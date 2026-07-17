import importlib.util
import json
import pathlib


ROOT = pathlib.Path(__file__).resolve().parents[2]


def _load():
    path = ROOT / "scripts/measure_ppl_offer_decision.py"
    spec = importlib.util.spec_from_file_location("measure_ppl_offer_decision", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class Result:
    def __init__(self, row=None):
        self.row = row

    def fetchone(self):
        return self.row


class FakeConnection:
    def __init__(self):
        self.statements = []

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def execute(self, sql, params=()):
        self.statements.append((sql, params))
        if "select id from decision.evaluation_batches" in sql:
            return Result((77,))
        if "select b.contract_version,b.id" in sql:
            return Result((
                "ppl-offer-api-v1", 77, 11, 12, 13,
                "2026-12-01T00:00:00.000000Z", "pg-jsonb-text-v1", "a" * 64,
                {"choice_set": {"choice_set_id": 21}, "results": [{"action": "TEST"}]},
                [{"offer_evaluation_id": 31, "manual_policy_action": "TEST"}],
            ))
        return Result()


def test_synthetic_measurement_stdout_is_byte_exact_and_secret_free(capsys, tmp_path):
    module = _load()
    dsn = "postgresql://synthetic-secret@127.0.0.1/synthetic"
    connection = FakeConnection()
    assert module.main(
        ["--dsn", dsn, "--synthetic-fixture"],
        connect=lambda *args, **kwargs: connection,
    ) == 0
    expected = {
        "contract_version": "ppl-offer-api-v1",
        "decision_cutoff_at": "2026-12-01T00:00:00.000000Z",
        "evaluation_batch_id": 77,
        "exact_inputs": {
            "choice_set": {"choice_set_id": 21},
            "results": [{"action": "TEST"}],
        },
        "formula_version_id": 11,
        "persisted_results": [{
            "offer_evaluation_id": 31,
            "manual_policy_action": "TEST",
        }],
        "policy_activation_id": 13,
        "risk_policy_id": 12,
        "snapshot_hash_contract": "pg-jsonb-text-v1",
        "snapshot_sha256": "a" * 64,
    }
    output = capsys.readouterr()
    assert output.out == json.dumps(
        expected, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
    assert output.err == ""
    for secret in (dsn, module.SYNTHETIC_MEMBER_ID, str(tmp_path)):
        assert secret not in output.out + output.err
    sql = "\n".join(statement for statement, _ in connection.statements).lower()
    for forbidden in (
        "get_ppl_offer_comparison", "set_config(", "clock_timestamp(",
        "transaction_timestamp(", "current_timestamp", "now()",
    ):
        assert forbidden not in sql
