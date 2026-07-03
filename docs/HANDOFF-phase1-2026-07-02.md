# HANDOFF — Phase 1 mid-execution (2026-07-02, updated post-push)

**Remote:** https://github.com/hkk009008-svg/evidence-ledger (PRIVATE; owner-authorized
creation). Branches `main` (spec baseline) and `phase1-foundation` (all work) pushed.

**Read first:** spec `docs/superpowers/specs/2026-07-02-evidence-ledger-design.md`
(approved by owner) → plan `docs/superpowers/plans/2026-07-02-phase1-foundation.md`
(16 tasks, kept in sync with all review-mandated fixes) → SDD ledger
`.superpowers/sdd/progress.md` (git-ignored scratch; per-task briefs/reports/diffs
live beside it).

## Where things stand

Branch `phase1-foundation` (16 commits, tree clean, tip `eda45e9`). Execution model:
superpowers subagent-driven development — fresh implementer per task, task-scoped
review, fix rounds until approved. Full db suite: **32/32 green**; `supabase db
reset` clean.

| Plan task | State |
|---|---|
| T1 toolchain, T2 harness, T3 schemas/roles, T4 entities, T5 slots/results, T6 PPL, T7 metric views, T8 trust.evidence, T9 RPCs | **complete + review-approved** (T2/5/7/8/9/11 after fix rounds) |
| T10 RLS/grants/seed users | implemented (`eda45e9`) + **Claude review Approved**; open only for the Codex GO re-check |
| T11 parser, T12 merge checklist | complete + approved |
| T13 import e2e | implemented (`ea2cb9a`) + reviewed: **2 Important fixes queued** — (a) re-run guard (abort if import_root evidence already exists; today a double-run silently corrupts reconciliation coverage), (b) placement dedup key must be (show, producer, month), not (show, month) |
| T14 real import | OWNER GATE (see agenda below) |
| T15 iOS scaffold | brief extracted (`.superpowers/sdd/task-15-brief.md`), not dispatched |
| T16 browse + acceptance | not started |

### Codex verification round (completed this session)

Codex run #2 (scope: all migrations + db tests + config) returned **NO-GO** with a
genuine new finding no Claude reviewer caught: no fence against a SECOND ROOT
result per slot → duplicate `latest_results` heads → double-counted P&L. Fix
batch **`ea1aec7`** landed all four Codex findings: partial unique index
`one_root_result_per_slot`, TRUNCATE trigger on `broadcast_results`,
**payload-bound** evidence hash (server computes `content_sha256` from the stored
payload — all three hash fields now server-owned), and `[auth.email]
enable_signup = false`. Suites: **db 33/33, import 10/10**, stack restarted for
the config change. The NO-GO has NOT been formally flipped: re-run Codex after
the T13 fixes land and record the GO.

## Trust-hardening delivered beyond the plan (all committed + plan-doc synced)

- Cross-slot supersede fence (`e0e0bcb`) — orphaned-slot hole in `latest_results`.
- TRUNCATE blocked on `trust.evidence`; formula-hypothesis limits (정액 NULL,
  net-basis B.E.P, air-vs-pay month) pinned in header+tests (`efffab0`).
- **Advisory-lock chain serialization** (`149376f`): the plan's `LOCK TABLE` in a
  trigger deadlocked under a genuine two-connection race (lock upgrade); replaced
  with `pg_advisory_xact_lock`; race test proves single unbroken chain, and with
  the lock disabled the test forks 3/3 (teeth verified).
- **Resolver precedence** (`120acc2`): `UNION ALL … LIMIT 1` had no cross-branch
  order guarantee — planner flip demonstrated an alias shadowing a canonical row;
  explicit `prec` key + adversarial shadow test under both `enable_seqscan` modes.

## Standing directives (user-principal)

1. **"For every need for important verification utilize Codex"** — codex-cli
   0.142.3 at `~/.local/bin/codex`. Every important verification (T13/14 parity,
   final whole-branch review) gets a `codex exec --sandbox read-only` cross-check
   IN ADDITION to Claude review. The trust-surface pass ran this session (verdict
   above); the post-T13-fix re-run that flips NO-GO→GO is still owed. (Ops note:
   a first Codex attempt zombied silently — after any codex background run,
   verify the process actually exited.)
2. Ask the owner at every stage what's needed/expected before proceeding
   (original instruction; the T14 gate is the next mandatory stop).

## T14 owner-gate agenda (batch these — don't drip questions)

1. Merge-checklist sign-off (`data/merges.csv` after `--propose-only` run) +
   reconciliation-diff adjudication (checkpoint 2 — may force a formula
   migration + re-import).
2. `entity_aliases.entity_id` has no FK (polymorphic over 4 tables) — orphaned
   alias fails silently. Options: validation trigger / append-only entity rule /
   accept (T4 review carry-forward).
3. Spec §9 "rate bounds **per commission model**" was narrowed to flat
   `commission_rate ≤ 1` (T9 review) — per-model bounds are a business-rule
   decision; matters most for Phase 2 entry forms.
4. Formula-hypothesis items pinned for parity: 정액 NULL P&L rows, net-basis
   B.E.P vs gross target, `ppl_monthly` air-month vs pay-month semantics.

## Resume protocol (next session, in order)

1. `supabase start` if the stack is down (Docker Desktop installed via DMG
   workaround; first-run privileged helper already approved). Ports: REST 54321,
   DB `postgresql://postgres:postgres@127.0.0.1:54322/postgres`, Studio 54323.
   Local users: `user1@evidence-ledger.local` / `user2@…` (passwords
   `test-password-1/2` — LOCAL DEV ONLY).
2. `scripts/db_test.sh` → expect 33/33; `scripts/import_test.sh` → 10/10.
3. Dispatch the T13 fix batch (2 Important findings in the table above; then
   re-review).
4. Re-run the Codex trust-surface pass → record GO (closes T10 and the NO-GO).
5. Dispatch T15 (brief exists), then T16 implementation. Then T14 with the
   agenda above (real import + owner adjudications).
6. Final whole-branch review: most capable model + Codex, fed the
   Minor-findings roll-up in `.superpowers/sdd/progress.md`. Push updates to
   origin as work lands.

## Environment cautions

- The harness action-safety classifier had intermittent outages this session
  (Bash/Agent gated for minutes at a time). Read tools keep working; retry after
  a pause, and prefer having ≥1 background task in flight so its completion
  re-wakes a stalled turn.
- `.superpowers/` is git-excluded (`.git/info/exclude`) — the ledger does not
  survive `git clean -fdx`; recover from `git log` + this handoff.
- Real workbook: `~/Desktop/Homes/홈쇼핑분석.xlsx` (year 2026 verified via weekday
  annotations). NEVER commit it (`data/`, `*.xlsx` gitignored).
- Apple Developer enrollment still pending (affects T16 device install; Simulator
  path is fine).
