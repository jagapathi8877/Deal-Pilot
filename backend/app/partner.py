from datetime import date

from pydantic import BaseModel, Field

from app.database import lock


class Update(BaseModel):
    state: str
    day: date | None = None
    reference: str = Field(min_length=1, max_length=200)


def resources(db, ctx):
    if ctx.role == "vendor":
        return db.execute(
            "select t.id,t.scope_label,t.state,t.due_at from event_tasks t where business_id=%s and partner_for(business_id,null,vendor_id) order by due_at",
            (ctx.business,),
        ).fetchall()
    if ctx.role == "venue_manager":
        return db.execute(
            "select id,name,capacity from venues where business_id=%s and partner_for(business_id,id,null) order by name",
            (ctx.business,),
        ).fetchall()
    raise PermissionError("Partner role required")


def update(db, ctx, resource, body):
    if ctx.role == "vendor":
        if body.state not in ("accepted", "declined", "complete"):
            raise ValueError("Invalid vendor decision")
        expected = "accepted" if body.state == "complete" else "approved"
        r = db.execute(
            "update event_tasks set state=%s,partner_reference=%s,partner_actor=%s,partner_updated_at=now() where business_id=%s and id=%s and state=%s and partner_for(business_id,null,vendor_id) returning id",
            (body.state, body.reference, ctx.user, ctx.business, resource, expected),
        ).fetchone()
    elif ctx.role == "venue_manager":
        if not body.day or body.state not in ("available", "unavailable"):
            raise ValueError("Date and availability required")
        lock(db, resource)
        r = db.execute(
            """insert into venue_availability(business_id,venue_id,event_date,revision,state,source_label,checked_at,valid_until,supplier_reference)
        select v.business_id,v.id,%s,coalesce((select max(revision) from venue_availability a where a.business_id=v.business_id and venue_id=v.id and event_date=%s and purpose='wedding'),0)+1,
        %s,'Partner update',now(),now()+interval '24 hours',%s from venues v where v.business_id=%s and v.id=%s and partner_for(v.business_id,v.id,null) returning id""",
            (body.day, body.day, body.state, body.reference, ctx.business, resource),
        ).fetchone()
    else:
        raise PermissionError("Partner role required")
    if not r:
        raise ValueError("Resource unavailable or action is stale")
    return r
