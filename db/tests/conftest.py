import pathlib
import uuid

import psycopg
import pytest

PGHOST = "127.0.0.1"
PGPORT = "54322"
ADMIN_DSN = f"postgresql://postgres:postgres@{PGHOST}:{PGPORT}/postgres"
REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
MIGRATIONS = sorted((REPO_ROOT / "supabase" / "migrations").glob("*.sql"))


def _install_supabase_auth_helpers(conn):
    conn.execute(
        """
        create schema if not exists auth;

        create or replace function auth.jwt() returns jsonb
        language sql stable as $$
          select coalesce(nullif(current_setting('request.jwt.claims', true), '')::jsonb, '{}'::jsonb)
        $$;

        create or replace function auth.uid() returns uuid
        language sql stable as $$
          select nullif(
            coalesce(
              current_setting('request.jwt.claim.sub', true),
              nullif(current_setting('request.jwt.claims', true), '')::jsonb ->> 'sub'
            ),
            ''
          )::uuid
        $$;
        """
    )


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
        _install_supabase_auth_helpers(conn)
        for mig in MIGRATIONS:
            conn.execute(mig.read_text())  # no params → multi-statement OK in psycopg3
        yield conn
    finally:
        if conn is not None:
            conn.close()
        with psycopg.connect(ADMIN_DSN, autocommit=True) as admin:
            admin.execute(f"DROP DATABASE {name} WITH (FORCE)")
