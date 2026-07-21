"""Contract tests for the fixed strict-xfail regression runner."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

import run_regression_pins as runner


def test_pytest_argv_is_the_exact_fixed_unit_pin_command():
    assert runner.pytest_argv("/synthetic/python") == (
        "/synthetic/python",
        "-m",
        "pytest",
        "tests/unit",
        "--runxfail",
        "-q",
    )


@pytest.mark.parametrize("returncode", [0, 23])
def test_main_runs_once_at_repo_root_without_shell_and_returns_code(
    monkeypatch: pytest.MonkeyPatch,
    returncode: int,
):
    calls: list[tuple[tuple[object, ...], dict[str, object]]] = []

    def fake_run(*args: object, **kwargs: object) -> SimpleNamespace:
        calls.append((args, kwargs))
        return SimpleNamespace(returncode=returncode)

    monkeypatch.setattr(runner.subprocess, "run", fake_run)

    assert runner.main() == returncode
    assert calls == [
        ((runner.pytest_argv(),), {"cwd": runner.ROOT, "check": False})
    ]
    assert "shell" not in calls[0][1]
