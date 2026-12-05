"""Claim and revalidate before delivery. Uncertain sends stay visible for reconciliation."""

from datetime import datetime
from zoneinfo import ZoneInfo

from app.agents.catalogue import venues
from app.database import lock, policy
from app.workflows.quotations import fresh


def prepare(db, ctx, job):
    row = db.execute(
        "select * from scheduled_jobs where id=%s and business_id=%s and kind='followup' and state in ('ready_for_delivery','requires_replanning') for update",
        (job, ctx.business),
    ).fetchone()
    if not row:
        return None
    follow = db.execute(
        "select * from followups where business_id=%s and id=%s for update", (ctx.business, row["payload"]["followup"])
    ).fetchone()
    lock(db, follow["customer_id"])
    consent = db.execute(
        "select allowed from consent_records where business_id=%s and customer_id=%s and purpose='follow_up'",
        (ctx.business, follow["customer_id"]),
    ).fetchone()
    clock = datetime.now(ZoneInfo("Asia/Kolkata"))
    if (
        follow["state"] != "scheduled"
        or not consent
        or not consent["allowed"]
        or not policy(db, ctx.business)["permissions"]["followups"]
    ):
        db.execute("update scheduled_jobs set state='cancelled' where business_id=%s and id=%s", (ctx.business, job))
        return None
    if not 9 <= clock.hour < 20 or follow["due_at"] > clock:
        return None
    recipient = db.execute(
        "select chat_ref from channel_identities where business_id=%s and customer_id=%s and provider='telegram' and account_ref='customer' and active",
        (ctx.business, follow["customer_id"]),
    ).fetchone()
    if not recipient:
        return None
    q = db.execute(
        "select * from quotations where business_id=%s and id=%s", (ctx.business, follow["quote_id"])
    ).fetchone()
    if fresh(db, ctx, q):
        message = f"Godavari Events is following up as agreed about quotation v{q['version']} for {q['public_snapshot']['venue']}. Would you like to discuss it?"
    else:
        req = db.execute(
            "select details from wedding_requirements where business_id=%s and lead_id=%s order by version desc limit 1",
            (ctx.business, q["lead_id"]),
        ).fetchone()
        alternatives = venues(db, ctx, req["details"])
        message = "Godavari Events is following up as agreed. Your earlier quotation needs rechecking. " + (
            "Current partner options include " + ", ".join(x["name"] for x in alternatives[:2]) + "."
            if alternatives
            else "May we check another date or area?"
        )
    db.execute("update followups set state='sending' where id=%s and business_id=%s", (follow["id"], ctx.business))
    db.execute(
        "update scheduled_jobs set state='sending',lease_until=now()+interval '90 seconds' where id=%s and business_id=%s",
        (job, ctx.business),
    )
    return recipient["chat_ref"], message, follow["id"]
