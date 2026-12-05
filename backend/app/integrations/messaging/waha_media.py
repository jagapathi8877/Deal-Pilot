"""WAHA media controls. Only a signed update can associate a file with a customer."""

import base64
import re
from hashlib import sha256
from urllib.parse import urlsplit

import httpx
from psycopg.types.json import Jsonb

from app.config import settings
from app.integrations.voice import transcript
from app.workflows.quotations import fresh, latest_quote
from app.workflows.sales_graph import handle

MEDIA_TYPES = {"image/jpeg", "image/png", "application/pdf", "audio/ogg", "audio/webm", "audio/mpeg", "audio/wav"}


def metadata(media):
    path = urlsplit(media.get("url", "")).path
    mime = str(media.get("mimetype", "")).partition(";")[0].lower()
    if mime not in MEDIA_TYPES or not re.fullmatch(
        r"/api/files/(?:[A-Za-z0-9_-]+/)*[A-Za-z0-9_-]+[.][A-Za-z0-9]+", path
    ):
        raise ValueError("Unsupported WAHA media reference")
    return {"path": path, "mime": mime}


def fetch(client, media):
    cfg = settings()
    limit = 2 * 1024**2 if media["mime"].startswith("audio/") else 10 * 1024**2
    data = bytearray()
    with client.stream(
        "GET",
        cfg.waha_base_url.rstrip("/") + media["path"],
        headers={"X-Api-Key": cfg.waha_api_key},
        follow_redirects=False,
        timeout=15,
    ) as response:
        response.raise_for_status()
        if response.headers.get("content-type", "").partition(";")[0].lower() not in (
            media["mime"],
            "application/octet-stream",
        ):
            raise ValueError("Unexpected attachment content type")
        for chunk in response.iter_bytes(65536):
            if len(data) + len(chunk) > limit:
                raise ValueError("Attachment exceeds size limit")
            data.extend(chunk)
    return bytes(data)


def send_file(client, config, chat, content, filename, mime):
    route = {
        "application/pdf": "sendFile",
        "image/png": "sendImage",
        "image/jpeg": "sendImage",
        "audio/ogg": "sendVoice",
    }[mime]
    response = client.post(
        config.waha_base_url.rstrip("/") + "/api/" + route,
        headers={"X-Api-Key": config.waha_api_key},
        json={
            "session": "default",
            "chatId": chat,
            "file": {"filename": filename, "mimetype": mime, "data": base64.b64encode(content).decode("ascii")},
        },
        timeout=20,
    )
    response.raise_for_status()
    return response.json()


def control(db, ctx, message, receipt, interpreter):
    if receipt["control_response"] is not None:
        return receipt["control_response"]
    media, text = receipt["media"], receipt["body"].strip()
    if media:
        with httpx.Client() as client:
            content = fetch(client, media)
        if media["mime"].startswith("audio/"):
            spoken = transcript(content)
            db.execute(
                "insert into voice_receipts(business_id,customer_id,event_ref,transcript,expires_at) values(%s,%s,%s,%s,now()+interval '15 minutes') on conflict do nothing",
                (ctx.business, ctx.customer, message["event_ref"], spoken[:4000]),
            )
            answer = {
                "text": f"Please check the dates, numbers and names: {spoken}\nSend /confirmvoice {message['event_ref']} or type a correction."
            }
        else:
            # A reference attachment is never commercial or payment evidence.
            answer = {
                "text": "Your reference attachment was received. Please describe the wedding requirement in text.",
                "reference_digest": sha256(content).hexdigest(),
            }
    elif text.startswith("/confirmvoice "):
        ref = text.split(maxsplit=1)[1]
        row = db.execute(
            "select transcript from voice_receipts where business_id=%s and customer_id=%s and event_ref=%s and expires_at>now() and not consumed for update",
            (ctx.business, ctx.customer, ref),
        ).fetchone()
        if row:
            answer = handle(
                db, ctx, "waha", "default", message["chat_ref"], message["event_ref"], row["transcript"], interpreter
            )
            db.execute(
                "update voice_receipts set consumed=true where business_id=%s and customer_id=%s and event_ref=%s",
                (ctx.business, ctx.customer, ref),
            )
        else:
            answer = {"text": "Please send a current voice note or type your request."}
    elif text == "/quotation":
        q = latest_quote(db, ctx)
        answer = {"text": "Please request a current quotation first."}
        if fresh(db, ctx, q):
            answer = {"text": "Your current wedding quotation.", "quotation": str(q["id"])}
    else:
        return None
    db.execute(
        "update message_inbox set control_response=%s where business_id=%s and id=%s",
        (Jsonb(answer), ctx.business, receipt["id"]),
    )
    return answer
