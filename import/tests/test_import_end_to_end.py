import hashlib
import json
import pathlib
import sys
import threading
import uuid

import psycopg
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import make_fixture  # noqa: E402
import run_import  # noqa: E402

ADMIN_DSN = "postgresql://postgres:postgres@127.0.0.1:54322/postgres"
REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
MIGRATIONS = sorted((REPO_ROOT / "supabase" / "migrations").glob("*.sql"))


@pytest.fixture()
def fresh_db():
    name = f"import_{uuid.uuid4().hex[:12]}"
    with psycopg.connect(ADMIN_DSN, autocommit=True) as admin:
        admin.execute(f"CREATE DATABASE {name}")
    dsn = f"postgresql://postgres:postgres@127.0.0.1:54322/{name}"
    with psycopg.connect(dsn, autocommit=True) as conn:
        for m in MIGRATIONS:
            conn.execute(m.read_text())
    yield name, dsn
    with psycopg.connect(ADMIN_DSN, autocommit=True) as admin:
        admin.execute(f"DROP DATABASE {name} WITH (FORCE)")


def _decide_all(path: pathlib.Path):
    """Owner stand-in: first variant group MERGE, everything else KEEP."""
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    out = [lines[0]]
    for ln in lines[1:]:
        parts = ln.split(",")
        parts[3] = "MERGE" if parts[4] != "단독" else "KEEP"
        out.append(",".join(parts))
    path.write_text("﻿" + "\n".join(out), encoding="utf-8")


def test_full_import_on_fixture(fresh_db, tmp_path, monkeypatch):
    name, dsn = fresh_db
    monkeypatch.chdir(tmp_path)          # reports land in tmp data/reports/
    wb = tmp_path / "fixture.xlsx"
    make_fixture.build(wb)
    checklist = tmp_path / "merges.csv"

    run_import.main(["--workbook", str(wb), "--year", "2026",
                     "--checklist", str(checklist), "--propose-only",
                     "--entered-by", "테스트", "--db-name", name])
    _decide_all(checklist)
    run_import.main(["--workbook", str(wb), "--year", "2026",
                     "--checklist", str(checklist),
                     "--entered-by", "테스트", "--db-name", name])

    with psycopg.connect(dsn) as conn:
        slots = conn.execute("SELECT count(*) FROM biz.broadcast_slots").fetchone()[0]
        results = conn.execute("SELECT count(*) FROM biz.broadcast_results").fetchone()[0]
        assert slots == 8 and results == 7          # 1 planned row has no result
        # GS입고 resolved to canonical GS via alias
        codes = conn.execute("SELECT DISTINCT c.code FROM biz.broadcast_slots s"
                             " JOIN biz.channels c ON c.id=s.channel_id ORDER BY 1").fetchall()
        assert ("GS입고",) not in codes
        # evidence chain: genesis import_root + checklist + reports
        kinds = [r[0] for r in conn.execute(
            "SELECT kind FROM trust.evidence ORDER BY id").fetchall()]
        assert kinds[0] == "import_root"
        assert {"merge_checklist", "import_report", "reconciliation_report"} <= set(kinds)
        # the deliberate mismatch row shows up in the reconciliation diff
        payload = conn.execute(
            "SELECT payload FROM trust.evidence WHERE kind='reconciliation_report'"
        ).fetchone()[0]
        assert payload["diff_count"] >= 1

    diff_csv = tmp_path / "data" / "reports" / "reconciliation_diff.csv"
    assert diff_csv.exists()
    assert "achievement_rate" in diff_csv.read_text(encoding="utf-8-sig")


def test_rerun_on_same_workbook_aborts_and_does_not_duplicate(fresh_db, tmp_path, monkeypatch):
    """Second import of the same workbook must abort before writing anything (review finding a)."""
    name, dsn = fresh_db
    monkeypatch.chdir(tmp_path)
    wb = tmp_path / "fixture.xlsx"
    make_fixture.build(wb)
    checklist = tmp_path / "merges.csv"

    run_import.main(["--workbook", str(wb), "--year", "2026",
                     "--checklist", str(checklist), "--propose-only",
                     "--entered-by", "테스트", "--db-name", name])
    _decide_all(checklist)
    run_import.main(["--workbook", str(wb), "--year", "2026",
                     "--checklist", str(checklist),
                     "--entered-by", "테스트", "--db-name", name])

    with psycopg.connect(dsn) as conn:
        counts_before = {
            "slots": conn.execute("SELECT count(*) FROM biz.broadcast_slots").fetchone()[0],
            "results": conn.execute("SELECT count(*) FROM biz.broadcast_results").fetchone()[0],
            "placements": conn.execute("SELECT count(*) FROM biz.ppl_placements").fetchone()[0],
            "evidence": conn.execute("SELECT count(*) FROM trust.evidence").fetchone()[0],
        }

    with pytest.raises(SystemExit) as exc_info:
        run_import.main(["--workbook", str(wb), "--year", "2026",
                         "--checklist", str(checklist),
                         "--entered-by", "테스트", "--db-name", name])
    assert exc_info.value.code != 0

    with psycopg.connect(dsn) as conn:
        counts_after = {
            "slots": conn.execute("SELECT count(*) FROM biz.broadcast_slots").fetchone()[0],
            "results": conn.execute("SELECT count(*) FROM biz.broadcast_results").fetchone()[0],
            "placements": conn.execute("SELECT count(*) FROM biz.ppl_placements").fetchone()[0],
            "evidence": conn.execute("SELECT count(*) FROM trust.evidence").fetchone()[0],
        }
    assert counts_after == counts_before


def test_concurrent_rerun_blocks_on_advisory_lock(fresh_db, tmp_path, monkeypatch):
    """Two concurrent run_import invocations on the same workbook must not both
    pass the re-run guard (review finding: READ COMMITTED TOCTOU race). The
    second run must block on a transaction-scoped advisory lock keyed on the
    workbook identity until the first commits, then see the committed
    import_root row and abort."""
    name, dsn = fresh_db
    monkeypatch.chdir(tmp_path)
    wb = tmp_path / "fixture.xlsx"
    make_fixture.build(wb)
    checklist = tmp_path / "merges.csv"
    year = 2026

    run_import.main(["--workbook", str(wb), "--year", str(year),
                     "--checklist", str(checklist), "--propose-only",
                     "--entered-by", "테스트", "--db-name", name])
    _decide_all(checklist)

    workbook_sha = hashlib.sha256(wb.read_bytes()).hexdigest()
    lock_key = "import_root:" + workbook_sha + ":" + str(year)

    conn_a = psycopg.connect(dsn)
    conn_a.execute(
        "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (lock_key,)
    )

    result = {}

    def run_second():
        try:
            run_import.main(["--workbook", str(wb), "--year", str(year),
                             "--checklist", str(checklist),
                             "--entered-by", "테스트", "--db-name", name])
        except SystemExit as e:
            result["exit_code"] = e.code
        except Exception as e:  # pragma: no cover - diagnostic aid
            result["exception"] = e

    t = threading.Thread(target=run_second)
    t.start()
    t.join(timeout=2)
    assert t.is_alive(), "run_import should block on the advisory lock while connection A holds it"

    payload = {"workbook_file": wb.name, "workbook_sha256": workbook_sha,
               "year": year, "row_count": 0}
    content_str = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    content_sha = hashlib.sha256(content_str.encode()).hexdigest()
    conn_a.execute(
        "INSERT INTO trust.evidence(kind, payload, content_sha256) VALUES (%s,%s,%s)",
        ("import_root", content_str, content_sha),
    )
    conn_a.commit()
    conn_a.close()

    t.join(timeout=10)
    assert not t.is_alive(), "run_import did not finish after the lock was released"
    assert "exit_code" in result, f"expected SystemExit from the blocked run, got {result}"
    assert result["exit_code"] != 0

    with psycopg.connect(dsn) as conn:
        slots = conn.execute("SELECT count(*) FROM biz.broadcast_slots").fetchone()[0]
    assert slots == 0
