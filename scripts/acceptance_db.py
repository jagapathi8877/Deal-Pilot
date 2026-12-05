"""Exercise two independent SQL sessions and persisted approvals in an isolated fictional QA business."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4
import json, sys
import psycopg
from env_support import ROOT, settings as private
from seed import seed

sys.path.insert(0, str(ROOT / "backend"))
from app.config import settings
from app.database import transaction, staff_context, customer_context, scope
from app.agents.intake import Interpretation
from app.workflows.sales_graph import handle
from app.workflows.owner import approval, incident, report
from signed_booking_fixture import pay,mirror_fixture
from app.workflows.quotations import latest_quote, fresh
from app.agents.catalogue import venues


def run():
    code = "GODAVARI_EVENTS_ACCEPTANCE"
    seed(code=code)
    cfg = settings()
    cfg.business_code = code
    with psycopg.connect(private()["DATABASE_URL"]) as admin:
        b, uid = admin.execute(
            """select test.id,m.user_id from dealpilot.businesses test,dealpilot.businesses demo
          join dealpilot.business_memberships m on m.business_id=demo.id and m.role='owner' and m.active
          where test.code=%s and test.synthetic and demo.code='GODAVARI_EVENTS' and demo.synthetic""",
            (code,),
        ).fetchone()
        admin.execute(
            "insert into dealpilot.business_memberships values(%s,%s,'owner',true) on conflict do nothing",
            (b, uid),
        )
    runid = str(uuid4())
    turns = json.loads((ROOT / "evals/walkthrough.json").read_text(encoding="utf8"))
    prepared = []
    confirmed = None
    try:
        for n in range(2):
            sender = runid + str(n)
            with transaction() as db:
                ctx = customer_context(db, "replay", "race", sender, sender)
                for i in (0, 1, 3, 8):
                    text, expected = turns[i]
                    if i == 8:
                        text = "We accept the ₹4.50 lakh package."
                        expected = {"intent": "accept", "offer_paise": 45000000}
                    handle(
                        db,
                        ctx,
                        "replay",
                        "race",
                        sender,
                        sender + str(i),
                        text,
                        lambda *_: Interpretation(**expected),
                    )
                q = latest_quote(db, ctx)
                assert q and q["version"] == 1
                assert (
                    len(
                        venues(
                            db,
                            ctx,
                            {
                                "guest_count": 500,
                                "event_date": "2027-02-15",
                                "city": "Rajahmundry",
                                "ac": True,
                                "budget_paise": 50000000,
                            },
                        )
                    )
                    == 0
                )
                # RLS forbids reading another customer's CRM and quote.
                if prepared:
                    assert not db.execute(
                        "select id from quotations where id=%s", (prepared[0][2],)
                    ).fetchone()
                action = db.execute(
                    "select id from action_requests where business_id=%s and customer_id=%s and kind='booking'",
                    (b, ctx.customer),
                ).fetchone()["id"]
                booking = db.execute(
                    "select id from bookings where business_id=%s and quote_id=%s",
                    (b, q["id"]),
                ).fetchone()["id"]
                prepared.append((action, booking, q["id"]))
            with transaction() as db:
                assert approval(db, staff_context(db, uid), action) == "pending"
        barrier = Barrier(2)

        def compete(p):
            barrier.wait(timeout=20)
            with transaction() as db:
                return approval(
                    db,
                    staff_context(db, uid),
                    p[0],
                    "approved",
                    "QA synthetic partner confirmation",
                )

        with ThreadPoolExecutor(max_workers=2) as workers:
            results = list(workers.map(compete, prepared))
        assert sorted(results) == ["approved", "stale"], results
        confirmed = prepared[results.index("approved")][1]
        with transaction() as db:
            owner = staff_context(db, uid)
            assert pay(db, owner, confirmed, runid, 45000000) == "verified"
            assert pay(db, owner, confirmed, runid, 45000000) == "verified"
            assert (
                db.execute(
                    "select count(*) n from action_outbox where business_id=%s and booking_id=%s and state='disabled'",
                    (b, confirmed),
                ).fetchone()["n"]
                == 1
            )
            assert "owner" in incident(db, owner, confirmed, "vendor_cancellation")
            tasks = db.execute(
                "select count(*) n from event_tasks where business_id=%s and booking_id=%s",
                (b, confirmed),
            ).fetchone()["n"]
            assert tasks == 4
            assert report(db, owner)["confirmed"] >= 1
            mirror_fixture(db,owner,confirmed)
        print(
            "PASS: distinct customer RLS, unavailable day, durable approval interrupt and resume, concurrent booking, four vendor holds, one fixture payment, one disabled calendar action, four event tasks, incident and BI."
        )
    finally:
        # Release only this run's generated QA reservations, leaving its trace for inspection.
        with psycopg.connect(private()["DATABASE_URL"]) as db:
            for _, booking, _ in prepared:
                args = (b, booking)
                db.execute(
                    "update dealpilot.resource_reservations set released_at=now() where business_id=%s and booking_id=%s and released_at is null",
                    args,
                )
                db.execute(
                    "update dealpilot.bookings set status='cancelled' where business_id=%s and id=%s and status in ('confirmed','awaiting_payment','pending_approval')",
                    args,
                )


if __name__ == "__main__":
    run()
