## Summary
<!-- 1-3 sentences. What changed and why, in operator-friendly language. -->

## Why
<!-- Motivation. If this implements a recorded decision, link the DECISIONS.md
entry or the relevant docs/ handoff section. -->

## Test plan
- [ ] `.venv/bin/python scripts/ci_smoke.py` passes locally (governance gates + runtime smoke)
- [ ] `.venv/bin/python -m pytest tests/unit -q` clean (baseline 2026-07-18: **49 pass / 0 skip / 0 fail**)
- [ ] Hermetic import suites clean (baseline 2026-07-18: **80 pass**, five files):
      `.venv/bin/python -m pytest import/tests/test_parse_workbook.py import/tests/test_parse_agency_schedule.py import/tests/test_propose_merges.py import/tests/test_load_agency_unit.py import/tests/test_profile_agency_workbook.py -q`
- [ ] CI (`.github/workflows/ci.yml`) is green on this PR (smoke, pytest-unit, import-hermetic, db-tests)
- [ ] If `db/`, `supabase/`, live-DB `import/tests/` suites, or `ios/` were touched: `scripts/ci_local.sh` run locally with the Supabase stack up (iOS tests are local-only — no macOS CI job)
- [ ] ARCHITECTURE.md updated if a documented subsystem (iOS app, Supabase schema/auth, import pipeline, governance gate scripts) was touched
- [ ] [DECISIONS.md](../DECISIONS.md) appended (new ADR) if this is an architectural decision

## Verification output
<!--
If this PR makes inventory-shaped claims (counts, file presence, LOC, etc.),
paste the producing command and output here. See OPERATIONS.md for retained
verification guidance and DECISIONS.md ADR-008 for governance provenance.
-->

```
$ <command>
<output>
```

## Out of scope
<!-- Anything noticed but deliberately not addressed. Record follow-ups in the
current docs/ handoff or as a DECISIONS.md candidate. -->
