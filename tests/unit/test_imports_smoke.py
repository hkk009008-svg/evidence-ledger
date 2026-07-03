"""Import smoke for this repo's two Python surfaces.

(a) The six copied governance gate scripts import cleanly by bare name with
    ``scripts/`` on sys.path (mirrors ``pythonpath = [".", "scripts"]`` in
    pyproject.toml and how ci_smoke.py invokes its sibling gates).
(b) The ``import/`` Excel-pipeline modules import cleanly with ``import/`` on
    sys.path. ``import`` is a Python keyword, so the directory can never be a
    package — bare-name import with a sys.path entry is the pipeline's own
    convention (each module shims its siblings via ``__file__``; see
    import/run_import.py and import/tests/).

Path setup is self-contained relative to the repo root via ``__file__`` so
these tests do not depend on external env, the pytest ini, or the CWD.
"""
from __future__ import annotations

import importlib
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]

GATE_SCRIPTS = [
    "ci_smoke",
    "check_doc_claims",
    "check_placeholders",
    "check_no_ceremony",
    "check_arch_freshness",
    "consume_reviewer_result",
]

IMPORT_PIPELINE = [
    "load_staging",
    "parse_workbook",
    "parse_agency_schedule",
    "propose_merges",
    "reconcile",
    "run_import",
    "profile_agency_workbook",
    # measure_manual_example additionally shims import/tests/ onto sys.path
    # itself (for make_fixture) — importing it is still hermetic (no DB I/O
    # at import time; the DSN is just a constant).
    "measure_manual_example",
]


def _ensure_on_path(directory: Path) -> None:
    p = str(directory)
    if p not in sys.path:
        sys.path.insert(0, p)


@pytest.mark.parametrize("name", GATE_SCRIPTS)
def test_gate_script_imports_by_bare_name(name: str):
    _ensure_on_path(REPO_ROOT / "scripts")
    mod = importlib.import_module(name)
    # Every gate is a CLI: importable without side effects, entrypoint present.
    assert callable(getattr(mod, "main")), f"{name} has no callable main()"
    assert Path(mod.__file__).resolve().parent == REPO_ROOT / "scripts"


@pytest.mark.parametrize("name", IMPORT_PIPELINE)
def test_import_pipeline_module_imports_by_bare_name(name: str):
    _ensure_on_path(REPO_ROOT / "import")
    mod = importlib.import_module(name)
    assert Path(mod.__file__).resolve().parent == REPO_ROOT / "import"
