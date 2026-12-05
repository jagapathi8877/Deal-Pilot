import hashlib

from psycopg.types.json import Jsonb

from app.agents.catalogue import rates
from app.database import policy


def latest_quote(db, ctx):
    return db.execute(
        "select * from quotations where business_id=%s and customer_id=%s order by created_at desc,version desc limit 1",
        (ctx.business, ctx.customer),
    ).fetchone()


def fresh(db, ctx, q, check_slot=True):
    if not q:
        return False
    row = db.execute(
        """
      select w.details,q.valid_until>now() and a.valid_until>now() and a.state='available'
      and q.requirement_version=w.version and a.id=q.availability_id and v.approved and v.capacity>=(w.details->>'guest_count')::integer
      and q.terms_version=(select max(t.version) from package_terms t where t.business_id=q.business_id and t.guests @> (w.details->>'guest_count')::int)
      and q.venue_rate_version=r.version and (b.synthetic or (not v.synthetic and a.supplier_reference is not null and r.supplier_reference is not null))
      and (not %s or resource_day_open(v.id,(w.details->>'event_date')::date)) as valid
      from quotations q join venues v on v.business_id=q.business_id and v.id=q.venue_id join businesses b on b.id=q.business_id
      cross join lateral(select * from wedding_requirements where business_id=q.business_id and lead_id=q.lead_id order by version desc limit 1) w
      cross join lateral(select * from venue_availability where business_id=q.business_id and venue_id=v.id and event_date=(w.details->>'event_date')::date and purpose='wedding' order by revision desc limit 1) a
      cross join lateral(select version,supplier_reference from venue_rates where business_id=q.business_id and venue_id=v.id and valid_dates @> (w.details->>'event_date')::date order by version desc limit 1) r
      where q.business_id=%s and q.customer_id=%s and q.id=%s
      and not exists(select from quotations newer where newer.business_id=q.business_id and newer.lead_id=q.lead_id and newer.version>q.version)
      """,
        (check_slot, ctx.business, q["customer_id"], q["id"]),
    ).fetchone()
    if not row or not row["valid"] or policy(db, ctx.business)["version"] != q["policy_version"]:
        return False
    current = {str(r["id"]): r["cost_paise"] for r in rates(db, ctx, row["details"], True)}
    return all(current.get(i["id"]) == i["unit_cost"] for i in q["rate_evidence"])


def save_quote(db, ctx, lead, version, pol, req, v, items, cost, term, price, event):
    current = latest_quote(db, ctx)
    evidence = [
        {"id": str(i["id"]), "vendor_id": str(i["vendor_id"]), "scope": i["scope_label"], "unit_cost": i["cost_paise"]}
        for i in items
    ]
    public = {
        "venue": v["name"],
        "guests": req["guest_count"],
        "date": req["event_date"],
        "services": [i["scope_label"] for i in items],
        "selling_paise": price,
        "status": "Proposed",
        "terms": {
            k: v for k, v in term["terms"].items() if k in ("status", "taxes", "payment", "exclusions", "cancellation")
        },
        "synthetic": v["synthetic"],
    }
    if (
        current
        and current["public_snapshot"] == public
        and current["rate_evidence"] == evidence
        and fresh(db, ctx, current)
    ):
        return current
    n = current["version"] + 1 if current else 1
    return db.execute(
        """insert into quotations(business_id,customer_id,lead_id,requirement_version,policy_version,version,request_key,request_digest,venue_id,availability_id,venue_rate_version,selling_paise,cost_paise,public_snapshot,rate_evidence,valid_until,agreed_terms,terms_version)
       values(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,now()+interval '1 day',%s,%s) returning *""",
        (
            ctx.business,
            ctx.customer,
            lead,
            version,
            pol["version"],
            n,
            event,
            hashlib.sha256(event.encode()).digest(),
            v["id"],
            v["availability_id"],
            v["rate_version"],
            price,
            cost,
            Jsonb(public),
            Jsonb(evidence),
            Jsonb(term["terms"]),
            term["version"],
        ),
    ).fetchone()


def request_action(db, ctx, q, kind, amount):
    args = (ctx.business, q["customer_id"], q["id"], q["version"], q["policy_version"], kind, amount, q["valid_until"])
    db.execute(
        """insert into action_requests(business_id,customer_id,quote_id,quote_version,policy_version,kind,amount_paise,expires_at)
      values(%s,%s,%s,%s,%s,%s,%s,%s) on conflict do nothing""",
        args,
    )
    return db.execute(
        "select id from action_requests where business_id=%s and customer_id=%s and quote_id=%s and kind=%s and amount_paise=%s",
        (ctx.business, q["customer_id"], q["id"], kind, amount),
    ).fetchone()["id"]
