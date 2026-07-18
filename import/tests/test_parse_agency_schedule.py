import csv
import datetime
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from propose_merges import _group, write_checklist, MergeRow  # noqa: E402
import make_agency_fixture  # noqa: E402
import parse_agency_schedule as agency_parser  # noqa: E402
from parse_agency_schedule import (  # noqa: E402
    parse, sheet_snapshot_date, entity_streams, AgencyParseOutput,
    AgencyPlacementRow,
)


@pytest.fixture(scope="module")
def fixture_path(tmp_path_factory):
    p = tmp_path_factory.mktemp("wb") / "agency_fixture.xlsx"
    make_agency_fixture.build(p)
    return p


@pytest.fixture(scope="module")
def output(fixture_path) -> AgencyParseOutput:
    return parse(fixture_path)


# ---------------------------------------------------------------------------
# snapshot-date-from-name
# ---------------------------------------------------------------------------

def test_snapshot_date_from_sheet_name():
    assert sheet_snapshot_date("테스트A 0102") == datetime.date(2026, 1, 2)
    assert sheet_snapshot_date("테스트A 0105") == datetime.date(2026, 1, 5)
    assert sheet_snapshot_date("테스트B 0105 및 부가") == datetime.date(2026, 1, 5)


def test_snapshot_date_december_is_prior_year():
    assert sheet_snapshot_date("알부민 1222") == datetime.date(2025, 12, 22)
    assert sheet_snapshot_date("PS 1231_오후") == datetime.date(2025, 12, 31)


def test_output_has_four_snapshot_sheets(output):
    assert len(output.snapshots) == 5
    names = {s.sheet_name for s in output.snapshots}
    assert names == {"테스트A 0102", "테스트A 0105", "테스트B 0105 및 부가", "테스트C 0109",
                      "테스트D 0110"}


# ---------------------------------------------------------------------------
# header-drift mapping (r2 / r3 + duplicated 홈쇼핑 header)
# ---------------------------------------------------------------------------

def test_header_drift_r2_and_r3_both_parsed(output):
    by_sheet = {s.sheet_name: s.n_rows for s in output.snapshots}
    assert by_sheet["테스트A 0102"] == 2       # header at r2
    assert by_sheet["테스트A 0105"] == 20      # header at r3 (+1: missing_date row)
    assert by_sheet["테스트B 0105 및 부가"] == 2


def test_duplicated_homeshopping_header_maps_broadcast_and_company(output):
    rows = [r for r in output.all_rows if r.source_ref.startswith("테스트B 0105 및 부가")]
    normal = next(r for r in rows if r.channel_raw and r.channel_raw.upper().startswith("NS")
                  and r.company_raw == "농")
    assert normal.channel_raw.upper().startswith("NS")
    assert normal.start_time_raw is not None
    assert normal.company_raw == "농"


def test_separate_broadcast_and_bare_homeshopping_headers_dont_collide(output):
    """Regression: a sheet with BOTH '홈쇼핑 방송' and a separate bare '홈쇼핑'
    header must map the bare column to company, not re-collide it with
    broadcast (found against the real workbook's '알부민 1226 오전'-shaped
    sheets, where this previously duplicated the channel string into
    start_time_raw)."""
    row = next(r for r in output.all_rows if r.ppl_show_raw == "동거동락")
    assert row.channel_raw == "SK"
    assert row.start_time_raw == "18:00"
    assert row.company_raw == "에스"


# ---------------------------------------------------------------------------
# year-bug corrected via weekday+window; far-forward booking untouched
# ---------------------------------------------------------------------------

def test_year_bug_corrected_via_weekday_and_window(output):
    row = next(r for r in output.all_rows if r.ppl_show_raw and "밤하늘의별" in r.ppl_show_raw)
    assert row.air_date == datetime.date(2026, 1, 8)
    assert row.weekday_ok is True


def test_far_forward_booking_not_corrected(output):
    row = next(r for r in output.all_rows if r.ppl_show_raw == "가을특집드라마")
    assert row.air_date == datetime.date(2026, 10, 6)
    assert row.weekday_ok is True


# ---------------------------------------------------------------------------
# overnight string + 2500 time normalization
# ---------------------------------------------------------------------------

def test_overnight_string_date_and_2500_time(output):
    row = next(r for r in output.all_rows if r.ppl_show_raw == "심야PPL드라마")
    assert row.air_date == datetime.date(2026, 1, 16)
    assert row.overnight is True
    assert row.weekday_ok is True
    # 2500 -> next-day 01:00
    assert row.start_time_raw in ("01:00", "0100", "01:00:00") or "01:00" in str(row.start_time_raw)


def _row_and_anomaly_kinds(output, show_name):
    row = next(r for r in output.all_rows if r.ppl_show_raw == show_name)
    kinds = {a.kind for a in output.anomalies if a.source_ref == row.source_ref}
    return row, kinds


def test_overnight_full_mmdd_right_side_month_crossing_parses(output):
    """'04/30->05/01' (full MM/DD on the right side, crossing a month
    boundary; 34 real rows) -- air_date = the LEFT side, overnight=True,
    weekday validated against the X of 'X->Y', no unparseable_date."""
    row, kinds = _row_and_anomaly_kinds(output, "월말심야쇼")
    assert row.air_date == datetime.date(2026, 4, 30)
    assert row.overnight is True
    assert row.weekday_ok is True
    assert "unparseable_date" not in kinds
    assert any(r.ppl_show_raw == "월말심야쇼" for r in output.collapsed)


def test_overnight_full_mmdd_right_side_same_month_parses(output):
    """'02/17->02/18' (full MM/DD right side, same month; 29 real rows)."""
    row, kinds = _row_and_anomaly_kinds(output, "이월심야쇼")
    assert row.air_date == datetime.date(2026, 2, 17)
    assert row.overnight is True
    assert row.weekday_ok is True
    assert "unparseable_date" not in kinds


def test_overnight_single_digit_full_right_side_parses(output):
    """'3/24->3/25' (single-digit month/day, full right side; 14 real rows)."""
    row, kinds = _row_and_anomaly_kinds(output, "삼월심야쇼")
    assert row.air_date == datetime.date(2026, 3, 24)
    assert row.overnight is True
    assert row.weekday_ok is True
    assert "unparseable_date" not in kinds


def test_overnight_fat_arrow_variant_parses(output):
    """'1/31 =>2/1' ('=>' arrow with a space before it, month-crossing;
    32 real rows)."""
    row, kinds = _row_and_anomaly_kinds(output, "월경계심야쇼")
    assert row.air_date == datetime.date(2026, 1, 31)
    assert row.overnight is True
    assert row.weekday_ok is True
    assert "unparseable_date" not in kinds


def test_korean_month_day_date_parses_not_overnight(output):
    """'04월 16일' with a plain 요일 (5 real rows) -- a plain date, NOT
    overnight; weekday validated against the plain annotation."""
    row, kinds = _row_and_anomaly_kinds(output, "한글날짜쇼")
    assert row.air_date == datetime.date(2026, 4, 16)
    assert row.overnight is False
    assert row.weekday_ok is True
    assert "unparseable_date" not in kinds
    assert any(r.ppl_show_raw == "한글날짜쇼" for r in output.collapsed)


def test_double_slash_typo_date_parses_overnight_via_weekday(output):
    """'09//15' (double-slash typo; 3 real rows) with an overnight 요일
    '화->수' -- parses as 09/15, and the X->Y weekday annotation alone
    carries the overnight signal."""
    row, kinds = _row_and_anomaly_kinds(output, "이중슬래시쇼")
    assert row.air_date == datetime.date(2026, 9, 15)
    assert row.overnight is True
    assert row.weekday_ok is True
    assert "unparseable_date" not in kinds


def test_korean_date_year_corrected_via_weekday_and_window(output):
    """The datetime branch's +1-year weekday/window correction must apply to
    the new string forms too: '01월 20일' 요일=수 mismatches 2026-01-20 (화)
    but matches 2027-01-20 (수), which is inside the snapshot window."""
    row, kinds = _row_and_anomaly_kinds(output, "한글연도보정쇼")
    assert row.air_date == datetime.date(2027, 1, 20)
    assert row.weekday_ok is True
    assert "unparseable_date" not in kinds and "year_ambiguous" not in kinds


def test_plain_date_with_late_broadcast_time_is_overnight(output):
    """A plain (non-string) weekday-consistent date whose broadcast cell's OWN
    time token is >=2400 must still yield overnight=True (independent of any
    overnight signal on the date cell itself)."""
    row = next(r for r in output.all_rows if r.ppl_show_raw == "심야단독쇼")
    assert row.air_date == datetime.date(2026, 1, 13)
    assert row.overnight is True
    assert "01:00" in str(row.start_time_raw)


# ---------------------------------------------------------------------------
# latest-MENTION-per-slot-key collapse (plan amendment b869a83, 2026-07-03)
# ---------------------------------------------------------------------------

def test_key_updated_in_later_snapshot_appears_once_with_newest_version(output):
    """A slot key mentioned in both 0102 and 0105 (different cost) collapses
    to a single row: the newest-mentioned (0105) version wins."""
    matches = [r for r in output.collapsed if r.ppl_show_raw == "장수의품격"]
    assert len(matches) == 1
    assert matches[0].cost == 2500          # 0105 value, not the 2000 from 0102
    assert matches[0].source_ref.startswith("테스트A 0105")


def test_key_mentioned_only_in_earlier_snapshot_is_collapsed_with_last_mentioned_version(output):
    """A slot key that dropped out of the family's later forward-schedule
    (present ONLY in 0102, absent from 0105) still appears in `collapsed` --
    with its last-mentioned (0102) version -- because it carries the cost
    evidence for a past/historical slot (plan amendment b869a83: 'latest
    MENTION of every slot key ever observed', not 'latest sheet only')."""
    matches = [r for r in output.collapsed if r.ppl_show_raw == "새아침드라마"]
    assert len(matches) == 1
    assert matches[0].cost == 1200
    assert matches[0].source_ref.startswith("테스트A 0102")
    # still retained in the full per-snapshot row list too
    snap_shows = {r.ppl_show_raw for r in output.all_rows}
    assert "새아침드라마" in snap_shows


def test_collapsed_has_exactly_one_row_per_distinct_slot_key_within_family(output):
    """No duplicate slot keys survive collapse: exactly one row per distinct
    (family, air_date, channel upper, start_time) key, regardless of how many
    snapshots mentioned it."""
    def slot_key(r):
        chan = (r.channel_raw or "").upper()
        return (r.family, r.air_date, chan, r.start_time_raw)

    keys = [slot_key(r) for r in output.collapsed if r.air_date is not None]
    assert len(keys) == len(set(keys))

    # cross-check against the ground-truth set of distinct keys seen anywhere
    # in all_rows for the two families exercised by the superseded/dropped
    # fixture rows (테스트A) -- both the dropped-only key and the
    # updated-in-both key must be present, contributing exactly one row each.
    a_collapsed_keys = {slot_key(r) for r in output.collapsed
                         if r.family == "테스트A" and r.air_date is not None}
    a_all_keys = {slot_key(r) for r in output.all_rows
                  if r.family == "테스트A" and r.air_date is not None}
    assert a_collapsed_keys == a_all_keys


# ---------------------------------------------------------------------------
# NO-PPL row
# ---------------------------------------------------------------------------

def test_no_ppl_row_keeps_slot_with_none_show(output):
    row = next(r for r in output.all_rows if r.channel_raw and r.channel_raw.upper().startswith("LT"))
    assert row.ppl_show_raw is None
    assert row.air_date == datetime.date(2026, 1, 9)


# ---------------------------------------------------------------------------
# noise token -> anomaly, not channel
# ---------------------------------------------------------------------------

def test_noise_token_becomes_anomaly_not_channel(output):
    row = next(r for r in output.all_rows if r.ppl_show_raw == "정체불명방송")
    assert row.channel_raw is None or row.channel_raw == ""
    kinds = {a.kind for a in output.anomalies if a.source_ref == row.source_ref}
    assert "noise_channel_token" in kinds


def test_ppl_cancelled_token_becomes_anomaly_not_channel(tmp_path):
    path = tmp_path / "agency_loud_keep.xlsx"
    make_agency_fixture.build_loud_keep(path)
    out = parse(path)

    row = next(r for r in out.all_rows if r.ppl_show_raw == "PPL취소쇼")
    assert row.channel_raw is None
    assert row.start_time_raw is None
    kinds = {a.kind for a in out.anomalies if a.source_ref == row.source_ref}
    assert "noise_channel_token" in kinds


# ---------------------------------------------------------------------------
# shifted row -> column_shift_suspect; cost not swallowed into agency vocab
# ---------------------------------------------------------------------------

def test_shifted_row_flagged_and_cost_not_in_agency_vocab(output):
    row = next(r for r in output.all_rows if r.ppl_show_raw == "이동아이템쇼")
    kinds = {a.kind for a in output.anomalies if a.source_ref == row.source_ref}
    assert "column_shift_suspect" in kinds
    streams = entity_streams(output)
    for producer in streams["producer"]:
        assert producer != "1600" and producer != 1600


# ---------------------------------------------------------------------------
# non-numeric cost anomaly (issue text landed in the cost-adjacent column)
# ---------------------------------------------------------------------------

def test_non_numeric_cost_flagged(output):
    row = next(r for r in output.all_rows if r.ppl_show_raw == "이동아이템쇼")
    assert row.cost is None
    kinds = {a.kind for a in output.anomalies if a.source_ref == row.source_ref}
    assert "non_numeric_cost" in kinds or "column_shift_suspect" in kinds


# ---------------------------------------------------------------------------
# compensation row -> NULL cost by design (no anomaly required, just no crash)
# ---------------------------------------------------------------------------

def test_compensation_row_null_cost(output):
    row = next(r for r in output.all_rows if r.ppl_show_raw == "보상건 재편성")
    assert row.cost is None


# ---------------------------------------------------------------------------
# qualifier stripped into ppl_qualifier
# ---------------------------------------------------------------------------

def test_ppl_qualifier_stripped(output):
    row = next(r for r in output.all_rows if r.source_ref.startswith("테스트A 0105")
               and r.ppl_show_raw and r.ppl_show_raw.startswith("드라마X"))
    assert row.ppl_show_raw == "드라마X"
    assert row.ppl_qualifier == "12/31"


# ---------------------------------------------------------------------------
# package-deal note retained
# ---------------------------------------------------------------------------

def test_package_deal_note_retained(output):
    row = next(r for r in output.all_rows if r.ppl_show_raw == "패키지드라마")
    assert row.note_raw and "01/17" in row.note_raw and "01/25" in row.note_raw


# ---------------------------------------------------------------------------
# entity_streams feeds propose_merges._group() roundtrip
# ---------------------------------------------------------------------------

def test_entity_streams_groups_feed_propose_merges_roundtrip(output, tmp_path):
    streams = entity_streams(output)
    assert set(streams) == {"channel", "producer", "tv_show"}
    assert all(isinstance(v, list) for v in streams.values())

    merges: list[MergeRow] = []
    for etype, values in streams.items():
        for canonical, variants in _group(values).items():
            for v in variants:
                merges.append(MergeRow(etype, canonical, v))
    assert merges
    path = tmp_path / "agency_merges.csv"
    write_checklist(merges, path)
    assert path.exists()
    content = path.read_text(encoding="utf-8-sig")
    assert "entity_type" in content.splitlines()[0]


def _cli_row(source_ref, *, item, channel, company, show, agency):
    return AgencyPlacementRow(
        source_ref=source_ref,
        family="PS",
        item_raw=item,
        air_date=datetime.date(2026, 1, 3),
        overnight=False,
        weekday_ok=True,
        ppl_show_raw=show,
        ppl_qualifier=None,
        channel_raw=channel,
        start_time_raw="09:00",
        company_raw=company,
        issue_raw=None,
        cost=100,
        agency_raw=agency,
        note_raw=None,
        snapshot_date=datetime.date(2026, 1, 2),
    )


def test_cli_merge_checklist_uses_adr006_policy(tmp_path, monkeypatch, capsys):
    rows = [
        _cli_row("PS 0102!r2", item="PS", channel="GS", company="NS 불가",
                 show="쇼A", agency="유안"),
        _cli_row("PS 0102!r3", item="미정", channel="NS", company="농",
                 show="쇼B", agency="이안"),
    ]
    parsed = AgencyParseOutput(snapshots=[], collapsed=rows,
                               anomalies=[], all_rows=rows)
    monkeypatch.setattr(agency_parser, "parse", lambda _: parsed)
    out_dir = tmp_path / "agency-out"

    agency_parser.main(["ignored.xlsx", "--out-dir", str(out_dir)])

    with (out_dir / "agency_merges.csv").open(
            newline="", encoding="utf-8-sig") as handle:
        checklist = list(csv.DictReader(handle))
    pairs = {(row["entity_type"], row["variant"]) for row in checklist}
    assert {row["entity_type"] for row in checklist} == {
        "channel", "product", "tv_show", "producer",
    }
    assert ("channel", "농") in pairs
    assert ("channel", "NS 불가") not in pairs
    assert ("product", "PS") in pairs
    assert ("product", "미정") not in pairs
    stdout = capsys.readouterr().out
    assert "홈쇼핑사 열 메모 1종 채널 후보에서 제외" in stdout
    assert "상품 placeholder 1종 상품 후보에서 제외" in stdout


def test_source_ref_convention(output):
    for row in output.all_rows:
        assert "!r" in row.source_ref
        sheet, _, rest = row.source_ref.partition("!r")
        assert rest.isdigit()


# ---------------------------------------------------------------------------
# T17 review IMPORTANT #1: deterministic same-snapshot_date tie-break, loud
# anomaly (import/parse_agency_schedule.py collapse + worksheet-iteration
# order). sheet_snapshot_date() maps '테스트E 0201_오전' and '테스트E 0201_현재'
# to the SAME date; the collapsed winner must be identical regardless of
# physical sheet order, and the tie must be reported, never silent.
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("sheet_order", ["morning_first", "current_first"])
def test_same_snapshot_date_tie_collapsed_winner_is_order_independent(tmp_path, sheet_order):
    path = tmp_path / f"same_date_{sheet_order}.xlsx"
    make_agency_fixture.build_same_date_tie(path, sheet_order=sheet_order)
    out = parse(path)

    matches = [r for r in out.collapsed if r.ppl_show_raw == "동일날짜쇼"]
    assert len(matches) == 1
    # The 현재 sheet (intraday rank 3) must win over 오전 (rank 1) regardless
    # of which sheet openpyxl iterates first -- physical sheet order alone
    # must never decide the winner when a suffix ranking is available.
    assert matches[0].cost == 9900
    assert matches[0].source_ref.startswith("테스트E 0201_현재")


@pytest.mark.parametrize("sheet_order", ["morning_first", "current_first"])
def test_same_snapshot_date_tie_emits_anomaly(tmp_path, sheet_order):
    path = tmp_path / f"same_date_{sheet_order}.xlsx"
    make_agency_fixture.build_same_date_tie(path, sheet_order=sheet_order)
    out = parse(path)

    tie_anoms = [a for a in out.anomalies if a.kind == "same_snapshot_date_tie"]
    assert len(tie_anoms) == 1
    a = tie_anoms[0]
    assert "테스트E 0201_오전" in a.detail
    assert "테스트E 0201_현재" in a.detail
    assert "suffix rank" in a.detail
    assert a.source_ref.startswith("테스트E 0201_현재")


# ---------------------------------------------------------------------------
# T17 review MINOR #2: silent zero-row sheet on header miss must be loud
# (sheet_unparseable anomaly), not swallowed.
# ---------------------------------------------------------------------------

def test_unparseable_sheet_header_miss_is_loud(output):
    unparseable = [s for s in output.snapshots if s.sheet_name == "테스트D 0110"]
    assert len(unparseable) == 1
    assert unparseable[0].n_rows == 0

    kinds = {a.kind for a in output.anomalies if a.source_ref.startswith("테스트D 0110")}
    assert "sheet_unparseable" in kinds


# ---------------------------------------------------------------------------
# T17 review MINOR #3: irresolvable-year branch (neither stored year nor
# +1-year correction is weekday-consistent) -- previously untested.
# ---------------------------------------------------------------------------

def test_irresolvable_year_neither_stored_nor_corrected_matches_weekday(output):
    row = next(r for r in output.all_rows if r.ppl_show_raw == "미해결연도쇼")
    assert row.weekday_ok is False
    # air_date stays the STORED (uncorrected) date -- never silently guessed.
    assert row.air_date == datetime.date(2026, 1, 20)
    kinds = {a.kind for a in output.anomalies if a.source_ref == row.source_ref}
    assert "year_ambiguous" in kinds


# ---------------------------------------------------------------------------
# Unparseable string date must be LOUD (user-manual overclaim review,
# 2026-07-03): a non-blank 날짜 cell that parses as neither a datetime nor an
# overnight 'MM/DD->DD' string leaves air_date=None, and air_date=None rows
# never enter `collapsed` -- i.e. the placements CSV. Without an anomaly the
# row would appear in NO output file at all, contradicting the parser's
# loud-anomaly design.
# ---------------------------------------------------------------------------

def test_unparseable_string_date_is_loud_not_silently_dropped(output):
    row = next(r for r in output.all_rows if r.ppl_show_raw == "날짜미정쇼")
    assert row.air_date is None
    # no slot key without an air_date -> correctly absent from collapsed ...
    assert all(r.ppl_show_raw != "날짜미정쇼" for r in output.collapsed)
    # ... which is exactly why the drop must be loud, with the row's provenance:
    kinds = {a.kind for a in output.anomalies if a.source_ref == row.source_ref}
    assert "unparseable_date" in kinds


# ---------------------------------------------------------------------------
# Final whole-branch review Finding 1: a BLANK/None 날짜 cell on a row whose
# 홈쇼핑 방송 (broadcast) cell IS populated survives the both-blank row guard,
# _resolve_date returns (None, ...) with anomaly_kind=None, and the row is then
# dropped from every output with NO anomaly -- its cost evidence vanishes
# without a trace. This is a DIFFERENT data condition from unparseable_date
# (empty cell vs. non-blank stray text), so it earns its own `missing_date`
# kind. The drop must be loud, carrying the row's provenance + cost.
# ---------------------------------------------------------------------------

def test_missing_date_with_broadcast_is_loud_not_silently_dropped(output):
    row = next(r for r in output.all_rows if r.ppl_show_raw == "누락날짜쇼")
    # the row's cost evidence is still parsed and retained on the row ...
    assert row.air_date is None
    assert row.cost == 5000
    assert row.channel_raw is not None and row.channel_raw.upper().startswith("NS")
    # ... it just can never earn a slot key, so it is (correctly) absent from
    # collapsed -- which is exactly why the drop must be LOUD:
    assert all(r.ppl_show_raw != "누락날짜쇼" for r in output.collapsed)
    kinds = {a.kind for a in output.anomalies if a.source_ref == row.source_ref}
    assert "missing_date" in kinds
    # missing_date is a distinct condition, NOT overloaded onto unparseable_date
    assert "unparseable_date" not in kinds


def test_missing_date_anomaly_detail_carries_provenance(output):
    row = next(r for r in output.all_rows if r.ppl_show_raw == "누락날짜쇼")
    anom = next(a for a in output.anomalies
                if a.source_ref == row.source_ref and a.kind == "missing_date")
    # detail mentions the (empty) date cell + the surviving broadcast so a
    # human can locate the row and its cost evidence in the source workbook.
    assert "broadcast" in anom.detail
