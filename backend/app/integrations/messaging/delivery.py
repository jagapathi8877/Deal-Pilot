"""Send a saved Telegram reply once, with bounded retries on known rejection."""

import asyncio
import logging
from datetime import timedelta
from time import monotonic

from telegram.error import BadRequest, Forbidden, RetryAfter, TelegramError

from app.database import customer_context, transaction
from app.integrations.messaging.render import chunks

logger = logging.getLogger(__name__)


def receipt(mid, sender, chat, *, state=None, seconds=0, error=None):
    with transaction() as db:
        ctx = customer_context(db, "telegram", "customer", sender, chat)
        scope = (ctx.business, ctx.customer, mid)
        if state is None:
            return db.execute(
                """update message_inbox set delivery_state='sending',delivery_started_at=now(),
                delivery_attempts=delivery_attempts+1 where business_id=%s and customer_id=%s and id=%s
                and provider='telegram' and account_ref='customer' and state='processed'
                and delivery_state='pending' and delivery_due_at<=now() returning delivery_attempts""",
                scope,
            ).fetchone()
        result = db.execute(
            """update message_inbox set delivery_state=%s,delivery_due_at=now()+%s*interval '1 second',
            delivery_error=%s,delivery_started_at=null where business_id=%s and customer_id=%s and id=%s
            and provider='telegram' and delivery_state='sending' returning event_ref""",
            (state, seconds, error, *scope),
        ).fetchone()
        if result and state == "sent":
            db.execute(
                """update inbound_events set transport_state='sent' where business_id=%s and customer_id=%s
                and provider='telegram' and account_ref='customer' and event_ref=%s""",
                (ctx.business, ctx.customer, result["event_ref"]),
            )
        return result


async def send_reply(mid, sender, chat, text, send):
    claim = await asyncio.to_thread(receipt, mid, sender, chat)
    if not claim:
        return "already claimed"
    state, seconds, error = "sent", 0, None
    completed = 0
    started = monotonic()
    try:
        for part in chunks(text):
            await send(part)
            completed += 1
    except RetryAfter as exc:
        error = "rate_limited"
        retry_after = exc.retry_after
        seconds = int(retry_after.total_seconds()) if isinstance(retry_after, timedelta) else int(retry_after)
        seconds = max(1, seconds)
        state = "uncertain" if completed else ("pending" if claim["delivery_attempts"] < 3 else "failed")
    except (Forbidden, BadRequest) as exc:
        state, error = ("uncertain" if completed else "failed"), type(exc).__name__
    except (TelegramError, OSError, TimeoutError) as exc:
        state, error = "uncertain", type(exc).__name__
    await asyncio.to_thread(receipt, mid, sender, chat, state=state, seconds=seconds, error=error)
    logger.log(
        logging.INFO if state == "sent" else logging.WARNING,
        "telegram_reply outcome=%s error=%s elapsed_ms=%d",
        state,
        error,
        round(1000 * (monotonic() - started)),
    )
    return state
