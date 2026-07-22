from contextlib import contextmanager
from pathlib import Path
import uuid

import psycopg
from psycopg import sql
import pytest

from conftest import ADMIN_DSN, _install_supabase_auth_helpers


REPO_ROOT = Path(__file__).resolve().parents[2]
MIGRATIONS = sorted((REPO_ROOT / "supabase" / "migrations").glob("*.sql"))
COMPAT_MIGRATION = (
    REPO_ROOT
    / "supabase/migrations/20260717000450_pgcrypto_schema_compat.sql"
)


@contextmanager
def _scratch_database(*, pgcrypto_schema: str | None = None):
    database_name = f"test_{uuid.uuid4().hex[:12]}"
    with psycopg.connect(ADMIN_DSN, autocommit=True) as admin:
        admin.execute(
            sql.SQL("create database {} template template0").format(
                sql.Identifier(database_name)
            )
        )
    dsn = f"postgresql://postgres:postgres@127.0.0.1:54322/{database_name}"
    connection = None
    try:
        connection = psycopg.connect(dsn, autocommit=True)
        if pgcrypto_schema is not None:
            connection.execute(
                sql.SQL("create schema {}; create extension pgcrypto with schema {}").format(
                    sql.Identifier(pgcrypto_schema),
                    sql.Identifier(pgcrypto_schema),
                )
            )
        _install_supabase_auth_helpers(connection)
        yield connection
    finally:
        if connection is not None:
            connection.close()
        with psycopg.connect(ADMIN_DSN, autocommit=True) as admin:
            admin.execute(
                sql.SQL("drop database {} with (force)").format(
                    sql.Identifier(database_name)
                )
            )


def _replay_all_migrations(connection):
    assert MIGRATIONS
    for migration in MIGRATIONS:
        connection.execute(migration.read_text(encoding="utf-8"))


def _assert_normalized_pgcrypto_contract(connection):
    extension = connection.execute(
        """select n.nspname,e.extrelocatable,pg_get_userbyid(e.extowner)
             from pg_extension e
             join pg_namespace n on n.oid=e.extnamespace
            where e.extname='pgcrypto'"""
    ).fetchone()
    assert extension is not None
    assert extension[:2] == ("extensions", True)
    assert extension[2]
    migration_owner = connection.execute("select current_user").fetchone()[0]

    wrappers = connection.execute(
        """select pg_get_function_identity_arguments(p.oid),
                  p.provolatile,p.proisstrict,p.proparallel,p.prosecdef,p.proconfig,
                  pg_get_userbyid(p.proowner),
                  not exists (
                    select 1
                      from aclexplode(coalesce(p.proacl,acldefault('f',p.proowner))) acl
                     where acl.grantee=0 and acl.privilege_type='EXECUTE'
                  ) as public_execute_denied,
                  has_function_privilege('anon',p.oid,'EXECUTE'),
                  has_function_privilege('authenticated',p.oid,'EXECUTE'),
                  pg_get_functiondef(p.oid)
             from pg_proc p
             join pg_namespace n on n.oid=p.pronamespace
            where n.nspname='public' and p.proname='digest'
            order by pg_get_function_identity_arguments(p.oid)"""
    ).fetchall()
    assert [row[0] for row in wrappers] == [
        "p_data bytea, p_type text",
        "p_data text, p_type text",
    ]
    for wrapper in wrappers:
        assert wrapper[1:6] == (
            "i",
            True,
            "s",
            False,
            ["search_path=pg_catalog, pg_temp"],
        )
        assert wrapper[6] == migration_owner
        assert wrapper[7:10] == (True, False, False)
        assert "extensions.digest" in wrapper[10]

    byte_value = b"\x00synthetic-pgcrypto\xff"
    assert connection.execute(
        """select public.digest(%s::bytea,'sha256')=
                         extensions.digest(%s::bytea,'sha256')""",
        (byte_value, byte_value),
    ).fetchone() == (True,)
    assert connection.execute(
        """select public.digest(%s::text,'sha256')=
                         extensions.digest(%s::text,'sha256')""",
        ("합성 pgcrypto", "합성 pgcrypto"),
    ).fetchone() == (True,)

    for role in ("anon", "authenticated"):
        connection.execute(sql.SQL("set role {}").format(sql.Identifier(role)))
        try:
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                connection.execute("select public.digest('denied','sha256')")
        finally:
            connection.execute("reset role")


def test_supabase_shaped_replay_normalizes_pgcrypto_and_closes_wrappers():
    with _scratch_database(pgcrypto_schema="extensions") as connection:
        _replay_all_migrations(connection)
        _assert_normalized_pgcrypto_contract(connection)


def test_empty_scratch_replay_moves_public_pgcrypto_without_breaking_history():
    with _scratch_database() as connection:
        _replay_all_migrations(connection)
        _assert_normalized_pgcrypto_contract(connection)


@pytest.mark.parametrize(
    ("precondition", "expected_message"),
    [
        ("missing", "pgcrypto compatibility requires the pgcrypto extension"),
        ("unexpected", "pgcrypto compatibility rejects extension schema"),
        ("conflict", "pgcrypto compatibility rejects conflicting function"),
    ],
)
def test_compat_migration_fails_closed_on_invalid_precondition(
    precondition, expected_message
):
    schema = "unexpected_pgcrypto" if precondition == "unexpected" else None
    if precondition == "conflict":
        schema = "extensions"
    with _scratch_database(pgcrypto_schema=schema) as connection:
        if precondition == "conflict":
            connection.execute(
                """create function public.digest(p_data bytea,p_type text)
                   returns bytea language sql immutable strict
                   as 'select p_data'"""
            )
        assert COMPAT_MIGRATION.exists()
        with pytest.raises(psycopg.errors.RaiseException) as exc:
            connection.execute(COMPAT_MIGRATION.read_text(encoding="utf-8"))
        assert exc.value.diag.message_primary.startswith(expected_message)


def test_compat_migration_rejects_unexpected_public_digest_overload():
    with _scratch_database(pgcrypto_schema="extensions") as connection:
        connection.execute(
            """create function public.digest(
                   p_data text,p_type text,p_extra text
                 ) returns bytea language sql immutable strict
                 as 'select p_data::bytea'"""
        )
        assert connection.execute(
            """select has_function_privilege(
                 'anon','public.digest(text,text,text)','EXECUTE')"""
        ).fetchone() == (True,)
        with pytest.raises(psycopg.errors.RaiseException) as exc:
            connection.execute(COMPAT_MIGRATION.read_text(encoding="utf-8"))
        assert exc.value.diag.message_primary.startswith(
            "pgcrypto compatibility rejects conflicting function"
        )
