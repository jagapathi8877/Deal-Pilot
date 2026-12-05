from app.database import customer_context, transaction
from app.documents.quotation import pdf
from app.workflows.quotations import fresh, latest_quote


def attachment(sender, chat):
    with transaction() as db:
        ctx = customer_context(db, "telegram", "customer", sender, chat)
        q = latest_quote(db, ctx)
        if not fresh(db, ctx, q):
            raise ValueError("Please request a current quotation first.")
    return pdf(q), f"Godavari-Events-v{q['version']}.pdf"
