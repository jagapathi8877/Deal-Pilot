from datetime import UTC, datetime

from app.database import customer_context, transaction
from app.documents.quotation import pdf
from app.workflows.quotations import fresh, latest_quote


class QuoteUnavailable(ValueError):
    pass


def attachment(sender, chat):
    with transaction() as db:
        ctx = customer_context(db, "telegram", "customer", sender, chat)
        q = latest_quote(db, ctx)
        if not q:
            raise QuoteUnavailable("I couldn’t find a quotation in this chat. Ask for a package price to get started.")
        if q["valid_until"] <= datetime.now(UTC):
            raise QuoteUnavailable("This quotation has expired. Ask for an updated package price.")
        if not fresh(db, ctx, q, check_slot=False):
            raise QuoteUnavailable("This quotation needs updating. Ask for a current package price.")
    return pdf(q), f"Godavari-Events-v{q['version']}.pdf"
