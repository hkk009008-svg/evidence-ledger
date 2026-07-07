import psycopg
import pytest


def _seed_slot(db) -> int:
    db.execute("INSERT INTO biz.channels(code,name_ko) VALUES ('GS','GS홈쇼핑') ON CONFLICT DO NOTHING")
    db.execute("INSERT INTO biz.products(name_ko) VALUES ('알부민 3+3') ON CONFLICT DO NOTHING")
    return db.execute(
        """INSERT INTO biz.broadcast_slots
             (broadcast_date, start_time, channel_id, product_id, commission_model,
              sale_price, commission_rate, target_amount, target_qty,
              source, entered_by)
           VALUES ('2026-01-02','10:25',
                   (SELECT id FROM biz.channels WHERE code='GS'),
                   (SELECT id FROM biz.products WHERE name_ko='알부민 3+3'),
                   '반특', 379000, 0.25, 321570700, 848,
                   'excel_import', '수환이사')
           RETURNING id"""
    ).fetchone()[0]


def _insert_result(db, slot_id, stage, gross, net, supersedes=None, reason=None) -> int:
    return db.execute(
        """INSERT INTO biz.broadcast_results
             (slot_id, stage, gross_amount, net_amount, supersedes_id, reason, source, entered_by)
           VALUES (%s,%s,%s,%s,%s,%s,'excel_import','수환이사') RETURNING id""",
        (slot_id, stage, gross, net, supersedes, reason),
    ).fetchone()[0]


def test_results_are_immutable(db):
    slot = _seed_slot(db)
    rid = _insert_result(db, slot, "provisional", 358013700, 289139400)
    with pytest.raises(psycopg.errors.RaiseException):
        db.execute("UPDATE biz.broadcast_results SET net_amount = 0 WHERE id=%s", (rid,))
    with pytest.raises(psycopg.errors.RaiseException):
        db.execute("DELETE FROM biz.broadcast_results WHERE id=%s", (rid,))


def test_correction_requires_reason(db):
    slot = _seed_slot(db)
    rid = _insert_result(db, slot, "provisional", 100, 90)
    with pytest.raises(psycopg.errors.CheckViolation):
        _insert_result(db, slot, "provisional", 100, 80, supersedes=rid, reason=None)


def test_latest_results_is_head_of_supersedes_chain(db):
    slot = _seed_slot(db)
    r1 = _insert_result(db, slot, "provisional", 100, 90)
    r2 = _insert_result(db, slot, "settled", 100, 85, supersedes=r1, reason="정산 확정")
    # a provisional correction AFTER settlement still becomes the head (spec §4.1)
    r3 = _insert_result(db, slot, "provisional", 100, 84, supersedes=r2, reason="반품 1건 추가 반영")
    rows = db.execute(
        "SELECT id, net_amount FROM biz.latest_results WHERE slot_id=%s", (slot,)
    ).fetchall()
    assert rows == [(r3, 84)]


def test_universal_checks_reject_negative_money(db):
    slot = _seed_slot(db)
    with pytest.raises(psycopg.errors.CheckViolation):
        _insert_result(db, slot, "provisional", -1, 0)


def test_negative_net_is_recorded_reality(db):
    # ADR-004 (owner, 2026-07-07): 순주문 may be negative — returns/cancellations
    # from earlier broadcasts net against a later date's row. Gross stays >= 0.
    slot = _seed_slot(db)
    rid = _insert_result(db, slot, "provisional", 100, -50)
    rows = db.execute(
        "SELECT id, net_amount FROM biz.latest_results WHERE slot_id=%s", (slot,)
    ).fetchall()
    assert rows == [(rid, -50)]


def test_cross_slot_supersede_is_forbidden(db):
    slot_a = _seed_slot(db)
    slot_b = _seed_slot(db)   # second slot, same helper
    r1 = _insert_result(db, slot_a, "provisional", 100, 90)
    with pytest.raises(psycopg.errors.RaiseException):
        _insert_result(db, slot_b, "provisional", 100, 80, supersedes=r1, reason="잘못된 참조")


def test_second_root_result_per_slot_is_rejected(db):
    slot = _seed_slot(db)
    _insert_result(db, slot, "provisional", 100, 90)
    with pytest.raises(psycopg.errors.UniqueViolation):
        _insert_result(db, slot, "provisional", 200, 180)   # second ROOT, same slot
    # but a proper correction chain still works
    head = db.execute("SELECT id FROM biz.latest_results WHERE slot_id=%s", (slot,)).fetchone()[0]
    _insert_result(db, slot, "settled", 100, 85, supersedes=head, reason="정산 확정")
    rows = db.execute("SELECT count(*) FROM biz.latest_results WHERE slot_id=%s", (slot,)).fetchone()[0]
    assert rows == 1


def test_truncate_is_blocked_direct_and_cascade(db):
    slot = _seed_slot(db)
    rid = _insert_result(db, slot, "provisional", 100, 90)

    # direct TRUNCATE on broadcast_results itself
    with pytest.raises(psycopg.errors.RaiseException, match="forbidden: append a new revision instead"):
        db.execute("TRUNCATE biz.broadcast_results")

    # cascade path: TRUNCATE on the referenced parent (broadcast_slots) must
    # also be blocked, since it would truncate broadcast_results too (spec §4.1)
    with pytest.raises(psycopg.errors.RaiseException, match="forbidden: append a new revision instead"):
        db.execute("TRUNCATE biz.broadcast_slots CASCADE")

    # both attempts were rejected before any rows were removed
    rows = db.execute("SELECT id FROM biz.broadcast_results WHERE id=%s", (rid,)).fetchall()
    assert rows == [(rid,)]
