# Daily Runbook — evidence-ledger

The one visible loop. Everything else is a pointer.

---

## The Loop

```
controller implements (via subagents)  →  independent verify  →  GO / NITS / FAIL  →  push
```

1. **Controller** (the Claude Code session) scopes the smallest sufficient
   change and implements it — through ephemeral implementer subagents on opus
   (R-OPUS-IMPL) for non-trivial work, directly for small tightly-coupled work.
2. **Independent verify:** reviewer subagents check the actual diff; for any
   important change (task GO/NO-GO, whole-branch review, trust-fence /
   money-math / auth-posture change, real-data step) add a Codex cross-check —
   `codex exec --sandbox read-only` (R-CODEX-VERIFY).
3. **Record the verdict** — GO, NITS, or FAIL with file:line evidence — in
   `.superpowers/sdd/` (gitignored scratch ledger).
4. **Act on it:**
   - GO → push (and only then).
   - NITS → land the nit-fix diff, re-verify the diff only.
   - FAIL → diagnose, re-implement, repeat.

---

## Four state facts (one line each)

- **Smoke first:** `.venv/bin/python scripts/ci_smoke.py` at session start (R-START).
- **Real business data never enters git** — `data/`, `*.xlsx`, `Config.plist`
  are gitignored; synthetic fixtures only until the T14 owner gate (R-DATA).
- **No push before GO** on important changes (R-CODEX-VERIFY).
- **A green gate banner is not a correctness proof** — cite the executed test run.

---

## Less-common paths → see these files (trigger → reference)

| Trigger | See |
|---|---|
| Session-start checklist / staleness discipline | `CLAUDE.md` (R-START) / `AGENTS.md` |
| Multi-task plan (≥5 sub-tasks or ≥800 LOC) | `docs/protocol/claude/orchestration.md` |
| Git sharp edges (phantom index, pathspec, env flags) | `docs/protocol/claude/core.md` §"Git-tooling sharp edges" |
| Measurement behind a GO/NO-GO verdict | `docs/protocol/claude/core.md` (R-MEASURE) |
| Rule provenance (why a rule exists) | `docs/PROTOCOL-RULES-LOG.md` |
| Where Phase 1 stands + the T14 owner gate | `docs/HANDOFF-phase1-2026-07-02.md` |
| Full test harness (db + import + iOS) | `scripts/ci_local.sh` / OPERATIONS.md |
| Trust fences / data model before touching db, import, ios | design spec `docs/superpowers/specs/2026-07-02-evidence-ledger-design.md` §4–§5 |
| Owner-facing behavior (Korean manual) | `docs/MANUAL.md` |
