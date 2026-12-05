"""Load only the fictional PDF inventory. Never upgrade a real business to a demo."""

import argparse
import json
import psycopg
from psycopg.types.json import Jsonb
from env_support import ROOT, settings


def seed(link_owner=False, code="GODAVARI_EVENTS"):
    if code not in ("GODAVARI_EVENTS", "GODAVARI_EVENTS_ACCEPTANCE"):
        raise ValueError("Only the two synthetic fixtures may be seeded")
    business_code = code
    env = settings()
    data = json.loads((ROOT / "data/demo.json").read_text())
    with psycopg.connect(
        env["DATABASE_URL"], options="-c search_path=dealpilot,extensions,public"
    ) as db:
        db.execute("select pg_advisory_xact_lock(23847620)")
        db.execute(
            "insert into businesses(code,name,time_zone,synthetic) values(%s,'Godavari Events','Asia/Kolkata',true) on conflict do nothing",
            (business_code,),
        )
        b = db.execute(
            "select id from businesses where code=%s and synthetic", (business_code,)
        ).fetchone()[0]
        db.execute(
            "insert into business_policies(business_id,version,intake_enabled,approved_partner_venues_only,approved_vendors_only,booking_approval_required,payment_verification_required,customer_cost_visibility) values(%s,1,true,true,true,true,true,false) on conflict do nothing",
            (b,),
        )
        db.execute(
            "insert into pricing_policies values(%s,1,1500,500) on conflict do nothing",
            (b,),
        )
        for code, name, area, capacity, cost, kind, available in data["venues"]:
            rid = db.execute(
                "insert into resources(canonical_code) values(%s) on conflict(canonical_code) do update set canonical_code=excluded.canonical_code returning id",
                (
                    ("demo:" if business_code == data["business"] else "acceptance:")
                    + code,
                ),
            ).fetchone()[0]
            db.execute(
                "insert into venues(business_id,resource_id,code,name,city,area,venue_type,capacity,facility_score,reliability_score,approved,synthetic) values(%s,%s,%s,%s,'Rajahmundry',%s,%s,%s,100,100,true,true) on conflict do nothing",
                (b, rid, code, name, area, kind, capacity),
            )
            v = db.execute(
                "select id from venues where business_id=%s and code=%s and synthetic",
                (b, code),
            ).fetchone()[0]
            db.execute(
                "insert into venue_rates(business_id,venue_id,version,cost_paise,valid_dates) values(%s,%s,1,%s,'[2027-02-14,2027-02-15)') on conflict do nothing",
                (b, v, cost * 100),
            )
            dates = [(data["date"], "wedding")]
            if code in ("RJM_V001", "RJM_V002"):
                dates.append(("2027-02-07", "visit"))
            for day, purpose in dates:
                db.execute(
                    "insert into venue_availability(business_id,venue_id,event_date,revision,state,source_label,checked_at,valid_until,purpose) values(%s,%s,%s,1,%s,'PDF demo register',now(),greatest(now()+interval '1 day',timestamptz '2027-02-15'),%s) on conflict do nothing",
                    (b, v, day, "available" if available else "unavailable", purpose),
                )
            if code == "RJM_V001":
                db.execute(
                    "insert into documents(business_id,venue_id,code,revision,title,audience,approved,synthetic) values(%s,%s,'RJM_V001-BROCHURE',1,'Morampudi venue profile (section 16.2)','customer',true,true) on conflict do nothing",
                    (b, v),
                )
        for code, name, service, scope, cost, per_guest, simplified in data["vendors"]:
            db.execute(
                "insert into vendors(business_id,code,name,service,approved,synthetic) values(%s,%s,%s,%s,true,true) on conflict do nothing",
                (b, code, name, service),
            )
            vendor = db.execute(
                "select id from vendors where business_id=%s and code=%s and synthetic",
                (b, code),
            ).fetchone()[0]
            db.execute(
                "insert into vendor_rates(business_id,vendor_id,version,scope_label,cost_paise,per_guest,guest_range,available_dates,simplified) select %s,%s,1,%s,%s,%s,'[1,1001)','[2027-02-14,2027-02-15)',%s where not exists(select from vendor_rates where business_id=%s and vendor_id=%s and scope_label=%s)",
                (b, vendor, scope, cost * 100, per_guest, simplified, b, vendor, scope),
            )
        for guests, price in [("[500,501)", 45000000), ("[700,701)", 50000000)]:
            terms = {
                "status": "Synthetic demonstration only",
                "taxes": "Pending supplier confirmation",
                "exclusions": "Services outside the listed scope",
                "payment": "Advance subject to verified terms",
                "cancellation": "Subject to final contract",
            }
            db.execute(
                "insert into package_terms values(%s,1,%s,%s,%s) on conflict do nothing",
                (b, guests, price, Jsonb(terms)),
            )
        if link_owner:
            users = db.execute(
                "select id from auth.users where email_confirmed_at is not null"
            ).fetchall()
            if len(users) != 1:
                raise ValueError("Explicit verified subject required")
            uid = users[0][0]
            db.execute("insert into users values(%s) on conflict do nothing", (uid,))
            db.execute(
                "insert into business_memberships values(%s,%s,'owner',true) on conflict do nothing",
                (b, uid),
            )
            db.execute(
                "insert into channel_identities(business_id,provider,account_ref,sender_ref,chat_ref,user_id) values(%s,'telegram','owner',%s,%s,%s) on conflict do nothing",
                (b, env["TELEGRAM_OWNER_USER_ID"], env["TELEGRAM_OWNER_CHAT_ID"], uid),
            )
        print("Loaded PDF catalogue; synthetic venues:", len(data["venues"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--link-demo-owner", action="store_true")
    seed(parser.parse_args().link_demo_owner)
