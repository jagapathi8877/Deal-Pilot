def compare(db, ctx, service, day):
    if ctx.role not in ("owner", "staff"):
        raise PermissionError("Staff required")
    return db.execute(
        """select v.name,q.scope_label,q.amount_paise,q.reliability,q.available,q.id
    from vendor_quotations q join vendors v on (v.business_id,v.id)=(q.business_id,q.vendor_id)
    where q.business_id=%s and v.service=%s and v.approved and q.event_date=%s and q.valid_until>now()
    and q.available order by q.amount_paise,q.reliability desc""",
        (ctx.business, service, day),
    ).fetchall()


def authorize_task(db, ctx, task):
    if ctx.role != "owner":
        raise PermissionError("Owner required")
    row = db.execute(
        """update event_tasks t set state='approved' from bookings b where t.business_id=%s and t.id=%s
    and (b.business_id,b.id)=(t.business_id,t.booking_id) and b.status='confirmed' and t.state='proposed'
    returning t.id,t.vendor_id,t.state""",
        (ctx.business, task),
    ).fetchone()
    if not row:
        raise ValueError("Assignment is stale or unavailable")
    return row
