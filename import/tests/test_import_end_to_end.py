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
from db_setup import install_supabase_auth_helpers  # noqa: E402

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
        install_supabase_auth_helpers(conn)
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


def test_import_root_evidence_records_scan_counts_and_anomalies(fresh_db, tmp_path, monkeypatch, capsys):
    """Finding 2 (surfacing): the internal parser's dropped rows must be loud
    end-to-end -- scanned/emitted/dropped counts AND the kinded anomalies must
    appear in the hash-chained import_root evidence payload, and the drops must
    also show in the run summary output. The fixture carries 2 deliberate drop
    rows (1 missing_required_field, 1 unparseable_date)."""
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
        payload = conn.execute(
            "SELECT payload FROM trust.evidence WHERE kind='import_root'"
        ).fetchone()[0]
    # counts surfaced (row_count kept as an alias of rows_emitted for continuity)
    assert payload["rows_scanned"] == 10
    assert payload["rows_emitted"] == 8
    assert payload["rows_dropped"] == 2
    assert payload["row_count"] == 8
    assert payload["dropped_by_reason"]["missing_required_field"] == 1
    assert payload["dropped_by_reason"]["unparseable_date"] == 1
    # the anomalies themselves are bound into the evidence (not just a count)
    kinds = {a["kind"] for a in payload["parse_anomalies"]}
    assert {"missing_required_field", "unparseable_date"} <= kinds
    assert all("source_ref" in a for a in payload["parse_anomalies"])

    # loud in the run summary output too
    out_text = capsys.readouterr().out
    assert "dropped=2" in out_text or "누락" in out_text or "dropped" in out_text.lower()


def test_evidence_binds_full_report_shas_and_is_uncapped(fresh_db, tmp_path, monkeypatch):
    """Finding 4: the hash-chained evidence must attest the FULL reports, not a
    truncated slice. (a) the warnings/diffs payload lists must be uncapped
    (no [:200]/[:500]); (b) each report CSV's sha256 is bound into the
    evidence payload (filename -> sha256), and that sha256 must match the CSV
    actually written to disk -- so the append-only ledger integrity-binds the
    real report, not just a count."""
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
        import_report = conn.execute(
            "SELECT payload FROM trust.evidence WHERE kind='import_report'"
        ).fetchone()[0]
        recon_report = conn.execute(
            "SELECT payload FROM trust.evidence WHERE kind='reconciliation_report'"
        ).fetchone()[0]

    # (a) uncapped: the payload carries every warning/diff, not a slice
    assert len(import_report["warnings"]) == import_report["warning_count"]
    assert len(recon_report["diffs"]) == recon_report["diff_count"]

    # (b) each report CSV's sha256 is bound and matches the file on disk
    reports_dir = tmp_path / "data" / "reports"
    for kind_payload, fname in ((import_report, "import_report.csv"),
                                (recon_report, "reconciliation_diff.csv")):
        report_files = kind_payload["report_files"]
        assert fname in report_files
        disk_sha = hashlib.sha256((reports_dir / fname).read_bytes()).hexdigest()
        assert report_files[fname] == disk_sha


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


def test_uncovered_checklist_variant_blocks_signed_import(fresh_db, tmp_path, monkeypatch, capsys):
    """Defect (confirmed on real data 2026-07-07): a workbook (entity_type, raw)
    variant absent from the owner-signed checklist silently became its own
    canonical entity at signed import. The pre-write coverage guard must instead
    ABORT loudly (SystemExit != 0) before touching the DB, naming the uncovered
    variant. Two real incidents: a new tv_show variant from a fresh delivery, and
    a CRLF-corrupted checklist field that stopped byte-matching the parser."""
    name, dsn = fresh_db
    monkeypatch.chdir(tmp_path)
    wb = tmp_path / "fixture.xlsx"
    make_fixture.build(wb)
    checklist = tmp_path / "merges.csv"

    run_import.main(["--workbook", str(wb), "--year", "2026",
                     "--checklist", str(checklist), "--propose-only",
                     "--entered-by", "테스트", "--db-name", name])
    _decide_all(checklist)

    # Owner-signed checklist loses one decided data row (the simulated new
    # workbook variant / CRLF-corrupted field). Delete a tv_show row so the
    # workbook still carries a pair the signed checklist no longer covers.
    lines = checklist.read_text(encoding="utf-8-sig").splitlines()
    kept, deleted_variant = [lines[0]], None
    for ln in lines[1:]:
        parts = ln.split(",")
        if deleted_variant is None and parts[0] == "tv_show":
            deleted_variant = parts[2]      # (entity_type, variant=col 2)
            continue                        # drop this decided row
        kept.append(ln)
    assert deleted_variant, "fixture must yield at least one tv_show checklist row"
    checklist.write_text("﻿" + "\n".join(kept), encoding="utf-8")

    # Pin the pre-connect property directly: patch the connect the guard would
    # reach so it fails LOUD if the guard ever gets there. A post-connect
    # rollback would also leave the counts below at 0, so the row-count
    # assertions alone cannot distinguish pre-connect abort from rollback.
    # run_import.psycopg is the same module object this file imports, so scope
    # the patch to the failing run only (monkeypatch.context) — the count
    # checks further down do their own psycopg.connect(dsn) and must see the
    # real connect.
    with monkeypatch.context() as m:
        m.setattr(run_import.psycopg, "connect",
                  lambda *a, **k: pytest.fail("coverage guard must abort BEFORE psycopg.connect"))
        with pytest.raises(SystemExit) as exc_info:
            run_import.main(["--workbook", str(wb), "--year", "2026",
                             "--checklist", str(checklist),
                             "--entered-by", "테스트", "--db-name", name])
    assert exc_info.value.code != 0

    # Belt-and-suspenders after the pre-connect proof above: the DB really is
    # untouched (no evidence, no slots).
    with psycopg.connect(dsn) as conn:
        assert conn.execute("SELECT count(*) FROM trust.evidence").fetchone()[0] == 0
        assert conn.execute("SELECT count(*) FROM biz.broadcast_slots").fetchone()[0] == 0

    # loud Korean 차단 message naming the uncovered variant
    out = capsys.readouterr().out
    assert deleted_variant in out
    assert f"tv_show:{deleted_variant}" in out
    assert "차단" in out
    assert "propose-only" in out            # tells the owner the fix path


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


def test_both_import_lanes_take_reference_lock_before_other_stateful_work():
    source = pathlib.Path(run_import.__file__).read_text(encoding="utf-8")
    agency = source[
        source.index("def _agency_main("):
        source.index("\ndef main(")
    ]
    internal = source[source.index("\ndef main("):]

    agency_connect = agency.index("with psycopg.connect(dsn) as conn:")
    agency_global = agency.index("_lock_ppl_reference_snapshot(conn)", agency_connect)
    assert agency_connect < agency_global < agency.index("_lock_agency_lane(conn)")
    assert agency_global < agency.index("_evidence(conn")

    internal_connect = internal.index("with psycopg.connect(dsn) as conn:")
    internal_global = internal.index("_lock_ppl_reference_snapshot(conn)", internal_connect)
    assert internal_connect < internal_global < internal.index("_lock_import_root(conn")
    assert internal_global < internal.index("_evidence(conn")
