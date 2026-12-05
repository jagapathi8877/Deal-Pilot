"""Verified Razorpay test events, invoked only by a configured test adapter."""

from hashlib import sha256

from app.database import lock
from app.integrations.payments import captured, settle


def receive(db, ctx, order_ref, event_ref, raw, signature, secret):
    record = db.execute(
        "select * from payment_intents where business_id=%s and order_ref=%s and test_mode", (ctx.business, order_ref)
    ).fetchone()
    if not record or not event_ref:
        raise ValueError("Unknown test order or missing event ID")
    payment_id = captured(raw, signature, secret, record["order_ref"], record["expected_paise"])
    lock(db, f"razorpay:{ctx.business}:{event_ref}")
    digest = sha256(raw).digest()
    existing = db.execute(
        "select body_digest,outcome from payment_webhook_receipts where business_id=%s and event_ref=%s",
        (ctx.business, event_ref),
    ).fetchone()
    if existing:
        if bytes(existing["body_digest"]) != digest:
            raise ValueError("Conflicting provider event ID")
        return existing["outcome"]
    outcome = settle(
        db, ctx, record["booking_id"], payment_id, record["expected_paise"], "razorpay", record["expected_paise"]
    )
    db.execute(
        "insert into payment_webhook_receipts values(%s,%s,%s,%s,%s)",
        (ctx.business, event_ref, order_ref, digest, outcome),
    )
    return outcome
