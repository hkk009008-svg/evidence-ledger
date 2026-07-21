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
from decimal import Decimal

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from load_agency import (  # noqa: E402
    AGENCY_CHANNEL_ALIASES,
    MANWON,
    PRODUCT_PLACEHOLDER_TOKENS,
    _channel_alias,
    _cost_to_krw,
    _equal_split,
    _is_channel_spelling,
    _is_product_placeholder,
    _time_ok,
    agency_channel_exclusions,
    agency_product_exclusions,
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
    _extract_channel,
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


def test_fractional_manwon_converts_to_exact_whole_krw():
    assert _cost_to_krw(Decimal("437.5")) == 4_375_000
    assert _cost_to_krw(Decimal("0.0001")) == 1
    with pytest.raises(ValueError, match="whole KRW"):
        _cost_to_krw(Decimal("0.00015"))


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
    assert AGENCY_CHANNEL_ALIASES["슥"] == "SSG"
    assert AGENCY_CHANNEL_ALIASES["롯"] == "LT"
    assert AGENCY_CHANNEL_ALIASES["씨"] == "CJ"


# ---------------------------------------------------------------------------
# Seam 3 (ADR-006): alias-table refresh — GS_D/LT_D were merged into GS/LT by
# the owner's session-2 override, so 'GSD'/'LTD' must map to the base codes
# (the stale GS_D/LT_D would insert channel codes that do not exist
# internally). '롯데' is added; CJD→CJ is unchanged; lookup is case-insensitive.
# ---------------------------------------------------------------------------

def test_agency_alias_table_refresh_seam3():
    assert AGENCY_CHANNEL_ALIASES["GSD"] == "GS"      # was GS_D (stale)
    assert AGENCY_CHANNEL_ALIASES["LTD"] == "LT"      # was LT_D (stale)
    assert AGENCY_CHANNEL_ALIASES["롯데"] == "LT"      # newly added
    assert AGENCY_CHANNEL_ALIASES["CJD"] == "CJ"      # unchanged
    # no mapping still points at a nonexistent split-channel code
    assert "GS_D" not in AGENCY_CHANNEL_ALIASES.values()
    assert "LT_D" not in AGENCY_CHANNEL_ALIASES.values()


def test_channel_alias_lookup_is_case_insensitive():
    assert _channel_alias("sk") == "SK"      # 'sk' resolves to SK (casefold)
    assert _channel_alias("Gs") == "GS"
    assert _channel_alias("롯데") == "LT"
    assert _channel_alias("농") == "NS"
    assert _channel_alias("없는채널") is None
    assert _channel_alias("") is None
    assert _channel_alias(None) is None


# ---------------------------------------------------------------------------
# Seam 1 (ADR-006): company_raw (홈쇼핑사 열) doubles as a free-text memo
# column. Only whitelisted §4 alias spellings are real channel entities;
# everything else ('NS 불가', 'GS, LT 가능', '정률', '롯데->홈앤으로 이동', …) is
# a memo, excluded from the channel entity stream + surfaced as a warning.
# Token-matching is NOT sufficient ('정률' has no space and no issue token, so
# it defeats parse_agency_schedule._looks_like_issue_text) — the alias table is
# the WHITELIST.
# ---------------------------------------------------------------------------

def test_is_channel_spelling_whitelists_alias_table_only():
    assert _is_channel_spelling("농") is True         # §4 short code
    assert _is_channel_spelling("sk") is True         # casefold match
    assert _is_channel_spelling("NS 불가") is False    # memo (issue text)
    assert _is_channel_spelling("GS, LT 가능") is False  # memo
    assert _is_channel_spelling("정률") is False        # memo, no space/token
    assert _is_channel_spelling("롯데->홈앤으로 이동") is False  # memo
    assert _is_channel_spelling(None) is False


def test_propose_agency_excludes_company_memo_from_channel_stream():
    rows = [
        _row(channel="GS", company="NS 불가"),   # real channel + memo company
        _row(channel="NS", company="정률"),       # real channel + no-space memo
        _row(channel="GS", company="농"),         # real channel spelling company
    ]
    merges = propose_agency(_output(rows))
    channel_variants = {m.variant for m in merges if m.entity_type == "channel"}
    # real channel_raw values still propose (not whitelisted, regex-guarded)
    assert "GS" in channel_variants
    assert "NS" in channel_variants
    # whitelisted company spelling proposes
    assert "농" in channel_variants
    # memo strings NEVER become channel entities
    assert "NS 불가" not in channel_variants
    assert "정률" not in channel_variants


def test_agency_channel_exclusions_aggregates_memos_per_distinct_value():
    rows = [
        _row(source_ref="s!r1", channel="GS", company="NS 불가"),
        _row(source_ref="s!r2", channel="GS", company="NS 불가"),
        _row(source_ref="s!r3", channel="NS", company="정률"),
        _row(source_ref="s!r4", channel="NS", company="농"),  # whitelisted, not excluded
    ]
    excl = agency_channel_exclusions(_output(rows))
    assert excl == {"NS 불가": 2, "정률": 1}


# ---------------------------------------------------------------------------
# Seam 4 (ADR-006): placeholder product tokens are owner-ruled — excluded from
# the product entity stream (the placement still loads, keeps its raw product
# text, gets NO product entity/alias), each surfaced as a warning.
# ---------------------------------------------------------------------------

def test_product_placeholder_token_set_is_exactly_owner_ruled():
    assert PRODUCT_PLACEHOLDER_TOKENS == {
        "미정", "아이템 미정", "아이템미정", "PS 예정", "PS? 마그네슘? 재방이 롯데임",
    }
    # owner merged 'PS MAX 런칭' into PS MAX via checklist — NOT a placeholder
    assert "PS MAX 런칭" not in PRODUCT_PLACEHOLDER_TOKENS


def test_is_product_placeholder_matches_owner_token_set():
    assert _is_product_placeholder("미정") is True
    assert _is_product_placeholder("PS 예정") is True
    assert _is_product_placeholder("PS") is False
    assert _is_product_placeholder("PS MAX") is False
    assert _is_product_placeholder("알부민") is False


def test_propose_agency_excludes_product_placeholder():
    rows = [
        _row(family="PS", item="PS"),
        _row(family="PS", item="미정"),      # placeholder
        _row(family="알부민", item=None),
    ]
    merges = propose_agency(_output(rows))
    product_variants = {m.variant for m in merges if m.entity_type == "product"}
    assert "PS" in product_variants
    assert "알부민" in product_variants
    assert "미정" not in product_variants     # placeholder excluded
    excl = agency_product_exclusions(_output(rows))
    assert excl == {"미정": 1}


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

def test_invalid_first_time_token_is_rejected_at_parser_loader_seam():
    raw = "GS 2460x0930"

    channel, time_value, kind, bump = _extract_channel(raw)

    assert channel == "GS"
    assert kind == "invalid_time_token"
    assert bump is False
    assert not _time_ok(time_value), "invalid parser output passed the loader gate"
    assert time_value == raw
    assert time_value is not None
    assert time_value != "09:30"  # the later token cannot rescue the invalid first token
    assert _time_ok(None)          # genuinely absent time remains a valid null coordinate


def test_time_ok_accepts_none_and_strict_hhmm_only():
    """_find_slot's %s::time cast may only ever see None or strict HH:MM.
    The T17 parser's _normalize_time falls back to the RAW broadcast string
    when the cell has no 3-4 digit token ('NS 불가'). Invalid matched tokens
    retain raw parser evidence and are rejected here; malformed direct callers
    remain guarded."""
    assert _time_ok(None)            # no time cell: NULL-start_time linkage is defined
    assert _time_ok("00:00")
    assert _time_ok("09:00")
    assert _time_ok("23:59")
    assert not _time_ok("NS 불가")      # raw-cell fallback (real row 알부민 0324!r83)
    assert not _time_ok("GSD 확인중")   # raw-cell fallback (real row 알부민 1224 오전!r32)
    assert not _time_ok("75:00")        # defense in depth for malformed callers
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
