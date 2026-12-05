"""Create only test-mode orders, bound to an accepted, approved and held reservation."""

from app.workflows.quotations import fresh


def create(db, ctx, booking, client, key, secret):
    if ctx.role != "owner" or not key.startswith("rzp_test_") or not secret:
        raise PermissionError("Owner and test-mode credentials required")
    row = db.execute(
        """select b.*,t.synthetic from bookings b join businesses t on t.id=b.business_id
        where b.business_id=%s and b.id=%s and b.status='awaiting_payment'
        and exists(select from resource_reservations r where r.business_id=b.business_id and r.booking_id=b.id and r.released_at is null and r.expires_at>now())
        and exists(select from approvals a where a.business_id=b.business_id and a.booking_id=b.id and a.booking_version=b.version and a.quote_version=b.quote_version and a.decision='approved' and a.partner_reference is not null)
        for update of b""",
        (ctx.business, booking),
    ).fetchone()
    if not row:
        raise ValueError("Current approved reservation and active hold required")
    q = db.execute(
        "select * from quotations where business_id=%s and id=%s", (ctx.business, row["quote_id"])
    ).fetchone()
    if not fresh(db, ctx, q, check_slot=False):
        raise ValueError("Quotation has changed")
    amount = (q["agreed_terms"] or {}).get("advance_paise") or (q["selling_paise"] if row["synthetic"] else None)
    if not amount or amount > q["selling_paise"]:
        raise ValueError("Agreed advance required")
    stored = db.execute(
        "select order_ref from payment_intents where business_id=%s and booking_id=%s and quote_version=%s",
        (ctx.business, booking, q["version"]),
    ).fetchone()
    if stored:
        return {"order_id": stored["order_ref"], "amount_paise": amount, "label": "TEST PAYMENT"}
    receipt = row["id"].hex
    notes = {"business": str(ctx.business), "quotation": str(q["id"]), "version": str(q["version"])}
    url = "https://api.razorpay.com/v1/orders"
    found = client.get(url, params={"receipt": receipt}, auth=(key, secret), timeout=12)
    found.raise_for_status()
    orders = [item for item in found.json()["items"] if item.get("receipt") == receipt]
    if not orders:
        result = client.post(
            url,
            json={"amount": amount, "currency": "INR", "receipt": receipt, "notes": notes},
            auth=(key, secret),
            timeout=12,
        )
        result.raise_for_status()
        orders = [result.json()]
    if len(orders) != 1:
        raise ValueError("Ambiguous gateway order requires reconciliation")
    order = orders[0]
    if (order.get("amount"), order.get("currency"), order.get("notes"), order.get("receipt")) != (
        amount,
        "INR",
        notes,
        receipt,
    ):
        raise ValueError("Gateway order does not match this reservation")
    db.execute(
        """insert into payment_intents(business_id,booking_id,quote_id,customer_id,quote_version,expected_paise,currency,order_ref,test_mode,created_by)
                  values(%s,%s,%s,%s,%s,%s,'INR',%s,true,%s)""",
        (ctx.business, booking, q["id"], row["customer_id"], q["version"], amount, order["id"], ctx.user),
    )
    return {"order_id": order["id"], "amount_paise": amount, "label": "TEST PAYMENT"}
