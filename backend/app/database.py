from contextlib import contextmanager
from dataclasses import dataclass
from functools import lru_cache
from uuid import UUID

from psycopg.conninfo import conninfo_to_dict, make_conninfo
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from app.config import settings


@dataclass(frozen=True)
class Context:
    business: UUID
    role: str
    customer: UUID | None = None
    user: UUID | None = None
    identity: UUID | None = None


def runtime_dsn():
    cfg = settings()
    dsn = cfg.dealpilot_live_database_url
    host = conninfo_to_dict(dsn).get("host", "")
    if cfg.dealpilot_transaction_pool_port and host.endswith(".pooler.supabase.com"):
        return make_conninfo(dsn, port=cfg.dealpilot_transaction_pool_port)
    return dsn


def small_pool():
    return ConnectionPool(
        runtime_dsn(),
        min_size=0,
        max_size=2,
        max_idle=15,
        timeout=15,
        check=ConnectionPool.check_connection,
        kwargs={"autocommit": True, "row_factory": dict_row, "prepare_threshold": None, "connect_timeout": 8},
    )


@lru_cache
def pool():
    return small_pool()


@contextmanager
def transaction():
    with pool().connection() as db, db.transaction():
        db.execute("set local role dealpilot_intake")
        db.execute("set local search_path=dealpilot,dealpilot_checkpoints,extensions,public")
        db.execute("set local statement_timeout='30s'")
        yield db


def scope(db, ctx):
    db.execute(
        "select set_config('dealpilot.business_id',%s,true),set_config('dealpilot.customer_id',%s,true),set_config('dealpilot.user_id',%s,true)",
        (str(ctx.business), str(ctx.customer or ""), str(ctx.user or "")),
    )


def customer_context(db, provider, account, sender, chat):
    row = db.execute(
        "select * from dealpilot_gateway.customer_session(%s,%s,%s,%s,%s)",
        (settings().business_code, provider, account, str(sender), str(chat)),
    ).fetchone()
    ctx = Context(row["b"], "customer", row["c"], identity=row["identity_id"])
    scope(db, ctx)
    return ctx


def staff_context(db, subject):
    row = db.execute(
        "select * from dealpilot_gateway.membership(%s,%s)", (subject, settings().business_code)
    ).fetchone()
    if not row:
        raise PermissionError("Active membership required")
    ctx = Context(row["b"], row["r"], user=subject)
    scope(db, ctx)
    return ctx


def lock(db, key):
    db.execute("select pg_advisory_xact_lock(hashtextextended(%s,0))", (str(key),))


def policy(db, b):
    return db.execute(
        "select p.*,r.minimum_margin_basis_points margin,r.maximum_discount_basis_points discount from business_policies p join pricing_policies r using(business_id,version) where business_id=%s order by version desc limit 1",
        (b,),
    ).fetchone()


@lru_cache
def checkpoint_pool():
    return small_pool()


@contextmanager
def checkpoint(ctx):
    from langgraph.checkpoint.postgres import PostgresSaver

    with checkpoint_pool().connection() as conn, conn.transaction():
        conn.execute("set local role dealpilot_intake")
        conn.execute("set local search_path=dealpilot_checkpoints,dealpilot,extensions,public")
        scope(conn, ctx)
        yield PostgresSaver(conn)
