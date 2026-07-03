import datetime
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import make_fixture  # noqa: E402  (lives in tests/)
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1].parent / "import"))


@pytest.fixture(scope="module")
def workbook(tmp_path_factory):
    p = tmp_path_factory.mktemp("wb") / "fixture.xlsx"
    make_fixture.build(p)
    return p


def test_parses_only_real_data_rows(workbook):
    from parse_workbook import parse
    out = parse(workbook, year=2026)
    assert len(out.rows) == 8            # junk/marker rows excluded


def test_dates_and_weekday_validation(workbook):
    from parse_workbook import parse
    out = parse(workbook, year=2026)
    first = out.rows[0]
    assert first.broadcast_date == datetime.date(2026, 1, 2)
    assert first.weekday_ok is True      # 2026-01-02 was a Friday (금)
    assert all(r.weekday_ok for r in out.rows)


def test_planned_row_has_no_results(workbook):
    from parse_workbook import parse
    out = parse(workbook, year=2026)
    planned = [r for r in out.rows if r.gross_amount is None]
    assert len(planned) == 1
    assert planned[0].target_amount == 120000000


def test_derived_cells_captured_for_reconciliation(workbook):
    from parse_workbook import parse
    out = parse(workbook, year=2026)
    mismatch = [r for r in out.rows if r.broadcast_date == datetime.date(2026, 1, 6)][0]
    assert mismatch.derived_cells["achievement_rate"] == 0.5   # workbook's (wrong) value


def test_ppl_payments_sheet(workbook):
    from parse_workbook import parse
    out = parse(workbook, year=2026)
    assert (datetime.date(2026, 5, 1), 437800000) in out.ppl_payments


def test_start_time_parsed_from_time_cells(workbook):
    from parse_workbook import parse
    out = parse(workbook, year=2026)
    first = out.rows[0]
    assert first.start_time == datetime.time(10, 25)      # real time cell → parsed
    sk_row = [r for r in out.rows if r.channel_raw == "SK"][0]
    assert sk_row.start_time is None                      # string-typed cell → None fallback


# ---------------------------------------------------------------------------
# Finding 2: the internal parser must have a loud-anomaly channel (parity with
# the agency parser). Rows dropped for missing-required-field / unparseable
# date must NOT vanish silently -- they must surface as counted, kinded
# anomalies on the parse result so run_import can bind them into evidence.
# ---------------------------------------------------------------------------

def test_scanned_emitted_dropped_counts(workbook):
    from parse_workbook import parse
    out = parse(workbook, year=2026)
    # 8 clean data rows emitted + 2 deliberate drop-case rows scanned.
    assert out.rows_emitted == 8
    assert out.rows_emitted == len(out.rows)
    assert out.rows_scanned == out.rows_emitted + out.rows_dropped
    assert out.rows_dropped == 2


def test_dropped_by_reason_breakdown(workbook):
    from parse_workbook import parse
    out = parse(workbook, year=2026)
    assert out.dropped_by_reason.get("missing_required_field") == 1
    assert out.dropped_by_reason.get("unparseable_date") == 1


def test_dropped_rows_surface_as_kinded_anomalies(workbook):
    from parse_workbook import parse
    out = parse(workbook, year=2026)
    kinds = {a.kind for a in out.anomalies}
    assert "missing_required_field" in kinds
    assert "unparseable_date" in kinds
    # each anomaly carries a source_ref (sheet!rN) + raw values for provenance
    for a in out.anomalies:
        assert a.sheet == "방송스케줄"
        assert "!r" in a.source_ref
    unp = next(a for a in out.anomalies if a.kind == "unparseable_date")
    assert "날짜미상" in unp.detail          # the offending raw date value is recorded


def test_clean_fixture_rows_produce_no_anomalies_beyond_drops(workbook):
    from parse_workbook import parse
    out = parse(workbook, year=2026)
    # only the two deliberate drop rows are anomalous; the 8 real rows are quiet
    assert len(out.anomalies) == 2
