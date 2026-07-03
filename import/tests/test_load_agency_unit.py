"""Hermetic unit tests for the agency load lane's pure helpers (no DB).

Covers the T14 owner decisions (2026-07-04, .superpowers/sdd/progress.md T14
entry) at the unit level:
  Q3 — propose_agency must NEVER suggest merging PS into PS MAX (four distinct
       canonical products: 알부민, PS, PS MAX, 마그네슘);
  Q4 — package-note date parsing (first air month comes from these dates);
  §4 — channel canonical suggestions follow the alias table in
       docs/data-sources/2026-07-03-agency-schedule-analysis.md §4.
"""
import datetime
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from load_agency import (  # noqa: E402
    AGENCY_CHANNEL_ALIASES,
    MANWON,
    _equal_split,
    _time_ok,
    package_dates,
    product_of,
    propose_agency,
    scope_families,
    snapshot_scope,
)
from parse_agency_schedule import (  # noqa: E402
    AgencyParseOutput,
    AgencyPlacementRow,
    SnapshotSheet,
)


def _row(source_ref="시트!r3", family="알부민", item=None, air=datetime.date(2026, 1, 3),
         show="쇼", channel="NS", time="09:00", company=None, issue=None,
         cost=100, agency="유안", snapshot=datetime.date(2026, 1, 2)):
    return AgencyPlacementRow(
        source_ref=source_ref, family=family, item_raw=item, air_date=air,
        overnight=False, weekday_ok=True, ppl_show_raw=show, ppl_qualifier=None,
        channel_raw=channel, start_time_raw=time, company_raw=company,
        issue_raw=issue, cost=cost, agency_raw=agency, note_raw=issue,
        snapshot_date=snapshot)


def _output(rows, snapshots=None):
    return AgencyParseOutput(snapshots=snapshots or [], collapsed=rows,
                             anomalies=[], all_rows=rows)


# ---------------------------------------------------------------------------
# Q1 — 만원 unit
# ---------------------------------------------------------------------------

def test_manwon_factor_is_ten_thousand():
    assert MANWON == 10_000


# ---------------------------------------------------------------------------
# Q4 — package-note date parsing
# ---------------------------------------------------------------------------

def test_package_dates_plus_joined_form():
    dates, warn = package_dates("01/17+02/21", datetime.date(2026, 2, 21))
    assert warn is None
    assert dates == [datetime.date(2026, 1, 17), datetime.date(2026, 2, 21)]


def test_package_dates_month_crossing_year_inference():
    # anchor January 2026, token 12/28 must land in DECEMBER 2025 (prior year)
    dates, warn = package_dates("12/28+01/01", datetime.date(2026, 1, 1))
    assert warn is None
    assert dates == [datetime.date(2025, 12, 28), datetime.date(2026, 1, 1)]


def test_package_dates_hapcheoseo_form():
    # real-file form: "(09/14+12/28+1/11 합쳐서 15000)" (analysis §4)
    dates, warn = package_dates("(09/14+12/28+1/11 합쳐서 15000)",
                                datetime.date(2026, 1, 11))
    assert warn is None
    assert dates == [datetime.date(2025, 9, 14), datetime.date(2025, 12, 28),
                     datetime.date(2026, 1, 11)]


def test_package_dates_slash_list_with_weekday_qualifiers():
    # real-file form: "3/11(수) / 3/30(월) / 4/21(화)" (analysis §4)
    dates, warn = package_dates("3/11(수) / 3/30(월) / 4/21(화)",
                                datetime.date(2026, 3, 11))
    assert warn is None
    assert dates == [datetime.date(2026, 3, 11), datetime.date(2026, 3, 30),
                     datetime.date(2026, 4, 21)]


def test_package_dates_unjoined_multi_date_note_is_suspect_not_package():
    # a schedule-change note, NOT a package: must warn loudly, never fan out
    dates, warn = package_dates("1/5 방송분 1/8로 변경", datetime.date(2026, 1, 5))
    assert dates is None
    assert warn is not None and "패키지 의심" in warn


def test_package_dates_single_or_no_date_is_quietly_not_a_package():
    assert package_dates("01/17", datetime.date(2026, 1, 17)) == (None, None)
    assert package_dates("방송 취소", datetime.date(2026, 1, 17)) == (None, None)
    assert package_dates(None, datetime.date(2026, 1, 17)) == (None, None)


def test_equal_split_preserves_total_with_remainder_on_first():
    parts = _equal_split(10_000_001, 3)
    assert sum(parts) == 10_000_001
    assert len(parts) == 3
    assert parts[0] >= parts[1] == parts[2]


# ---------------------------------------------------------------------------
# Q3 — four distinct canonical products; no auto-merge PS -> PS MAX
# ---------------------------------------------------------------------------

def test_product_of_prefers_item_column_then_family():
    assert product_of(_row(family="PS", item="PS MAX")) == "PS MAX"
    assert product_of(_row(family="알부민", item=None)) == "알부민"


def test_propose_agency_never_suggests_merging_ps_into_ps_max():
    rows = [
        _row(family="PS", item="PS"),
        _row(family="PS", item="PS MAX"),
        _row(family="알부민", item=None),
        _row(family="PS", item="마그네슘"),
    ]
    merges = propose_agency(_output(rows))
    products = [(m.canonical_suggestion, m.variant) for m in merges
                if m.entity_type == "product"]
    # every product is its own canonical: no cross-suggestion at all
    assert ("PS", "PS") in products
    assert ("PS MAX", "PS MAX") in products
    assert ("알부민", "알부민") in products
    assert ("마그네슘", "마그네슘") in products
    assert all(canon == variant for canon, variant in products)


# ---------------------------------------------------------------------------
# §4 — channel canonical suggestions from the analysis-doc alias table
# ---------------------------------------------------------------------------

def test_agency_channel_alias_table_matches_analysis_section4():
    # spot-check the load-bearing mappings (docs/data-sources/…analysis.md §4)
    assert AGENCY_CHANNEL_ALIASES["농"] == "NS"
    assert AGENCY_CHANNEL_ALIASES["지"] == "GS"
    assert AGENCY_CHANNEL_ALIASES["HNS"] == "H&S"
    assert AGENCY_CHANNEL_ALIASES["홈앤"] == "H&S"
    assert AGENCY_CHANNEL_ALIASES["GSD"] == "GS_D"
    assert AGENCY_CHANNEL_ALIASES["슥"] == "SSG"
    assert AGENCY_CHANNEL_ALIASES["롯"] == "LT"
    assert AGENCY_CHANNEL_ALIASES["씨"] == "CJ"


def test_propose_agency_channel_suggestions_use_section4_table():
    rows = [_row(channel="HNS", company="홈앤"), _row(channel="NS", company="농")]
    merges = propose_agency(_output(rows))
    channels = {(m.canonical_suggestion, m.variant) for m in merges
                if m.entity_type == "channel"}
    assert ("H&S", "HNS") in channels
    assert ("H&S", "홈앤") in channels
    assert ("NS", "농") in channels
    assert ("NS", "NS") in channels


def test_propose_agency_emits_producer_and_show_streams():
    rows = [_row(show="드라마A", agency="유안"), _row(show="드라마B", agency="이안")]
    merges = propose_agency(_output(rows))
    types = {m.entity_type for m in merges}
    assert {"channel", "product", "tv_show", "producer"} <= types


# ---------------------------------------------------------------------------
# start_time gate before the ::time cast (T14 build review round 1)
# ---------------------------------------------------------------------------

def test_time_ok_accepts_none_and_strict_hhmm_only():
    """_find_slot's %s::time cast may only ever see None or strict HH:MM.
    The T17 parser's _normalize_time falls back to the RAW broadcast string
    when the cell has no 3-4 digit token ('NS 불가'), and a 9900-style token
    yields an out-of-range hour ('75:00' — hh>=24 is decremented only once):
    both crashed the load with psycopg InvalidDatetimeFormat before the gate."""
    assert _time_ok(None)            # no time cell: NULL-start_time linkage is defined
    assert _time_ok("00:00")
    assert _time_ok("09:00")
    assert _time_ok("23:59")
    assert not _time_ok("NS 불가")      # raw-cell fallback (real row 알부민 0324!r83)
    assert not _time_ok("GSD 확인중")   # raw-cell fallback (real row 알부민 1224 오전!r32)
    assert not _time_ok("75:00")        # 9900-token fallout from _normalize_time
    assert not _time_ok("24:00")        # parser never emits it; reject anyway
    assert not _time_ok("9:00")         # parser always zero-pads; reject anyway
    assert not _time_ok("")


# ---------------------------------------------------------------------------
# Re-run-guard scope key
# ---------------------------------------------------------------------------

def test_snapshot_scope_is_deterministic_per_family_latest_snapshot():
    snaps = [
        SnapshotSheet("알부민 0102", "알부민", datetime.date(2026, 1, 2), 2),
        SnapshotSheet("알부민 0105", "알부민", datetime.date(2026, 1, 5), 8),
        SnapshotSheet("PS 0105", "PS", datetime.date(2026, 1, 5), 3),
    ]
    scope = snapshot_scope(_output([], snapshots=snaps))
    assert scope == "PS@2026-01-05;알부민@2026-01-05"


def test_scope_families_parses_scope_strings():
    """Round-2 finding 2: overlap detection is at FAMILY granularity — an
    updated re-share changes the per-family latest date, so the date part of
    the scope key must be ignored when deciding overlap."""
    assert scope_families("PS@2026-01-05;알부민@2026-01-05") == {"PS", "알부민"}
    assert scope_families("알부민@2026-01-10") == {"알부민"}
    assert scope_families("") == set()
    # overlap despite a NEWER per-family latest date (the appended-sheet case)
    assert scope_families("PS@2026-01-05;알부민@2026-01-10") \
        & scope_families("PS@2026-01-05;알부민@2026-01-05") == {"PS", "알부민"}
