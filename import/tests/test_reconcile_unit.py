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
