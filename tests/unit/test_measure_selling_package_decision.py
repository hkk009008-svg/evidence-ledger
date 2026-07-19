from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest


SCRIPT = (
    Path(__file__).resolve().parents[2]
    / "scripts"
    / "measure_selling_package_decision.py"
)


def _load():
    assert SCRIPT.exists(), "persisted-result measurement script is absent"
    spec = importlib.util.spec_from_file_location("measure_package", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class _Cursor:
    def __init__(self, row):
        self.row = row

    def fetchone(self):
        return self.row


class _Connection:
    def __init__(self, row):
        self.row = row
        self.calls = []

    def execute(self, query, params):
        self.calls.append((query, params))
        return _Cursor(self.row)


def test_measurement_reads_only_persisted_batch_and_evaluation_rows():
    module = _load()
    connection = _Connection((
        7, 3, 1, 1, 1, 1, "a" * 64, 5,
        [{"package_evaluation_id": 5, "rank": 1, "manual_policy_action": "TEST"}],
    ))
    result = module.measure(connection, 7)
    assert set(result) == {
        "evaluation_batch_id", "selling_case_id",
        "selling_case_revision_id", "formula_version_id", "risk_policy_id",
        "policy_activation_id", "snapshot_sha256",
        "winner_package_evaluation_id", "persisted_results",
        "consistency",
    }
    query, params = connection.calls[0]
    assert params == (7,)
    assert "decision.selling_package_evaluation_batches" in query
    assert "decision.selling_package_evaluations" in query
    assert "manual_scenario" not in query
    assert "_ppl_calculate_offer" not in query
    assert "_ppl_select_action" not in query


def test_measurement_output_redacts_credentials_and_source_payloads(capsys):
    module = _load()
    row = (
        7, 3, 1, 1, 1, 1, "b" * 64, None,
        [{"package_evaluation_id": 6, "rank": 1, "manual_policy_action": "SKIP"}],
    )

    class _ContextConnection(_Connection):
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

    module.main(
        ["--dsn", "postgresql://secret:credential@example.test/db",
         "--evaluation-batch-id", "7"],
        connect=lambda *_, **__: _ContextConnection(row),
    )
    output = capsys.readouterr().out
    decoded = json.loads(output)
    assert decoded["evaluation_batch_id"] == 7
    for forbidden in (
        "secret", "credential", "source_ref", "source_payload",
        "input_snapshot", "scenario_values",
    ):
        assert forbidden not in output


def test_measurement_cli_accepts_no_scenario_or_policy_selector():
    module = _load()
    with pytest.raises(SystemExit):
        module._arguments([
            "--dsn", "postgresql://example",
            "--evaluation-batch-id", "1",
            "--scenario", "100",
        ])
