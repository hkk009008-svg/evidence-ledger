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


def test_source_refs_bind_same_coordinate_to_workbook_identity(tmp_path):
    import openpyxl
    from make_fixture import HEADER
    from parse_workbook import parse

    def write_workbook(path, title):
        wb = openpyxl.Workbook()
        wb.properties.title = title
        ws = wb.active
        ws.title = "방송스케줄"
        ws.append(HEADER)
        row = [None] * len(HEADER)
        header_index = {
            str(name).replace("\n", "").strip(): index
            for index, name in enumerate(HEADER)
        }
        row[header_index["방송일자"]] = "01/02(금)"
        row[header_index["운영상품"]] = "합성 상품"
        row[header_index["방송구분"]] = "합성 구분"
        ws.append(row)
        ws2 = wb.create_sheet("PPL 지급 요약")
        ws2.append(["비용 월", "PPL 계"])
        wb.save(path)

    first_path = tmp_path / "first.xlsx"
    second_path = tmp_path / "second.xlsx"
    write_workbook(first_path, "첫 번째 합성 워크북")
    write_workbook(second_path, "두 번째 합성 워크북")

    first = parse(first_path, year=2026)
    second = parse(second_path, year=2026)

    assert len(first.workbook_sha256) == 64
    assert len(second.workbook_sha256) == 64
    assert first.workbook_sha256 != second.workbook_sha256
    assert first.rows[0].source_ref == (
        f"sha256:{first.workbook_sha256}:방송스케줄!r2"
    )
    assert second.rows[0].source_ref == (
        f"sha256:{second.workbook_sha256}:방송스케줄!r2"
    )
    assert first.rows[0].source_ref != second.rows[0].source_ref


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
    # each anomaly carries a workbook-bound source_ref + raw values for provenance
    for a in out.anomalies:
        assert a.sheet == "방송스케줄"
        prefix = f"sha256:{out.workbook_sha256}:방송스케줄!r"
        assert a.source_ref.startswith(prefix)
        assert a.source_ref.removeprefix(prefix).isdigit()
    unp = next(a for a in out.anomalies if a.kind == "unparseable_date")
    assert "날짜미상" in unp.detail          # the offending raw date value is recorded


def test_clean_fixture_rows_produce_no_anomalies_beyond_drops(workbook):
    from parse_workbook import parse
    out = parse(workbook, year=2026)
    # only the two deliberate drop rows are anomalous, plus the one real row
    # whose 시작시간 is text, not a time cell (kept, start_time None -- loud)
    assert len(out.anomalies) == 3
    assert sorted(a.kind for a in out.anomalies) == [
        "missing_required_field", "unparseable_date", "unparsed_start_time"]


def test_impossible_calendar_date_is_loud_drop(tmp_path):
    import openpyxl
    from make_fixture import HEADER
    from parse_workbook import parse

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "방송스케줄"
    ws.append(HEADER)
    row = [None] * len(HEADER)
    header_index = {
        str(name).replace("\n", "").strip(): index
        for index, name in enumerate(HEADER)
    }
    row[header_index["방송일자"]] = "02/30(월)"
    row[header_index["운영상품"]] = "합성 상품"
    row[header_index["방송구분"]] = "합성 구분"
    ws.append(row)
    ws2 = wb.create_sheet("PPL 지급 요약")
    ws2.append(["비용 월", "PPL 계"])
    path = tmp_path / "impossible-date.xlsx"
    wb.save(path)

    out = parse(path, year=2026)

    assert out.rows == []
    assert out.rows_scanned == 1
    assert out.rows_dropped == 1
    assert out.dropped_by_reason == {"unparseable_date": 1}
    assert [(a.kind, a.raw_date) for a in out.anomalies] == [
        ("unparseable_date", "02/30(월)"),
    ]


# ---------------------------------------------------------------------------
# Owner ruling 2026-07-07 (FINDING-ppl-amount-annotation): annotation strings
# in the PPL금액 column ('4/3 KT 합' = consolidated into that row's amount) are
# NOT values — coerce to None with a loud kinded anomaly, but KEEP the row (its
# 안분 still loads). Numeric-typed strings must survive coercion as numbers.
# ---------------------------------------------------------------------------

def test_nonnumeric_ppl_amount_coerced_loudly_row_kept(tmp_path):
    import openpyxl
    from make_fixture import HEADER
    from parse_workbook import parse

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "방송스케줄"
    ws.append(HEADER)  # row 1: header (parser locates it by content)
    base = [0.03, 129181.8, "", "", "1월", "01/02(금)", "GS", None, "알부민 3+3",
            "반특", 379000, 0.25, 100000000, 848, 1000000, 90000000, 0.9,
            80000000, 0.88, 0.9, 5000000, "", 600000, 0.9, 0.9, "채널A",
            "잘살면좋자나", "유안"]
    ws.append(base + [16000000, "", "", ""])          # r2: real numeric amount
    ws.append(base + ["1/2 GS 합", "", "", ""])       # r3: annotation string
    ws.append(base + ["16000000", "", "", ""])        # r4: numeric-typed string
    ws2 = wb.create_sheet("PPL 지급 요약")
    ws2.append(["[홈쇼핑] 비용 관련", ""])
    ws2.append(["비용 월", "PPL 계"])
    ws2.append(["1월", 0])
    path = tmp_path / "annotation.xlsx"
    wb.save(path)

    out = parse(path, year=2026)
    assert len(out.rows) == 3                          # annotation row is KEPT
    assert out.rows[0].ppl_amount == 16000000
    assert out.rows[1].ppl_amount is None              # coerced, not a value
    assert out.rows[2].ppl_amount == 16000000          # numeric string survives
    assert out.rows_dropped == 0                       # field coercion ≠ row drop
    anoms = [a for a in out.anomalies if a.kind == "nonnumeric_ppl_amount"]
    assert len(anoms) == 1
    assert "1/2 GS 합" in anoms[0].detail              # original text preserved


def test_error_string_derived_cell_coerced_loudly_row_kept(tmp_path):
    # FINDING-nonnumeric-derived-cells-2026-07-07: propagated Excel error
    # strings ('#DIV/0!') in derived columns must coerce to None with a loud
    # kinded anomaly (row kept) — reconcile()'s float() must never see them.
    import openpyxl
    from make_fixture import HEADER
    from parse_workbook import parse

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "방송스케줄"
    ws.append(HEADER)
    row = [0.03, 129181.8, "", "", "1월", "01/02(금)", "GS", None, "알부민 3+3",
           "반특", 379000, 0.25, 100000000, 848, 1000000, 90000000, "#DIV/0!",
           80000000, 0.88, 0.9, None, "", "0.95", 0.9, 0.9, "", "", "",
           None, "", "", ""]
    ws.append(row)
    ws2 = wb.create_sheet("PPL 지급 요약")
    ws2.append(["[홈쇼핑] 비용 관련", ""])
    ws2.append(["비용 월", "PPL 계"])
    ws2.append(["1월", 0])
    path = tmp_path / "errcell.xlsx"
    wb.save(path)

    out = parse(path, year=2026)
    assert len(out.rows) == 1                                   # row KEPT
    assert out.rows[0].derived_cells["achievement_rate"] is None  # error -> None
    assert out.rows[0].derived_cells["operating_profit"] == 0.95  # numeric str survives
    assert out.rows_dropped == 0
    anoms = [a for a in out.anomalies if a.kind == "nonnumeric_derived_cell"]
    assert len(anoms) == 1
    assert "#DIV/0!" in anoms[0].detail                         # original text preserved


# ---------------------------------------------------------------------------
# A date-typed cell must not crash the import: a dropped row's raw values ride
# the hash-chained import_root evidence (json.dumps), so dates/datetimes/times
# are recorded deterministically as ISO strings. All data here is synthetic.
# ---------------------------------------------------------------------------

def test_date_typed_cells_in_anomalies_are_iso_strings(tmp_path):
    import dataclasses
    import json

    import openpyxl
    from make_fixture import HEADER
    from parse_workbook import parse

    index = {str(name).replace("\n", "").strip(): i for i, name in enumerate(HEADER)}

    def row(date_cell, product_cell):
        cells = [None] * len(HEADER)
        cells[index["방송일자"]] = date_cell
        cells[index["운영상품"]] = product_cell
        return cells

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "방송스케줄"
    ws.append(HEADER)
    ws.append(row(datetime.datetime(2026, 1, 4), "합성 상품"))     # r2
    ws.append(row(datetime.datetime(2026, 1, 5, 10, 25), None))   # r3
    ws.append(row(None, datetime.time(10, 25)))                   # r4
    ws2 = wb.create_sheet("PPL 지급 요약")
    ws2.append(["비용 월", "PPL 계"])
    path = tmp_path / "date-typed.xlsx"
    wb.save(path)

    out = parse(path, year=2026)

    assert out.rows == []
    assert [(a.row, a.kind, a.raw_date, a.raw_product) for a in out.anomalies] == [
        (2, "unparseable_date", "2026-01-04T00:00:00", "합성 상품"),
        (3, "missing_required_field", "2026-01-05T10:25:00", None),
        (4, "missing_required_field", None, "10:25:00"),
    ]
    # exactly how run_import._evidence serializes the import_root payload
    payload = {"parse_anomalies": [dataclasses.asdict(a) for a in out.anomalies]}
    first = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    again = parse(path, year=2026)
    assert first == json.dumps(
        {"parse_anomalies": [dataclasses.asdict(a) for a in again.anomalies]},
        sort_keys=True, ensure_ascii=False)


# ---------------------------------------------------------------------------
# Values of an unexpected cell type must not vanish silently: a 시작시간 that
# is not a time cell loads as no start time WITH a loud anomaly (row kept), and
# a 'N월' payment amount keeps numeric strings as numbers and reports anything
# else instead of skipping the month. All data here is synthetic.
# ---------------------------------------------------------------------------

def _typed_cells_workbook(path, start_times, payment_rows):
    import openpyxl
    from make_fixture import HEADER

    index = {str(name).replace("\n", "").strip(): i for i, name in enumerate(HEADER)}
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "방송스케줄"
    ws.append(HEADER)
    for n, start in enumerate(start_times):
        cells = [None] * len(HEADER)
        cells[index["방송일자"]] = "01/02(금)"
        cells[index["운영상품"]] = f"합성 상품 {n}"
        cells[index["홈사"]] = "합성채널"
        cells[index["시작시간"]] = start
        ws.append(cells)
    ws2 = wb.create_sheet("PPL 지급 요약")
    ws2.append(["비용 월", "PPL 계"])
    for payment_row in payment_rows:
        ws2.append(payment_row)
    wb.save(path)


def test_non_time_start_time_is_loud_and_row_kept(tmp_path):
    from parse_workbook import parse

    path = tmp_path / "start-times.xlsx"
    _typed_cells_workbook(path, [
        datetime.time(10, 25),                  # r2: real time cell -> parsed
        "10:25:00",                             # r3: text
        datetime.datetime(2026, 1, 2, 10, 25),  # r4: date-time cell
        None,                                   # r5: blank -> quiet
        "  ",                                   # r6: whitespace -> quiet
    ], [])

    out = parse(path, year=2026)

    assert [r.start_time for r in out.rows] == [
        datetime.time(10, 25), None, None, None, None]
    assert out.rows_dropped == 0                       # field coercion, rows kept
    anoms = [a for a in out.anomalies if a.kind == "unparsed_start_time"]
    assert [a.row for a in anoms] == [3, 4]
    assert "10:25:00" in anoms[0].detail               # original value preserved
    assert "2026, 1, 2, 10, 25" in anoms[1].detail
    assert len(out.anomalies) == 2


def test_ppl_payment_amounts_of_unexpected_type_are_not_silently_skipped(tmp_path):
    from parse_workbook import parse

    path = tmp_path / "payments.xlsx"
    _typed_cells_workbook(path, [datetime.time(10, 25)], [
        ["1월", 1000],                          # r2: number
        ["2월", "2,000"],                       # r3: numeric string -> number
        ["3월", "합계 참조"],                    # r4: text -> loud, not loaded
        ["4월", datetime.datetime(2026, 4, 1)], # r5: date cell -> loud
        ["5월", None],                          # r6: blank month -> quiet
        ["메모", "무시"],                        # r7: not a month row -> quiet
    ])

    out = parse(path, year=2026)

    assert out.ppl_payments == [(datetime.date(2026, 1, 1), 1000),
                                (datetime.date(2026, 2, 1), 2000)]
    anoms = [a for a in out.anomalies if a.kind == "nonnumeric_ppl_payment"]
    assert [(a.sheet, a.row, a.raw_date) for a in anoms] == [
        ("PPL 지급 요약", 4, "3월"), ("PPL 지급 요약", 5, "4월")]
    assert anoms[0].source_ref == f"sha256:{out.workbook_sha256}:PPL 지급 요약!r4"
    assert "합계 참조" in anoms[0].detail
    assert len(out.anomalies) == 2
