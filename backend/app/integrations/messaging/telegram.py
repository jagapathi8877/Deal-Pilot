"""Separate customer and owner Telegram polling processes."""

import argparse
import asyncio
import re
import subprocess
from io import BytesIO
from uuid import UUID
from zoneinfo import ZoneInfo

import httpx
import psycopg
from groq import APIError
from telegram import LinkPreviewOptions
from telegram.error import TelegramError
from telegram.ext import Application, MessageHandler, filters

from app.business_logic.pricing_engine import inr
from app.config import settings
from app.database import staff_context, transaction
from app.integrations.messaging.render import chunks
from app.integrations.messaging.voice_receipts import confirmed, stage
from app.integrations.voice import synthesize, transcript
from app.observability import configure
from app.workflows.owner import approval, desk

WELCOME = "Welcome to the Godavari Events wedding demo. Share your date, preferred area and guest count to check venues. Include your budget and services for a package. Use /help for options."
HELP = "Send your wedding date, preferred area and guest count to check venues. Add your budget and services for a package. Use /quotation for your latest PDF. If a date is unavailable, ask to check alternate dates."
OWNER_HELP = "Ask about bookings, open enquiries or contribution. Use /approvals to see current requests, /approve ACTION_ID [PARTNER_REFERENCE] to approve, or /reject ACTION_ID to reject."
UNAVAILABLE = "I couldn’t complete that request. Please try again in a moment."
TYPED = "Please type the dates, guest count and other details so I can verify them."
PREVIEW = LinkPreviewOptions(is_disabled=True)
STEPS = (APIError, ValueError, psycopg.Error, httpx.HTTPError, RuntimeError, OSError, subprocess.SubprocessError)


def parse_command(text, username=None):
    match = re.fullmatch(r"/([a-z0-9_]+)(?:@([a-z0-9_]+))?(?:\s+(.*))?", text.strip(), re.IGNORECASE | re.DOTALL)
    if not match:
        return None, ""
    name, recipient, argument = match.groups()
    if recipient and (not username or recipient.casefold() != username.casefold()):
        return "", ""
    return name.casefold(), (argument or "").strip()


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
    command, argument = parse_command(text)
    if command in ("approve", "reject"):
        ident, _, reference = argument.partition(" ")
        try:
            action = UUID(ident)
        except ValueError:
            return OWNER_HELP
        if command == "reject" and reference:
            return OWNER_HELP
        if len(reference) > 200:
            return "Use a partner confirmation reference of at most 200 characters."
        try:
            result = approval(db, ctx, action, "approved" if command == "approve" else "rejected", reference or None)
        except ValueError as exc:
            if str(exc) == "Partner confirmation reference required":
                return "A booking approval needs a partner reference. Use /approve ACTION_ID PARTNER_REFERENCE."
            return "Couldn’t apply that decision. Use /approvals to review current requests."
        return f"Decision status: {result.replace('_', ' ')}. Use /approvals to review remaining requests."
    if command == "approvals":
        rows = desk(db, ctx, "pending-approvals")
        if not rows:
            return "No pending requests."
        lines = []
        for row in rows[:20]:
            expiry = row["expires_at"].astimezone(ZoneInfo("Asia/Kolkata"))
            lines.append(
                f"{row['kind'].capitalize()} · Quote v{row['quote_version']} · {inr(row['amount_paise'])}\nExpires {expiry:%d %b %H:%M} IST\nID {row['id']}"
            )
        note = "\nShowing the first 20. Open Owner Desk for the full list." if len(rows) > 20 else ""
        return "Pending decisions\n\n" + "\n\n".join(lines) + note
    if command in ("start", "help"):
        return ("Godavari Events Owner Desk. " if command == "start" else "") + OWNER_HELP
    if command is not None:
        return OWNER_HELP
    from app.agents.intelligence import review

    return review(db, ctx, text)


async def reply(msg, text):
    for part in chunks(text):
        await msg.reply_text(part, link_preview_options=PREVIEW)


async def voice_to_text(msg, cfg):
    duration = msg.voice.duration
    duration = duration.total_seconds() if hasattr(duration, "total_seconds") else duration
    if duration > 120 or (msg.voice.file_size or 0) > 2097152:
        return None
    media = await msg.voice.get_file()
    data = bytes(await media.download_as_bytearray())
    text = await asyncio.to_thread(transcript, data, cfg.telegram_voice_language)
    return text if len(text.strip().split()) >= 2 else None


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
        sender, chat, event = msg.from_user.id, msg.chat.id, update.update_id
        if account == "owner" and str(sender) != cfg.telegram_owner_user_id:
            return
        text = (msg.text or "").strip()
        try:
            if msg.voice:
                text = await voice_to_text(msg, cfg)
                if not text:
                    await reply(msg, TYPED)
                    return
                if account == "customer":
                    await asyncio.to_thread(stage, sender, chat, event, text)
                    await reply(
                        msg,
                        f"Check these details before I use them:\n{text}\n\nSend /confirmvoice {event} to confirm, or type a correction.",
                    )
                    return
                if text.startswith("/"):
                    await reply(msg, "Type owner commands to confirm them.")
                    return
            if not text or len(text) > 8000:
                await reply(msg, "Send a text message or a voice note up to two minutes. Use /help for options.")
                return
            command, argument = parse_command(text, getattr(getattr(context, "bot", None), "username", None))
            if command == "":
                return
            normalized = f"/{command} {argument}".rstrip() if command else text
            if account == "owner":

                def read_owner():
                    with transaction() as db:
                        return owner_reply(db, sender, chat, normalized)

                await reply(msg, await asyncio.to_thread(read_owner))
                return
            if command in ("start", "help"):
                await reply(msg, WELCOME if command == "start" else HELP)
                return
            if command == "quotation":
                from app.integrations.messaging.quote_attachment import QuoteUnavailable, attachment

                try:
                    content, name = await asyncio.to_thread(attachment, sender, chat)
                except QuoteUnavailable as exc:
                    await reply(msg, str(exc))
                else:
                    await msg.reply_document(
                        document=BytesIO(content), filename=name, caption="Godavari Events quotation"
                    )
                return
            if command == "confirmvoice":
                if not argument.isascii() or not argument.isdecimal() or len(argument) > 12:
                    await reply(msg, "Send /confirmvoice followed by the reference in your voice transcript.")
                    return
                answer = await asyncio.to_thread(confirmed, sender, chat, event, argument)
                await reply(msg, answer)
                if cfg.deepgram_tts_enabled:
                    lang = "te" if any("ఀ" <= character <= "౿" for character in answer) else "en"
                    try:
                        wave = await asyncio.to_thread(synthesize, answer, lang)
                        await msg.reply_audio(audio=BytesIO(wave), filename="DealPilot.wav")
                    except (httpx.HTTPError, TelegramError, ValueError):
                        pass
                return
            if command == "confirmbooking" and not re.fullmatch(r"[0-9a-f]{32}", argument):
                await reply(msg, "Use the confirmation command shown when you review the current quote.")
                return
            if command == "stop":
                normalized = "Stop follow-ups"
            elif command and command != "confirmbooking":
                await reply(msg, HELP)
                return
            from app.integrations.messaging.delivery import send_reply
            from app.integrations.messaging.ingress import process, store

            mid = await asyncio.to_thread(store, "telegram", "customer", sender, chat, event, normalized)
            result = await asyncio.to_thread(process, mid)

            async def send(part):
                await msg.reply_text(part, link_preview_options=PREVIEW)

            await send_reply(mid, sender, chat, result["text"], send)
        except PermissionError:
            return
        except TelegramError:
            # A network timeout can leave a send's acceptance unknown.
            return
        except STEPS:
            await reply(msg, TYPED if msg.voice else UNAVAILABLE)

    bot.add_handler(MessageHandler(filters.ChatType.PRIVATE & filters.UpdateType.MESSAGE, receive))
    bot.run_polling(drop_pending_updates=False, allowed_updates=["message"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("account", choices=("customer", "owner"))
    start(parser.parse_args().account)
