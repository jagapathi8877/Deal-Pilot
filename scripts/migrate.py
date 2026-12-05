"""Replay only missing reviewed migrations in one transaction each."""

from pathlib import Path
import psycopg
from env_support import ROOT, settings


def migrate():
    with psycopg.connect(settings()["DATABASE_URL"], autocommit=True) as conn:
        for path in sorted(Path(ROOT, "supabase/migrations").glob("*.sql")):
            version, name = path.stem.split("_", 1)
            with conn.transaction():
                conn.execute("select pg_advisory_xact_lock(23847619)")
                if conn.execute(
                    "select 1 from supabase_migrations.schema_migrations where version=%s",
                    (version,),
                ).fetchone():
                    continue
                statement = path.read_text(encoding="utf8")
                conn.execute(statement)
                conn.execute(
                    "insert into supabase_migrations.schema_migrations(version,name,statements) values(%s,%s,%s)",
                    (version, name, [statement]),
                )
                print("Applied", path.name)


if __name__ == "__main__":
    migrate()
