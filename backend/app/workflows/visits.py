from zoneinfo import ZoneInfo

from psycopg.errors import ExclusionViolation, NoDataFound


def propose(db, ctx, q):
    slot = db.execute(
        """select s.id,s.starts_at from visit_slots s join venues v on (v.business_id,v.id)=(s.business_id,s.venue_id)
    where s.business_id=%s and s.venue_id=%s and s.available and s.valid_until>now() and s.starts_at>now()
    and resource_day_open(v.id,(s.starts_at at time zone 'Asia/Kolkata')::date)
    order by starts_at limit 1""",
        (ctx.business, q["venue_id"]),
    ).fetchone()
    if not slot:
        return "We need a supplier-confirmed visit appointment.", {}
    local = slot["starts_at"].astimezone(ZoneInfo("Asia/Kolkata"))
    return f"A visit is available on {local:%Y-%m-%d at %H:%M} IST. Please confirm this appointment.", {
        "slot": str(slot["id"]),
        "quote": str(q["id"]),
    }


def confirm(db, ctx, q):
    receipt = db.execute(
        """select id,response from inbound_events where business_id=%s and customer_id=%s and response ? 'visit' order by received_at desc,id desc limit 1""",
        (ctx.business, ctx.customer),
    ).fetchone()
    if not receipt or receipt["response"]["visit"].get("quote") != str(q["id"]):
        return "Please request a new visit appointment for your current package."
    try:
        with db.transaction():
            db.execute("select confirm_visit(%s)", (receipt["id"],)).fetchone()
    except (ExclusionViolation, NoDataFound):
        return "The proposed time is no longer available. Please request a new appointment."
    return "Your venue visit is confirmed in the booking calendar."
