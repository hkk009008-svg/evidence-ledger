# Codebase Scan Remediation Design

**Date:** 2026-07-18

## Objective

Resolve the actionable findings from the external codebase scan without
turning intentional product decisions into refactors or overwriting the
already-staged governance retirement.

## Scope

This remediation has four deliverables:

1. Make the staged retirement of Claude-specific governance surfaces an
   explicit decision that narrowly supersedes ADR-001.
2. Prevent the read-only agency-workbook profiler from crashing when a
   leap-day datetime cannot be shifted into the following year.
3. Make the documented standalone agency parser CLI generate the same
   owner-signable checklist as the canonical agency import orchestrator.
4. Report and document the complete validation inventory, including the
   separate `tests/unit` lane.

The iOS reconciliation fields are out of scope. Their omission remains the
intentional architecture described in `ARCHITECTURE.md` and ADR-002. The
production parser's string-date branch is also out of scope because its fixed
2025/2026 year construction rejects `02/29` before the year-shift operation.

## Design

### 1. Governance retirement

Preserve the currently staged deletions. Append ADR-013 to `DECISIONS.md` to
partially supersede ADR-001:

- retire `.claude/`, `CLAUDE.md`, `AGENTS.md`,
  `docs/protocol/claude/`, and `docs/PROTOCOL-RULES-LOG.md` because they are
  runtime-specific, no longer execute in the active Codex workflow, and now
  duplicate or contradict live executable controls;
- retain `scripts/ci_smoke.py` and the other fail-closed gate scripts,
  `.github/workflows/ci.yml`, `RUNBOOK-DAILY.md`, and the coordination
  collision primitives;
- replace automatic SessionStart-hook claims with an explicit local command,
  `.venv/bin/python scripts/ci_smoke.py`, while CI remains the binding remote
  enforcement path;
- record that ADR-001 remains historical truth for the original adoption but
  no longer governs the retired Claude-specific surfaces.

Update live references in `ARCHITECTURE.md`, `OPERATIONS.md`,
`RUNBOOK-DAILY.md`, and `coordination/presence/README.md`. Historical text
inside ADR-001 remains unchanged because `DECISIONS.md` is append-only.

### 2. Leap-day profiler behavior

Add an import-suite regression test that builds a minimal synthetic workbook
containing a `2028-02-29` datetime with a mismatched weekday annotation. The
test calls `profile_agency_workbook.profile()` and requires:

- no exception;
- the original date remains part of the profile input;
- no false year-bug correction is counted.

The implementation will mirror the working parser pattern: catch
`ValueError` from `d.replace(year=d.year + 1)`, set the candidate correction
to `None`, and only apply/count a correction when a valid candidate exists.

### 3. Canonical standalone checklist

Keep `entity_streams()` as a raw parser-vocabulary compatibility helper, but
stop using it for owner-signable CLI output. Mark it clearly as unsuitable for
ADR-006 checklist generation.

`parse_agency_schedule.main()` will lazily import and call the existing pure
proposal functions from `load_agency.py`:

- `propose_agency(output)` for the checklist;
- `agency_channel_exclusions(output)` for excluded memo warnings;
- `agency_product_exclusions(output)` for excluded placeholder warnings.

`load_agency.py` does not open a database or import a database driver; database
access remains owned by `run_import.py`. The parser library therefore remains
safe to import and parse without a database, while both CLI entry points share
one policy implementation.

Add a CLI-level regression test with a synthetic parsed output containing a
company memo, a whitelisted company spelling, a real product, and a placeholder
product. The generated `agency_merges.csv` must include the whitelisted channel
and real product, exclude the memo and placeholder, and contain all four entity
types required by the signed loader.

### 4. Validation truth

After implementation, run every distinct local lane:

```text
.venv/bin/python scripts/ci_smoke.py
.venv/bin/python -m pytest tests/unit -q
.venv/bin/python -m pytest db/tests -q
.venv/bin/python -m pytest import/tests -q
xcodebuild -project ios/EvidenceLedger/EvidenceLedger.xcodeproj \
  -scheme EvidenceLedger \
  -destination 'platform=iOS Simulator,name=iPhone 17 Pro' test
```

Update `ARCHITECTURE.md` with the resulting import-test count and fresh timing.
The final handoff must list `tests/unit` separately from `ci_smoke.py` and call
the DB lane live-stack integration coverage rather than pure unit coverage.

## Error Handling and Compatibility

- Invalid leap-year correction is a non-correction, not a dropped date and not
  a crash.
- The signed agency-load path and its pre-write coverage guard do not change.
- Direct parser users still receive placements and anomaly CSVs at the same
  paths; only checklist contents become canonical and warning output becomes
  explicit.
- Existing staged changes remain intact. No merge, push, or publication is in
  scope.

## Acceptance Criteria

- ADR-013 and all live documentation agree on the retained versus retired
  governance surfaces.
- No live documentation points readers to a deleted Claude-specific file,
  except historical ADR-001 text explaining the original adoption.
- A leap-day datetime reproduction passes without exception and without a
  false correction.
- Both agency propose-only entry points apply the same ADR-006 exclusions and
  product policy.
- Smoke, unit, DB, import, and iOS lanes all pass and are reported separately.
- The iOS models and views remain unchanged.
