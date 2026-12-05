from datetime import time

from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field, model_validator

from app.database import lock


class Terms(BaseModel):
    guests_from: int = Field(gt=0)
    guests_to: int = Field(gt=0)
    selling_paise: int = Field(gt=0)
    start_time: time
    end_time: time
    setup_minutes: int = Field(ge=0, le=1440)
    cleanup_minutes: int = Field(ge=0, le=1440)
    supplier_terms_reference: str = Field(min_length=2, max_length=180)
    advance_paise: int = Field(gt=0)
    taxes: str = Field(min_length=1, max_length=400)
    exclusions: str = Field(min_length=1, max_length=400)
    payment: str = Field(min_length=1, max_length=400)
    cancellation: str = Field(min_length=1, max_length=400)

    @model_validator(mode="after")
    def consistent(self):
        if (
            self.guests_from > self.guests_to
            or self.advance_paise > self.selling_paise
            or self.start_time >= self.end_time
        ):
            raise ValueError("Invalid guest band, interval or advance")
        return self


def publish(db, ctx, terms):
    if ctx.role != "owner":
        raise PermissionError("Owner required")
    lock(db, ctx.business)
    metadata = terms.model_dump(mode="json", exclude={"selling_paise", "guests_from", "guests_to"})
    return db.execute(
        """insert into package_terms(business_id,version,guests,selling_paise,terms)
    select %s,coalesce(max(version),0)+1,int4range(%s::int,%s::int,'[]'),%s,%s from package_terms where business_id=%s returning version""",
        (ctx.business, terms.guests_from, terms.guests_to, terms.selling_paise, Jsonb(metadata), ctx.business),
    ).fetchone()
