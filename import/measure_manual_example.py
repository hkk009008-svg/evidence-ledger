"""Reproduce the docs/MANUAL.md §3.5 worked example (01/02(금) GS slot P&L).

Read-only analysis instrument: builds the synthetic test fixture (same one
import/tests/test_import_end_to_end.py uses), imports it into a scratch
database, and queries `biz.slot_pnl` for the 01/02(금) GS row exactly the way
the manual's §3.5 numbers were produced. No production database is touched —
a fresh scratch database is created and dropped around the run.

The manual quotes this instrument by name in §3.5 and §4 검증 문화 as the
committed, rerunnable script backing its worked-example numbers
(operating_profit ≈ -15,667,926.12, bep_ratio ≈ -0.4964).

Usage:
    .venv/bin/python import/measure_manual_example.py [--db-name-prefix manual_measure]
"""
import argparse
import os
import pathlib
import sys
import tempfile
import uuid

import psycopg

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "import"))
sys.path.insert(0, str(REPO_ROOT / "import" / "tests"))
import make_fixture  # noqa: E402
import run_import  # noqa: E402

ADMIN_DSN = "postgresql://postgres:postgres@127.0.0.1:54322/postgres"
MIGRATIONS = sorted((REPO_ROOT / "supabase" / "migrations").glob("*.sql"))


def _decide_all(path: pathlib.Path) -> None:
    """Owner stand-in: first variant group MERGE, everything else KEEP.

    Mirrors import/tests/test_import_end_to_end.py::_decide_all exactly, so
    this instrument reproduces the same checklist decisions the e2e test
    (and thus the manual's original measurement) used.
    """
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    out = [lines[0]]
    for ln in lines[1:]:
        parts = ln.split(",")
        parts[3] = "MERGE" if parts[4] != "단독" else "KEEP"
        out.append(",".join(parts))
    path.write_text("﻿" + "\n".join(out), encoding="utf-8")


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--db-name-prefix", default="manual_measure",
                     help="prefix for the scratch database name (default: manual_measure)")
    args = ap.parse_args(argv)

    db_name = f"{args.db_name_prefix}_{uuid.uuid4().hex[:12]}"
    dsn = f"postgresql://postgres:postgres@127.0.0.1:54322/{db_name}"

    with psycopg.connect(ADMIN_DSN, autocommit=True) as admin:
        admin.execute(f"CREATE DATABASE {db_name}")

    try:
        with psycopg.connect(dsn, autocommit=True) as conn:
            for m in MIGRATIONS:
                conn.execute(m.read_text())

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = pathlib.Path(tmp)
            wb = tmp_path / "fixture.xlsx"
            make_fixture.build(wb)
            checklist = tmp_path / "merges.csv"

            cwd = os.getcwd()
            os.chdir(tmp_path)
            try:
                run_import.main(["--workbook", str(wb), "--year", "2026",
                                 "--checklist", str(checklist), "--propose-only",
                                 "--entered-by", "측정도구", "--db-name", db_name])
                _decide_all(checklist)
                run_import.main(["--workbook", str(wb), "--year", "2026",
                                 "--checklist", str(checklist),
                                 "--entered-by", "측정도구", "--db-name", db_name])
            finally:
                os.chdir(cwd)

        with psycopg.connect(dsn) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT * FROM biz.slot_pnl WHERE broadcast_date=%s AND channel_code=%s",
                    ("2026-01-02", "GS"),
                )
                colnames = [d.name for d in cur.description]
                result = cur.fetchone()
            if result is None:
                raise SystemExit("no biz.slot_pnl row found for 2026-01-02 / GS")
            print("biz.slot_pnl WHERE broadcast_date='2026-01-02' AND channel_code='GS':")
            for name, value in zip(colnames, result):
                print(f"{name}={value}")
    finally:
        with psycopg.connect(ADMIN_DSN, autocommit=True) as admin:
            admin.execute(f"DROP DATABASE {db_name} WITH (FORCE)")


if __name__ == "__main__":
    main()
