"""Recover per-update response delivery without sending an uncertain provider action twice."""

from app.database import customer_context, transaction


def transition(sender, chat, event, old, new):
    with transaction() as db:
        ctx = customer_context(db, "telegram", "customer", sender, chat)
        row = db.execute(
            """update inbound_events set transport_state=%s where business_id=%s and customer_id=%s and provider='telegram'
        and account_ref='customer' and event_ref=%s and transport_state=%s returning id""",
            (new, ctx.business, ctx.customer, str(event), old),
        ).fetchone()
        return row is not None
