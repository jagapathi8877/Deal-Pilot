"""Exercise the two initially disabled standing permissions inside a rolled-back QA transaction."""

import sys
from contextlib import ExitStack
from uuid import uuid4

import psycopg
from psycopg.rows import dict_row

from env_support import ROOT, settings as private

sys.path.insert(0, str(ROOT / "backend"))
from app.agents.intake import Interpretation
from app.config import settings
from app.database import customer_context, policy, scope, staff_context
from app.integrations.test_orders import create
from app.integrations.test_gateway import receive
from app.workflows.booking import decide
from app.workflows.finance import record_expense
from app.workflows.owner import update_policy
from app.workflows.sales_graph import handle


def denied(operation):
    try:
        operation()
    except PermissionError:
        return
    raise AssertionError("Action should require individual owner approval")


def run():
    code = "GODAVARI_EVENTS_ACCEPTANCE"
    settings().business_code = code
    staff_id = uuid4()
    sender = str(uuid4())
    with ExitStack() as stack:
        admin = stack.enter_context(
            psycopg.connect(private()["DATABASE_URL"], row_factory=dict_row)
        )
        db = admin
        b = db.execute(
            "select id from dealpilot.businesses where code=%s and synthetic", (code,)
        ).fetchone()["id"]
        owner_id = db.execute(
            "select user_id from dealpilot.business_memberships where business_id=%s and active and role='owner'",
            (b,),
        ).fetchone()["user_id"]
        db.execute("insert into auth.users(id) values(%s)", (staff_id,))
        db.execute("insert into dealpilot.users(id) values(%s)", (staff_id,))
        db.execute(
            "insert into dealpilot.business_memberships(business_id,user_id,role) values(%s,%s,'staff')",
            (b, staff_id),
        )
        vendor_id = uuid4()
        db.execute("insert into auth.users(id) values(%s)", (vendor_id,))
        db.execute("insert into dealpilot.users(id) values(%s)", (vendor_id,))
        db.execute(
            "insert into dealpilot.business_memberships(business_id,user_id,role) values(%s,%s,'vendor')",
            (b, vendor_id),
        )
        db.execute(
            "insert into dealpilot.partner_access(business_id,user_id,vendor_id) select business_id,%s,id from dealpilot.vendors where business_id=%s and synthetic",
            (vendor_id, b),
        )
        admin.commit()

        def release_fixture():
            admin.execute(
                "delete from dealpilot.partner_access where business_id=%s and user_id=%s",
                (b, vendor_id),
            )
            admin.execute(
                "delete from dealpilot.business_memberships where business_id=%s and user_id=%s",
                (b, vendor_id),
            )
            admin.execute("delete from dealpilot.users where id=%s", (vendor_id,))
            admin.execute("delete from auth.users where id=%s", (vendor_id,))
            admin.execute(
                "delete from dealpilot.business_memberships where business_id=%s and user_id=%s",
                (b, staff_id),
            )
            admin.execute("delete from dealpilot.users where id=%s", (staff_id,))
            admin.execute("delete from auth.users where id=%s", (staff_id,))
            admin.commit()

        stack.callback(release_fixture)
        db = stack.enter_context(
            psycopg.connect(
                private()["DEALPILOT_LIVE_DATABASE_URL"], row_factory=dict_row
            )
        )
        db.execute("set local role dealpilot_intake")
        db.execute(
            "set local search_path=dealpilot,dealpilot_checkpoints,extensions,public"
        )
        staff = staff_context(db, staff_id)
        denied(
            lambda: decide(
                db, staff, uuid4(), "approved", "fixture", standing_policy=True
            )
        )
        denied(lambda: record_expense(db, staff, uuid4(), 10000, "fixture"))
        owner = staff_context(db, owner_id)
        old = policy(db, b)
        update_policy(
            db,
            owner,
            old["version"],
            old["permissions"] | {"vendor_expenses": True, "confirm_bookings": True},
            old["margin"],
            old["discount"],
        )
        ctx = customer_context(db, "replay", "authority", sender, sender)
        for stage, fields in enumerate(
            (
                dict(
                    intent="quote",
                    city="Rajahmundry",
                    guest_count=500,
                    budget_paise=50000000,
                    event_date="2027-02-14",
                    areas=["Morampudi"],
                    services=["venue", "catering", "decoration", "photography"],
                    ac=True,
                ),
                dict(intent="accept", offer_paise=45000000),
            )
        ):
            handle(
                db,
                ctx,
                "replay",
                "authority",
                sender,
                sender + str(stage),
                str(fields),
                lambda *_: Interpretation(**fields),
            )
        scope(db, staff)
        action = db.execute(
            "select id from action_requests where business_id=%s and customer_id=%s and kind='booking'",
            (b, ctx.customer),
        ).fetchone()["id"]
        booking = db.execute(
            "select id from bookings where business_id=%s and customer_id=%s and purpose='wedding'",
            (b, ctx.customer),
        ).fetchone()["id"]
        denied(
            lambda: decide(
                db, staff, action, "approved", "unpermitted individual decision"
            )
        )
        assert (
            decide(
                db,
                staff,
                action,
                "approved",
                "QA venue confirmation",
                standing_policy=True,
            )
            == "approved"
        )
        basis = db.execute(
            "select authorization_basis,decided_by from approvals where business_id=%s and booking_id=%s",
            (b, booking),
        ).fetchone()
        assert basis == {
            "authorization_basis": "standing_policy",
            "decided_by": staff_id,
        }
        assert (
            db.execute(
                "select status from bookings where business_id=%s and id=%s",
                (b, booking),
            ).fetchone()["status"]
            == "awaiting_payment"
        )
        scope(db, owner)
        import httpx, json, hmac, hashlib, secrets

        def gateway(request):
            if request.method == "GET":
                return httpx.Response(200, json={"items": []})
            return httpx.Response(
                200, json={**json.loads(request.content), "id": "order_" + sender}
            )

        with httpx.Client(transport=httpx.MockTransport(gateway)) as client:
            order = create(db, owner, booking, client, "rzp_test_fixture", "fixture")
            assert (
                create(db, owner, booking, client, "rzp_test_fixture", "fixture")
                == order
            )
        secret = secrets.token_hex(16)

        def captured(amount):
            raw = json.dumps(
                {
                    "event": "payment.captured",
                    "payload": {
                        "payment": {
                            "entity": {
                                "id": "pay_" + sender,
                                "order_id": order["order_id"],
                                "amount": amount,
                                "currency": "INR",
                                "status": "captured",
                            }
                        }
                    },
                }
            ).encode()
            return raw, hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()

        raw, signature = captured(45000000)
        for _ in range(2):
            assert (
                receive(db, owner, order["order_id"], sender, raw, signature, secret)
                == "verified"
            )
        assert (
            db.execute(
                "select count(*) as n from payment_webhook_receipts where business_id=%s and event_ref=%s",
                (b, sender),
            ).fetchone()["n"]
            == 1
        )
        scope(db, staff)
        assert record_expense(db, staff, booking, 10000, sender) == record_expense(
            db, staff, booking, 10000, sender
        )
        assert (
            db.execute(
                "select recorded_by from expense_records where business_id=%s and booking_id=%s",
                (b, booking),
            ).fetchone()["recorded_by"]
            == staff_id
        )
        from app.agents.vendor import authorize_task
        from app.partner import Update, update
        from app.workflows.finance import resolve_incident, close_event
        from app.workflows.owner import incident

        scope(db, owner)
        incident(db, owner, booking, "catering_delay")
        issue = db.execute(
            "select id from event_incidents where business_id=%s and booking_id=%s",
            (b, booking),
        ).fetchone()["id"]
        tasks = db.execute(
            "select id from event_tasks where business_id=%s and booking_id=%s",
            (b, booking),
        ).fetchall()
        assert len(tasks) == 4
        for task in tasks:
            authorize_task(db, owner, task["id"])
        vendor = staff_context(db, vendor_id)
        for task in tasks:
            for state in ("accepted", "complete"):
                update(
                    db,
                    vendor,
                    task["id"],
                    Update(state=state, reference="QA vendor receipt " + state),
                )
        scope(db, owner)
        try:
            close_event(db, owner, booking)
        except ValueError:
            pass
        else:
            raise AssertionError("Unresolved incident allowed financial close")
        assert (
            resolve_incident(db, owner, issue, "QA catering receipt")["state"]
            == "resolved"
        )
        assert close_event(db, owner, booking)["id"]
        assert (
            db.execute(
                "select realized_contribution_paise from event_profitability where business_id=%s and booking_id=%s",
                (b, booking),
            ).fetchone()["realized_contribution_paise"]
            == 44990000
        )
        db.rollback()
    print(
        "PASS: default denial, owner policy version, partner evidence, standing booking authorization, payment gate, expense attribution and replay."
    )


if __name__ == "__main__":
    run()
