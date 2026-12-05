from datetime import date
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from app.database import lock


class Rate(BaseModel):
    resource_id: UUID
    cost_paise: int = Field(gt=0, le=10**11)
    valid_from: date
    valid_to: date
    reference: str = Field(min_length=1, max_length=200)
    scope_label: str = Field(min_length=1, max_length=200)
    per_guest: bool = False
    minimum_guests: int = Field(ge=1)
    maximum_guests: int = Field(ge=1)
    simplified: bool = False

    @model_validator(mode="after")
    def bounds(self):
        if self.valid_to < self.valid_from or self.maximum_guests < self.minimum_guests:
            raise ValueError("Invalid validity or capacity interval")
        return self


def submit(db, ctx, rate):
    lock(db, rate.resource_id)
    args = {
        "b": ctx.business,
        "r": rate.resource_id,
        "c": rate.cost_paise,
        "start": rate.valid_from,
        "end": rate.valid_to,
        "s": rate.scope_label,
        "p": rate.per_guest,
        "lo": rate.minimum_guests,
        "hi": rate.maximum_guests,
        "simple": rate.simplified,
        "ref": rate.reference,
    }
    if ctx.role == "venue_manager":
        row = db.execute(
            """insert into venue_rates(business_id,venue_id,version,cost_paise,valid_dates,supplier_reference)
          select v.business_id,v.id,coalesce((select max(version) from venue_rates where business_id=v.business_id and venue_id=v.id),0)+1,%(c)s,
          daterange(%(start)s,%(end)s,'[]'),%(ref)s from venues v where v.business_id=%(b)s and v.id=%(r)s and partner_for(v.business_id,v.id,null) returning version""",
            args,
        ).fetchone()
    elif ctx.role == "vendor":
        row = db.execute(
            """insert into vendor_rates(business_id,vendor_id,version,scope_label,cost_paise,per_guest,guest_range,available_dates,simplified,supplier_reference)
          select v.business_id,v.id,coalesce((select max(version) from vendor_rates where business_id=v.business_id and vendor_id=v.id and scope_label=%(s)s),0)+1,
          %(s)s,%(c)s,%(p)s,int4range(%(lo)s::int,%(hi)s::int,'[]'),daterange(%(start)s,%(end)s,'[]'),%(simple)s,%(ref)s from vendors v
          where v.business_id=%(b)s and v.id=%(r)s and partner_for(v.business_id,null,v.id) returning version""",
            args,
        ).fetchone()
    else:
        raise PermissionError("Supplier membership required")
    if not row:
        raise PermissionError("Resource assignment required")
    return row
