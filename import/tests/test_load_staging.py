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
