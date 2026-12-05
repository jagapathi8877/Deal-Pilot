"""Signed offline Razorpay contract and explicit fixture path; no gateway connection is enabled."""

import hashlib
import hmac
import json

from app.config import settings
from app.database import lock
from app.workflows.quotations import fresh


def captured(raw, signature, secret, order, amount):
    if not secret or not hmac.compare_digest(signature, hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()):
        raise ValueError("Invalid payment signature")
    event = json.loads(raw)
    p = event["payload"]["payment"]["entity"]
    if (event["event"], p["status"], p["order_id"], p["currency"], p["amount"]) != (
        "payment.captured",
        "captured",
        order,
        "INR",
        amount,
    ):
        raise ValueError("Unexpected payment event or association")
    return p["id"]


def mock_payment(db, ctx, booking, event, amount):
    return settle(db, ctx, booking, event, amount, "fixture", None)


def settle(db, ctx, booking, event, amount, provider, expected):
    if provider not in ("fixture", "razorpay"):
        raise ValueError("Unsupported payment source")
    if ctx.role != "owner":
        raise PermissionError("Owner required")
    row = db.execute(
        "select b.*,t.synthetic from bookings b join businesses t on t.id=b.business_id where b.business_id=%s and b.id=%s for update of b",
        (ctx.business, booking),
    ).fetchone()
    if not row or (provider == "fixture" and not row["synthetic"]):
        raise ValueError("Offline fixture limited to synthetic bookings")
    previous = db.execute(
        "select booking_id,amount_paise,state from payments where business_id=%s and provider=%s and event_ref=%s",
        (ctx.business, provider, event),
    ).fetchone()
    if previous:
        if previous["booking_id"] != row["id"] or amount != previous["amount_paise"]:
            raise ValueError("Payment event mismatch")
        return previous["state"]
    q = db.execute(
        "select * from quotations where business_id=%s and id=%s", (ctx.business, row["quote_id"])
    ).fetchone()
    # The PDF specifies no numeric advance; this offline fixture uses the full accepted amount.
    if amount != (expected if expected is not None else q["selling_paise"]):
        raise ValueError("Fixture amount mismatch")
    lock(db, row["resource_id"])
    hold = db.execute(
        "select id from resource_reservations where business_id=%s and booking_id=%s and released_at is null and expires_at>now() for update",
        (ctx.business, booking),
    ).fetchone()
    authorized = db.execute(
        "select id from approvals where business_id=%s and booking_id=%s and booking_version=%s and quote_version=%s and policy_version=%s and decision='approved' and partner_reference is not null",
        (ctx.business, booking, row["version"], q["version"], q["policy_version"]),
    ).fetchone()
    valid = row["status"] == "awaiting_payment" and hold and authorized and fresh(db, ctx, q, check_slot=False)
    state = "verified" if valid else "reconciliation"
    db.execute(
        "insert into payments(business_id,customer_id,booking_id,provider,event_ref,amount_paise,currency,state,synthetic) values(%s,%s,%s,%s,%s,%s,'INR',%s,%s)",
        (ctx.business, row["customer_id"], booking, provider, event, amount, state, provider == "fixture"),
    )
    if valid:
        db.execute(
            "insert into events(business_id,booking_id) values(%s,%s) on conflict do nothing", (ctx.business, booking)
        )
        db.execute("update bookings set status='confirmed' where business_id=%s and id=%s", (ctx.business, booking))
        db.execute(
            "update resource_reservations set expires_at=null where business_id=%s and booking_id=%s",
            (ctx.business, booking),
        )
        db.execute(
            "insert into action_outbox(business_id,customer_id,booking_id,kind,state) values(%s,%s,%s,'calendar_sync',%s) on conflict do nothing",
            (ctx.business, row["customer_id"], booking, "pending" if settings().calendar_enabled else "disabled"),
        )
        for item in q["rate_evidence"]:
            db.execute(
                "insert into event_tasks(business_id,booking_id,vendor_id,scope_label,due_at) values(%s,%s,%s,%s,%s) on conflict do nothing",
                (ctx.business, booking, item["vendor_id"], item["scope"], row["starts_at"]),
            )
        for audience in ("customer", "vendors"):
            db.execute(
                "insert into scheduled_jobs(business_id,kind,action_key,payload,due_at,state) values(%s,'notification',%s,jsonb_build_object('booking',%s::text),now(),'awaiting_consent') on conflict do nothing",
                (ctx.business, audience + ":" + str(booking), str(booking)),
            )
    return state
