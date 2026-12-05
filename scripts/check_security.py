"""Rolled-back SQL checks of the actual Supabase policies. No authenticated identities persist."""

import psycopg
from uuid import uuid4
from env_support import settings

with psycopg.connect(settings()["DATABASE_URL"]) as db:
    a, b = [
        r[0]
        for r in db.execute(
            "select id from dealpilot.businesses where code in ('GODAVARI_EVENTS','GODAVARI_EVENTS_ACCEPTANCE') order by code"
        )
    ]
    objects = []
    probe = "qa-" + str(uuid4())
    for tenant in (a, b):
        name = str(tenant) + "/" + str(uuid4()) + ".pdf"
        db.execute(
            "insert into storage.objects(bucket_id,name) values('dealpilot-wedding-quotations',%s)",
            (name,),
        )
        objects.append(name)
        db.execute("select realtime.send('{}'::jsonb,%s,%s,true)",(probe,"dealpilot:"+str(tenant)))
    for role in ("owner", "staff", "vendor", "venue_manager"):
        u = uuid4()
        db.execute("insert into auth.users(id) values(%s)", (u,))
        db.execute("insert into dealpilot.users values(%s)", (u,))
        db.execute(
            "insert into dealpilot.business_memberships values(%s,%s,%s,true)",
            (a, u, role),
        )
        db.execute("select set_config('request.jwt.claim.sub',%s,true)", (str(u),))
        for tenant in (a, b):
            db.execute("set local role authenticated")
            allowed = db.execute(
                "select dealpilot_gateway.staff_of(%s)", (str(tenant),)
            ).fetchone()[0]
            assert allowed == (tenant == a and role in ("owner", "staff"))
            db.execute("select set_config('realtime.topic',%s,true)",("dealpilot:"+str(tenant),))
            topics=db.execute("select topic from realtime.messages where event=%s",(probe,)).fetchall()
            assert topics == ([("dealpilot:"+str(tenant),)] if allowed else [])
            visible = db.execute(
                "select name from storage.objects where bucket_id='dealpilot-wedding-quotations' and name=any(%s)",
                (objects,),
            ).fetchall()
            assert [r[0] for r in visible] == (
                [objects[0]] if role in ("owner", "staff") else []
            )
            for verb in ("select", "insert", "update", "delete"):
                # No browser role has schema USAGE on the private SQL surface.
                try:
                    with db.transaction():
                        db.execute(
                            {
                                "select": "select id from dealpilot.quotations limit 0",
                                "insert": "insert into dealpilot.quotations default values",
                                "update": "update dealpilot.quotations set version=version where false",
                                "delete": "delete from dealpilot.quotations where false",
                            }[verb]
                        )
                except psycopg.errors.InsufficientPrivilege:
                    pass
                else:
                    raise AssertionError((role, verb))
            db.execute("reset role")

        db.execute(
            "select set_config('dealpilot.business_id',%s,true),set_config('dealpilot.user_id',%s,true)",
            (str(a), str(u)),
        )
        with psycopg.connect(settings()["DEALPILOT_LIVE_DATABASE_URL"]) as runtime:
            runtime.execute("set local role dealpilot_intake")
            runtime.execute(
                "select set_config('dealpilot.business_id',%s,true),set_config('dealpilot.user_id',%s,true)",
                (str(a), str(u)),
            )
            assert (
                runtime.execute(
                    "select count(*) from dealpilot.venues where business_id=%s", (b,)
                ).fetchone()[0]
                == 0
            )
        assert db.execute("select dealpilot.active_staff(%s)", (a,)).fetchone()[0] == (
            role in ("staff", "owner")
        )
        db.execute("reset role")
    assert (
        db.execute(
            "select count(*) from storage.buckets where id like 'dealpilot-%' and public"
        ).fetchone()[0]
        == 0
    )
    db.rollback()
print(
    "PASS: four membership roles, two tenants, browser CRUD blocked on internal quotes, scoped runtime inventory and private buckets."
)
