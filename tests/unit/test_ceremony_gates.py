"""Unit tests for scripts/check_no_ceremony.py — the anti-ceremony detector.

Covers the pure, mailbox-free helpers (R6 `_pass_reports_missing_runxfail`,
R5 `_utv_status_violations`, the `_is_xfail_decorator` AST classifier) plus the
top-level `main()` GO/NO-GO on this repo (currently clean -> exit 0).

Hermetic: no network, no git, no filesystem writes — all inputs are in-memory
strings / AST nodes, and `main()` only reads committed source.
"""
from __future__ import annotations

import ast
import contextlib
import io
from pathlib import Path

import pytest

import check_no_ceremony as cnc


# --------------------------------------------------------------------------
# main() — the whole detector on THIS repo (it currently passes -> exit 0)
# --------------------------------------------------------------------------

def test_main_returns_zero_on_clean_repo():
    """The repo is ceremony-clean today, so main() must return 0 (no HARD violation)."""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = cnc.main()
    assert rc == 0
    out = buf.getvalue()
    # sanity: it actually ran the rule pipeline, not a short-circuit
    assert "CEREMONY CHECK" in out
    assert "RESULT: no ceremony detected" in out


# --------------------------------------------------------------------------
# R6 — _pass_reports_missing_runxfail (pure over (label, result) pairs)
# --------------------------------------------------------------------------

def test_pass_with_no_runxfail_command_flags_violation():
    """A `pass` verdict whose commands[] cites no --runxfail pin is ceremony."""
    out = cnc._pass_reports_missing_runxfail([("r", {"verdict": "pass", "commands": []})])
    assert len(out) == 1
    assert out[0].startswith("r:")
    assert "--runxfail" in out[0]


def test_pass_citing_runxfail_command_is_clean():
    """A `pass` whose commands[] cites an executed --runxfail run yields no violation."""
    results = [
        ("r", {"verdict": "pass", "commands": [{"command": "pytest tests/pins --runxfail -q"}]})
    ]
    assert cnc._pass_reports_missing_runxfail(results) == []


def test_non_pass_verdicts_are_not_gated():
    """`issues` / `unable_to_verify` make no GO claim, so they owe no pin re-exec."""
    results = [
        ("a", {"verdict": "issues", "commands": []}),
        ("b", {"verdict": "unable_to_verify", "commands": []}),
    ]
    assert cnc._pass_reports_missing_runxfail(results) == []


def test_pass_with_non_list_commands_is_a_clean_fail_not_a_crash():
    """Wrong-type commands[] is treated as 'no pin cited' -> one violation, no exception."""
    out = cnc._pass_reports_missing_runxfail([("r", {"verdict": "pass", "commands": None})])
    assert len(out) == 1
    assert "--runxfail" in out[0]


# --------------------------------------------------------------------------
# R5 — _utv_status_violations over an inventory markdown string
# --------------------------------------------------------------------------

def test_utv_status_violation_flags_exact_cell_match():
    """A data row with a cell that is exactly `unable_to_verify` is flagged."""
    text = (
        "| id | subsystem | status |\n"
        "|----|-----------|--------|\n"
        "| r1 | foo | unable_to_verify |\n"
        "| r2 | bar | open |\n"
    )
    out = cnc._utv_status_violations(text)
    assert len(out) == 1
    assert out[0].startswith("row 'r1':")
    assert "unable_to_verify" in out[0]


def test_utv_status_clean_table_passes():
    """No data row carries the UTV verdict as a status -> no violations.

    The header row's `status` column header is prose, not the token, so it is
    not flagged; the separator and header rows are skipped entirely.
    """
    text = (
        "| id | subsystem | status |\n"
        "|----|-----------|--------|\n"
        "| r1 | foo | open |\n"
        "| r2 | bar | done |\n"
    )
    assert cnc._utv_status_violations(text) == []


def test_utv_status_is_case_insensitive():
    """The exact-cell match is case-insensitive (Unable_To_Verify is still UTV)."""
    text = (
        "| id | subsystem | status |\n"
        "|----|-----------|--------|\n"
        "| r9 | baz | Unable_To_Verify |\n"
    )
    out = cnc._utv_status_violations(text)
    assert len(out) == 1
    assert out[0].startswith("row 'r9':")


# --------------------------------------------------------------------------
# _is_xfail_decorator — AST classifier
# --------------------------------------------------------------------------

def _first_decorator(snippet: str) -> ast.expr:
    tree = ast.parse(snippet)
    fn = tree.body[-1]  # the decorated def is the last statement
    return fn.decorator_list[0]


def test_is_xfail_decorator_identifies_pytest_mark_xfail_call():
    """A `@pytest.mark.xfail(...)` Call node is recognized and returned as-is."""
    deco = _first_decorator(
        "import pytest\n"
        "@pytest.mark.xfail(strict=True, reason='known defect')\n"
        "def test_x():\n    pass\n"
    )
    assert isinstance(deco, ast.Call)
    assert cnc._is_xfail_decorator(deco) is deco


def test_is_xfail_decorator_identifies_bare_attribute():
    """A bare `@pytest.mark.xfail` Attribute node is also recognized."""
    deco = _first_decorator(
        "import pytest\n"
        "@pytest.mark.xfail\n"
        "def test_x():\n    pass\n"
    )
    assert isinstance(deco, ast.Attribute)
    assert cnc._is_xfail_decorator(deco) is deco


def test_is_xfail_decorator_rejects_non_xfail_marker():
    """A non-xfail marker (e.g. pytest.mark.skip) returns None."""
    deco = _first_decorator(
        "import pytest\n"
        "@pytest.mark.skip\n"
        "def test_x():\n    pass\n"
    )
    assert cnc._is_xfail_decorator(deco) is None


# --------------------------------------------------------------------------
# R4 — exact workflow witness plus executable fixed-runner contract
# --------------------------------------------------------------------------

def _write_runner(path: Path, body: str) -> Path:
    path.write_text(body, encoding="utf-8")
    return path


def _valid_runner_body() -> str:
    return (
        "def pytest_argv(python=None):\n"
        "    return (python, '-m', 'pytest', 'tests/unit', '--runxfail', '-q')\n"
    )


def test_workflow_helper_accepts_only_the_exact_single_line_runner_invocation():
    text = (
        "steps:\n"
        "  - name: Execute strict-xfail regression pins\n"
        "    run: python scripts/run_regression_pins.py\n"
    )
    assert cnc._workflow_invokes_regression_runner(text) is True


def test_r4_workflow_helper_rejects_comment_spoof():
    text = "# run: python scripts/run_regression_pins.py\n"
    assert cnc._workflow_invokes_regression_runner(text) is False


def test_r4_workflow_helper_rejects_step_name_spoof():
    text = "- name: python scripts/run_regression_pins.py\n"
    assert cnc._workflow_invokes_regression_runner(text) is False


def test_r4_workflow_helper_rejects_unrelated_runxfail_string():
    text = "run: echo --runxfail\n"
    assert cnc._workflow_invokes_regression_runner(text) is False


def test_r4_workflow_helper_rejects_alternate_script():
    text = "run: python scripts/other.py --runxfail\n"
    assert cnc._workflow_invokes_regression_runner(text) is False


def test_workflow_helper_rejects_folded_runner_command():
    text = "run: >-\n  python scripts/run_regression_pins.py\n"
    assert cnc._workflow_invokes_regression_runner(text) is False


def test_runner_contract_accepts_the_canonical_runner():
    assert cnc._runner_contract_is_executable(
        cnc.ROOT / "scripts" / "run_regression_pins.py"
    ) is True


def test_runner_contract_rejects_argv_without_runxfail(tmp_path: Path):
    runner = _write_runner(
        tmp_path / "missing_pin.py",
        "def pytest_argv(python=None):\n"
        "    return (python, '-m', 'pytest', 'tests/unit', '-q')\n",
    )
    assert cnc._runner_contract_is_executable(runner) is False


def test_runner_contract_does_not_call_main(tmp_path: Path):
    runner = _write_runner(
        tmp_path / "main_trap.py",
        _valid_runner_body()
        + "def main():\n"
        + "    raise AssertionError('main must not run during R4 validation')\n",
    )
    assert cnc._runner_contract_is_executable(runner) is True


@pytest.mark.parametrize(
    ("name", "body"),
    [
        ("syntax.py", "def pytest_argv(:\n"),
        ("attribute.py", "VALUE = 1\n"),
        ("import.py", "import packet4_dependency_that_does_not_exist\n"),
        (
            "type.py",
            "def pytest_argv(python=None):\n"
            "    raise TypeError('synthetic wrong type')\n",
        ),
    ],
)
def test_runner_contract_fails_closed_for_invalid_modules(
    tmp_path: Path,
    name: str,
    body: str,
):
    assert cnc._runner_contract_is_executable(
        _write_runner(tmp_path / name, body)
    ) is False


def test_runner_contract_fails_closed_for_missing_file(tmp_path: Path):
    assert cnc._runner_contract_is_executable(tmp_path / "absent.py") is False


def test_r4_rejects_comment_only_runxfail_even_with_valid_runner(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    workflow_dir = tmp_path / ".github" / "workflows"
    workflow_dir.mkdir(parents=True)
    (workflow_dir / "ci.yml").write_text(
        "# pytest tests/unit --runxfail -q\n",
        encoding="utf-8",
    )
    runner = tmp_path / "scripts" / "run_regression_pins.py"
    runner.parent.mkdir()
    _write_runner(runner, _valid_runner_body())
    monkeypatch.setattr(cnc, "ROOT", tmp_path)

    status, evidence = cnc.rule_ci_runs_runxfail()

    assert status == "FAIL"
    assert "workflow invocation missing" in evidence[0]


def test_r4_distinguishes_invalid_runner_contract(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    workflow_dir = tmp_path / ".github" / "workflows"
    workflow_dir.mkdir(parents=True)
    (workflow_dir / "ci.yml").write_text(
        "run: python scripts/run_regression_pins.py\n",
        encoding="utf-8",
    )
    runner = tmp_path / "scripts" / "run_regression_pins.py"
    runner.parent.mkdir()
    _write_runner(runner, "def pytest_argv(python=None): return (python,)\n")
    monkeypatch.setattr(cnc, "ROOT", tmp_path)

    status, evidence = cnc.rule_ci_runs_runxfail()

    assert status == "FAIL"
    assert "runner contract invalid" in evidence[0]
