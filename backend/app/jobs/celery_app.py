from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from celery import Celery
from psycopg.types.json import Jsonb

from app.config import settings
from app.database import policy, staff_context, transaction
from app.workflows.quotations import fresh

cfg = settings()
app = Celery("dealpilot", broker=cfg.celery_broker_url or cfg.redis_url)
app.conf.update(
    timezone="UTC",
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_time_limit=60,
    beat_schedule={"dispatch-due": {"task": "dealpilot.dispatch", "schedule": 45.0}},
)


@app.task(name="dealpilot.dispatch")
def dispatch():
    with transaction() as db:
        db.execute("select dealpilot_gateway.reconcile_jobs(%s)", (cfg.business_code,))
        db.execute("select dealpilot_gateway.sweep(%s)", (cfg.business_code,))
        jobs = db.execute("select * from dealpilot_gateway.claim_due(%s)", (cfg.business_code,)).fetchall()
        pending = db.execute("select id from dealpilot_gateway.overdue_messages(%s)", (cfg.business_code,)).fetchall()
        calendar = (
            db.execute("select * from dealpilot_gateway.due_calendar_actions(%s)", (cfg.business_code,)).fetchall()
            if cfg.calendar_enabled
            else []
        )
    for action in calendar:
        sync_calendar.delay(str(action["action_id"]), str(action["actor_id"]))
    for receipt in pending:
        recover_message.delay(str(receipt["id"]))
    for j in jobs:
        process.delay(str(j["job"]), str(j["actor"]), j["attempt"])
    return len(jobs)


@app.task(name="dealpilot.process")
def process(job, actor, attempt):
    with transaction() as db:
        ctx = staff_context(db, actor)
        row = db.execute(
            "select * from scheduled_jobs where business_id=%s and id=%s and state='processing' and attempts=%s and lease_until>now() for update",
            (ctx.business, job, attempt),
        ).fetchone()
        if not row:
            return "already handled"
        if row["kind"] == "daily_review":
            from app.workflows.operations_graph import run

            data = run(db, ctx, "report", module="overview")
            state = "complete"
        else:
            f = db.execute(
                "select f.*,c.allowed from followups f left join consent_records c on c.business_id=f.business_id and c.customer_id=f.customer_id and c.purpose='follow_up' where f.business_id=%s and f.id=%s for update of f",
                (ctx.business, row["payload"]["followup"]),
            ).fetchone()
            data = dict(row["payload"])
            now = datetime.now(ZoneInfo("Asia/Kolkata"))
            if (
                not f
                or not f["allowed"]
                or f["state"] != "scheduled"
                or not policy(db, ctx.business)["permissions"]["followups"]
            ):
                state = "cancelled"
            elif now.hour < 9 or now.hour >= 20:
                due = (now + timedelta(days=now.hour >= 20)).replace(hour=9, minute=0, second=0, microsecond=0)
                db.execute(
                    "update scheduled_jobs set state='pending',due_at=%s,lease_until=null,attempts=0 where business_id=%s and id=%s",
                    (due, ctx.business, job),
                )
                return "quiet hours"
            else:
                q = db.execute(
                    "select * from quotations where business_id=%s and id=%s", (ctx.business, f["quote_id"])
                ).fetchone()
                state = "ready_for_delivery" if fresh(db, ctx, q) else "requires_replanning"
                data["quote_version"] = f["quote_version"]
        db.execute(
            "update scheduled_jobs set state=%s,lease_until=null,payload=%s where business_id=%s and id=%s",
            (state, Jsonb(data), ctx.business, job),
        )
    if state in ("ready_for_delivery", "requires_replanning") and cfg.telegram_followup_delivery:
        deliver_followup.delay(job, actor)
    return state


@app.task(name="dealpilot.sync_calendar")
def sync_calendar(action, actor):
    from google.auth.exceptions import GoogleAuthError

    from app.config import ROOT
    from app.integrations.calendar_client import authorized_client
    from app.integrations.calendar_dispatch import deliver

    if not cfg.calendar_enabled:
        return "disabled"
    with transaction() as db:
        ctx = staff_context(db, actor)
        try:
            service = authorized_client(ROOT / cfg.google_oauth_token_file, True)
        except (OSError, ValueError, GoogleAuthError):
            db.execute(
                "update action_outbox set state='uncertain',attempts=attempts+1,error_code='calendar_credentials' where business_id=%s and id=%s and state in ('pending','uncertain')",
                (ctx.business, action),
            )
            return "sync_pending"
        return deliver(db, ctx, action, service, cfg.google_calendar_id)


@app.task(name="dealpilot.deliver_followup")
def deliver_followup(job, actor):
    from app.jobs.outbox import deliver

    if not cfg.telegram_followup_delivery:
        return "delivery_disabled"
    return deliver(job, actor)


@app.task(name="dealpilot.recover_message")
def recover_message(mid):
    import asyncio

    import httpx

    from app.database import customer_context
    from app.integrations.messaging.ingress import process as process_message
    from app.integrations.messaging.waha_transport import send_text

    with transaction() as db:
        m = db.execute("select * from dealpilot_gateway.message_context(%s,%s)", (mid, cfg.business_code)).fetchone()
    if not m or (m["provider"] == "waha" and not cfg.waha_connected):
        return "disconnected"
    response = process_message(mid)
    if m["provider"] == "telegram":
        from telegram import Bot, LinkPreviewOptions

        from app.integrations.messaging.delivery import send_reply

        async def recover():
            async with Bot(cfg.telegram_customer_bot_token) as bot:

                async def send(text):
                    await bot.send_message(
                        m["chat_ref"], text, link_preview_options=LinkPreviewOptions(is_disabled=True)
                    )

                return await send_reply(mid, m["sender_ref"], m["chat_ref"], response["text"], send)

        return asyncio.run(recover())

    def mark(old, new):
        with transaction() as db:
            ctx = customer_context(db, m["provider"], m["account_ref"], m["sender_ref"], m["chat_ref"])
            return db.execute(
                "update message_inbox set delivery_state=%s where business_id=%s and customer_id=%s and id=%s and delivery_state=%s returning id",
                (new, ctx.business, ctx.customer, mid, old),
            ).fetchone()

    if not mark("pending", "sending"):
        return "already claimed"
    if m["provider"] == "waha":
        from app.documents.quotation import pdf
        from app.integrations.messaging.waha_media import send_file
        from app.workflows.quotations import latest_quote

        attachment = None
        if response.get("quotation"):
            with transaction() as db:
                ctx = customer_context(db, "waha", m["account_ref"], m["sender_ref"], m["chat_ref"])
                quote = latest_quote(db, ctx)
                if quote and str(quote["id"]) == response["quotation"] and fresh(db, ctx, quote):
                    attachment = pdf(quote), f"Godavari-Events-v{quote['version']}.pdf"
                else:
                    response = {"text": "Your quotation has changed. Please request a current copy."}
        with httpx.Client() as client:
            try:
                if attachment:
                    send_file(client, cfg, m["chat_ref"], *attachment, "application/pdf")
                else:
                    send_text(
                        client, cfg.waha_base_url, cfg.waha_api_key, m["account_ref"], m["chat_ref"], response["text"]
                    )
            except httpx.HTTPError:
                mark("sending", "uncertain")
                raise
    mark("sending", "sent")
    return "sent"
