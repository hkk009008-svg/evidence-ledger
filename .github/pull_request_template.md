## Summary
<!-- 1-3 sentences. What changed and why, in operator-friendly language. -->

## Why
<!-- Motivation. If this implements a recorded decision, link the DECISIONS.md
entry or the relevant docs/ handoff section. -->

## Test plan
- [ ] `.venv/bin/python scripts/ci_smoke.py` passes locally (governance gates + runtime smoke)
- [ ] `.venv/bin/python -m pytest tests/unit -q` clean (baseline 2026-07-03: **47 pass / 0 skip / 0 fail**)
- [ ] Hermetic import suites clean (baseline 2026-07-03: **51 pass**):
      `.venv/bin/python -m pytest import/tests/test_parse_workbook.py import/tests/test_parse_agency_schedule.py import/tests/test_propose_merges.py -q`
- [ ] CI (`.github/workflows/ci.yml`) is green on this PR (smoke, pytest-unit, import-hermetic, db-tests)
- [ ] If `db/`, `supabase/`, live-DB `import/tests/` suites, or `ios/` were touched: `scripts/ci_local.sh` run locally with the Supabase stack up (iOS tests are local-only — no macOS CI job)
- [ ] ARCHITECTURE.md updated if a documented subsystem (iOS app, Supabase schema/auth, import pipeline, governance gate scripts) was touched
- [ ] [DECISIONS.md](../DECISIONS.md) appended (new ADR) if this is an architectural decision

## Verification output
<!--
Per CLAUDE.md / AGENTS.md "Verification discipline" (R-EVIDENCE): if this PR
makes inventory-shaped claims (counts, file presence, LOC, etc.), paste the
producing command + output here. Authority-voice claims without verifying
output get pushed back.
-->

```
$ <command>
<output>
```

## Out of scope
<!-- Anything noticed but deliberately not addressed. Record follow-ups in the
current docs/ handoff or as a DECISIONS.md candidate. -->
