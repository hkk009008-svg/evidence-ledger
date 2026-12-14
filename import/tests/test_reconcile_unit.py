import pathlib
import sys
from types import SimpleNamespace


sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))


class _Result:
    def fetchone(self):
        return (1.0, 1.0, 1.0)


class _Connection:
    def __init__(self):
        self.calls = []

    def execute(self, sql, params):
        self.calls.append((sql, params))
        return _Result()


def test_reconcile_uses_complete_emitted_source_ref_unchanged():
    from reconcile import reconcile

    source_ref = f"sha256:{'a' * 64}:방송스케줄!r2"
    row = SimpleNamespace(
        source_ref=source_ref,
        gross_amount=1,
        derived_cells={
            "achievement_rate": 1.0,
            "conversion_rate": 1.0,
            "operating_profit": 1.0,
        },
    )
    conn = _Connection()

    assert reconcile(conn, [row]) == []
    assert len(conn.calls) == 1
    assert conn.calls[0][1] == (row.source_ref,)


# ---------------------------------------------------------------------------
# A metric the database cannot compute (NULL) while the workbook shows a value
# is a mismatch, not a pass. A metric the workbook does not show (blank cell,
# or an error cell already reported as nonnumeric_derived_cell) stays out of
# the comparison. Synthetic values only.
# ---------------------------------------------------------------------------

class _ScriptedResult:
    def __init__(self, row):
        self._row = row

    def fetchone(self):
        return self._row


class _ScriptedConnection:
    def __init__(self, row):
        self._row = row

    def execute(self, _sql, _params):
        return _ScriptedResult(self._row)


def test_null_database_metric_against_a_workbook_value_is_a_diff():
    from decimal import Decimal

    from reconcile import Diff, reconcile

    source_ref = f"sha256:{'b' * 64}:방송스케줄!r7"
    row = SimpleNamespace(
        source_ref=source_ref,
        gross_amount=1,
        derived_cells={
            "achievement_rate": 0.9,     # database NULL -> diff
            "conversion_rate": 0.5,      # database agrees -> no diff
            "operating_profit": None,    # workbook shows nothing -> not compared
        },
    )
    conn = _ScriptedConnection((None, Decimal("0.5"), Decimal("123.4")))

    assert reconcile(conn, [row]) == [
        Diff(source_ref, "achievement_rate", 0.9, None),
    ]


def test_metric_missing_on_both_sides_is_not_a_diff():
    from reconcile import reconcile

    row = SimpleNamespace(
        source_ref=f"sha256:{'b' * 64}:방송스케줄!r8",
        gross_amount=1,
        derived_cells={"achievement_rate": None, "conversion_rate": None,
                       "operating_profit": None},
    )

    assert reconcile(_ScriptedConnection((None, None, None)), [row]) == []
