import pathlib
import sys
from types import SimpleNamespace

import pytest


sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))


def test_negative_agency_cost_blocks_before_checklist_or_database(monkeypatch, capsys):
    import run_import
    from parse_agency_schedule import AgencyParseOutput, Anomaly

    source_ref = "음수비용 0102!r2"
    output = AgencyParseOutput(
        snapshots=[],
        collapsed=[],
        anomalies=[Anomaly(source_ref, "negative_cost", "cost=-12.5")],
        all_rows=[],
    )
    touched = {"checklist": False, "coverage": False, "connect": False}

    monkeypatch.setattr(run_import, "parse_agency", lambda _: output)

    def unexpected_checklist(*_args, **_kwargs):
        touched["checklist"] = True
        return []

    def unexpected_coverage(*_args, **_kwargs):
        touched["coverage"] = True
        return []

    def unexpected_connect(*_args, **_kwargs):
        touched["connect"] = True
        raise AssertionError("negative cost must block before psycopg.connect")

    monkeypatch.setattr(run_import, "read_checklist", unexpected_checklist)
    monkeypatch.setattr(run_import, "uncovered_variants", unexpected_coverage)
    monkeypatch.setattr(run_import.psycopg, "connect", unexpected_connect)
    args = SimpleNamespace(
        agency_workbook="synthetic-negative.xlsx",
        propose_only=False,
        checklist="synthetic-merges.csv",
        db_name="synthetic",
        entered_by="합성승인자",
    )

    with pytest.raises(SystemExit) as raised:
        run_import._agency_main(args)

    assert raised.value.code == 1
    assert touched == {"checklist": False, "coverage": False, "connect": False}
    stdout = capsys.readouterr().out
    assert "negative_cost" in stdout
    assert source_ref in stdout
