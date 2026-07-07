import importlib.util
import pathlib
import sys


SCRIPT = pathlib.Path(__file__).resolve().parents[2] / "import" / "measure_cross_source_reconciliation.py"


def _module():
    spec = importlib.util.spec_from_file_location("measure_cross_source_reconciliation", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_monthly_summary_keeps_pay_month_air_month_and_agency_lanes_separate():
    m = _module()
    rows = [
        m.MonthRow("2026-01-01", 100, 80, 70, 20),
        m.MonthRow("2026-02-01", 0, 40, 10, -40),
    ]

    summary = m.summarize_months(rows)

    assert summary.total_paid == 100
    assert summary.total_internal_air_alloc == 120
    assert summary.total_agency_air_alloc == 80
    assert summary.total_paid_minus_internal_air_alloc == -20
    assert summary.months_with_timing_lag == 2
    assert summary.months_with_agency_evidence == 2
    assert summary.interpretation == (
        "paid_total is pay-month evidence; alloc_total and agency_alloc_total are air-month evidence; "
        "nonzero diff is timing-lag/adjudication material, not a corruption verdict"
    )


class _Result:
    def __init__(self, rows):
        self.rows = rows

    def __iter__(self):
        return iter(self.rows)

    def fetchall(self):
        return self.rows

    def fetchone(self):
        assert len(self.rows) == 1
        return self.rows[0]


class _FakeConn:
    def execute(self, sql):
        if "FROM biz.ppl_monthly" in sql:
            return _Result([("2026-01-01", 100, 80, 20, 70)])
        if "FROM trust.evidence" in sql:
            return _Result([(1, "import_root", "internal"), (2, "import_root", "agency")])
        if "FROM biz.slot_pnl" in sql:
            return _Result([(3, 2, 1)])
        if "FROM biz.ppl_placements" in sql:
            return _Result([("excel_import", 1, 100), ("agency_excel_import", 1, 70)])
        if "FROM biz.ppl_allocations" in sql:
            return _Result([("excel_import", 1, 80), ("agency_excel_import", 1, 70)])
        raise AssertionError(f"unexpected SQL: {sql}")


def test_report_briefs_owner_on_cost_month_decision_without_double_counting_pnl():
    m = _module()

    report = m.build_report(_FakeConn(), "2026-07-07T00:00:00Z")

    assert "## Owner Briefing" in report
    assert "비용 월" in report
    assert "지급월" in report
    assert "방송월" in report
    assert "대행사 비용은 별도 대조 열" in report
    assert "손익에 중복 반영되지 않습니다" in report
