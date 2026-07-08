import json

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


def test_authenticated_can_execute_only_entry_rpcs(db):
    db.execute("INSERT INTO biz.channels(code,name_ko) VALUES ('NS','NS홈쇼핑')")
    db.execute("INSERT INTO biz.products(name_ko) VALUES ('테스트상품A')")
    db.execute("SET ROLE authenticated")
    db.execute(
        "SELECT set_config('request.jwt.claim.sub', '11111111-1111-4111-8111-111111111111', false)"
    )
    db.execute(
        "SELECT set_config('request.jwt.claims', %s, false)",
        (json.dumps({
            "sub": "11111111-1111-4111-8111-111111111111",
            "email": "owner1@example.test",
        }),),
    )
    try:
        slot = db.execute(
            "SELECT biz.record_slot(%s::jsonb)",
            (json.dumps({
                "broadcast_date": "2026-08-05",
                "channel_code": "NS",
                "product_name_ko": "테스트상품A",
                "source": "form",
                "entered_by": "위조된입력자",
            }),),
        ).fetchone()[0]
        assert slot["id"]
        result = db.execute(
            "SELECT biz.record_result(%s::jsonb)",
            (json.dumps({
                "slot_id": slot["id"],
                "stage": "provisional",
                "gross_amount": 100,
                "net_amount": 90,
                "source": "form",
                "entered_by": "위조된입력자",
            }),),
        ).fetchone()[0]
        assert result["id"]

        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            db.execute("SELECT biz.resolve_channel('NS')")
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            db.execute("SELECT biz.resolve_product('테스트상품A')")
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            db.execute("INSERT INTO biz.channels(code,name_ko) VALUES ('GS','GS홈쇼핑')")
    finally:
        db.execute("RESET ROLE")
        db.execute("SELECT set_config('request.jwt.claim.sub', '', false)")
        db.execute("SELECT set_config('request.jwt.claims', '', false)")


def test_anon_sees_nothing(db):
    db.execute("INSERT INTO biz.channels(code,name_ko) VALUES ('GS','GS홈쇼핑')")
    db.execute("SET ROLE anon")
    try:
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            db.execute("SELECT * FROM biz.channels")
    finally:
        db.execute("RESET ROLE")
