from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.database import lock
from app.rag.retriever import index_pages


class ReviewedDocument(BaseModel):
    venue: UUID
    code: str = Field(min_length=2, max_length=80)
    title: str = Field(min_length=2, max_length=160)
    language: Literal["en", "te"]
    audience: Literal["customer", "staff"]
    pages: list[str] = Field(min_length=1, max_length=60)


def publish(db, ctx, doc):
    if ctx.role != "owner":
        raise PermissionError("Owner review required")
    if sum(len(s) for s in doc.pages) > 160000:
        raise ValueError("Document too large")
    lock(db, f"{ctx.business}:{doc.code}")
    row = db.execute(
        """insert into documents(business_id,venue_id,code,revision,title,audience,approved,synthetic)
    select v.business_id,v.id,%s,coalesce((select max(revision) from documents d where d.business_id=v.business_id and d.code=%s),0)+1,
    %s,%s,true,v.synthetic from venues v where v.business_id=%s and v.id=%s and v.approved returning id,revision""",
        (doc.code, doc.code, doc.title, doc.audience, ctx.business, doc.venue),
    ).fetchone()
    if not row:
        raise ValueError("Authorized venue required")
    count = index_pages(db, ctx.business, row["id"], doc.pages, doc.language)
    return {**row, "chunks": count}
