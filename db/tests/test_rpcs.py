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
        "SELECT biz._record_slot_trusted(%s::jsonb)", (_slot_payload(channel_code="GS입고"),)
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
        "SELECT biz._record_slot_trusted(%s::jsonb)", (_slot_payload(commission_model=None),)
    ).fetchone()[0]
    model = db.execute(
        "SELECT commission_model FROM biz.broadcast_slots WHERE id=%s", (res["id"],)
    ).fetchone()[0]
    assert model is None
    with pytest.raises(psycopg.errors.CheckViolation):
        db.execute(
            "SELECT biz._record_slot_trusted(%s::jsonb)",
            (_slot_payload(commission_model="반값특가"),),
        )


def test_goforward_violation_warns_for_import_but_raises_for_form(db):
    _seed_entities(db)
    res = db.execute(
        "SELECT biz._record_slot_trusted(%s::jsonb)", (_slot_payload(commission_rate=1.5),)
    ).fetchone()[0]
    assert any("commission_rate" in w for w in res["warnings"])
    with pytest.raises(psycopg.errors.RaiseException):
        db.execute(
            "SELECT biz._record_slot_trusted(%s::jsonb)",
            (_slot_payload(commission_rate=1.5, source="form"),),
        )


def test_form_rejects_nonpositive_target_qty(db):
    _seed_entities(db)
    with pytest.raises(psycopg.errors.RaiseException, match="입력 검증 실패"):
        db.execute(
            "SELECT biz._record_slot_trusted(%s::jsonb)",
            (_slot_payload(target_qty=0, source="form"),),
        )


def test_near_duplicate_slot_warns_never_blocks(db):
    _seed_entities(db)
    first = db.execute(
        "SELECT biz._record_slot_trusted(%s::jsonb)", (_slot_payload(source="form"),)
    ).fetchone()[0]
    out = db.execute(
        "SELECT biz._record_slot_trusted(%s::jsonb)", (_slot_payload(source="form"),)
    ).fetchone()[0]
    assert first["id"] and out["id"]
    assert any("근접 중복" in w for w in out["warnings"])


@pytest.mark.parametrize("target_qty", [0, -1])
def test_excel_import_source_only_warns_on_target_qty(db, target_qty):
    _seed_entities(db)
    out = db.execute(
        "SELECT biz._record_slot_trusted(%s::jsonb)",
        (_slot_payload(target_qty=target_qty, source="excel_import"),),
    ).fetchone()[0]
    assert out["id"]
    assert any("target_qty" in w for w in out["warnings"])
    stored = db.execute(
        "SELECT target_qty FROM biz.broadcast_slots WHERE id=%s", (out["id"],)
    ).fetchone()[0]
    if target_qty < 0:
        assert stored is None
    else:
        assert stored == target_qty


def test_excel_import_source_only_warns_on_negative_target_amount(db):
    _seed_entities(db)
    out = db.execute(
        "SELECT biz._record_slot_trusted(%s::jsonb)",
        (_slot_payload(target_amount=-1, source="excel_import"),),
    ).fetchone()[0]
    assert out["id"]
    assert any("target_amount" in w for w in out["warnings"])
    stored = db.execute(
        "SELECT target_amount FROM biz.broadcast_slots WHERE id=%s", (out["id"],)
    ).fetchone()[0]
    assert stored is None


@pytest.mark.parametrize(
    ("model", "limit"),
    [
        ("정률", 0.48),
        ("반특", 0.45),
        ("완특", 0.25),
        ("직매입", 0.49),
        ("반반특", 0.30),
        ("정액", 0.15),
    ],
)
def test_form_rejects_model_specific_commission_rate_upper_bounds(db, model, limit):
    _seed_entities(db)
    with pytest.raises(psycopg.errors.RaiseException, match="입력 검증 실패"):
        db.execute(
            "SELECT biz._record_slot_trusted(%s::jsonb)",
            (
                _slot_payload(
                    commission_model=model,
                    commission_rate=limit + 0.01,
                    source="form",
                ),
            ),
        )


@pytest.mark.parametrize(
    ("model", "limit"),
    [
        ("정률", 0.48),
        ("반특", 0.45),
        ("완특", 0.25),
        ("직매입", 0.49),
        ("반반특", 0.30),
        ("정액", 0.15),
    ],
)
def test_commission_rate_upper_bounds_accept_limit_and_null(db, model, limit):
    _seed_entities(db)
    at_limit = db.execute(
        "SELECT biz._record_slot_trusted(%s::jsonb)",
        (
            _slot_payload(
                commission_model=model,
                commission_rate=limit,
                source="form",
            ),
        ),
    ).fetchone()[0]
    null_rate = db.execute(
        "SELECT biz._record_slot_trusted(%s::jsonb)",
        (
            _slot_payload(
                broadcast_date="2026-01-03",
                commission_model=model,
                commission_rate=None,
                source="form",
            ),
        ),
    ).fetchone()[0]
    assert at_limit["warnings"] == []
    assert null_rate["warnings"] == []


def test_excel_import_source_only_warns_on_model_specific_commission_rate(db):
    _seed_entities(db)
    out = db.execute(
        "SELECT biz._record_slot_trusted(%s::jsonb)",
        (
            _slot_payload(
                commission_model="완특",
                commission_rate=0.26,
                source="excel_import",
            ),
        ),
    ).fetchone()[0]
    assert out["id"]
    assert any("commission_rate" in w and "완특" in w for w in out["warnings"])


def test_record_result_net_gross_rule(db):
    _seed_entities(db)
    slot = db.execute(
        "SELECT biz._record_slot_trusted(%s::jsonb)", (_slot_payload(),)
    ).fetchone()[0]["id"]
    payload = json.dumps({
        "slot_id": slot, "stage": "provisional",
        "gross_amount": 100, "net_amount": 200,   # net > gross → go-forward violation
        "source": "excel_import", "entered_by": "수환이사",
    })
    res = db.execute("SELECT biz._record_result_trusted(%s::jsonb)", (payload,)).fetchone()[0]
    assert any("net_amount" in w for w in res["warnings"])


def test_unknown_entity_is_hard_error_even_for_import(db):
    _seed_entities(db)
    with pytest.raises(psycopg.errors.RaiseException):
        db.execute(
            "SELECT biz._record_slot_trusted(%s::jsonb)", (_slot_payload(channel_code="현대"),)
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
