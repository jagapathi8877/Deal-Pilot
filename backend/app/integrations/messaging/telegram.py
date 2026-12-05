"""Start the customer and private owner polling processes separately."""

import argparse
import asyncio
import subprocess
from io import BytesIO
from uuid import UUID

import httpx
import psycopg
from groq import APIError
from telegram.error import TelegramError
from telegram.ext import Application, MessageHandler, filters

from app.config import settings
from app.database import staff_context, transaction
from app.integrations.messaging.voice_receipts import confirmed, stage
from app.integrations.voice import synthesize, transcript
from app.observability import configure
from app.workflows.owner import approval, desk


def owner_reply(db, sender, chat, text):
    cfg = settings()
    if str(sender) != cfg.telegram_owner_user_id:
        raise PermissionError("Private owner bot")
    user = db.execute(
        "select dealpilot_gateway.owner_subject(%s,%s,%s) id", (cfg.business_code, str(sender), str(chat))
    ).fetchone()["id"]
    if not user:
        raise PermissionError("Active owner mapping required")
    ctx = staff_context(db, user)
    parts = text.split(maxsplit=2)
    if parts and parts[0] in ("/approve", "/reject") and len(parts) >= 2:
        return approval(
            db,
            ctx,
            UUID(parts[1]),
            "approved" if parts[0] == "/approve" else "rejected",
            parts[2] if len(parts) > 2 else None,
        )
    if text == "/approvals":
        rows = desk(db, ctx, "approvals")
        return (
            "\n".join(f"{r['id']} · {r['kind']} · v{r['quote_version']} · {r['state']}" for r in rows)
            or "No pending requests."
        )
    if text == "/start":
        return "Godavari Events Owner Desk. Ask about bookings, open enquiries or contribution. Use /approvals for pending decisions."
    from app.agents.intelligence import review

    return review(db, ctx, text)


def dispatch(account, sender, chat, event, text):
    if account == "owner":
        with transaction() as db:
            return owner_reply(db, sender, chat, text)
    if text == "/start":
        return "Welcome to the fictional Godavari Events demonstration. What date, city, guest count and budget are you planning for?"
    from app.integrations.messaging.ingress import process, store

    mid = store("telegram", "customer", sender, chat, event, text)
    return process(mid)["text"]


def start(account):
    configure()
    cfg = settings()
    bot = (
        Application.builder()
        .token(cfg.telegram_owner_bot_token if account == "owner" else cfg.telegram_customer_bot_token)
        .build()
    )

    async def receive(update, context):
        msg = update.effective_message
        if not msg or msg.chat.type != "private" or not msg.from_user:
            return
        if account == "owner" and str(msg.from_user.id) != cfg.telegram_owner_user_id:
            return
        text = msg.text
        if account == "customer" and text == "/quotation":
            from app.integrations.messaging.quote_attachment import attachment

            try:
                content, filename = await asyncio.to_thread(attachment, msg.from_user.id, msg.chat.id)
                await msg.reply_document(document=BytesIO(content), filename=filename)
            except ValueError as exc:
                await msg.reply_text(str(exc))
            return
        if msg.voice:
            duration = (
                msg.voice.duration.total_seconds()
                if hasattr(msg.voice.duration, "total_seconds")
                else msg.voice.duration
            )
            if duration > 120 or (msg.voice.file_size or 0) > 2097152:
                await msg.reply_text("Please send a shorter voice note or type the details.")
                return
            try:
                media = await msg.voice.get_file()
                text = await asyncio.to_thread(transcript, bytes(await media.download_as_bytearray()))
            except (httpx.HTTPError, TelegramError, ValueError, OSError, subprocess.SubprocessError):
                await msg.reply_text("Please type the details so we can verify them.")
                return
            if account == "customer":
                await asyncio.to_thread(stage, msg.from_user.id, msg.chat.id, update.update_id, text)
                await msg.reply_text(
                    f"Please check the dates, numbers and names: {text}\nTo confirm, send /confirmvoice {update.update_id}. You can also type a correction."
                )
                return
            if text.startswith("/"):
                await msg.reply_text("Please type an owner action to confirm it.")
                return
        if not text:
            return
        try:
            if account == "customer" and text.startswith("/confirmvoice "):
                reply = await asyncio.to_thread(
                    confirmed, msg.from_user.id, msg.chat.id, update.update_id, text.split(maxsplit=1)[1]
                )
            else:
                reply = await asyncio.to_thread(
                    dispatch, account, msg.from_user.id, msg.chat.id, update.update_id, text
                )
        except PermissionError:
            return
        except (APIError, ValueError, psycopg.Error, httpx.HTTPError, RuntimeError):
            reply = "We could not verify that request. Please retry or contact the planner."
        from app.integrations.messaging.delivery import transition

        tracked = (
            account == "customer"
            and text != "/start"
            and not reply.startswith(("We could not verify", "That voice confirmation", "The planner is handling"))
        )
        if tracked and not await asyncio.to_thread(
            transition, msg.from_user.id, msg.chat.id, update.update_id, "pending", "sending"
        ):
            return
        await msg.reply_text(("Godavari Events · PDF demo\n" + reply)[:4000])
        if tracked:
            await asyncio.to_thread(transition, msg.from_user.id, msg.chat.id, update.update_id, "sending", "sent")

        if cfg.deepgram_tts_enabled and (msg.voice or text.startswith("/confirmvoice ")):
            lang = "te" if any("ఀ" <= ch <= "౿" for ch in reply) else "en"
            try:
                wav = await asyncio.to_thread(synthesize, reply, lang)
                await msg.reply_audio(audio=BytesIO(wav), filename="DealPilot.wav")
            except (httpx.HTTPError, TelegramError, ValueError):
                pass  # The verified text was already delivered.

    bot.add_handler(MessageHandler(filters.ChatType.PRIVATE & (filters.TEXT | filters.VOICE), receive))
    bot.run_polling(drop_pending_updates=False, allowed_updates=["message"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("account", choices=("customer", "owner"))
    start(parser.parse_args().account)
