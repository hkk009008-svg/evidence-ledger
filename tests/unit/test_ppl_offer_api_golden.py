from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import ModuleType

import pytest


REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "scripts" / "extract_ppl_offer_api_golden.py"
API = REPO_ROOT / "docs" / "domain" / "ppl-offer-api-v1.md"
FIXTURES = REPO_ROOT / "tests" / "fixtures" / "ppl_offer_api_v1"
EXPECTED_NAMES = {
    "normal-command.json",
    "normal-response.json",
    "replay-response.json",
    "empty-read.json",
    "stale-head-error.json",
    "policy-inactive-error.json",
    "unknown-field-error.json",
    "payload-limit-error.json",
    "confirmed-absent.json",
    "comparison-missing-scenario.json",
}


def load_extractor() -> ModuleType:
    assert SCRIPT.is_file(), f"missing extractor implementation: {SCRIPT}"
    spec = importlib.util.spec_from_file_location("extract_ppl_offer_api_golden", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def canonical_json_bytes(value: object) -> bytes:
    return (
        json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        + "\n"
    ).encode("utf-8")


def test_extractor_matches_the_exact_tracked_fixture_inventory(tmp_path: Path) -> None:
    module = load_extractor()
    output = tmp_path / "fixtures"

    module.extract(API, output)

    assert {path.name for path in output.glob("*.json")} == EXPECTED_NAMES
    assert FIXTURES.is_dir(), f"missing tracked fixture directory: {FIXTURES}"
    assert {path.name for path in FIXTURES.glob("*.json")} == EXPECTED_NAMES
    for name in EXPECTED_NAMES:
        assert (output / name).read_bytes() == (FIXTURES / name).read_bytes()


def test_tracked_fixtures_are_canonical_synthetic_json() -> None:
    module = load_extractor()
    assert FIXTURES.is_dir(), f"missing tracked fixture directory: {FIXTURES}"

    for name in EXPECTED_NAMES:
        raw = (FIXTURES / name).read_bytes()
        assert raw.endswith(b"\n")
        assert not raw.endswith(b"\n\n")
        value = json.loads(raw)
        assert raw == canonical_json_bytes(value)
        module._synthetic(value)


def test_missing_scenario_fixture_pins_the_cross_field_abstention() -> None:
    load_extractor()
    payload = json.loads((FIXTURES / "comparison-missing-scenario.json").read_bytes())

    assert payload["schema_version"] == 1
    assert payload["warnings"] == []
    assert payload["data"]["owner_decision"] is None
    assert payload["data"]["next_cursor"] is None
    [item] = payload["data"]["items"]
    assert item["scenario_set_id"] is None
    assert item["manual_policy_action"] == "NEEDS_INFO"
    assert item["reason_codes"] == ["missing_critical_term"]
    assert item["missing_fields"] == [
        {"code": "missing_scenario", "path": "/scenarios", "scope_id": 602}
    ]
    for key in (
        "downside_contribution",
        "base_contribution",
        "upside_contribution",
        "downside_profit",
        "base_profit",
        "upside_profit",
        "downside_loss",
        "required_contribution_to_break_even",
        "break_even_incremental_settled_sales",
        "break_even_incremental_settled_units",
        "scenario_based_quote_ceiling",
    ):
        assert item[key] is None


def test_modified_api_hash_fails_closed(tmp_path: Path) -> None:
    module = load_extractor()
    modified = tmp_path / "ppl-offer-api-v1.md"
    modified.write_bytes(API.read_bytes() + b"\n")

    with pytest.raises(module.GoldenError, match="API SHA-256 mismatch"):
        module.extract(modified, tmp_path / "out")


def test_existing_extra_fixture_fails_closed(tmp_path: Path) -> None:
    module = load_extractor()
    output = tmp_path / "fixtures"
    output.mkdir()
    (output / "extra.json").write_text("{}\n", encoding="utf-8")

    with pytest.raises(module.GoldenError, match="unexpected existing fixture"):
        module.extract(API, output)


def test_duplicate_json_keys_fail_closed() -> None:
    module = load_extractor()

    with pytest.raises(module.GoldenError, match="duplicate JSON key: duplicate"):
        module._object([("duplicate", 1), ("duplicate", 2)])


def test_non_json_constants_fail_closed() -> None:
    module = load_extractor()

    with pytest.raises(module.GoldenError, match="non-JSON constant: NaN"):
        module._constant("NaN")
