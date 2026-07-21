#!/usr/bin/env python3
"""Execute the repository's fixed strict-xfail regression-pin profile."""
from __future__ import annotations

import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
PYTEST_ARGS = ("-m", "pytest", "tests/unit", "--runxfail", "-q")


def pytest_argv(python: str | None = None) -> tuple[str, ...]:
    """Return the one supported regression-pin command."""
    return (python or sys.executable, *PYTEST_ARGS)


def main() -> int:
    completed = subprocess.run(pytest_argv(), cwd=ROOT, check=False)
    return completed.returncode


if __name__ == "__main__":
    raise SystemExit(main())
