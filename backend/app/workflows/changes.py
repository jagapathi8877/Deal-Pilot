from psycopg.errors import ExclusionViolation
from psycopg.types.range import Range
from pydantic import AwareDatetime, BaseModel, Field

from app.config import settings
from app.database import lock
from app.workflows.booking import IST


class Authorization(BaseModel):
    version: int = Field(ge=1)
    partner_reference: str = Field(min_length=2, max_length=200)
    customer_reference: str = Field(min_length=2, max_length=200)


class TimeChange(Authorization):
    starts_at: AwareDatetime
    ends_at: AwareDatetime


def booking_row(db, ctx, bid, version):
    if ctx.role != "owner":
        raise PermissionError("Owner approval required")
    r = db.execute(
        "select * from bookings where business_id=%s and id=%s and status in ('confirmed','awaiting_payment') and version=%s for update",
        (ctx.business, bid, version),
    ).fetchone()
    if not r:
        raise ValueError("Booking state or version has changed")
    lock(db, r["resource_id"])
    return r


def cancel(db, ctx, bid, auth):
    r = booking_row(db, ctx, bid, auth.version)
    db.execute(
        "update resource_reservations set released_at=now() where business_id=%s and booking_id=%s and released_at is null",
        (ctx.business, bid),
    )
    db.execute(
        "update bookings set status='cancelled',version=version+1 where business_id=%s and id=%s", (ctx.business, bid)
    )
    db.execute(
        """insert into scheduled_jobs(business_id,kind,action_key,payload,due_at,state)
    values(%s,'cancellation_review',%s,jsonb_build_object('customer_reference',%s::text,'partner_reference',%s::text),now(),'review')
    on conflict do nothing""",
        (ctx.business, str(bid), auth.customer_reference, auth.partner_reference),
    )
    db.execute(
        "insert into action_outbox(business_id,customer_id,booking_id,kind,state) values(%s,%s,%s,'calendar_cancel',%s) on conflict do nothing",
        (ctx.business, r["customer_id"], bid, "pending" if settings().calendar_enabled else "disabled"),
    )
    return {"state": "cancelled", "refund": "requires reconciliation"}


def reschedule(db, ctx, bid, change):
    r = booking_row(db, ctx, bid, change.version)
    if r["status"] != "confirmed":
        raise ValueError("Finalize or release the pending reservation before rescheduling")
    if (
        change.ends_at <= change.starts_at
        or change.starts_at.astimezone(IST).date() != r["starts_at"].astimezone(IST).date()
    ):
        raise ValueError("A date change requires updated requirements, a new quotation and fresh supplier approval")
    before = r["starts_at"] - r["slot"].lower
    after = r["slot"].upper - r["ends_at"]
    slot = Range(change.starts_at - before, change.ends_at + after, "[)")
    try:
        with db.transaction():
            db.execute(
                "update resource_reservations set slot=%s where business_id=%s and booking_id=%s and released_at is null",
                (slot, ctx.business, bid),
            )
            db.execute(
                "update vendor_reservations set slot=%s where business_id=%s and booking_id=%s and released_at is null",
                (slot, ctx.business, bid),
            )
            db.execute(
                "update bookings set starts_at=%s,ends_at=%s,slot=%s,version=version+1 where business_id=%s and id=%s",
                (change.starts_at, change.ends_at, slot, ctx.business, bid),
            )
            db.execute(
                """insert into booking_reschedules(business_id,customer_id,booking_id,previous_version,old_slot,new_slot,partner_reference,customer_reference,actor_id)
            values(%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                (
                    ctx.business,
                    r["customer_id"],
                    bid,
                    r["version"],
                    r["slot"],
                    slot,
                    change.partner_reference,
                    change.customer_reference,
                    ctx.user,
                ),
            )
    except ExclusionViolation as exc:
        raise ValueError("The new interval conflicts with an existing reservation") from exc
    db.execute(
        "update action_outbox set state=case when state='disabled' then 'disabled' else 'pending' end where business_id=%s and booking_id=%s and kind='calendar_sync'",
        (ctx.business, bid),
    )
    return {"state": "rescheduled", "version": change.version + 1}
