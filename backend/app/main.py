from contextlib import asynccontextmanager
from typing import Annotated, Literal
from uuid import UUID

import httpx
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field, StrictBool

from app.config import settings
from app.database import checkpoint_pool, pool, staff_context, transaction
from app.workflows.operations_graph import run as run_operations
from app.workflows.owner import approval, desk, update_policy


@asynccontextmanager
async def lifespan(app):
    yield
    for factory in (pool, checkpoint_pool):
        if factory.cache_info().currsize:
            factory().close()
            factory.cache_clear()


app = FastAPI(title="DealPilot AI", version="0.1.0", lifespan=lifespan)


def identity(authorization: str = Header(default="")):
    if not authorization.startswith("Bearer "):
        raise HTTPException(401, "Sign in required")
    cfg = settings()
    with httpx.Client(timeout=8) as client:
        r = client.get(
            cfg.supabase_url + "/auth/v1/user",
            headers={"apikey": cfg.supabase_publishable_key, "Authorization": authorization},
        )
    if r.status_code != 200:
        raise HTTPException(401, "Session expired or invalid")
    return UUID(r.json()["id"])


VerifiedUser = Annotated[UUID, Depends(identity)]


@app.exception_handler(PermissionError)
async def forbidden(request, exc):
    return JSONResponse({"detail": str(exc)}, 403)


@app.exception_handler(ValueError)
async def conflict(request, exc):
    return JSONResponse({"detail": str(exc)}, 409)


@app.get("/health")
def health():
    with transaction() as db:
        db.execute("select 1")
    from app.config import settings

    cfg = settings()
    return {
        "database": "connected",
        "whatsapp": "enabled" if cfg.waha_connected else "disconnected",
        "calendar": "enabled" if cfg.calendar_enabled else "disconnected",
        "razorpay": "test_enabled" if cfg.razorpay_test_enabled else "deferred",
    }


@app.get("/api/me")
def me(user: VerifiedUser):
    with transaction() as db:
        ctx = staff_context(db, user)
        return {"business": ctx.business, "role": ctx.role}


@app.get("/api/desk/{module}")
def read(module: str, user: VerifiedUser):
    with transaction() as db:
        return desk(db, staff_context(db, user), module)


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: Literal["approved", "rejected"]
    partner_reference: str | None = Field(None, max_length=200)


@app.post("/api/approvals/{action}")
def approve(action: UUID, body: Decision, user: VerifiedUser):
    with transaction() as db:
        return {"state": approval(db, staff_context(db, user), action, body.decision, body.partner_reference)}


class PartnerConfirmation(BaseModel):
    reference: str = Field(min_length=2, max_length=200)


@app.post("/api/bookings/partner-confirmation/{action}")
def partner_confirmation(action: UUID, body: PartnerConfirmation, user: VerifiedUser):
    from app.workflows.booking import decide

    with transaction() as db:
        ctx = staff_context(db, user)
        return {"state": decide(db, ctx, action, "approved", body.reference, standing_policy=True)}


class Policy(BaseModel):
    version: int
    permissions: dict[str, StrictBool]
    margin: int = Field(ge=500, le=3500)
    discount: int = Field(ge=0, le=1500)


@app.post("/api/settings")
def settings_update(body: Policy, user: VerifiedUser):
    with transaction() as db:
        return {"version": update_policy(db, staff_context(db, user), **body.model_dump())}


@app.post("/api/events/{booking}/incidents/{kind}")
def report_incident(booking: UUID, kind: str, user: VerifiedUser):
    with transaction() as db:
        return {"plan": run_operations(db, staff_context(db, user), "incident", booking=booking, kind=kind)}


@app.get("/api/quotes/{quote}/pdf")
def quotation(quote: UUID, user: VerifiedUser):
    from app.documents.quotation import pdf

    with transaction() as db:
        ctx = staff_context(db, user)
        if ctx.role not in ("owner", "staff"):
            raise PermissionError("Planner required")
        q = db.execute(
            "select id,public_snapshot,version,valid_until from quotations where business_id=%s and id=%s",
            (ctx.business, quote),
        ).fetchone()
        if not q:
            raise HTTPException(404, "Unknown quotation")
    return Response(
        pdf(q),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="quotation-v{q["version"]}.pdf"'},
    )


@app.post("/webhooks/waha", status_code=202)
async def whatsapp(request: Request):
    cfg = settings()
    if not cfg.waha_connected:
        raise HTTPException(503, "WhatsApp is disconnected")
    from asyncio import to_thread

    from kombu.exceptions import OperationalError

    from app.integrations.messaging.ingress import accept_waha
    from app.jobs.celery_app import recover_message

    body = bytearray()
    async for part in request.stream():
        if len(body) + len(part) > 1048576:
            raise HTTPException(413, "Webhook too large")
        body.extend(part)
    try:
        mid = await to_thread(
            accept_waha,
            bytes(body),
            request.headers.get("X-Webhook-Hmac", ""),
            cfg.waha_webhook_hmac_secret,
            request.headers.get("X-Webhook-Hmac-Algorithm", "sha512"),
        )
    except ValueError:
        raise HTTPException(401, "Invalid webhook") from None
    if mid:
        try:
            await to_thread(recover_message.delay, str(mid))
        except OperationalError:
            pass  # Beat reconciles the durable receipt.
    return {"accepted": bool(mid)}


@app.post("/api/bookings/{booking}/test-order")
def payment_order(booking: UUID, user: VerifiedUser):
    from app.config import settings
    from app.integrations.test_orders import create

    cfg = settings()
    if not cfg.razorpay_test_enabled:
        raise HTTPException(503, "Razorpay Test Mode is deferred")
    with transaction() as db, httpx.Client() as client:
        return create(db, staff_context(db, user), booking, client, cfg.razorpay_key_id, cfg.razorpay_key_secret)


@app.post("/webhooks/razorpay")
async def payment_webhook(request: Request):
    import hashlib
    import hmac
    import json

    from app.config import settings
    from app.integrations.test_gateway import receive

    cfg = settings()
    if not cfg.razorpay_test_enabled or not cfg.razorpay_key_id.startswith("rzp_test_"):
        raise HTTPException(503, "Razorpay Test Mode is deferred")
    raw = bytearray()
    async for chunk in request.stream():
        if len(raw) + len(chunk) > 262144:
            raise HTTPException(413, "Event too large")
        raw.extend(chunk)
    signature = request.headers.get("X-Razorpay-Signature", "")
    if not cfg.razorpay_webhook_secret or not hmac.compare_digest(
        signature, hmac.new(cfg.razorpay_webhook_secret.encode(), raw, hashlib.sha256).hexdigest()
    ):
        raise HTTPException(401, "Invalid signature")
    event = json.loads(raw)
    if event.get("event") != "payment.captured":
        return {"state": "awaiting_capture"}
    order = event["payload"]["payment"]["entity"]["order_id"]
    with transaction() as db:
        actor = db.execute(
            "select dealpilot_gateway.test_order_actor(%s,%s) id", (cfg.business_code, order)
        ).fetchone()["id"]
        if not actor:
            raise HTTPException(409, "Unknown test order")
        return {
            "state": receive(
                db,
                staff_context(db, actor),
                order,
                request.headers.get("X-Razorpay-Event-Id", ""),
                bytes(raw),
                signature,
                cfg.razorpay_webhook_secret,
            )
        }


from app.partner import Update, resources, update


@app.get("/api/partner")
def partner_resources(user: VerifiedUser):
    with transaction() as db:
        return resources(db, staff_context(db, user))


@app.post("/api/partner/{resource}")
def partner_update(resource: UUID, body: Update, user: VerifiedUser):
    with transaction() as db:
        return update(db, staff_context(db, user), resource, body)


from datetime import date

from app.agents.supplier import Rate, submit
from app.agents.vendor import authorize_task


@app.post("/api/supplier-rates")
def supplier_rate(body: Rate, user: VerifiedUser):
    with transaction() as db:
        return submit(db, staff_context(db, user), body)


@app.get("/api/vendor-quotes")
def compare_quotes(service: str, day: date, user: VerifiedUser):
    with transaction() as db:
        return run_operations(db, staff_context(db, user), "vendor_comparison", service=service, day=day)


@app.post("/api/tasks/{task}/approve")
def approve_task(task: UUID, user: VerifiedUser):
    with transaction() as db:
        return authorize_task(db, staff_context(db, user), task)


@app.post("/api/quotes/{quote}/archive")
def archive_quote(quote: UUID, user: VerifiedUser, authorization: str = Header()):
    from app.documents.quotation import pdf
    from app.integrations.storage import archive

    with transaction() as db:
        ctx = staff_context(db, user)
        if ctx.role not in ("owner", "staff"):
            raise PermissionError("Staff required")
        q = db.execute(
            "select id,public_snapshot,version,valid_until from quotations where business_id=%s and id=%s",
            (ctx.business, quote),
        ).fetchone()
        if not q:
            raise HTTPException(404, "Unknown quotation")
    return {"url": archive(ctx, quote, pdf(q), authorization.removeprefix("Bearer "))}


from fastapi import Request

from app.documents.ingest import pages
from app.documents.review import ReviewedDocument, publish
from app.procurement import QuoteReply, RequestQuote
from app.procurement import request as request_quote
from app.procurement import respond as vendor_reply


@app.post("/api/procurement")
def new_request(body: RequestQuote, user: VerifiedUser):
    with transaction() as db:
        return request_quote(db, staff_context(db, user), body)


@app.post("/api/procurement/{item}")
def reply_to_request(item: UUID, body: QuoteReply, user: VerifiedUser):
    with transaction() as db:
        return vendor_reply(db, staff_context(db, user), item, body)


@app.get("/api/procurement")
def requests(user: VerifiedUser):
    with transaction() as db:
        ctx = staff_context(db, user)
        return db.execute(
            "select id,vendor_id,event_date,scope_label,deadline,state from quotation_requests where business_id=%s order by deadline",
            (ctx.business,),
        ).fetchall()


@app.post("/api/documents/review")
async def review_upload(request: Request, user: VerifiedUser):
    with transaction() as db:
        if staff_context(db, user).role != "owner":
            raise PermissionError("Owner required")
    buf = bytearray()
    async for part in request.stream():
        if len(buf) + len(part) > 20 * 1024**2:
            raise HTTPException(413, "PDF too large")
        buf.extend(part)
    from asyncio import to_thread

    return await to_thread(pages, bytes(buf))


@app.post("/api/documents/publish")
def publish_document(body: ReviewedDocument, user: VerifiedUser):
    with transaction() as db:
        return publish(db, staff_context(db, user), body)


from app.workflows.finance import close_event, record_expense


class Expense(BaseModel):
    amount_paise: int = Field(gt=0)
    receipt: str = Field(min_length=2, max_length=200)


@app.post("/api/events/{booking}/expenses")
def expense(booking: UUID, body: Expense, user: VerifiedUser):
    with transaction() as db:
        return record_expense(db, staff_context(db, user), booking, body.amount_paise, body.receipt)


@app.post("/api/events/{booking}/complete")
def complete_event(booking: UUID, user: VerifiedUser):
    with transaction() as db:
        return close_event(db, staff_context(db, user), booking)


@app.post("/api/incidents/{incident}/resolve")
def confirm_recovery(incident: UUID, body: PartnerConfirmation, user: VerifiedUser):
    from app.workflows.finance import resolve_incident

    with transaction() as db:
        return resolve_incident(db, staff_context(db, user), incident, body.reference)


from app.workflows.changes import Authorization, TimeChange, cancel, reschedule


@app.post("/api/bookings/{booking}/cancel")
def cancel_booking(booking: UUID, body: Authorization, user: VerifiedUser):
    with transaction() as db:
        return cancel(db, staff_context(db, user), booking, body)


@app.post("/api/bookings/{booking}/reschedule")
def change_slot(booking: UUID, body: TimeChange, user: VerifiedUser):
    with transaction() as db:
        return reschedule(db, staff_context(db, user), booking, body)


from app.agents.terms import Terms
from app.agents.terms import publish as publish_terms


@app.post("/api/package-terms")
def save_terms(body: Terms, user: VerifiedUser):
    with transaction() as db:
        return publish_terms(db, staff_context(db, user), body)
