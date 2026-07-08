"""Live-DB end-to-end tests for the agency load lane (T14 item 6 build half).

Mirrors test_import_end_to_end.py's fresh_db UUID-scratch pattern. Everything
is fixture-driven (the real agency workbook is not on disk — owner locating
it); encodes the T14 owner decisions of 2026-07-04:
  Q1 비용 unit = 만원 -> x10,000 to KRW at load
  Q2 source='agency_excel_import' + workbook sha bound into evidence
  Q3 알부민 / PS / PS MAX / 마그네슘 = four DISTINCT canonical products
  Q4 package deals -> ONE placement, period_month = FIRST air month
"""
import datetime
import hashlib
import pathlib
import sys
import uuid

import psycopg
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import make_agency_fixture  # noqa: E402
import run_import  # noqa: E402
from db_setup import install_supabase_auth_helpers  # noqa: E402

ADMIN_DSN = "postgresql://postgres:postgres@127.0.0.1:54322/postgres"
REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
MIGRATIONS = sorted((REPO_ROOT / "supabase" / "migrations").glob("*.sql"))


@pytest.fixture()
def fresh_db():
    name = f"agency_{uuid.uuid4().hex[:12]}"
    with psycopg.connect(ADMIN_DSN, autocommit=True) as admin:
        admin.execute(f"CREATE DATABASE {name}")
    dsn = f"postgresql://postgres:postgres@127.0.0.1:54322/{name}"
    with psycopg.connect(dsn, autocommit=True) as conn:
        install_supabase_auth_helpers(conn)
        for m in MIGRATIONS:
            conn.execute(m.read_text())
    yield name, dsn
    with psycopg.connect(ADMIN_DSN, autocommit=True) as admin:
        admin.execute(f"DROP DATABASE {name} WITH (FORCE)")


# Internal slots the agency rows link to: (date, time, channel_code).
# Deliberately NO slot for (2026-01-09, 19:00, NS) — the orphan row.
INTERNAL_SLOTS = [
    (datetime.date(2026, 1, 3), "09:00", "NS"),
    (datetime.date(2026, 1, 4), "10:00", "GS"),
    (datetime.date(2026, 1, 8), "11:00", "KT"),
    (datetime.date(2026, 1, 16), "01:00", "SSG"),
    (datetime.date(2026, 1, 17), "14:00", "CJ"),   # package air date 1
    (datetime.date(2026, 1, 17), "20:00", "CJ"),   # same-day rebroadcast slot (C-15)
    (datetime.date(2026, 2, 21), "14:00", "CJ"),   # package air date 2
    (datetime.date(2026, 1, 24), "16:00", "CJ"),   # package 2 note date 1
    (datetime.date(2026, 2, 28), "16:00", "CJ"),   # package 2 note date 2
    (datetime.date(2026, 1, 6), "12:00", "SK"),
    (datetime.date(2026, 1, 13), "12:00", "SK"),
    (datetime.date(2026, 1, 7), "10:00", "LT"),
]


def _seed_internal_slots(dsn):
    """Pre-create channels + internal-lane slots the agency lane links to."""
    with psycopg.connect(dsn, autocommit=True) as conn:
        for code in ("NS", "GS", "KT", "SSG", "SK", "LT", "CJ"):
            conn.execute("INSERT INTO biz.channels(code, name_ko) VALUES (%s,%s)"
                         " ON CONFLICT (code) DO NOTHING", (code, code))
        conn.execute("INSERT INTO biz.products(name_ko) VALUES ('내부상품')"
                     " ON CONFLICT (name_ko) DO NOTHING")
        for d, t, code in INTERNAL_SLOTS:
            conn.execute(
                """INSERT INTO biz.broadcast_slots
                     (broadcast_date, start_time, channel_id, product_id,
                      commission_model, source, source_ref, entered_by)
                   VALUES (%s, %s,
                           (SELECT id FROM biz.channels WHERE code=%s),
                           (SELECT id FROM biz.products WHERE name_ko='내부상품'),
                           '정률', 'excel_import', '내부시트!r1', '테스트')""",
                (d, t, code))


def _sign_agency(path: pathlib.Path):
    """Owner stand-in: MERGE channel variants onto their §4 canonical,
    KEEP everything else as its own entity (Q3: never merge products)."""
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    out = [lines[0]]
    for ln in lines[1:]:
        parts = ln.split(",")
        parts[3] = ("MERGE" if parts[0] == "channel" and parts[1] != parts[2]
                    else "KEEP")
        out.append(",".join(parts))
    path.write_text("﻿" + "\n".join(out), encoding="utf-8")


def _run_agency(tmp_path, db_name, wb, checklist, propose_only=False):
    argv = ["--agency-workbook", str(wb), "--checklist", str(checklist),
            "--entered-by", "테스트", "--db-name", db_name]
    if propose_only:
        argv.append("--propose-only")
    run_import.main(argv)


def _loaded(fresh_db, tmp_path, monkeypatch):
    """Propose -> sign -> load the loadable fixture; return (name, dsn, wb)."""
    name, dsn = fresh_db
    monkeypatch.chdir(tmp_path)
    _seed_internal_slots(dsn)
    wb = tmp_path / "agency.xlsx"
    make_agency_fixture.build_loadable(wb)
    checklist = tmp_path / "agency_merges.csv"
    _run_agency(tmp_path, name, wb, checklist, propose_only=True)
    _sign_agency(checklist)
    _run_agency(tmp_path, name, wb, checklist)
    return name, dsn, wb


# Slots the loud-keep fixture links to. Deliberately NO slot for the seam-2
# channel-less row (it has no channel) and a matching (2026-01-20, 20:00, NS)
# slot for the seam-3 weekday-mismatch row (so loud-keep still allocates).
LOUD_KEEP_SLOTS = [
    (datetime.date(2026, 1, 19), "09:00", "NS"),   # 정상쇼 (control)
    (datetime.date(2026, 1, 20), "20:00", "NS"),   # 요일불일치쇼 (seam 3)
    (datetime.date(2026, 1, 21), "11:00", "GS"),   # 메모회사쇼 (seam 1)
    (datetime.date(2026, 1, 22), "12:00", "GS"),   # 정률메모쇼 (seam 1)
    (datetime.date(2026, 1, 23), "13:00", "NS"),   # 미정상품쇼 (seam 4)
]


def _seed_loud_keep_slots(dsn):
    with psycopg.connect(dsn, autocommit=True) as conn:
        for code in ("NS", "GS"):
            conn.execute("INSERT INTO biz.channels(code, name_ko) VALUES (%s,%s)"
                         " ON CONFLICT (code) DO NOTHING", (code, code))
        conn.execute("INSERT INTO biz.products(name_ko) VALUES ('내부상품')"
                     " ON CONFLICT (name_ko) DO NOTHING")
        for d, t, code in LOUD_KEEP_SLOTS:
            conn.execute(
                """INSERT INTO biz.broadcast_slots
                     (broadcast_date, start_time, channel_id, product_id,
                      commission_model, source, source_ref, entered_by)
                   VALUES (%s, %s,
                           (SELECT id FROM biz.channels WHERE code=%s),
                           (SELECT id FROM biz.products WHERE name_ko='내부상품'),
                           '정률', 'excel_import', '내부시트!r1', '테스트')""",
                (d, t, code))


def _loaded_loud_keep(fresh_db, tmp_path, monkeypatch):
    """Propose -> sign -> load the loud-keep (ADR-006) fixture; return (name, dsn)."""
    name, dsn = fresh_db
    monkeypatch.chdir(tmp_path)
    _seed_loud_keep_slots(dsn)
    wb = tmp_path / "agency_loud_keep.xlsx"
    make_agency_fixture.build_loud_keep(wb)
    checklist = tmp_path / "agency_merges.csv"
    _run_agency(tmp_path, name, wb, checklist, propose_only=True)
    _sign_agency(checklist)
    _run_agency(tmp_path, name, wb, checklist)
    return name, dsn


def _loud_keep_report(dsn):
    with psycopg.connect(dsn) as conn:
        return conn.execute(
            "SELECT payload FROM trust.evidence WHERE kind='import_report'"
        ).fetchone()[0]


# ---------------------------------------------------------------------------
# ADR-006 seam 2: a costed row with an empty/noise 홈쇼핑 방송 cell (no channel)
# LOADS as a placement with no slot allocation — the cost evidence is the
# reconciliation value; a loud warning + a distinct count accompany it. Before
# this seam the row was rejected and aborted the whole one-transaction load.
# ---------------------------------------------------------------------------

def test_agency_channel_less_costed_row_loads_without_allocation(fresh_db, tmp_path, monkeypatch):
    _, dsn = _loaded_loud_keep(fresh_db, tmp_path, monkeypatch)
    with psycopg.connect(dsn) as conn:
        rows = conn.execute(
            """SELECT pl.id, pl.amount FROM biz.ppl_placements pl
                 JOIN biz.tv_shows t ON t.id = pl.tv_show_id
                WHERE t.name_ko = '채널없는쇼'""").fetchall()
        assert len(rows) == 1                          # placement kept
        assert int(rows[0][1]) == 6_000_000            # 600만원 -> KRW
        n_alloc = conn.execute(
            "SELECT count(*) FROM biz.ppl_allocations WHERE placement_id=%s",
            (rows[0][0],)).fetchone()[0]
        assert n_alloc == 0                            # no channel -> no allocation
    report = _loud_keep_report(dsn)
    assert report["placements_without_channel"] == 2
    assert any("채널없는쇼" in ref or "PS 0201" in ref for ref, _m in report["warnings"])
    assert any("채널" in msg and "슬롯 연결 없이" in msg for _r, msg in report["warnings"])


def test_agency_ppl_cancelled_token_loads_without_ppl_channel(fresh_db, tmp_path, monkeypatch):
    _, dsn = _loaded_loud_keep(fresh_db, tmp_path, monkeypatch)
    with psycopg.connect(dsn) as conn:
        rows = conn.execute(
            """SELECT pl.id, pl.amount, pl.source_ref FROM biz.ppl_placements pl
                 JOIN biz.tv_shows t ON t.id = pl.tv_show_id
                WHERE t.name_ko = 'PPL취소쇼'""").fetchall()
        channels = {c for (c,) in conn.execute(
            "SELECT code FROM biz.channels").fetchall()}
        root = conn.execute(
            "SELECT payload FROM trust.evidence WHERE kind='import_root'"
        ).fetchone()[0]
        assert len(rows) == 1
        row_id, amount, source_ref = rows[0]
        assert int(amount) == 6_500_000
        n_alloc = conn.execute(
            "SELECT count(*) FROM biz.ppl_allocations WHERE placement_id=%s",
            (row_id,)).fetchone()[0]
        assert n_alloc == 0
    report = _loud_keep_report(dsn)
    assert "PPL" not in channels
    assert report["placements_without_channel"] == 2
    assert any(ref == source_ref and "채널" in msg for ref, msg in report["warnings"])
    assert any(a["source_ref"] == source_ref and a["kind"] == "noise_channel_token"
               for a in root["parse_anomalies"])


# ---------------------------------------------------------------------------
# ADR-006 seam 3: a weekday_ok=False row is loud-kept (warning), not rejected;
# the whole load still commits, and with a matching internal slot the kept row
# earns its allocation.
# ---------------------------------------------------------------------------

def test_agency_weekday_mismatch_row_is_loud_kept_not_rejected(fresh_db, tmp_path, monkeypatch):
    _, dsn = _loaded_loud_keep(fresh_db, tmp_path, monkeypatch)
    with psycopg.connect(dsn) as conn:
        rows = conn.execute(
            """SELECT pl.id, pl.amount FROM biz.ppl_placements pl
                 JOIN biz.tv_shows t ON t.id = pl.tv_show_id
                WHERE t.name_ko = '요일불일치쇼'""").fetchall()
        assert len(rows) == 1                          # kept, not rejected
        assert int(rows[0][1]) == 14_000_000           # 1400만원 -> KRW
        n_alloc = conn.execute(
            "SELECT count(*) FROM biz.ppl_allocations WHERE placement_id=%s",
            (rows[0][0],)).fetchone()[0]
        assert n_alloc == 1                            # matching slot -> allocated
    report = _loud_keep_report(dsn)
    assert report["rows_weekday_mismatch"] == 1
    assert any("요일 불일치" in msg for _r, msg in report["warnings"])


# ---------------------------------------------------------------------------
# ADR-006 seam 1: company_raw (홈쇼핑사 열) memo strings never become channel
# entities — the alias table is the whitelist. 'NS 불가' (spaced issue text)
# and '정률' (no space, no issue token — defeats _looks_like_issue_text) are
# both excluded; the memo-bearing placements still load on their real channels.
# ---------------------------------------------------------------------------

def test_agency_company_memo_excluded_from_channel_entities(fresh_db, tmp_path, monkeypatch):
    _, dsn = _loaded_loud_keep(fresh_db, tmp_path, monkeypatch)
    with psycopg.connect(dsn) as conn:
        codes = {c for (c,) in conn.execute(
            "SELECT code FROM biz.channels").fetchall()}
        aliases = {a for (a,) in conn.execute(
            "SELECT alias FROM biz.entity_aliases WHERE entity_type='channel'").fetchall()}
        # the memo-bearing placements still loaded (on GS)
        loaded = conn.execute(
            """SELECT count(*) FROM biz.ppl_placements pl
                 JOIN biz.tv_shows t ON t.id = pl.tv_show_id
                WHERE t.name_ko IN ('메모회사쇼','정률메모쇼')""").fetchone()[0]
    assert loaded == 2
    # memo strings are NOT channel entities or aliases
    assert "NS 불가" not in codes and "NS 불가" not in aliases
    assert "정률" not in codes and "정률" not in aliases
    report = _loud_keep_report(dsn)
    assert report["channel_memos_excluded"] == {"NS 불가": 1, "정률": 1}
    assert any("메모" in msg and "NS 불가" in msg for _r, msg in report["warnings"])


# ---------------------------------------------------------------------------
# ADR-006 seam 4: placeholder product tokens ('미정', …) are excluded from the
# product entity stream; the placement still loads (it carries no product_id).
# ---------------------------------------------------------------------------

def test_agency_product_placeholder_excluded_from_product_entities(fresh_db, tmp_path, monkeypatch):
    _, dsn = _loaded_loud_keep(fresh_db, tmp_path, monkeypatch)
    with psycopg.connect(dsn) as conn:
        products = {p for (p,) in conn.execute(
            "SELECT name_ko FROM biz.products").fetchall()}
        loaded = conn.execute(
            """SELECT count(*) FROM biz.ppl_placements pl
                 JOIN biz.tv_shows t ON t.id = pl.tv_show_id
                WHERE t.name_ko = '미정상품쇼'""").fetchone()[0]
    assert loaded == 1                                  # placement kept
    assert "미정" not in products                        # placeholder not an entity
    assert "PS" in products                              # real product still created
    report = _loud_keep_report(dsn)
    assert report["product_placeholders_excluded"] == {"미정": 1}
    assert any("placeholder" in msg or "상품" in msg for _r, msg in report["warnings"])
    assert all("placement은 반영" not in msg for _r, msg in report["warnings"])


# ---------------------------------------------------------------------------
# Whole-fixture accounting: all seven loud-keep rows load in ONE committed
# transaction (nothing rejected), with the seam counts bound into evidence.
# ---------------------------------------------------------------------------

def test_agency_loud_keep_fixture_commits_all_seven_rows(fresh_db, tmp_path, monkeypatch):
    _, dsn = _loaded_loud_keep(fresh_db, tmp_path, monkeypatch)
    with psycopg.connect(dsn) as conn:
        n_placements = conn.execute(
            "SELECT count(*) FROM biz.ppl_placements "
            "WHERE source='agency_excel_import'").fetchone()[0]
        n_alloc = conn.execute(
            "SELECT count(*) FROM biz.ppl_allocations "
            "WHERE source='agency_excel_import'").fetchone()[0]
    assert n_placements == 7                             # every row kept
    assert n_alloc == 5                                  # both no-channel rows skip allocation
    report = _loud_keep_report(dsn)
    assert report["placements"] == 7
    assert report["allocations"] == 5
    assert report["placements_without_channel"] == 2
    assert report["rows_weekday_mismatch"] == 1


# ---------------------------------------------------------------------------
# Propose-only stays available and writes no DB rows
# ---------------------------------------------------------------------------

def test_agency_propose_only_writes_checklist_and_no_db_rows(fresh_db, tmp_path, monkeypatch):
    name, dsn = fresh_db
    monkeypatch.chdir(tmp_path)
    wb = tmp_path / "agency.xlsx"
    make_agency_fixture.build_loadable(wb)
    checklist = tmp_path / "agency_merges.csv"
    _run_agency(tmp_path, name, wb, checklist, propose_only=True)

    text = checklist.read_text(encoding="utf-8-sig")
    assert "channel,NS,농" in text          # §4 short code -> internal canonical
    assert "product,PS,PS," in text          # Q3: PS its own canonical
    assert "product,PS MAX,PS MAX," in text  # Q3: PS MAX its own canonical
    with psycopg.connect(dsn) as conn:
        assert conn.execute("SELECT count(*) FROM trust.evidence").fetchone()[0] == 0
        assert conn.execute("SELECT count(*) FROM biz.ppl_placements").fetchone()[0] == 0


# ---------------------------------------------------------------------------
# Q1 만원 -> KRW + collapse semantics (latest mention wins)
# ---------------------------------------------------------------------------

def test_agency_load_converts_manwon_to_krw_and_uses_collapse_winner(fresh_db, tmp_path, monkeypatch):
    _, dsn, _ = _loaded(fresh_db, tmp_path, monkeypatch)
    with psycopg.connect(dsn) as conn:
        rows = conn.execute(
            """SELECT t.name_ko, pl.amount, pl.period_month, pl.source
                 FROM biz.ppl_placements pl
                 JOIN biz.tv_shows t ON t.id = pl.tv_show_id
                ORDER BY pl.id""").fetchall()
    by_show = {show: (int(amount), month, source) for show, amount, month, source in rows}
    # 11 placements: 8 알부민-family costed groups (both packages dedup their
    # two member rows to ONE placement each; incl. the time-less 무시간쇼 row)
    # + 3 PS-family costed rows
    assert len(rows) == 11
    # Q1: 만원 x 10,000 -> KRW (2500 -> 25,000,000), collapse winner not 2000
    assert by_show["장수의품격"][0] == 25_000_000
    assert by_show["새아침드라마"][0] == 12_000_000
    assert by_show["밤하늘의별"][0] == 18_000_000       # year-bug corrected row
    assert by_show["심야PPL드라마"][0] == 9_000_000     # overnight row
    # Q2: agency evidence-source label on every placement
    assert {src for (_a, _m, src) in by_show.values()} == {"agency_excel_import"}
    # producer = 대행사 (analysis §4)
    with psycopg.connect(dsn) as conn:
        producer = conn.execute(
            """SELECT p.name_ko FROM biz.ppl_placements pl
                 JOIN biz.tv_shows t ON t.id = pl.tv_show_id
                 JOIN biz.producers p ON p.id = pl.producer_id
                WHERE t.name_ko = '장수의품격'""").fetchone()
    assert producer == ("이안",)


# ---------------------------------------------------------------------------
# Q4 package: ONE placement, period_month = FIRST air month, real air dates
# ---------------------------------------------------------------------------

def test_agency_package_single_placement_first_air_month(fresh_db, tmp_path, monkeypatch):
    _, dsn, _ = _loaded(fresh_db, tmp_path, monkeypatch)
    with psycopg.connect(dsn) as conn:
        placements = conn.execute(
            """SELECT pl.id, pl.amount, pl.period_month, pl.source_ref
                 FROM biz.ppl_placements pl
                 JOIN biz.tv_shows t ON t.id = pl.tv_show_id
                WHERE t.name_ko = '패키지드라마'""").fetchall()
        # ONE placement (Q4) even though the fixture carries TWO member rows
        # (one per air date) each repeating the same package note
        assert len(placements) == 1
        pid, amount, month, source_ref = placements[0]
        assert int(amount) == 45_000_000               # Q1: 4500만원 -> KRW
        # row air date is 2026-02-21 but FIRST air month is January (Q4)
        assert month == datetime.date(2026, 1, 1)
        assert "패키지" in source_ref                  # package noted (Q4)

        allocs = conn.execute(
            """SELECT s.broadcast_date, a.amount, a.method, a.method_reason, a.source
                 FROM biz.ppl_allocations a
                 JOIN biz.broadcast_slots s ON s.id = a.slot_id
                WHERE a.placement_id = %s ORDER BY s.broadcast_date""",
            (pid,)).fetchall()
    # linked slots keep their REAL air dates (Q4)
    assert [d for d, *_ in allocs] == [datetime.date(2026, 1, 17),
                                       datetime.date(2026, 2, 21)]
    assert [int(a) for _d, a, *_ in allocs] == [22_500_000, 22_500_000]
    assert {m for _d, _a, m, *_ in allocs} == {"equal_split"}
    assert all("패키지" in reason for *_x, reason, _src in allocs)
    assert {src for *_x, src in allocs} == {"agency_excel_import"}

    # member-date mismatch package: still ONE placement, and the uncovered
    # member row (03/07, not in the note) surfaces as a LOUD warning
    with psycopg.connect(dsn) as conn:
        pkg2 = conn.execute(
            """SELECT count(*) FROM biz.ppl_placements pl
                 JOIN biz.tv_shows t ON t.id = pl.tv_show_id
                WHERE t.name_ko = '패키지드라마2'""").fetchone()[0]
        report = conn.execute(
            "SELECT payload FROM trust.evidence WHERE kind='import_report'"
        ).fetchone()[0]
    assert pkg2 == 1
    assert any("패키지 구성일 불일치" in msg and "2026-03-07" in msg
               for _ref, msg in report["warnings"])


# ---------------------------------------------------------------------------
# Round-2 finding 1: a package member airing on the SAME date as the first
# mention but at a DIFFERENT time is a distinct broadcast slot (same-day
# rebroadcast, C-15). The first mention's fan-out linked 14:00 only, so the
# member's own 20:00 slot receives no allocation — that fold must be LOUD,
# never a silent `continue` (its agency cost evidence would vanish from every
# output while the sibling uncovered-DATE path warns).
# ---------------------------------------------------------------------------

def test_agency_package_same_date_different_time_member_is_loud(fresh_db, tmp_path, monkeypatch):
    _, dsn, _ = _loaded(fresh_db, tmp_path, monkeypatch)
    with psycopg.connect(dsn) as conn:
        # still ONE placement for the package (Q4 dedup unchanged)
        n_placements = conn.execute(
            """SELECT count(*) FROM biz.ppl_placements pl
                 JOIN biz.tv_shows t ON t.id = pl.tv_show_id
                WHERE t.name_ko = '패키지드라마'""").fetchone()[0]
        assert n_placements == 1
        # the pre-seeded same-day 20:00 slot got NO allocation
        n_alloc_2000 = conn.execute(
            """SELECT count(*) FROM biz.ppl_allocations a
                 JOIN biz.broadcast_slots s ON s.id = a.slot_id
                WHERE s.broadcast_date = '2026-01-17'
                  AND s.start_time = '20:00'""").fetchone()[0]
        assert n_alloc_2000 == 0
        report = conn.execute(
            "SELECT payload FROM trust.evidence WHERE kind='import_report'"
        ).fetchone()[0]
    # ...and that missing linkage is LOUD: a source_ref'd slot-mismatch warning
    # naming the member's own slot (20:00) — parity with the uncovered-DATE path
    assert any("패키지 구성 슬롯 불일치" in msg and "20:00" in msg
               for _ref, msg in report["warnings"])
    # the fold still never inflates the allocation accounting
    assert report["allocations"] == 11


# ---------------------------------------------------------------------------
# Round-2 finding 2: an UPDATED re-share of the same cumulative workbook (one
# new snapshot sheet appended) changes BOTH sha256 and snapshot_scope, so the
# exact-identity re-run guard passes — but every previously loaded sheet is
# still inside, so a wholesale re-load would re-insert every collapsed row as
# a NEW placement and double the reconciliation columns
# (slot_pnl.agency_ppl_allocated / ppl_monthly.agency_alloc_total). It must be
# BLOCKED while agency-lane rows are live; after delete-and-reload it proceeds.
# ---------------------------------------------------------------------------

def test_agency_updated_workbook_reload_blocked_on_scope_overlap(fresh_db, tmp_path, monkeypatch, capsys):
    name, dsn, _ = _loaded(fresh_db, tmp_path, monkeypatch)
    checklist = tmp_path / "agency_merges.csv"
    wb2 = tmp_path / "agency_v2.xlsx"
    make_agency_fixture.build_loadable_v2(wb2)
    with psycopg.connect(dsn) as conn:
        before = (
            conn.execute("SELECT count(*) FROM biz.ppl_placements").fetchone()[0],
            conn.execute("SELECT count(*) FROM biz.ppl_allocations").fetchone()[0],
            conn.execute("SELECT count(*) FROM trust.evidence").fetchone()[0],
        )
    with pytest.raises(SystemExit) as exc_info:
        _run_agency(tmp_path, name, wb2, checklist)
    assert exc_info.value.code != 0
    out = capsys.readouterr().out
    assert "반영 차단(범위 겹침)" in out
    assert "알부민" in out            # names the overlapping family
    with psycopg.connect(dsn) as conn:
        after = (
            conn.execute("SELECT count(*) FROM biz.ppl_placements").fetchone()[0],
            conn.execute("SELECT count(*) FROM biz.ppl_allocations").fetchone()[0],
            conn.execute("SELECT count(*) FROM trust.evidence").fetchone()[0],
        )
    assert after == before            # nothing loaded, nothing doubled


def test_agency_updated_workbook_loads_after_delete_and_reload(fresh_db, tmp_path, monkeypatch, capsys):
    """The documented recovery path (MANUAL 절차 4): delete the live
    agency-lane rows, then re-load the FULL updated workbook. The overlap
    guard must then proceed — loudly — and the v2 content loads exactly once
    (11 re-loaded placements + 1 new from the appended sheet)."""
    name, dsn, _ = _loaded(fresh_db, tmp_path, monkeypatch)
    checklist = tmp_path / "agency_merges.csv"
    wb2 = tmp_path / "agency_v2.xlsx"
    make_agency_fixture.build_loadable_v2(wb2)
    with psycopg.connect(dsn, autocommit=True) as conn:
        conn.execute("DELETE FROM biz.ppl_allocations WHERE source='agency_excel_import'")
        conn.execute("DELETE FROM biz.ppl_placements WHERE source='agency_excel_import'")
    _run_agency(tmp_path, name, wb2, checklist)
    out = capsys.readouterr().out
    assert "주의(범위 겹침)" in out    # proceeds, but never silently
    with psycopg.connect(dsn) as conn:
        n_placements = conn.execute(
            "SELECT count(*) FROM biz.ppl_placements "
            "WHERE source='agency_excel_import'").fetchone()[0]
        recon = conn.execute(
            """SELECT sum(agency_ppl_allocated) FROM biz.slot_pnl
                WHERE broadcast_date = '2026-01-04'""").fetchone()[0]
    assert n_placements == 12          # 11 re-loaded + 1 new, no duplicates
    assert int(recon) == 25_000_000    # recon column back to single-counted


# ---------------------------------------------------------------------------
# Q3: PS and PS MAX stay DISTINCT canonical products
# ---------------------------------------------------------------------------

def test_agency_products_ps_and_ps_max_are_distinct(fresh_db, tmp_path, monkeypatch):
    _, dsn, _ = _loaded(fresh_db, tmp_path, monkeypatch)
    with psycopg.connect(dsn) as conn:
        products = dict(conn.execute(
            "SELECT name_ko, id FROM biz.products WHERE name_ko IN "
            "('알부민','PS','PS MAX','마그네슘')").fetchall())
        # four distinct canonical rows (Q3)
        assert set(products) == {"알부민", "PS", "PS MAX", "마그네슘"}
        assert len(set(products.values())) == 4
        # and no alias folds PS into PS MAX (or vice versa)
        aliases = conn.execute(
            "SELECT alias, entity_id FROM biz.entity_aliases "
            "WHERE entity_type='product'").fetchall()
    assert not any(alias in ("PS", "PS MAX") for alias, _eid in aliases)


# ---------------------------------------------------------------------------
# Orphan path: costed row with no matching internal slot -> placement kept,
# allocation loudly skipped (accounted in the evidence)
# ---------------------------------------------------------------------------

def test_agency_orphan_slot_is_loud_and_placement_kept(fresh_db, tmp_path, monkeypatch):
    _, dsn, _ = _loaded(fresh_db, tmp_path, monkeypatch)
    with psycopg.connect(dsn) as conn:
        orphan = conn.execute(
            """SELECT pl.id, pl.amount FROM biz.ppl_placements pl
                 JOIN biz.tv_shows t ON t.id = pl.tv_show_id
                WHERE t.name_ko = '무연결쇼'""").fetchall()
        assert len(orphan) == 1                        # placement still loads
        assert int(orphan[0][1]) == 7_000_000
        n_alloc = conn.execute(
            "SELECT count(*) FROM biz.ppl_allocations WHERE placement_id=%s",
            (orphan[0][0],)).fetchone()[0]
        assert n_alloc == 0                            # no slot -> no allocation
        report = conn.execute(
            "SELECT payload FROM trust.evidence WHERE kind='import_report'"
        ).fetchone()[0]
    assert report["allocations_skipped_no_slot"] == 1
    # loud, source_ref'd Korean warning
    assert any("무연결쇼" in ref or "알부민 0105" in ref
               for ref, _msg in report["warnings"])
    assert any("슬롯" in msg for _ref, msg in report["warnings"])


# ---------------------------------------------------------------------------
# Costed row whose broadcast cell has NO time token: parser fallback hands the
# RAW cell string ('NS 불가') to the load as start_time_raw. Before the round-1
# fix this crashed the whole run inside the row loop (psycopg
# InvalidDatetimeFormat on the %s::time cast) — no reject/warning report at
# all. It must instead take the LOUD skipped-linkage path.
# ---------------------------------------------------------------------------

def test_agency_costed_row_without_time_token_is_loud_not_a_crash(fresh_db, tmp_path, monkeypatch):
    _, dsn, _ = _loaded(fresh_db, tmp_path, monkeypatch)
    with psycopg.connect(dsn) as conn:
        rows = conn.execute(
            """SELECT pl.id, pl.amount FROM biz.ppl_placements pl
                 JOIN biz.tv_shows t ON t.id = pl.tv_show_id
                WHERE t.name_ko = '무시간쇼'""").fetchall()
        assert len(rows) == 1                          # placement (cost evidence) kept
        assert int(rows[0][1]) == 5_600_000            # Q1: 560만원 -> KRW
        n_alloc = conn.execute(
            "SELECT count(*) FROM biz.ppl_allocations WHERE placement_id=%s",
            (rows[0][0],)).fetchone()[0]
        assert n_alloc == 0                            # no castable time -> no linkage
        report = conn.execute(
            "SELECT payload FROM trust.evidence WHERE kind='import_report'"
        ).fetchone()[0]
    # distinct accounting: bad-time skips are NOT folded into no-slot skips
    assert report["allocations_skipped_bad_time"] == 1
    assert report["allocations_skipped_no_slot"] == 1  # still only the 무연결쇼 row
    # loud, source_ref'd Korean warning quoting the raw cell value
    assert any("NS 불가" in msg and "시간" in msg for _ref, msg in report["warnings"])


# ---------------------------------------------------------------------------
# Evidence parity: sha-bound reports, uncapped lists, anomaly accounting
# ---------------------------------------------------------------------------

def test_agency_evidence_binding_full_parity(fresh_db, tmp_path, monkeypatch):
    _, dsn, wb = _loaded(fresh_db, tmp_path, monkeypatch)
    with psycopg.connect(dsn) as conn:
        kinds = [r[0] for r in conn.execute(
            "SELECT kind FROM trust.evidence ORDER BY id").fetchall()]
        root = conn.execute(
            "SELECT payload FROM trust.evidence WHERE kind='import_root'"
        ).fetchone()[0]
        report = conn.execute(
            "SELECT payload FROM trust.evidence WHERE kind='import_report'"
        ).fetchone()[0]
    assert kinds[0] == "import_root"
    assert {"merge_checklist", "import_report"} <= set(kinds)

    # Q2: workbook identity (sha256) carried in the import evidence
    assert root["lane"] == "agency"
    assert root["workbook_sha256"] == hashlib.sha256(wb.read_bytes()).hexdigest()
    assert root["snapshot_scope"] == "PS@2026-01-05;알부민@2026-01-05"

    # (d) anomaly accounting flows into import_root, uncapped
    kinds_seen = {a["kind"] for a in root["parse_anomalies"]}
    assert "noise_channel_token" in kinds_seen         # the 삭제됨 fixture row
    assert root["anomaly_count"] == len(root["parse_anomalies"])
    assert all("source_ref" in a for a in root["parse_anomalies"])

    # (c) uncapped warnings + report CSV sha bound and matching disk bytes
    assert len(report["warnings"]) == report["warning_count"]
    fname = "agency_import_report.csv"
    disk = tmp_path / "data" / "reports" / fname
    assert disk.exists()
    assert report["report_files"][fname] == hashlib.sha256(disk.read_bytes()).hexdigest()
    # load accounting is in the evidence, not just stdout
    assert report["placements"] == 11
    assert report["allocations"] == 11        # 4 single + 2+2 package + 3 PS-family
    assert report["allocations_skipped_bad_time"] == 1  # the 무시간쇼 row
    assert report["rows_without_cost"] == 3   # NO PPL + 보상건 + noise row


# ---------------------------------------------------------------------------
# (a) re-run guard keyed (workbook_sha256, snapshot_scope)
# ---------------------------------------------------------------------------

def test_agency_rerun_guard_blocks_same_workbook_and_scope(fresh_db, tmp_path, monkeypatch, capsys):
    name, dsn, wb = _loaded(fresh_db, tmp_path, monkeypatch)
    checklist = tmp_path / "agency_merges.csv"
    with psycopg.connect(dsn) as conn:
        before = (
            conn.execute("SELECT count(*) FROM biz.ppl_placements").fetchone()[0],
            conn.execute("SELECT count(*) FROM biz.ppl_allocations").fetchone()[0],
            conn.execute("SELECT count(*) FROM trust.evidence").fetchone()[0],
        )
    with pytest.raises(SystemExit) as exc_info:
        _run_agency(tmp_path, name, wb, checklist)
    assert exc_info.value.code != 0
    assert "재실행 차단" in capsys.readouterr().out
    with psycopg.connect(dsn) as conn:
        after = (
            conn.execute("SELECT count(*) FROM biz.ppl_placements").fetchone()[0],
            conn.execute("SELECT count(*) FROM biz.ppl_allocations").fetchone()[0],
            conn.execute("SELECT count(*) FROM trust.evidence").fetchone()[0],
        )
    assert after == before


# ---------------------------------------------------------------------------
# Symmetric-sibling guard (Rule #13): an agency workbook (entity_type, raw)
# variant absent from the owner-signed checklist silently became its own
# canonical entity at signed import (load_agency._ensure_entities cmap.get
# fallback). The pre-write coverage guard must ABORT loudly BEFORE psycopg
# touches the DB — same defect, same fix as the internal lane.
# ---------------------------------------------------------------------------

def test_agency_uncovered_checklist_variant_blocks_signed_import(fresh_db, tmp_path, monkeypatch, capsys):
    name, dsn = fresh_db
    monkeypatch.chdir(tmp_path)
    _seed_internal_slots(dsn)
    wb = tmp_path / "agency.xlsx"
    make_agency_fixture.build_loadable(wb)
    checklist = tmp_path / "agency_merges.csv"
    _run_agency(tmp_path, name, wb, checklist, propose_only=True)
    _sign_agency(checklist)

    # signed checklist loses one decided tv_show data row (the simulated new
    # delivery variant / CRLF-corrupted field)
    lines = checklist.read_text(encoding="utf-8-sig").splitlines()
    kept, deleted_variant = [lines[0]], None
    for ln in lines[1:]:
        parts = ln.split(",")
        if deleted_variant is None and parts[0] == "tv_show":
            deleted_variant = parts[2]
            continue
        kept.append(ln)
    assert deleted_variant, "fixture must yield at least one tv_show checklist row"
    checklist.write_text("﻿" + "\n".join(kept), encoding="utf-8")

    # Pin the pre-connect property directly: patch the connect the guard would
    # reach so it fails LOUD if the guard ever gets there. A post-connect
    # rollback would also leave the counts below at 0, so the row-count
    # assertions alone cannot distinguish pre-connect abort from rollback.
    # run_import.psycopg is the same module object this file imports, so scope
    # the patch to the failing run only (monkeypatch.context) — the count
    # checks further down do their own psycopg.connect(dsn) and must see the
    # real connect.
    with monkeypatch.context() as m:
        m.setattr(run_import.psycopg, "connect",
                  lambda *a, **k: pytest.fail("coverage guard must abort BEFORE psycopg.connect"))
        with pytest.raises(SystemExit) as exc_info:
            _run_agency(tmp_path, name, wb, checklist)
    assert exc_info.value.code != 0

    # Belt-and-suspenders after the pre-connect proof above: the DB really is
    # untouched (no evidence, no placements).
    with psycopg.connect(dsn) as conn:
        assert conn.execute("SELECT count(*) FROM trust.evidence").fetchone()[0] == 0
        assert conn.execute("SELECT count(*) FROM biz.ppl_placements").fetchone()[0] == 0

    out = capsys.readouterr().out
    assert deleted_variant in out
    assert f"tv_show:{deleted_variant}" in out
    assert "차단" in out
    assert "propose-only" in out


# ---------------------------------------------------------------------------
# (b) one-transaction load with loud rejects -> full rollback. After ADR-006
# (owner 2026-07-07) weekday mismatch and channel-less costed rows are
# loud-KEPT, so the ONLY remaining reject is a costed row with no PPL name (no
# tv_show entity -> no placement can be created). The rollback mechanic must
# still fire and discard everything — including the clean row that WOULD load.
# ---------------------------------------------------------------------------

def test_agency_costed_row_without_ppl_name_rejects_and_rolls_back(fresh_db, tmp_path, monkeypatch, capsys):
    name, dsn = fresh_db
    monkeypatch.chdir(tmp_path)
    wb = tmp_path / "agency_reject.xlsx"
    make_agency_fixture.build_reject_no_ppl(wb)
    checklist = tmp_path / "agency_merges.csv"
    _run_agency(tmp_path, name, wb, checklist, propose_only=True)
    _sign_agency(checklist)
    with pytest.raises(SystemExit) as exc_info:
        _run_agency(tmp_path, name, wb, checklist)
    assert exc_info.value.code != 0
    out = capsys.readouterr().out
    assert "PPL 명이 없음" in out
    with psycopg.connect(dsn) as conn:
        assert conn.execute("SELECT count(*) FROM biz.ppl_placements").fetchone()[0] == 0
        assert conn.execute("SELECT count(*) FROM biz.ppl_allocations").fetchone()[0] == 0
        assert conn.execute("SELECT count(*) FROM trust.evidence").fetchone()[0] == 0
