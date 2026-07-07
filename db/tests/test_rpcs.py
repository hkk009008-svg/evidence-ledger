import json

import psycopg
import pytest


def _seed_entities(db):
    db.execute("INSERT INTO biz.channels(code,name_ko) VALUES ('GS','GS홈쇼핑')")
    db.execute("INSERT INTO biz.products(name_ko) VALUES ('알부민 3+3')")
    db.execute(
        """INSERT INTO biz.entity_aliases(entity_type, entity_id, alias, source, approved_by)
           SELECT 'channel', id, 'GS입고', 'excel_import', '노부장' FROM biz.channels WHERE code='GS'"""
    )


def _slot_payload(**over):
    p = {
        "broadcast_date": "2026-01-02", "start_time": "10:25",
        "channel_code": "GS", "product_name_ko": "알부민 3+3",
        "commission_model": "반특", "sale_price": 379000,
        "commission_rate": 0.25, "target_amount": 321570700, "target_qty": 848,
        "source": "excel_import", "source_ref": "방송스케줄!r16", "entered_by": "수환이사",
    }
    p.update(over)
    return json.dumps(p, ensure_ascii=False)


def test_record_slot_resolves_alias(db):
    _seed_entities(db)
    res = db.execute(
        "SELECT biz.record_slot(%s::jsonb)", (_slot_payload(channel_code="GS입고"),)
    ).fetchone()[0]
    assert res["warnings"] == []
    ch = db.execute(
        "SELECT c.code FROM biz.broadcast_slots s JOIN biz.channels c ON c.id=s.channel_id WHERE s.id=%s",
        (res["id"],),
    ).fetchone()[0]
    assert ch == "GS"


def test_null_commission_model_accepted_unknown_string_rejected(db):
    # ADR-005 (owner, 2026-07-07): blank 수수료형태 = 미정 — future-schedule rows
    # import with commission_model NULL; unknown model strings still fail loud.
    _seed_entities(db)
    res = db.execute(
        "SELECT biz.record_slot(%s::jsonb)", (_slot_payload(commission_model=None),)
    ).fetchone()[0]
    model = db.execute(
        "SELECT commission_model FROM biz.broadcast_slots WHERE id=%s", (res["id"],)
    ).fetchone()[0]
    assert model is None
    with pytest.raises(psycopg.errors.CheckViolation):
        db.execute(
            "SELECT biz.record_slot(%s::jsonb)",
            (_slot_payload(commission_model="반값특가"),),
        )


def test_goforward_violation_warns_for_import_but_raises_for_form(db):
    _seed_entities(db)
    res = db.execute(
        "SELECT biz.record_slot(%s::jsonb)", (_slot_payload(commission_rate=1.5),)
    ).fetchone()[0]
    assert any("commission_rate" in w for w in res["warnings"])
    with pytest.raises(psycopg.errors.RaiseException):
        db.execute(
            "SELECT biz.record_slot(%s::jsonb)",
            (_slot_payload(commission_rate=1.5, source="form"),),
        )


def test_record_result_net_gross_rule(db):
    _seed_entities(db)
    slot = db.execute(
        "SELECT biz.record_slot(%s::jsonb)", (_slot_payload(),)
    ).fetchone()[0]["id"]
    payload = json.dumps({
        "slot_id": slot, "stage": "provisional",
        "gross_amount": 100, "net_amount": 200,   # net > gross → go-forward violation
        "source": "excel_import", "entered_by": "수환이사",
    })
    res = db.execute("SELECT biz.record_result(%s::jsonb)", (payload,)).fetchone()[0]
    assert any("net_amount" in w for w in res["warnings"])


def test_unknown_entity_is_hard_error_even_for_import(db):
    _seed_entities(db)
    with pytest.raises(psycopg.errors.RaiseException):
        db.execute(
            "SELECT biz.record_slot(%s::jsonb)", (_slot_payload(channel_code="현대"),)
        )


def test_alias_cannot_shadow_canonical(db):
    _seed_entities(db)
    db.execute("INSERT INTO biz.channels(code,name_ko) VALUES ('NS','NS홈쇼핑')")
    # adversarial: an approved alias whose TEXT equals another channel's canonical code
    db.execute(
        """INSERT INTO biz.entity_aliases(entity_type, entity_id, alias, source, approved_by)
           SELECT 'channel', id, 'NS', 'excel_import', '노부장' FROM biz.channels WHERE code='GS'"""
    )
    ns_id = db.execute("SELECT id FROM biz.channels WHERE code='NS'").fetchone()[0]
    # canonical must win under BOTH planner strategies
    for setting in ("on", "off"):
        db.execute(f"SET enable_seqscan = {setting}")
        try:
            resolved = db.execute("SELECT biz.resolve_channel('NS')").fetchone()[0]
            assert resolved == ns_id, f"alias shadowed canonical with enable_seqscan={setting}"
        finally:
            db.execute("RESET enable_seqscan")
