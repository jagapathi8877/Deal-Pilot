import asyncio
from datetime import timedelta

from telegram import Bot
from telegram.error import Forbidden, RetryAfter, TelegramError

from app.config import settings
from app.database import staff_context, transaction
from app.jobs.followup_delivery import prepare


async def send(chat, text):
    async with Bot(settings().telegram_customer_bot_token) as bot:
        return (await bot.send_message(chat_id=chat, text=text)).message_id


def deliver(job, actor, sender=None):
    with transaction() as db:
        ctx = staff_context(db, actor)
        prepared = prepare(db, ctx, job)
    if not prepared:
        return "ineligible"
    chat, text, followup = prepared
    ref = None
    delay = None
    try:
        ref = (sender or (lambda c, t: asyncio.run(send(c, t))))(chat, text)
        state = "sent"
    except RetryAfter as e:
        delay = e.retry_after if isinstance(e.retry_after, timedelta) else timedelta(seconds=e.retry_after)
        state = "scheduled"
    except Forbidden:
        state = "cancelled"
    except TelegramError:
        state = "uncertain"
    with transaction() as db:
        ctx = staff_context(db, actor)
        db.execute(
            "update followups set state=%s where business_id=%s and id=%s and state='sending'",
            (state, ctx.business, followup),
        )
        db.execute(
            """update scheduled_jobs set state=%s,lease_until=null,attempts=case when %s then 0 else attempts end,
        due_at=coalesce(now()+%s::interval,due_at),payload=payload||jsonb_build_object('provider_message_id',%s::text)
        where business_id=%s and id=%s and state='sending'""",
            ("pending" if delay else state, delay is not None, delay, str(ref) if ref else None, ctx.business, job),
        )
    return state
