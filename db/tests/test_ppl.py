import psycopg
import pytest


def _seed(db):
    db.execute("INSERT INTO biz.channels(code,name_ko) VALUES ('KT','KT알파') ON CONFLICT DO NOTHING")
    db.execute("INSERT INTO biz.products(name_ko) VALUES ('알부민 3+3') ON CONFLICT DO NOTHING")
    db.execute("INSERT INTO biz.tv_shows(name_ko, broadcaster_ko) VALUES ('잘살면 좋잖아','채널A') ON CONFLICT DO NOTHING")
    db.execute("INSERT INTO biz.producers(name_ko) VALUES ('유안') ON CONFLICT DO NOTHING")
    slot = db.execute(
        """INSERT INTO biz.broadcast_slots
             (broadcast_date, channel_id, product_id, commission_model, source, entered_by)
           VALUES ('2026-01-01',
                   (SELECT id FROM biz.channels WHERE code='KT'),
                   (SELECT id FROM biz.products WHERE name_ko='알부민 3+3'),
                   '정률','excel_import','노부장')
           RETURNING id"""
    ).fetchone()[0]
    placement = db.execute(
        """INSERT INTO biz.ppl_placements(tv_show_id, producer_id, amount, period_month, source, entered_by)
           VALUES ((SELECT id FROM biz.tv_shows WHERE name_ko='잘살면 좋잖아'),
                   (SELECT id FROM biz.producers WHERE name_ko='유안'),
                   13200000, '2026-01-01', 'excel_import', '노부장')
           RETURNING id"""
    ).fetchone()[0]
    return slot, placement


def test_manual_allocation_requires_reason(db):
    slot, placement = _seed(db)
    with pytest.raises(psycopg.errors.CheckViolation):
        db.execute(
            """INSERT INTO biz.ppl_allocations(placement_id, slot_id, amount, method, source, entered_by)
               VALUES (%s,%s,13200000,'manual','excel_import','노부장')""",
            (placement, slot),
        )


def test_rule_allocation_needs_no_reason(db):
    slot, placement = _seed(db)
    db.execute(
        """INSERT INTO biz.ppl_allocations(placement_id, slot_id, amount, method, source, entered_by)
           VALUES (%s,%s,13200000,'equal_split','excel_import','노부장')""",
        (placement, slot),
    )
    n = db.execute("SELECT count(*) FROM biz.ppl_allocations").fetchone()[0]
    assert n == 1


def test_payment_month_is_month_start(db):
    with pytest.raises(psycopg.errors.CheckViolation):
        db.execute(
            """INSERT INTO biz.ppl_payments(pay_month, amount, source, entered_by)
               VALUES ('2026-05-15', 437800000, 'excel_import', '노부장')"""
        )
