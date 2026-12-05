from datetime import date, datetime
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, Field

from app.database import policy


class RequestQuote(BaseModel):
    vendor_id: UUID
    event_date: date
    scope: str = Field(min_length=2, max_length=200)
    deadline: AwareDatetime


class QuoteReply(BaseModel):
    amount_paise: int = Field(gt=0, le=10**11)
    available: bool
    valid_until: AwareDatetime
    reference: str = Field(min_length=2, max_length=200)


def request(db, ctx, body):
    if ctx.role not in ("owner", "staff") or not policy(db, ctx.business)["permissions"]["vendor_quotes"]:
        raise PermissionError("Quotation requests need planner authorization")
    r = db.execute(
        """insert into quotation_requests(business_id,vendor_id,event_date,scope_label,deadline,created_by)
    select business_id,id,%s,%s,%s,%s from vendors where business_id=%s and id=%s and approved and %s>now()
    on conflict(business_id,vendor_id,event_date,scope_label,deadline) do update set deadline=excluded.deadline returning id,state""",
        (body.event_date, body.scope, body.deadline, ctx.user, ctx.business, body.vendor_id, body.deadline),
    ).fetchone()
    if not r:
        raise ValueError("Approved supplier and future deadline required")
    return r


def respond(db, ctx, rfq, body):
    if ctx.role != "vendor":
        raise PermissionError("Vendor membership required")
    row = db.execute(
        """select * from quotation_requests where business_id=%s and id=%s and state='requested' and deadline>=now()
    and partner_for(business_id,null,vendor_id) for update""",
        (ctx.business, rfq),
    ).fetchone()
    if not row:
        raise ValueError("Unknown or expired quotation request")
    if body.valid_until <= datetime.now(body.valid_until.tzinfo):
        raise ValueError("Quotation already expired")
    # Unknown reliability is handled as unscored; no supplier can assign its own score.
    db.execute(
        """insert into vendor_quotations(business_id,vendor_id,scope_label,event_date,amount_paise,available,reliability,valid_until,source_reference)
    values(%s,%s,%s,%s,%s,%s,0,%s,%s)""",
        (
            ctx.business,
            row["vendor_id"],
            row["scope_label"],
            row["event_date"],
            body.amount_paise,
            body.available,
            body.valid_until,
            body.reference,
        ),
    )
    db.execute("update quotation_requests set state='answered' where business_id=%s and id=%s", (ctx.business, rfq))
    return {"state": "answered"}
