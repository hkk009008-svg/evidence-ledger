"""Shared fixtures for the governance unit suite.

Root-module importability (``import check_placeholders`` etc.) comes from
``[tool.pytest.ini_options] pythonpath = [".", "scripts"]`` in pyproject.toml,
so test modules can import the gate scripts by bare name without a sys.path shim.
"""
from __future__ import annotations

from pathlib import Path

import pytest


@pytest.fixture
def repo_root() -> Path:
    """Absolute path to the repository root (parent of tests/)."""
    return Path(__file__).resolve().parent.parent
