import json

import psycopg
import pytest


AUTH_SUB = "11111111-1111-4111-8111-111111111111"
AUTH_EMAIL = "owner1@example.test"


def _seed_entities(db):
    db.execute("INSERT INTO biz.channels(code,name_ko) VALUES ('NS','NS홈쇼핑')")
    db.execute("INSERT INTO biz.products(name_ko) VALUES ('테스트상품A')")


def _slot_payload(**overrides):
    payload = {
        "broadcast_date": "2026-08-03",
        "start_time": "10:25",
        "channel_code": "NS",
        "product_name_ko": "테스트상품A",
        "commission_model": "정률",
        "sale_price": 10000,
        "commission_rate": 0.3,
        "target_amount": 1000000,
        "target_qty": 10,
        "source": "form",
        "source_ref": "entry-form-test",
        "entered_by": "위조된입력자",
    }
    payload.update(overrides)
    return payload


def _result_payload(slot_id, **overrides):
    payload = {
        "slot_id": slot_id,
        "stage": "provisional",
        "gross_amount": 200000,
        "net_amount": 120000,
        "source": "excel_import",
        "source_ref": "entry-result-test",
        "entered_by": "위조된입력자",
    }
    payload.update(overrides)
    return payload


def _become_authenticated(db):
    db.execute("SET ROLE authenticated")
    db.execute("SELECT set_config('request.jwt.claim.sub', %s, false)", (AUTH_SUB,))
    db.execute(
        "SELECT set_config('request.jwt.claims', %s, false)",
        (json.dumps({"sub": AUTH_SUB, "email": AUTH_EMAIL}),),
    )


def _reset_auth(db):
    db.execute("RESET ROLE")
    db.execute("SELECT set_config('request.jwt.claim.sub', '', false)")
    db.execute("SELECT set_config('request.jwt.claims', '', false)")


def test_authenticated_can_execute_entry_rpcs(db):
    _seed_entities(db)
    _become_authenticated(db)
    slot = db.execute(
        "SELECT biz.record_slot(%s::jsonb)",
        (json.dumps(_slot_payload()),),
    ).fetchone()[0]
    assert slot["id"]
    assert slot["warnings"] == []

    result = db.execute(
        "SELECT biz.record_result(%s::jsonb)",
        (json.dumps(_result_payload(slot["id"])),),
    ).fetchone()[0]
    assert result["id"]
    assert result["warnings"] == []


def test_entered_by_and_source_are_auth_stamped_for_authenticated_slot(db):
    _seed_entities(db)
    _become_authenticated(db)
    slot = db.execute(
        "SELECT biz.record_slot(%s::jsonb)",
        (json.dumps(_slot_payload(source="excel_import", entered_by="위조된입력자")),),
    ).fetchone()[0]

    _reset_auth(db)
    row = db.execute(
        "SELECT source, entered_by FROM biz.broadcast_slots WHERE id=%s",
        (slot["id"],),
    ).fetchone()
    assert row == ("form", AUTH_EMAIL)


def test_entered_by_and_source_are_auth_stamped_for_authenticated_result(db):
    _seed_entities(db)
    slot_id = db.execute(
        "SELECT biz.record_slot(%s::jsonb)",
        (json.dumps(_slot_payload(source="excel_import", entered_by="importer")),),
    ).fetchone()[0]["id"]

    _become_authenticated(db)
    result = db.execute(
        "SELECT biz.record_result(%s::jsonb)",
        (json.dumps(_result_payload(slot_id, entered_by="위조된입력자")),),
    ).fetchone()[0]

    _reset_auth(db)
    row = db.execute(
        "SELECT source, entered_by FROM biz.broadcast_results WHERE id=%s",
        (result["id"],),
    ).fetchone()
    assert row == ("form", AUTH_EMAIL)


def test_authenticated_still_cannot_execute_resolvers_or_insert_tables(db):
    _seed_entities(db)
    _become_authenticated(db)
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        db.execute("SELECT biz.resolve_channel('NS')")
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        db.execute(
            "INSERT INTO biz.channels(code,name_ko) VALUES ('GS','GS홈쇼핑')"
        )
