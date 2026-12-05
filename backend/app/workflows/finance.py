from app.database import lock, policy


def record_expense(db, ctx, booking, amount, reference):
    lock(db, ctx.business)
    if ctx.role != "owner" and not (ctx.role == "staff" and policy(db, ctx.business)["permissions"]["vendor_expenses"]):
        raise PermissionError("Owner sign-off required")
    if not reference.strip() or amount <= 0:
        raise ValueError("Receipt and positive amount required")
    row = db.execute(
        "select id from events where business_id=%s and booking_id=%s and state<>'completed' for update",
        (ctx.business, booking),
    ).fetchone()
    if not row:
        raise ValueError("Open contracted event required")
    db.execute(
        "insert into expense_records(business_id,booking_id,amount_paise,receipt_ref) values(%s,%s,%s,%s) on conflict do nothing",
        (ctx.business, booking, amount, reference),
    )
    expense = db.execute(
        "select id,amount_paise from expense_records where business_id=%s and booking_id=%s and receipt_ref=%s",
        (ctx.business, booking, reference),
    ).fetchone()
    if expense["amount_paise"] != amount:
        raise ValueError("Receipt already assigned another amount")
    return expense


def resolve_incident(db, ctx, incident, reference):
    if ctx.role != "owner":
        raise PermissionError("Owner required")
    if not reference.strip():
        raise ValueError("Verified recovery reference required")
    row = db.execute(
        """select i.booking_id,i.state from event_incidents i join bookings b
        on (b.business_id,b.id)=(i.business_id,i.booking_id) where i.business_id=%s and i.id=%s
        and b.status='confirmed' and b.version=i.booking_version for update of i""",
        (ctx.business, incident),
    ).fetchone()
    if not row:
        raise ValueError("Unknown or superseded incident")
    if row["state"] == "review":
        db.execute(
            "insert into scheduled_jobs(business_id,kind,action_key,payload,due_at,state) values(%s,'incident_resolution',%s,jsonb_build_object('reference',%s::text,'owner',%s::text),now(),'complete') on conflict do nothing",
            (ctx.business, str(incident), reference, str(ctx.user)),
        )
        db.execute(
            "update event_incidents set state='resolved' where business_id=%s and id=%s", (ctx.business, incident)
        )
    return {"state": "resolved"}


def close_event(db, ctx, booking):
    if ctx.role != "owner":
        raise PermissionError("Owner required")
    row = db.execute(
        """update events e set state='completed',completed_at=now() where business_id=%s and booking_id=%s
    and exists(select from bookings b where b.business_id=e.business_id and b.id=e.booking_id and b.status='confirmed')
    and e.state<>'completed'
    and exists(select from event_tasks where business_id=e.business_id and booking_id=e.booking_id)
    and not exists(select from event_tasks where business_id=e.business_id and booking_id=e.booking_id and state<>'complete')
    and not exists(select from event_incidents where business_id=e.business_id and booking_id=e.booking_id and state='review')
    and exists(select from expense_records where business_id=e.business_id and booking_id=e.booking_id) returning id""",
        (ctx.business, booking),
    ).fetchone()
    if not row:
        raise ValueError("Verify vendor completion, incidents and expenses before financial close")
    return row
