import pathlib
import uuid

import psycopg
import pytest

PGHOST = "127.0.0.1"
PGPORT = "54322"
ADMIN_DSN = f"postgresql://postgres:postgres@{PGHOST}:{PGPORT}/postgres"
REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
MIGRATIONS = sorted((REPO_ROOT / "supabase" / "migrations").glob("*.sql"))


@pytest.fixture()
def db():
    name = f"test_{uuid.uuid4().hex[:12]}"
    with psycopg.connect(ADMIN_DSN, autocommit=True) as admin:
        admin.execute(f"CREATE DATABASE {name}")
    dsn = f"postgresql://postgres:postgres@{PGHOST}:{PGPORT}/{name}"
    conn = None
    try:
        conn = psycopg.connect(dsn, autocommit=True)  # inside try: a failed connect must still drop the DB
        assert MIGRATIONS, "no migration files found — did Task 3 create them?"
        for mig in MIGRATIONS:
            conn.execute(mig.read_text())  # no params → multi-statement OK in psycopg3
        yield conn
    finally:
        if conn is not None:
            conn.close()
        with psycopg.connect(ADMIN_DSN, autocommit=True) as admin:
            admin.execute(f"DROP DATABASE {name} WITH (FORCE)")
