"""One-time Excel history import orchestrator (spec §9)."""
from __future__ import annotations

import argparse
import csv
import dataclasses
import hashlib
import json
import pathlib
import sys

import psycopg

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from load_staging import load  # noqa: E402
from parse_workbook import parse  # noqa: E402
from propose_merges import propose, read_checklist, write_checklist  # noqa: E402
from reconcile import reconcile  # noqa: E402


def _evidence(conn, kind: str, payload: dict) -> None:
    content = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    sha = hashlib.sha256(content.encode()).hexdigest()
    conn.execute(
        "INSERT INTO trust.evidence(kind, payload, content_sha256) VALUES (%s,%s,%s)",
        (kind, content, sha),
    )


def _write_report_csv(path: pathlib.Path, header: list, rows) -> str:
    """Write a report CSV and return the sha256 of the exact bytes written.

    The digest is computed over the same bytes landed on disk (utf-8-sig,
    CRLF-normalized by csv), so the sha256 bound into evidence can be
    re-verified against the file by any reviewer (Finding 4)."""
    import io

    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(header)
    w.writerows(rows)
    data = buf.getvalue().encode("utf-8-sig")
    path.write_bytes(data)
    return hashlib.sha256(data).hexdigest()


def _lock_import_root(conn, workbook_sha256: str, year: int) -> None:
    """Serialize concurrent re-run guards for the same workbook identity.

    Transaction-scoped advisory lock (mirrors the trust.evidence chain
    serialization idiom in supabase/migrations/20260702000600_trust_evidence.sql)
    acquired BEFORE the re-run pre-check SELECT. Under READ COMMITTED, two
    concurrent runs on the same workbook could otherwise both pass the
    pre-check (neither sees the other's uncommitted INSERT) and both write.
    With the lock: the first run holds it through commit; a concurrent second
    run blocks here, and once the first commits, the second's pre-check SELECT
    sees the committed import_root row and aborts.
    """
    key = f"import_root:{workbook_sha256}:{year}"
    conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (key,))


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workbook", required=True)
    ap.add_argument("--year", type=int, required=True)
    ap.add_argument("--checklist", required=True)
    ap.add_argument("--entered-by", required=True)
    ap.add_argument("--db-name", default="postgres")
    ap.add_argument("--propose-only", action="store_true")
    args = ap.parse_args(argv)

    wb_path = pathlib.Path(args.workbook)
    out = parse(wb_path, year=args.year)

    if args.propose_only:
        write_checklist(propose(out.rows), pathlib.Path(args.checklist))
        print(f"체크리스트 작성 완료: {args.checklist} — decision 열을 채운 뒤 다시 실행하세요")
        return

    checklist = read_checklist(pathlib.Path(args.checklist))  # raises if unsigned
    workbook_sha = hashlib.sha256(wb_path.read_bytes()).hexdigest()

    dsn = f"postgresql://postgres:postgres@127.0.0.1:54322/{args.db_name}"
    with psycopg.connect(dsn) as conn:  # ONE transaction: reject → rollback (spec §9.5)
        _lock_import_root(conn, workbook_sha, args.year)
        existing = conn.execute(
            """SELECT id FROM trust.evidence
                WHERE kind = 'import_root'
                  AND payload->>'workbook_sha256' = %s
                  AND (payload->>'year')::int = %s
                LIMIT 1""",
            (workbook_sha, args.year),
        ).fetchone()
        if existing is not None:
            print(f"재실행 차단: 동일 워크북이 이미 반영됨 (trust.evidence id={existing[0]})")
            raise SystemExit(1)
        # Finding 2: surface the internal parser's scan/drop accounting AND the
        # kinded drop anomalies into the import_root evidence -- so silently
        # dropped rows become loud and hash-chained, parity with the agency
        # parser (302058f). `row_count` kept as an alias of rows_emitted for
        # continuity with prior evidence.
        _evidence(conn, "import_root",
                  {"workbook_file": wb_path.name, "workbook_sha256": workbook_sha,
                   "year": args.year, "row_count": len(out.rows),
                   "rows_scanned": out.rows_scanned, "rows_emitted": out.rows_emitted,
                   "rows_dropped": out.rows_dropped,
                   "dropped_by_reason": out.dropped_by_reason,
                   "parse_anomalies": [dataclasses.asdict(a) for a in out.anomalies]})
        _evidence(conn, "merge_checklist",
                  {"rows": [dataclasses.asdict(m) for m in checklist]})
        rep = load(conn, out.rows, out.ppl_payments, checklist, args.entered_by)
        if rep.rejects:
            print("거부된 행 발생 — 전체 롤백:", rep.rejects)
            raise SystemExit(1)
        diffs = reconcile(conn, out.rows)

        # Finding 4: the append-only evidence must attest the FULL reports, not
        # a truncated slice. Write the report CSVs FIRST (inside the txn, so a
        # later rollback discards both the CSVs' evidence and the CSVs are
        # rewritten on the next run), then (a) bind the UNCAPPED warnings/diffs
        # into the payload -- jsonb handles this scale fine -- AND (b) bind each
        # CSV's sha256 into the payload (filename -> sha256), so the ledger
        # integrity-binds the exact bytes on disk. Both are implemented for
        # defense in depth: the inline lists give queryable content in the
        # chain; the sha map binds the gitignored CSV even if it is the only
        # copy a reviewer opens.
        reports = pathlib.Path("data/reports")
        reports.mkdir(parents=True, exist_ok=True)
        import_report_sha = _write_report_csv(
            reports / "import_report.csv", ["source_ref", "warning"], rep.warnings)
        recon_report_sha = _write_report_csv(
            reports / "reconciliation_diff.csv",
            ["source_ref", "metric", "workbook_value", "computed_value"],
            [dataclasses.astuple(d) for d in diffs])

        _evidence(conn, "import_report", {
            "slots": rep.slots_inserted, "results": rep.results_inserted,
            "warning_count": len(rep.warnings), "warnings": rep.warnings,
            "report_files": {"import_report.csv": import_report_sha},
        })
        _evidence(conn, "reconciliation_report", {
            "diff_count": len(diffs),
            "diffs": [dataclasses.asdict(d) for d in diffs],
            "report_files": {"reconciliation_diff.csv": recon_report_sha},
        })
        conn.commit()

    # Finding 2: dropped rows must be LOUD in the run summary, not just a
    # buried count -- print the per-reason breakdown when anything was dropped.
    if out.rows_dropped:
        reasons = ", ".join(f"{k}={v}" for k, v in sorted(out.dropped_by_reason.items()))
        print(f"경고: 내부 파서가 {out.rows_dropped}개 행을 드롭했습니다 "
              f"(scanned={out.rows_scanned} emitted={out.rows_emitted} "
              f"dropped={out.rows_dropped}; {reasons}) — "
              f"import_root.parse_anomalies 참조")
    print(f"완료: slots={rep.slots_inserted} results={rep.results_inserted} "
          f"warnings={len(rep.warnings)} diffs={len(diffs)}")


if __name__ == "__main__":
    main()
