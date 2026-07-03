#!/usr/bin/env python3
"""Evidence-ledger smoke checks + portable governance gates.

Two halves run in sequence:

  HALF A — Project runtime smoke (_project_smoke):
    Hermetic invariants of the evidence-ledger stack — no Supabase stack, no
    Xcode required:

    - import/ pipeline modules import cleanly (Excel-history import chain).
    - supabase/migrations/*.sql inventory is non-empty and every basename is
      timestamp-prefixed (YYYYMMDDHHMMSS_) — the schema source of truth.
    - DDL string pins: the evidence hash-chain migration keeps its tamper-
      evidence columns + advisory lock; the P&L views migration keeps its
      metric columns.
    - docs/MANUAL.md carries a real `Last verified: YYYY-MM-DD @ <sha7>`
      footer stamp.
    - supabase/config.toml auth posture: self-signup OFF, invited email
      signup ON (a twice-burned production regression — pinned on purpose).
    - Fixture generators (import/tests/make_*fixture.py) import cleanly.

  HALF B — Governance gates (portable):

    - Doc-anchor drift gate: check_doc_claims on ARCHITECTURE.md
      (hard-fail locally; warn in CI).
    - Commit-SHA ref drift WARN (git-backed; never a hard-fail).
    - Anti-ceremony gate: check_no_ceremony (hard-fail local + CI — a
      relied-on green must be backed by execution, never by a status string
      (origin-repo ADR; provenance: hkk009008-svg/governance-os)).
    - Reviewer-result schema validation: consume_reviewer_result smoke_check
      (schema-validation only; never re-runs pytest — historical pins re-run
      against today's HEAD would false-alarm (origin-repo ADR; provenance:
      hkk009008-svg/governance-os)).
    - Adoption-placeholder gate: check_placeholders (hard-fail local + CI —
      fail-closed scan so skeleton tokens cannot survive adoption silently
      (origin-repo ADR; provenance: hkk009008-svg/governance-os)).
    - ARCHITECTURE Last-verified gate: check_arch_freshness (inert unless
      ARCHITECTURE.md changed vs merge-base; hard-fail when it fires;
      skips with a visible note when no merge-base exists).

Usage:
    .venv/bin/python scripts/ci_smoke.py    # local
    python scripts/ci_smoke.py              # CI (after pip install)

Exit codes:
    0 — all checks pass
    1 — assertion failed (an invariant or gate broke)
   >1 — script error (import-time failure, etc.)
"""
from __future__ import annotations

import importlib
import os
import re
import sys
import tomllib
from pathlib import Path

# Bootstrap sys.path so we can import from the repo root regardless of CWD.
_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

# `Last verified: YYYY-MM-DD @ <7-hex sha>` — skeleton placeholders don't match.
_MANUAL_STAMP_RE = re.compile(r"Last verified.*\d{4}-\d{2}-\d{2}.*@ [0-9a-f]{7}")

# Migration basenames must be timestamp-prefixed (supabase migration ordering).
_MIGRATION_NAME_RE = re.compile(r"^\d{14}_")


def _project_smoke() -> int:
    """Project-runtime smoke: the evidence-ledger app's load-bearing invariants.

    All hermetic: pure imports + file reads. Nothing here talks to a database,
    the Supabase stack, or Xcode.
    """
    failures: list[str] = []
    root = Path(_REPO_ROOT)
    import_dir = root / "import"
    fixtures_dir = import_dir / "tests"

    # 1 + 6. import/ pipeline modules + fixture generators import cleanly.
    # The directory is named `import` (a keyword), so modules are imported by
    # stem with the directory on sys.path — mirroring how run_import.py and the
    # test suite load them.
    _added: list[str] = []
    for _p in (str(fixtures_dir), str(import_dir)):
        if _p not in sys.path:
            sys.path.insert(0, _p)
            _added.append(_p)
    try:
        _pipeline_mods = sorted(p.stem for p in import_dir.glob("*.py"))
        if not _pipeline_mods:
            failures.append("import/ contains no *.py pipeline modules")
        for _mod in _pipeline_mods:
            try:
                importlib.import_module(_mod)
            except Exception as e:  # surface the real import-time error
                failures.append(f"import/{_mod}.py failed to import: {e!r}")
        for _mod in ("make_fixture", "make_agency_fixture"):
            if not (fixtures_dir / f"{_mod}.py").exists():
                failures.append(f"import/tests/{_mod}.py missing (fixture generator)")
                continue
            try:
                importlib.import_module(_mod)
            except Exception as e:
                failures.append(f"import/tests/{_mod}.py failed to import: {e!r}")
    finally:
        for _p in _added:
            sys.path.remove(_p)

    # 2. Migration inventory: non-empty + every basename timestamp-prefixed.
    migrations = sorted((root / "supabase" / "migrations").glob("*.sql"))
    if not migrations:
        failures.append(
            "supabase/migrations/*.sql is empty — the schema source of truth is gone"
        )
    for _m in migrations:
        if not _MIGRATION_NAME_RE.match(_m.name):
            failures.append(
                f"migration basename not timestamp-prefixed (YYYYMMDDHHMMSS_): {_m.name}"
            )

    # 3. DDL string pins — tamper-evidence + P&L metric columns must not be
    # renamed/dropped silently (the iOS app and import pipeline reference them).
    def _ddl_pins(suffix: str, tokens: tuple[str, ...]) -> None:
        cands = [m for m in migrations if m.name.endswith(suffix)]
        if len(cands) != 1:
            failures.append(
                f"expected exactly one supabase/migrations/*{suffix}, found {len(cands)}"
            )
            return
        text = cands[0].read_text(encoding="utf-8")
        for tok in tokens:
            if tok not in text:
                failures.append(f"{cands[0].name}: DDL pin missing token {tok!r}")

    _ddl_pins(
        "_trust_evidence.sql",
        ("content_sha256", "prev_hash", "chain_hash", "pg_advisory_xact_lock"),
    )
    _ddl_pins(
        "_biz_metric_views.sql",
        ("commission_revenue", "operating_profit", "bep_ratio"),
    )

    # 4. docs/MANUAL.md carries a real Last-verified footer stamp.
    manual = root / "docs" / "MANUAL.md"
    if not manual.exists():
        failures.append("docs/MANUAL.md missing")
    elif not _MANUAL_STAMP_RE.search(
        manual.read_text(encoding="utf-8", errors="replace")
    ):
        failures.append(
            "docs/MANUAL.md: no valid 'Last verified: YYYY-MM-DD @ <sha7>' footer stamp"
        )

    # 5. supabase/config.toml auth posture pin (twice-burned production
    # regression): global self-signup must stay OFF while invited-email signup
    # stays ON — flipping either silently locks out invites or opens the door.
    cfg_path = root / "supabase" / "config.toml"
    try:
        with open(cfg_path, "rb") as f:
            cfg = tomllib.load(f)
    except Exception as e:
        failures.append(f"supabase/config.toml failed to parse: {e!r}")
    else:
        _auth = cfg.get("auth", {})
        if _auth.get("enable_signup") is not False:
            failures.append(
                "supabase/config.toml: [auth] enable_signup must be false "
                f"(invite-only app; got {_auth.get('enable_signup')!r})"
            )
        if _auth.get("email", {}).get("enable_signup") is not True:
            failures.append(
                "supabase/config.toml: [auth.email] enable_signup must be true "
                f"(invited users sign up via email; got "
                f"{_auth.get('email', {}).get('enable_signup')!r})"
            )

    if failures:
        print("PROJECT SMOKE — evidence-ledger runtime invariants")
        for _f in failures:
            print(f"  ! {_f}")
        return 1
    print("PROJECT SMOKE — evidence-ledger runtime invariants ... OK")
    return 0


def main() -> int:
    # --- HALF A: project runtime smoke ---
    _result = _project_smoke()
    if _result:
        return _result

    # --- HALF B: governance gates (portable) ---

    # Doc-anchor drift gate (check_doc_claims on ARCHITECTURE.md).
    # Hard-fail locally; warn-only in CI.
    import check_doc_claims as _cdc

    _repo_root = Path(_REPO_ROOT)
    _drifts = _cdc.run(["ARCHITECTURE.md"], _repo_root)
    if _drifts:
        _n = len(_drifts)
        if os.environ.get("CI"):
            print(
                f"WARNING: {_n} doc-anchor drift(s) found (non-blocking in CI; "
                f"run .venv/bin/python scripts/check_doc_claims.py --fix to repair)"
            )
            for _d in _drifts:
                print(f"  [{_d.kind}] {_d.target_file}:{_d.target_line} — {_d.message}")
        else:
            print(f"\nDOC-ANCHOR DRIFT: {_n} issue(s) found in ARCHITECTURE.md")
            for _d in _drifts:
                _hint = f"  → suggested line {_d.suggested_line}" if _d.suggested_line else ""
                print(f"  [{_d.kind}] {_d.target_file}:{_d.target_line}{_hint}")
                print(f"    {_d.message}")
            print(
                "\nRun: .venv/bin/python scripts/check_doc_claims.py --fix"
            )
            return 1

    # Commit-SHA ref drift WARN (git-backed; never a hard-fail — shallow clones
    # skip reachability, and SHA drift is not auto-fixable).
    _sha_drifts = _cdc.check_sha_refs(_cdc.SHA_DEFAULT_DOCS, _repo_root)
    if _sha_drifts:
        _sn = len(_sha_drifts)
        print(
            f"WARNING: {_sn} stale commit-SHA ref(s) in docs"
            f" (run .venv/bin/python scripts/check_doc_claims.py --sha-refs):"
        )
        for _sd in _sha_drifts:
            print(
                f"  [{_sd.kind}] {Path(_sd.doc_path).name}:{_sd.doc_line}"
                f" (sha: {_sd.symbol}) — {_sd.message}"
            )

    # Anti-ceremony gate: hard-fail local/CI smoke when verification ceremony is
    # detected — a green/PASS signal must be backed by actually executing the
    # check it claims (origin-repo ADR; provenance: hkk009008-svg/governance-os).
    import check_no_ceremony as _cnc

    _ceremony_exit = _cnc.main()
    if _ceremony_exit:
        return _ceremony_exit

    # Reviewer-result consumer: schema-validate any reviewer-result/1 blocks in
    # the mailbox. SCHEMA-VALIDATION half only — it never re-runs pytest
    # (re-running a historical event's pins against today's HEAD would
    # false-alarm; the fabrication re-run is the on-demand
    # `consume_reviewer_result.py <event>` CLI). Zero blocks (today) -> silent 0;
    # a present-but-invalid block hard-fails. Mirrors the check_no_ceremony
    # invocation above (origin-repo ADR; provenance: hkk009008-svg/governance-os).
    import consume_reviewer_result as _crr

    _consume_exit = _crr.smoke_check(_repo_root)
    if _consume_exit:
        return _consume_exit

    # Adoption-placeholder gate (check_placeholders). Hard-fail local + CI —
    # fail-closed so skeleton tokens cannot survive adoption silently
    # (origin-repo ADR; provenance: hkk009008-svg/governance-os).
    # Calls run() directly — NOT main() — to avoid mis-parsing ci_smoke's own argv.
    import check_placeholders as _cp

    _ph_violations = _cp.run(_repo_root)
    if _ph_violations:
        _ph_n = len(_ph_violations)
        print(
            f"\nPLACEHOLDER CHECK — FAIL: {_ph_n} violation(s): "
            f"placeholder token(s) found outside allowlist\n"
        )
        for _v in _ph_violations:
            print(f"  ! {_v}")
        print(
            "\nTo fix: either fill in the placeholder or add the file path to "
            "scripts/placeholder_allowlist.txt."
        )
        return 1
    print("PLACEHOLDER CHECK — PASS (no unallowlisted tokens).")

    # ARCHITECTURE Last-verified gate (check_arch_freshness). Inert unless
    # ARCHITECTURE.md changed vs merge-base; skips with a visible note when git
    # or a base ref is unavailable (e.g. a repo with no origin/merge-base).
    # Calls the underlying pure function directly — NOT main().
    import check_arch_freshness as _caf

    _af_base = _caf._resolve_base()
    if _af_base is None:
        print(
            "ARCH-FRESHNESS CHECK — git unavailable or no base ref found; "
            "skipping (exit 0)."
        )
    elif not _caf._arch_in_changeset(_af_base):
        print(
            "ARCH-FRESHNESS CHECK — ARCHITECTURE.md not in changeset; "
            "gate inert (exit 0)."
        )
    else:
        _af_old = _caf._show_at_base(_af_base)
        if _af_old is None:
            print(
                "ARCH-FRESHNESS CHECK — ARCHITECTURE.md is a new file at this base; "
                "gate inert (exit 0)."
            )
        elif not _caf.ARCH_FILE.exists():
            print(
                "ARCH-FRESHNESS CHECK — ARCHITECTURE.md absent in working tree; "
                "gate inert (exit 0)."
            )
        else:
            _af_new = _caf.ARCH_FILE.read_text(encoding="utf-8", errors="replace")
            if _caf.arch_freshness_violation(_af_old, _af_new):
                print(
                    "ARCH-FRESHNESS CHECK — FAIL\n"
                    "\n"
                    "  ARCHITECTURE.md body changed but no *Last verified:* stamp was bumped.\n"
                    "\n"
                    "  Remedy: update the *Last verified: <YYYY-MM-DD> @ <git-sha>* line(s)\n"
                    "  (header ~line 9 and footer ~last line) to today's date and your\n"
                    "  commit SHA before pushing.\n"
                )
                return 1
            else:
                print(
                    "ARCH-FRESHNESS CHECK — PASS (stamp bump detected or body unchanged)."
                )

    print("OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
