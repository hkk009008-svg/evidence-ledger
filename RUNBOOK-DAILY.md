# Daily Runbook — evidence-ledger

The one visible loop. Everything else is a pointer.

---

## The Loop

```
controller implements (via subagents)  →  independent verify  →  GO / NITS / FAIL  →  push
```

1. **Controller** (the Codex session) scopes the smallest sufficient
   change and implements it. The controller may use bounded ephemeral subagents
   for non-trivial independent work and may directly handle small or tightly
   coupled work.
2. **Independent verify:** important changes (task GO/NO-GO, whole-branch
   review, trust-fence / money-math / auth-posture change, real-data step)
   receive an independent read-only verification pass before GO.
3. **Record the verdict** — GO, NITS, or FAIL with file:line evidence — in
   `.superpowers/sdd/` (gitignored scratch ledger).
4. **Act on it:**
   - GO → push (and only then).
   - NITS → land the nit-fix diff, re-verify the diff only.
   - FAIL → diagnose, re-implement, repeat.

---

## Four state facts (one line each)

- **Smoke first:** run `.venv/bin/python scripts/ci_smoke.py` explicitly at session start.
- **Real business data never enters git** — `data/`, `*.xlsx`, `Config.plist`
  are gitignored; synthetic fixtures only until the T14 owner gate.
- **No push before GO** on important changes.
- **A green gate banner is not a correctness proof** — cite the executed test run.

---

## Less-common paths → see these files (trigger → reference)

| Trigger | See |
|---|---|
| Session-start checklist / staleness discipline | Run `.venv/bin/python scripts/ci_smoke.py`; require final `OK`; keep `ARCHITECTURE.md` current |
| Multi-task planning | Follow the controller loop in `RUNBOOK-DAILY.md`; use the workflows in `OPERATIONS.md` |
| Git sharp edges (phantom index, pathspec, env flags) | Inspect status and diffs explicitly; use the command patterns in `OPERATIONS.md` |
| Measurement behind a GO/NO-GO verdict | `ARCHITECTURE.md` §10 (committed instrument + persisted artifact) |
| Decision provenance (why a rule exists) | `DECISIONS.md` |
| Where Phase 1 stands + the T14 owner gate | `docs/HANDOFF-phase1-2026-07-02.md` |
| Full test harness (db + import + iOS) | `scripts/ci_local.sh` / OPERATIONS.md |
| Trust fences / data model before touching db, import, ios | design spec `docs/superpowers/specs/2026-07-02-evidence-ledger-design.md` §4–§5 |
| Owner-facing behavior (Korean manual) | `docs/MANUAL.md` |
