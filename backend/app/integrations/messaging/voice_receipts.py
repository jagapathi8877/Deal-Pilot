from app.database import customer_context, transaction
from app.workflows.sales_graph import handle


def stage(sender, chat, event, text):
    with transaction() as db:
        ctx = customer_context(db, "telegram", "customer", sender, chat)
        db.execute(
            "insert into voice_receipts(business_id,customer_id,event_ref,transcript,expires_at) values(%s,%s,%s,%s,now()+interval '15 minutes') on conflict do nothing",
            (ctx.business, ctx.customer, str(event), text[:4000]),
        )


def confirmed(sender, chat, event, reference):
    with transaction() as db:
        ctx = customer_context(db, "telegram", "customer", sender, chat)
        r = db.execute(
            "select * from voice_receipts where business_id=%s and customer_id=%s and event_ref=%s and not consumed and expires_at>now() for update",
            (ctx.business, ctx.customer, reference),
        ).fetchone()
        if not r:
            return "That voice confirmation has expired or was already processed."
        reply = handle(db, ctx, "telegram", "customer", str(chat), str(event), r["transcript"])
        db.execute(
            "update voice_receipts set consumed=true where business_id=%s and customer_id=%s and event_ref=%s",
            (ctx.business, ctx.customer, reference),
        )
        return reply["text"]
