"""One-time Excel history import orchestrator (spec §9).

Two lanes share this entrypoint and its trust mechanics (one transaction,
re-run guard, hash-chained evidence, sha-bound report CSVs):
  --workbook <xlsx> --year N      internal P&L workbook (Task 13)
  --agency-workbook <xlsx>        agency 편성 공유 schedule (T14 item 6;
                                  owner decisions Q1-Q4 of 2026-07-04 are
                                  encoded in load_agency.py)
"""
from __future__ import annotations

import argparse
import csv
import dataclasses
import datetime
import hashlib
import json
import pathlib
import sys
from collections import Counter

import psycopg

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from load_agency import (  # noqa: E402
    agency_channel_exclusions,
    agency_entity_pairs,
    agency_product_exclusions,
    load_agency,
    propose_agency,
    scope_families,
    snapshot_scope,
)
from load_staging import entity_pairs, load, uncovered_variants  # noqa: E402
from parse_agency_schedule import parse as parse_agency  # noqa: E402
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


def _lock_ppl_reference_snapshot(conn) -> None:
    """Acquire the repository-wide reference lock before any lane lock/write."""
    conn.execute("SELECT app.ppl_reference_snapshot_lock()")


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
    # The same-year guard (same_year_reimport_decision) reads state shared by
    # EVERY workbook of this --year, so it needs a year-wide key as well: two
    # concurrent runs of different-hash copies would not meet on the
    # per-workbook key above (same rationale as _lock_agency_lane).
    conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
                 (f"import_root_year:{year}",))


def _internal_year_state(conn, year: int):
    """(prior import roots, live slot count) for one internal-lane --year.

    Prior roots are (evidence id, workbook_file, workbook_sha256) of every
    import_root recorded with this year (agency roots carry no year, so they
    never match). Live slots are the excel_import broadcast_slots dated inside
    the year: the parser builds every air date from --year, so those rows can
    only have come from an internal import of the same year.
    """
    prior_roots = conn.execute(
        """SELECT id, payload->>'workbook_file', payload->>'workbook_sha256'
             FROM trust.evidence
            WHERE kind = 'import_root'
              AND (payload->>'year')::int = %s
            ORDER BY id""",
        (year,),
    ).fetchall()
    live_slots = conn.execute(
        """SELECT count(*) FROM biz.broadcast_slots
            WHERE source = 'excel_import'
              AND broadcast_date >= %s AND broadcast_date < %s""",
        (datetime.date(year, 1, 1), datetime.date(year + 1, 1, 1)),
    ).fetchone()[0]
    return prior_roots, live_slots


def same_year_reimport_decision(year: int, workbook_sha256: str,
                                prior_roots, live_slots: int):
    """Decide whether an internal-lane load may proceed once the exact-identity
    re-run guard has passed. Returns ("ok", None), ("notice", message) or
    ("block", message). Pure: no database access.

    The exact guard keys on the file bytes, so an EDITED or merely re-saved
    copy of an already-imported workbook (same --year, new sha256) passes it.
    Slots have no natural unique key (same-day rebroadcasts are legitimate) and
    every source_ref embeds the file hash, so loading that copy appends a
    second copy of every slot, a second root result per slot and a second set
    of placements -- P&L double-counts. Results are immutable, so there is no
    delete-and-reload path either. Fail closed: while excel_import slots of
    this year are live, any other workbook of the same year is refused, whether
    or not a prior import root can be named. A prior root whose rows are gone
    only earns a loud notice (parity with the agency lane's scope-overlap
    guard).
    """
    others = [(eid, fname, sha) for eid, fname, sha in prior_roots
              if sha != workbook_sha256]
    named = ", ".join(
        f"trust.evidence id={eid} 파일={fname} sha256={(sha or '')[:12]}"
        for eid, fname, sha in others)
    if live_slots:
        prior = named or "이전 import_root 증거를 찾지 못함"
        return "block", (
            f"반영 차단(연도 겹침): {year}년 내부 워크북이 이미 다른 파일 해시로 "
            f"반영되어 있습니다 (이전 반영: {prior} — 현재 {year}년 excel_import "
            f"슬롯 {live_slots}건). 수정하거나 다시 저장한 워크북은 파일 해시가 "
            f"달라 동일 워크북 재실행 차단에 걸리지 않으며, 그대로 반영하면 모든 "
            f"슬롯·실적·PPL이 한 번 더 만들어져 손익이 이중 계산됩니다. 조치: "
            f"이 파일을 다시 반영하지 마세요. 바뀐 실적은 정정(사유와 함께 새 "
            f"기록 추가, docs/MANUAL.md 3.3)으로 반영하고, 워크북 전체를 다시 "
            f"가져와야 한다면 {year}년 excel_import 행이 없는 데이터베이스에서 "
            f"진행하세요.")
    if others:
        return "notice", (
            f"주의(연도 겹침): {year}년 내부 워크북이 이전에 다른 파일 해시로 "
            f"반영된 기록이 있지만 ({named}), 현재 데이터베이스에 {year}년 "
            f"excel_import 슬롯이 없어 반영을 진행합니다")
    return "ok", None


def _lock_agency_lane(conn) -> None:
    """Agency-lane twin of _lock_import_root: same TOCTOU rationale, but
    LANE-WIDE. It was keyed (workbook_sha256, snapshot_scope) — enough while
    the only pre-check was the exact-identity guard — but the scope-overlap
    guard (round-2 review finding 2) reads EVERY prior agency import_root
    plus the live agency-lane row count, so two concurrent loads of
    *different* workbooks sharing a family could both pass their pre-checks
    under per-workbook keys. Agency loads are rare, owner-gated operations;
    lane-wide serialization costs nothing."""
    conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
                 ("agency_import_root",))


AGENCY_BLOCKING_ANOMALY_KINDS = frozenset({"negative_cost"})


def agency_blocking_anomalies(output):
    return [
        anomaly
        for anomaly in output.anomalies
        if anomaly.kind in AGENCY_BLOCKING_ANOMALY_KINDS
    ]


def _agency_main(args) -> None:
    """Agency load lane (T14 item 6 build half). Fixture-driven until the
    owner locates the real workbook (TalkFile_루템 편성 공유.xlsx,
    SHA 7db343a6…39c39) — the real run is a later, separately-gated step."""
    wb_path = pathlib.Path(args.agency_workbook)
    output = parse_agency(wb_path)

    if args.propose_only:
        write_checklist(propose_agency(output), pathlib.Path(args.checklist))
        # ADR-006 seams 1+4: memo/placeholder values are excluded from the
        # checklist entirely (no MERGE|KEEP decision can express EXCLUDE), so
        # the propose step surfaces them loudly here — the owner sees what was
        # dropped from the channel/product vocab before signing.
        memos = agency_channel_exclusions(output)
        if memos:
            names = ", ".join(f"{v}={n}" for v, n in sorted(memos.items()))
            print(f"경고: 홈쇼핑사 열 메모 {len(memos)}종 채널 후보에서 제외 "
                  f"({names}) — ADR-006 seam 1")
        placeholders = agency_product_exclusions(output)
        if placeholders:
            names = ", ".join(f"{v}={n}" for v, n in sorted(placeholders.items()))
            print(f"경고: 상품 placeholder {len(placeholders)}종 상품 후보에서 제외 "
                  f"({names}) — ADR-006 seam 4")
        print(f"체크리스트 작성 완료 (agency): {args.checklist} — "
              f"decision 열을 채운 뒤 다시 실행하세요")
        return

    blockers = agency_blocking_anomalies(output)
    if blockers:
        print("반영 차단(대행사 비용): 음수 비용은 환불/크레딧 의미가 승인되지 "
              "않아 데이터베이스 연결 전에 반영을 중단합니다.")
        for anomaly in blockers:
            print(f"  - {anomaly.kind}:{anomaly.source_ref}")
        raise SystemExit(1)

    checklist = read_checklist(pathlib.Path(args.checklist))  # raises if unsigned
    workbook_sha = hashlib.sha256(wb_path.read_bytes()).hexdigest()
    scope = snapshot_scope(output)

    # Pre-write coverage guard, symmetric with the internal lane (Rule #13):
    # an agency (entity_type, raw) variant absent from the owner-signed
    # checklist silently became its own canonical entity at signed import.
    # Byte-exact coverage over the SAME pairs _ensure_entities materializes
    # (collapsed is exactly what load_agency consumes) — runs before
    # psycopg.connect. agency_entity_pairs already encodes ADR-006 seams 1+4, so
    # memo company_raw strings + placeholder products (which the loader never
    # writes) are absent from the pair-set and never trigger a false abort.
    missing = uncovered_variants(agency_entity_pairs(output.collapsed), checklist)
    if missing:
        print("반영 차단(체크리스트 미포함): 대행사 워크북에 서명된 체크리스트가 "
              "다루지 않는 항목이 있습니다. 이 항목들은 반영 시 각각 별도의 표준 "
              "항목으로 잘못 등록될 수 있어 반영을 중단합니다.")
        for etype, variant in missing:
            print(f"  - {etype}:{variant}")
        print("조치: --propose-only 로 체크리스트를 재생성/추가하여 위 항목의 "
              "결정(MERGE/KEEP)을 채우고 다시 서명한 뒤 다시 실행하세요.")
        raise SystemExit(1)

    dsn = f"postgresql://postgres:postgres@127.0.0.1:54322/{args.db_name}"
    with psycopg.connect(dsn) as conn:  # ONE transaction: reject → rollback
        _lock_ppl_reference_snapshot(conn)
        _lock_agency_lane(conn)
        existing = conn.execute(
            """SELECT id FROM trust.evidence
                WHERE kind = 'import_root'
                  AND payload->>'workbook_sha256' = %s
                  AND payload->>'snapshot_scope' = %s
                LIMIT 1""",
            (workbook_sha, scope),
        ).fetchone()
        if existing is not None:
            print(f"재실행 차단: 동일 워크북(스냅샷 범위)이 이미 반영됨 "
                  f"(trust.evidence id={existing[0]})")
            raise SystemExit(1)

        # Round-2 review finding 2: the exact-identity guard above cannot see
        # an UPDATED re-share of the same cumulative workbook — the agency
        # appends a new snapshot sheet, changing BOTH sha256 and scope.
        # Snapshot files accumulate history, so wholesale re-loading a family
        # that was already loaded re-inserts every previously collapsed row
        # as a NEW placement (ppl_allocations' (placement_id, slot_id)
        # conflict key cannot dedup across new placement ids) and
        # double-counts the reconciliation columns
        # (slot_pnl.agency_ppl_allocated / ppl_monthly.agency_alloc_total).
        # Block on family overlap while agency-lane rows are live; recovery =
        # delete-and-reload (docs/MANUAL.md 절차 4, ADR-003).
        prior_scopes = conn.execute(
            """SELECT payload->>'snapshot_scope' FROM trust.evidence
                WHERE kind = 'import_root' AND payload->>'lane' = 'agency'"""
        ).fetchall()
        overlap = sorted(scope_families(scope) & {
            fam for (s,) in prior_scopes for fam in scope_families(s or "")})
        if overlap:
            live = conn.execute(
                """SELECT count(*) FROM biz.ppl_placements
                    WHERE source = 'agency_excel_import'""").fetchone()[0]
            if live:
                print(f"반영 차단(범위 겹침): 이미 반영된 대행사 워크북과 제품군이 "
                      f"겹칩니다 (겹침: {', '.join(overlap)} — 현재 대행사 출처 "
                      f"placements {live}건). 스냅샷 워크북은 과거 방송분을 계속 "
                      f"포함한 채 쌓이므로, 겹치는 범위를 다시 반영하면 placements가 "
                      f"중복 생성되어 대조 열(slot_pnl.agency_ppl_allocated / "
                      f"ppl_monthly.agency_alloc_total)이 이중 계산됩니다. 갱신본은 "
                      f"기존 대행사 출처 행을 삭제한 뒤 전체를 다시 반영하세요 "
                      f"(docs/MANUAL.md 절차 4)")
                raise SystemExit(1)
            print(f"주의(범위 겹침): 이전에 반영된 대행사 범위와 겹치지만 "
                  f"(겹침: {', '.join(overlap)}), 현재 데이터베이스에 대행사 출처 "
                  f"행이 없어(삭제 후 재반영 절차) 반영을 진행합니다")

        # trust parity (d): the parser's FULL anomaly accounting is bound into
        # the hash-chained import_root — kinds, counts, and every source_ref'd
        # anomaly, uncapped. Q2: the workbook identity (sha256) rides here.
        anomaly_counts = Counter(a.kind for a in output.anomalies)
        _evidence(conn, "import_root", {
            "lane": "agency",
            "workbook_file": wb_path.name, "workbook_sha256": workbook_sha,
            "snapshot_scope": scope,
            "sheets": len(output.snapshots),
            "families": sorted({s.family for s in output.snapshots}),
            "rows_all_snapshots": len(output.all_rows),
            "rows_collapsed": len(output.collapsed),
            "anomaly_count": len(output.anomalies),
            "anomalies_by_kind": dict(sorted(anomaly_counts.items())),
            "parse_anomalies": [dataclasses.asdict(a) for a in output.anomalies],
        })
        _evidence(conn, "merge_checklist",
                  {"lane": "agency",
                   "rows": [dataclasses.asdict(m) for m in checklist]})

        rep = load_agency(conn, output, checklist, args.entered_by)
        if rep.rejects:
            print("거부된 행 발생 — 전체 롤백:", rep.rejects)
            raise SystemExit(1)

        # trust parity (c): report CSV written inside the txn, its sha256
        # bound into the evidence; warnings list uncapped.
        reports = pathlib.Path("data/reports")
        reports.mkdir(parents=True, exist_ok=True)
        report_sha = _write_report_csv(
            reports / "agency_import_report.csv",
            ["source_ref", "warning"], rep.warnings)
        _evidence(conn, "import_report", {
            "lane": "agency",
            "placements": rep.placements_inserted,
            "allocations": rep.allocations_inserted,
            "allocations_skipped_no_slot": rep.allocations_skipped_no_slot,
            "allocations_skipped_bad_time": rep.allocations_skipped_bad_time,
            "rows_without_cost": rep.rows_without_cost,
            # ADR-006 loud-keep accounting (owner 2026-07-07)
            "placements_without_channel": rep.placements_without_channel,
            "rows_weekday_mismatch": rep.rows_weekday_mismatch,
            "channel_memos_excluded": rep.channel_memos_excluded,
            "product_placeholders_excluded": rep.product_placeholders_excluded,
            "warning_count": len(rep.warnings), "warnings": rep.warnings,
            "report_files": {"agency_import_report.csv": report_sha},
        })
        conn.commit()

    if output.anomalies:
        counts = ", ".join(f"{k}={v}" for k, v in sorted(anomaly_counts.items()))
        print(f"경고: 대행사 파서 이상 {len(output.anomalies)}건 ({counts}) — "
              f"import_root.parse_anomalies 참조")
    # ADR-006 loud-keep seams: LOUD run-summary lines (parity with the internal
    # lane's dropped-row breakdown) — the kept-but-flagged rows must not hide in
    # a bare warning count. Details ride import_report evidence + the report CSV.
    if rep.placements_without_channel:
        print(f"경고: 채널 없는 비용 행 {rep.placements_without_channel}건 — "
              f"슬롯 연결 없이 placement만 반영 (ADR-006 seam 2) — "
              f"agency_import_report.csv 참조")
    if rep.rows_weekday_mismatch:
        print(f"경고: 요일 불일치 행 {rep.rows_weekday_mismatch}건 — 경고 후 반영 "
              f"(ADR-006 seam 3) — agency_import_report.csv 참조")
    if rep.channel_memos_excluded:
        memos = ", ".join(f"{v}={n}" for v, n in sorted(rep.channel_memos_excluded.items()))
        print(f"경고: 홈쇼핑사 열 메모 {len(rep.channel_memos_excluded)}종 채널 "
              f"엔티티에서 제외 ({memos}) — ADR-006 seam 1")
    if rep.product_placeholders_excluded:
        phs = ", ".join(f"{v}={n}" for v, n in sorted(rep.product_placeholders_excluded.items()))
        print(f"경고: 상품 placeholder {len(rep.product_placeholders_excluded)}종 "
              f"상품 엔티티에서 제외 ({phs}) — ADR-006 seam 4")
    print(f"완료 (agency): placements={rep.placements_inserted} "
          f"allocations={rep.allocations_inserted} "
          f"skipped_no_slot={rep.allocations_skipped_no_slot} "
          f"skipped_bad_time={rep.allocations_skipped_bad_time} "
          f"rows_without_cost={rep.rows_without_cost} "
          f"warnings={len(rep.warnings)}")


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workbook", help="내부 P&L 워크북 (--year 필수)")
    ap.add_argument("--agency-workbook", help="대행사 편성 공유 워크북 (T14 item 6)")
    ap.add_argument("--year", type=int)
    ap.add_argument("--checklist", required=True)
    ap.add_argument("--entered-by", required=True)
    ap.add_argument("--db-name", default="postgres")
    ap.add_argument("--propose-only", action="store_true")
    args = ap.parse_args(argv)

    if bool(args.workbook) == bool(args.agency_workbook):
        ap.error("--workbook(내부) 또는 --agency-workbook(대행사) 중 정확히 하나를 지정하세요")
    if args.agency_workbook:
        return _agency_main(args)
    if args.year is None:
        ap.error("--workbook(내부 레인)에는 --year가 필요합니다")

    wb_path = pathlib.Path(args.workbook)
    out = parse(wb_path, year=args.year)

    if args.propose_only:
        write_checklist(propose(out.rows), pathlib.Path(args.checklist))
        print(f"체크리스트 작성 완료: {args.checklist} — decision 열을 채운 뒤 다시 실행하세요")
        return

    checklist = read_checklist(pathlib.Path(args.checklist))  # raises if unsigned
    workbook_sha = out.workbook_sha256

    # Pre-write coverage guard (defect confirmed on real data 2026-07-07):
    # a workbook (entity_type, raw) variant absent from the owner-signed
    # checklist silently became its own canonical entity at signed import.
    # Byte-exact coverage over the SAME pairs _ensure_entities writes — runs
    # before psycopg.connect, so it needs no DB and cannot possibly write.
    missing = uncovered_variants(entity_pairs(out.rows), checklist)
    if missing:
        print("반영 차단(체크리스트 미포함): 워크북에 서명된 체크리스트가 다루지 "
              "않는 항목이 있습니다. 이 항목들은 반영 시 각각 별도의 표준 항목으로 "
              "잘못 등록될 수 있어 반영을 중단합니다.")
        for etype, variant in missing:
            print(f"  - {etype}:{variant}")
        print("조치: --propose-only 로 체크리스트를 재생성/추가하여 위 항목의 "
              "결정(MERGE/KEEP)을 채우고 다시 서명한 뒤 다시 실행하세요.")
        raise SystemExit(1)

    dsn = f"postgresql://postgres:postgres@127.0.0.1:54322/{args.db_name}"
    with psycopg.connect(dsn) as conn:  # ONE transaction: reject → rollback (spec §9.5)
        _lock_ppl_reference_snapshot(conn)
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
        # The exact guard above cannot see an edited/re-saved copy of the same
        # workbook (new sha256): block it before anything is written.
        verdict, message = same_year_reimport_decision(
            args.year, workbook_sha, *_internal_year_state(conn, args.year))
        if verdict == "block":
            print(message)
            raise SystemExit(1)
        if verdict == "notice":
            print(message)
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
    # nonnumeric_ppl_amount is a FIELD coercion (row kept, 안분 still loads) —
    # not counted in rows_dropped, so it needs its own loud line (owner ruling
    # 2026-07-07: annotation cells are consolidated amounts, never values).
    coerced = [a for a in out.anomalies if a.kind == "nonnumeric_ppl_amount"]
    if coerced:
        refs = ", ".join(a.source_ref for a in coerced)
        print(f"경고: PPL금액 합산 표기 {len(coerced)}건 — 값 무시, 행 유지 ({refs}) — "
              f"import_root.parse_anomalies 참조")
    errcells = [a for a in out.anomalies if a.kind == "nonnumeric_derived_cell"]
    if errcells:
        refs = ", ".join(a.source_ref for a in errcells)
        print(f"경고: 파생셀 수식 오류 {len(errcells)}건 (#DIV/0! 등) — 대사 제외, "
              f"행 유지 ({refs}) — import_root.parse_anomalies 참조")
    # Field coercions of unexpected cell types (row kept / month skipped):
    # loud here too, never only inside the evidence.
    untimed = [a for a in out.anomalies if a.kind == "unparsed_start_time"]
    if untimed:
        refs = ", ".join(a.source_ref for a in untimed)
        print(f"경고: 시작시간이 시간 셀이 아닌 행 {len(untimed)}건 — 시작시간 없이 "
              f"반영, 행 유지 ({refs}) — import_root.parse_anomalies 참조")
    unpaid = [a for a in out.anomalies if a.kind == "nonnumeric_ppl_payment"]
    if unpaid:
        refs = ", ".join(a.source_ref for a in unpaid)
        print(f"경고: PPL 지급 요약 금액이 숫자가 아닌 월 {len(unpaid)}건 — 해당 월 "
              f"지급액 반영 안 함 ({refs}) — import_root.parse_anomalies 참조")
    print(f"완료: slots={rep.slots_inserted} results={rep.results_inserted} "
          f"warnings={len(rep.warnings)} diffs={len(diffs)}")


if __name__ == "__main__":
    main()
