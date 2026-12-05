import psycopg
from env_support import settings

with psycopg.connect(
    settings()["DATABASE_URL"], options="-c search_path=dealpilot,extensions,public"
) as db:
    b = db.execute(
        "select id from businesses where code='GODAVARI_EVENTS' and synthetic"
    ).fetchone()[0]
    for code, name, price, avail, reliability in [
        ("RJM_D001", "Demo Kadiyam Floral Decorators", 35000, True, 96),
        ("RJM_D002", "Morampudi Decor B", 32000, False, 90),
        ("RJM_D003", "Bommuru Decor C", 40000, True, 94),
    ]:
        db.execute(
            "insert into vendors(business_id,code,name,service,approved,synthetic) values(%s,%s,%s,'decoration',true,true) on conflict do nothing",
            (b, code, name),
        )
        db.execute(
            """insert into vendor_quotations(business_id,vendor_id,scope_label,event_date,amount_paise,available,reliability,valid_until,source_reference)
          select business_id,id,'Traditional floral decoration','2027-02-14',%s,%s,%s,'2027-02-15','PDF p22 simulated quote' from vendors where business_id=%s and code=%s and synthetic on conflict do nothing""",
            (price * 100, avail, reliability, b, code),
        )
print("Three PDF vendor comparisons seeded")
