from collections import defaultdict
from datetime import date

from app.business_logic.pricing_engine import optimize


def venues(db, ctx, req, limit=None, *, window=None):
    start, end = window or (date.fromisoformat(req["event_date"]),) * 2
    # Select the newest revision before filtering; an older available row cannot hide a cancellation.
    return db.execute(
        """
      select v.*,a.event_date,a.id availability_id,r.version rate_version,r.cost_paise,
      (.30*(case when v.area=any(%(areas)s) then 1 else 0 end)+.25*v.facility_score/100+
       .20*%(guests)s/v.capacity+.15*least(1,10000000.0/r.cost_paise)+.10*v.reliability_score/100) suitability
      from venues v join businesses b on b.id=v.business_id
      cross join lateral (select distinct on (event_date) * from venue_availability where business_id=v.business_id and venue_id=v.id
        and event_date between %(start)s and %(end)s and purpose='wedding' order by event_date,revision desc) a
      cross join lateral (select * from venue_rates where business_id=v.business_id and venue_id=v.id and valid_dates @> a.event_date
        order by version desc limit 1) r
      where v.business_id=%(b)s and v.approved and v.synthetic=b.synthetic and lower(v.city)=lower(%(city)s)
      and v.capacity>=%(guests)s and (not %(ac)s or v.venue_type='ac_hall')
      and (cardinality(%(areas)s::text[])=0 or lower(v.area)=any(select lower(unnest(%(areas)s::text[]))))
      and (%(cap)s::bigint is null or r.cost_paise<=%(cap)s) and a.state='available' and a.valid_until>now()
      and (b.synthetic or (r.supplier_reference is not null and a.supplier_reference is not null))
      and resource_day_open(v.id,a.event_date)
      order by a.event_date,suitability desc,r.cost_paise,v.code limit 100""",
        {
            "b": ctx.business,
            "areas": req.get("areas", []),
            "guests": req["guest_count"],
            "ac": req.get("ac", False),
            "city": req["city"],
            "start": start,
            "end": end,
            "cap": limit or req.get("budget_paise"),
        },
    ).fetchall()


def rates(db, ctx, req, simplify):
    return db.execute(
        """
      select existing.* from (
        select distinct on (v.id,r.scope_label) r.*,v.name,v.service,v.code,b.synthetic from vendors v
        join businesses b on b.id=v.business_id join vendor_rates r on (r.business_id,r.vendor_id)=(v.business_id,v.id)
        where v.business_id=%s and v.approved and v.synthetic=b.synthetic order by v.id,r.scope_label,r.version desc
      ) existing where guest_range @> %s::integer and available_dates @> %s::date and (not simplified or %s)
      and (synthetic or supplier_reference is not null) order by service,cost_paise,code
    """,
        (ctx.business, req["guest_count"], req["event_date"], simplify),
    ).fetchall()


def package(db, ctx, req, choices, eligible_rates):
    term = db.execute(
        "select * from package_terms where business_id=%s and guests @> %s::integer order by version desc limit 1",
        (ctx.business, req["guest_count"]),
    ).fetchone()
    if not term:
        return None
    groups = defaultdict(list)
    for row in eligible_rates:
        groups[row["service"]].append(row)
    services = set(req["services"]) - {"venue"} | {"planning"}
    options = []
    for v in choices:
        result = optimize([groups[s] for s in sorted(services)], v["cost_paise"], req["guest_count"])
        if result:
            cost, items = result
            options.append((cost, v, items))
    if options:
        cost, v, items = min(options, key=lambda option: option[0])
        return v, items, cost, term
