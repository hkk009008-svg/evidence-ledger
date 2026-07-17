"""Direct load() unit tests for the ppl_placements dedup key (review finding b)."""
import datetime
import pathlib
import sys
import uuid

import psycopg
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from load_staging import load  # noqa: E402
from parse_workbook import BroadcastRow  # noqa: E402
from db_setup import install_supabase_auth_helpers  # noqa: E402

ADMIN_DSN = "postgresql://postgres:postgres@127.0.0.1:54322/postgres"
REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
MIGRATIONS = sorted((REPO_ROOT / "supabase" / "migrations").glob("*.sql"))


@pytest.fixture()
def fresh_conn():
    name = f"load_{uuid.uuid4().hex[:12]}"
    with psycopg.connect(ADMIN_DSN, autocommit=True) as admin:
        admin.execute(f"CREATE DATABASE {name}")
    dsn = f"postgresql://postgres:postgres@127.0.0.1:54322/{name}"
    conn = None
    try:
        conn = psycopg.connect(dsn, autocommit=True)
        install_supabase_auth_helpers(conn)
        for m in MIGRATIONS:
            conn.execute(m.read_text())
        yield conn
    finally:
        if conn is not None:
            conn.close()
        with psycopg.connect(ADMIN_DSN, autocommit=True) as admin:
            admin.execute(f"DROP DATABASE {name} WITH (FORCE)")


def _row(source_ref, *, channel="GS", product="알부민 3+3", show="잘살면좋자나",
         producer="유안", broadcast_date=datetime.date(2026, 1, 2)) -> BroadcastRow:
    return BroadcastRow(
        source_ref=source_ref,
        broadcast_date=broadcast_date,
        weekday_ok=True,
        start_time=datetime.time(10, 25),
        channel_raw=channel,
        product_raw=product,
        commission_model="반특",
        sale_price=379000,
        commission_rate=0.25,
        vendor_fee_rate=None,
        set_cost=None,
        fixed_fee=None,
        target_amount=100000000,
        target_qty=None,
        gross_amount=None,
        net_amount=None,
        ppl_show_raw=show,
        producer_raw=producer,
        ppl_amount=13200000,
        ppl_allocated=None,
        responsible="",
        derived_cells={},
    )


def _placement_rows(conn):
    return conn.execute(
        """SELECT t.name_ko, p.name_ko, pl.period_month
             FROM biz.ppl_placements pl
             JOIN biz.tv_shows t ON t.id = pl.tv_show_id
             LEFT JOIN biz.producers p ON p.id = pl.producer_id
            ORDER BY pl.id"""
    ).fetchall()


def test_same_show_month_different_producers_creates_two_placements(fresh_conn):
    rows = [
        _row("r1", producer="유안"),
        _row("r2", producer="이안"),
    ]
    rep = load(fresh_conn, rows, [], checklist=[], entered_by="테스트")
    assert rep.rejects == []
    placements = _placement_rows(fresh_conn)
    assert len(placements) == 2
    producers = {p for (_show, p, _month) in placements}
    assert producers == {"유안", "이안"}


def test_same_show_month_same_producer_dedups_to_one_placement(fresh_conn):
    rows = [
        _row("r1", producer="유안"),
        _row("r2", producer="유안"),
    ]
    rep = load(fresh_conn, rows, [], checklist=[], entered_by="테스트")
    assert rep.rejects == []
    placements = _placement_rows(fresh_conn)
    assert len(placements) == 1


def test_producer_none_vs_producer_set_creates_two_placements(fresh_conn):
    rows = [
        _row("r1", producer=""),
        _row("r2", producer="유안"),
    ]
    rep = load(fresh_conn, rows, [], checklist=[], entered_by="테스트")
    assert rep.rejects == []
    placements = _placement_rows(fresh_conn)
    assert len(placements) == 2
    producers = {p for (_show, p, _month) in placements}
    assert producers == {None, "유안"}


# ---------------------------------------------------------------------------
# Finding 3 helpers
# ---------------------------------------------------------------------------

def _alloc_rows(conn):
    return conn.execute(
        """SELECT s.source_ref, a.amount
             FROM biz.ppl_allocations a
             JOIN biz.broadcast_slots s ON s.id = a.slot_id
            ORDER BY a.id"""
    ).fetchall()


def _row_with_amounts(source_ref, *, ppl_amount, ppl_allocated, **kw):
    r = _row(source_ref, **kw)
    r.ppl_amount = ppl_amount
    r.ppl_allocated = ppl_allocated
    return r


# ---------------------------------------------------------------------------
# Finding 3 (1): merged-cell style — the package PPL금액 sits only on the FIRST
# row of a (show, producer, month) group, while PPL안분비용 appears on EVERY
# row. The allocation on a subsequent row (amount blank on that row) must NOT
# be dropped just because that row lacks a same-row PPL금액 — decouple the
# allocation insert from same-row amount presence, or slot_pnl.ppl_allocated
# goes NULL and operating_profit is overstated.
# ---------------------------------------------------------------------------

def test_allocation_on_later_row_without_same_row_amount_is_not_dropped(fresh_conn):
    rows = [
        _row_with_amounts("r1", ppl_amount=13200000, ppl_allocated=5000000),  # package amount here
        _row_with_amounts("r2", ppl_amount=None,     ppl_allocated=4000000,   # merged cell: no amount
                          broadcast_date=datetime.date(2026, 1, 3)),
    ]
    rep = load(fresh_conn, rows, [], checklist=[], entered_by="테스트")
    assert rep.rejects == []
    # exactly one placement (the merged-cell group), but BOTH allocations land
    placements = _placement_rows(fresh_conn)
    assert len(placements) == 1
    allocs = _alloc_rows(fresh_conn)
    assert len(allocs) == 2
    assert {int(a) for (_ref, a) in allocs} == {5000000, 4000000}


def test_allocation_referencing_never_materialized_placement_is_loud(fresh_conn):
    """An allocation row whose (show, producer, month) group NEVER carried a
    PPL금액 on any row -> no placement can be created; that allocation cannot
    silently vanish. It must surface as a loud warning or reject with the
    row's source_ref (never a silent drop -> masked operating_profit)."""
    rows = [
        _row_with_amounts("orphan1", ppl_amount=None, ppl_allocated=4000000),
    ]
    rep = load(fresh_conn, rows, [], checklist=[], entered_by="테스트")
    allocs = _alloc_rows(fresh_conn)
    assert len(allocs) == 0                       # no placement -> no allocation
    loud = rep.warnings + rep.rejects
    assert any(ref == "orphan1" for (ref, _msg) in loud)


# ---------------------------------------------------------------------------
# Finding 3 (2): a later row of the same (show, producer, month) group carries
# a DIFFERENT PPL금액 than the first mention. The first-mention amount wins
# (existing dedup behavior), but the divergence must be recorded as a loud
# warning, not silently ignored.
# ---------------------------------------------------------------------------

def test_divergent_later_ppl_amount_records_loud_warning(fresh_conn):
    rows = [
        _row_with_amounts("r1", ppl_amount=13200000, ppl_allocated=None),
        _row_with_amounts("r2", ppl_amount=99999999, ppl_allocated=None,      # DIFFERENT amount
                          broadcast_date=datetime.date(2026, 1, 3)),
    ]
    rep = load(fresh_conn, rows, [], checklist=[], entered_by="테스트")
    assert rep.rejects == []
    placements = _placement_rows(fresh_conn)
    assert len(placements) == 1                   # still one placement (first wins)
    amount = fresh_conn.execute("SELECT amount FROM biz.ppl_placements").fetchone()[0]
    assert int(amount) == 13200000                # first mention wins
    # ... but the divergence is LOUD:
    assert any(ref == "r2" and "13200000" in msg and "99999999" in msg
               for (ref, msg) in rep.warnings)


def test_same_later_ppl_amount_does_not_warn(fresh_conn):
    rows = [
        _row_with_amounts("r1", ppl_amount=13200000, ppl_allocated=None),
        _row_with_amounts("r2", ppl_amount=13200000, ppl_allocated=None,      # SAME amount
                          broadcast_date=datetime.date(2026, 1, 3)),
    ]
    rep = load(fresh_conn, rows, [], checklist=[], entered_by="테스트")
    assert rep.rejects == []
    assert not any("divergen" in msg.lower() or "불일치" in msg for (_ref, msg) in rep.warnings)


# ---------------------------------------------------------------------------
# Finding 3 (3): a blank 홈사 cell ("") must reject cleanly through rep.rejects
# with the row's source_ref, not raise a bare KeyError (real sheets carry
# blank channel cells; a crash aborts the whole one-transaction import).
# ---------------------------------------------------------------------------

def test_blank_channel_cell_rejects_cleanly_not_keyerror(fresh_conn):
    rows = [_row("blankch", channel="")]
    # must NOT raise KeyError
    rep = load(fresh_conn, rows, [], checklist=[], entered_by="테스트")
    assert any(ref == "blankch" for (ref, _msg) in rep.rejects)
    # nothing partially inserted for the rejected row
    assert fresh_conn.execute("SELECT count(*) FROM biz.broadcast_slots").fetchone()[0] == 0


def test_trusted_loader_uses_private_helpers_and_preserves_import_source(fresh_conn):
    row = _row("trusted-helper")
    row.gross_amount = 1000
    row.net_amount = 900
    rep = load(fresh_conn, [row], [], checklist=[], entered_by="합성가져오기")
    assert rep.rejects == []
    assert fresh_conn.execute(
        "select source,entered_by from biz.broadcast_slots"
    ).fetchone() == ("excel_import", "합성가져오기")
    assert fresh_conn.execute(
        "select source,entered_by from biz.broadcast_results"
    ).fetchone() == ("excel_import", "합성가져오기")
