from google.auth.exceptions import GoogleAuthError
from googleapiclient.errors import HttpError

from app.integrations.calendar import remove, sync


def deliver(db, ctx, action_id, service, calendar_id):
    """The idempotent calendar ID survives an uncertain insert or response loss."""
    if ctx.role != "owner":
        raise PermissionError("Owner required")
    row = db.execute(
        "select * from action_outbox where business_id=%s and id=%s for update", (ctx.business, action_id)
    ).fetchone()
    if not row or row["state"] == "disabled":
        return "disabled"
    if row["state"] == "sent":
        return row["provider_event_ref"]
    booking = db.execute(
        "select * from bookings where business_id=%s and id=%s", (ctx.business, row["booking_id"])
    ).fetchone()
    cancel = row["kind"] == "calendar_cancel" and booking["status"] == "cancelled"
    if not cancel and (row["kind"] != "calendar_sync" or booking["status"] != "confirmed"):
        return "requires_reconciliation"
    try:
        ref = (remove if cancel else sync)(service, calendar_id, booking)
    except (HttpError, GoogleAuthError, OSError):
        db.execute(
            "update action_outbox set state='uncertain',attempts=attempts+1,error_code='calendar_unavailable' where business_id=%s and id=%s",
            (ctx.business, action_id),
        )
        return "sync_pending"
    db.execute(
        "update action_outbox set state='sent',provider_event_ref=%s,attempts=attempts+1,error_code=null where business_id=%s and id=%s",
        (ref, ctx.business, action_id),
    )
    return ref
