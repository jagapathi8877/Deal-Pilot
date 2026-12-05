from psycopg.types.json import Jsonb

from app.agents.intake import interpret
from app.config import settings
from app.database import customer_context, transaction
from app.integrations.messaging.waha_adapter import normalize
from app.workflows.sales_graph import handle


def store(provider, account, sender, chat, event, text, media=None):
    if (not text and not media) or len(text) > 8000:
        raise ValueError("Message outside supported size")
    with transaction() as db:
        ctx = customer_context(db, provider, account, sender, chat)
        db.execute(
            """insert into message_inbox(business_id,customer_id,identity_id,provider,account_ref,event_ref,body,media)
        values(%s,%s,%s,%s,%s,%s,%s,%s) on conflict do nothing""",
            (
                ctx.business,
                ctx.customer,
                ctx.identity,
                provider,
                account,
                str(event),
                text,
                Jsonb(media) if media else None,
            ),
        )
        r = db.execute(
            "select id,body,media from message_inbox where business_id=%s and customer_id=%s and provider=%s and account_ref=%s and event_ref=%s",
            (ctx.business, ctx.customer, provider, account, str(event)),
        ).fetchone()
        if not r or r["body"] != text or r["media"] != media:
            raise ValueError("Conflicting event ID")
        return r["id"]


def process(mid, interpreter=interpret):
    with transaction() as db:
        m = db.execute(
            "select * from dealpilot_gateway.message_context(%s,%s)", (mid, settings().business_code)
        ).fetchone()
        if not m:
            raise PermissionError("Verified identity required")
        ctx = customer_context(db, m["provider"], m["account_ref"], m["sender_ref"], m["chat_ref"])
        r = db.execute(
            "select * from message_inbox where business_id=%s and id=%s for update", (ctx.business, mid)
        ).fetchone()
        if not r or r["state"] == "failed":
            raise ValueError("Failed message requires planner review")
        if r["state"] == "processed" and r["control_response"] is not None:
            return r["control_response"]
        try:
            with db.transaction():
                from app.integrations.messaging.waha_media import control

                response = control(db, ctx, m, r, interpreter) if m["provider"] == "waha" else None
                response = response or handle(
                    db, ctx, m["provider"], m["account_ref"], m["chat_ref"], m["event_ref"], r["body"], interpreter
                )
        except Exception as exc:  # noqa: BLE001 - persist failure type and re-raise after committing the retry record
            # Roll back the business operation, commit its bounded retry record, then propagate.
            db.execute(
                """update message_inbox set attempts=attempts+1,error_code=%s,state=case when attempts>=2 then 'failed' else 'pending' end where business_id=%s and id=%s""",
                (type(exc).__name__, ctx.business, mid),
            )
            failure = exc
        else:
            db.execute(
                "update message_inbox set state='processed',error_code=null,control_response=%s where business_id=%s and id=%s",
                (Jsonb(response), ctx.business, mid),
            )
            return response
    raise failure


def accept_waha(raw, signature, secret, algorithm):
    m = normalize(raw, signature, secret, algorithm)
    if not m:
        return None
    return store("waha", "default", m["sender"], m["chat"], m["event"], m["text"], m.get("media"))
