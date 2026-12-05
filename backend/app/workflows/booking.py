from datetime import datetime, timedelta
from hashlib import sha256
from zoneinfo import ZoneInfo

from psycopg.errors import ExclusionViolation

from app.database import lock, policy
from app.workflows.quotations import fresh, request_action

IST = ZoneInfo("Asia/Kolkata")


def accept(db, ctx, q, req, key):
    if not fresh(db, ctx, q):
        return "This quotation has changed or expired. Please request a current package."
    from datetime import time

    terms = q["agreed_terms"] or {}
    if q["public_snapshot"]["synthetic"]:
        start_time, end_time, before, after = "09:00", "17:00", 60, 60
    else:
        needed = (
            "start_time",
            "end_time",
            "setup_minutes",
            "cleanup_minutes",
            "supplier_terms_reference",
            "advance_paise",
        )
        if any(terms.get(k) is None for k in needed):
            return "Please obtain supplier-confirmed terms, exact start and end times, buffers and advance before reserving."
        start_time, end_time, before, after = (terms[k] for k in needed[:4])
    start = datetime.combine(datetime.fromisoformat(req["event_date"]).date(), time.fromisoformat(start_time), IST)
    end = datetime.combine(start.date(), time.fromisoformat(end_time), IST)
    if end <= start or min(before, after) < 0:
        raise ValueError("Invalid reservation interval")
    db.execute(
        "insert into quote_acceptances(business_id,customer_id,quote_id,quote_version) values(%s,%s,%s,%s) on conflict do nothing",
        (ctx.business, ctx.customer, q["id"], q["version"]),
    )
    rid = db.execute(
        "select resource_id from venues where business_id=%s and id=%s", (ctx.business, q["venue_id"])
    ).fetchone()["resource_id"]
    db.execute(
        """insert into bookings(business_id,customer_id,quote_id,quote_version,venue_id,resource_id,purpose,starts_at,ends_at,slot,time_zone,request_key,request_digest)
    values(%s,%s,%s,%s,%s,%s,'wedding',%s,%s,tstzrange(%s,%s,'[)'),'Asia/Kolkata',%s,%s) on conflict(business_id,customer_id,request_key) do nothing""",
        (
            ctx.business,
            ctx.customer,
            q["id"],
            q["version"],
            q["venue_id"],
            rid,
            start,
            end,
            start - timedelta(minutes=before),
            end + timedelta(minutes=after),
            "accept:" + str(q["id"]),
            sha256(key.encode()).digest(),
        ),
    )
    request_action(db, ctx, q, "booking", q["selling_paise"])
    held = db.execute("select authorized_hold(%s) held", (q["id"],)).fetchone()["held"]
    if policy(db, ctx.business)["permissions"]["confirm_bookings"]:
        return ("A 30-minute temporary hold is recorded." if held else "Your accepted package is saved.") + (
            " The planner will verify the partner confirmation and advance under the current booking policy."
        )
    if held:
        return "A 30-minute temporary hold is recorded. Manager approval, partner confirmation and a verified advance are pending."
    return "Your accepted package is saved. Final resource checks, manager approval and a verified advance are pending."


def decide(db, ctx, action_id, decision, reference=None, *, standing_policy=False):
    if standing_policy:
        lock(db, ctx.business)
        if ctx.role not in ("owner", "staff") or not policy(db, ctx.business)["permissions"]["confirm_bookings"]:
            raise PermissionError("The current policy requires an individual owner decision")
    elif ctx.role != "owner":
        raise PermissionError("Owner approval required")
    action = db.execute(
        "select * from action_requests where business_id=%s and id=%s for update", (ctx.business, action_id)
    ).fetchone()
    if not action:
        raise ValueError("Unknown action")
    if standing_policy and (
        action["kind"] != "booking" or decision != "approved" or not reference or not reference.strip()
    ):
        raise ValueError("Standing authorization requires a booking and verified partner reference")
    if action["state"] != "pending":
        return action["state"]
    lock(db, action["customer_id"])
    q = db.execute(
        "select * from quotations where business_id=%s and id=%s", (ctx.business, action["quote_id"])
    ).fetchone()
    existing_hold = db.execute(
        "select r.id from resource_reservations r join bookings b on (b.business_id,b.id)=(r.business_id,r.booking_id) where b.business_id=%s and b.quote_id=%s and b.purpose='wedding' and r.released_at is null and r.expires_at>now()",
        (ctx.business, q["id"]),
    ).fetchone()
    if (
        not fresh(db, ctx, q, check_slot=not existing_hold)
        or not db.execute("select %s::timestamptz>now() ok", (action["expires_at"],)).fetchone()["ok"]
    ):
        decision = "stale"
    if decision == "approved" and action["kind"] == "booking":
        if not reference or not reference.strip():
            raise ValueError("Partner confirmation reference required")
        booking = db.execute(
            "select * from bookings where business_id=%s and quote_id=%s and purpose='wedding' and status='pending_approval' for update",
            (ctx.business, q["id"]),
        ).fetchone()
        if not booking:
            raise ValueError("No matching accepted reservation")
        lock(db, booking["resource_id"])
        db.execute("select expire_resource_holds(%s)", (booking["resource_id"],))
        if not existing_hold:
            try:
                with db.transaction():
                    db.execute(
                        "insert into resource_reservations(business_id,customer_id,booking_id,resource_id,slot,expires_at) values(%s,%s,%s,%s,%s,now()+interval '30 minutes')",
                        (ctx.business, booking["customer_id"], booking["id"], booking["resource_id"], booking["slot"]),
                    )
                    for vendor in sorted({i["vendor_id"] for i in q["rate_evidence"]}):
                        db.execute(
                            "insert into vendor_reservations(business_id,booking_id,vendor_id,slot) values(%s,%s,%s,%s)",
                            (ctx.business, booking["id"], vendor, booking["slot"]),
                        )
            except ExclusionViolation:
                decision = "stale"
        if decision == "approved":
            db.execute(
                "insert into approvals(business_id,customer_id,booking_id,booking_version,quote_id,quote_version,policy_version,decision,decided_by,partner_reference,authorization_basis) values(%s,%s,%s,%s,%s,%s,%s,'approved',%s,%s,%s)",
                (
                    ctx.business,
                    booking["customer_id"],
                    booking["id"],
                    booking["version"],
                    q["id"],
                    q["version"],
                    q["policy_version"],
                    ctx.user,
                    reference,
                    "standing_policy" if standing_policy else "owner",
                ),
            )
            db.execute(
                "update bookings set status='awaiting_payment' where business_id=%s and id=%s",
                (ctx.business, booking["id"]),
            )
    if action["kind"] == "booking" and decision in ("rejected", "stale"):
        if existing_hold:
            db.execute(
                "update resource_reservations set released_at=now() where business_id=%s and id=%s",
                (ctx.business, existing_hold["id"]),
            )
        db.execute(
            "update bookings set status='rejected' where business_id=%s and quote_id=%s and status='pending_approval'",
            (ctx.business, q["id"]),
        )
    db.execute(
        "update action_requests set state=%s,actor_id=%s where business_id=%s and id=%s",
        (decision, ctx.user, ctx.business, action_id),
    )
    return decision
