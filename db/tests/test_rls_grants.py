import psycopg
import pytest

TABLES = [
    "biz.channels", "biz.products", "biz.tv_shows", "biz.producers", "biz.entity_aliases",
    "biz.broadcast_slots", "biz.broadcast_results",
    "biz.ppl_placements", "biz.ppl_payments", "biz.ppl_allocations",
    "trust.evidence",
]


def test_rls_enabled_everywhere(db):
    for t in TABLES:
        schema, name = t.split(".")
        enabled = db.execute(
            """SELECT relrowsecurity FROM pg_class c
               JOIN pg_namespace n ON n.oid = c.relnamespace
               WHERE n.nspname=%s AND c.relname=%s""",
            (schema, name),
        ).fetchone()[0]
        assert enabled, f"RLS disabled on {t}"


def test_authenticated_can_select_but_never_write(db):
    db.execute("INSERT INTO biz.channels(code,name_ko) VALUES ('GS','GS홈쇼핑')")
    db.execute("SET ROLE authenticated")
    try:
        rows = db.execute("SELECT code FROM biz.channels").fetchall()
        assert rows == [("GS",)]
        assert db.execute("SELECT count(*) FROM biz.slot_pnl").fetchone()[0] == 0
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            db.execute("INSERT INTO biz.channels(code,name_ko) VALUES ('NS','NS홈쇼핑')")
    finally:
        db.execute("RESET ROLE")


def test_authenticated_cannot_execute_write_rpcs(db):
    db.execute("SET ROLE authenticated")
    try:
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            db.execute("SELECT biz.record_slot('{}'::jsonb)")
    finally:
        db.execute("RESET ROLE")


def test_anon_sees_nothing(db):
    db.execute("INSERT INTO biz.channels(code,name_ko) VALUES ('GS','GS홈쇼핑')")
    db.execute("SET ROLE anon")
    try:
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            db.execute("SELECT * FROM biz.channels")
    finally:
        db.execute("RESET ROLE")
