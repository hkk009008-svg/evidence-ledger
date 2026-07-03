# HANDOFF — Phase 1 mid-execution (2026-07-02; updated 2026-07-03 — T13 fixed, Codex GO recorded, second data source onboarded)

**Remote:** https://github.com/hkk009008-svg/evidence-ledger (PRIVATE; owner-authorized
creation). Branches `main` (spec baseline) and `phase1-foundation` (all work) pushed.

**Read first:** spec `docs/superpowers/specs/2026-07-02-evidence-ledger-design.md`
(approved by owner) → plan `docs/superpowers/plans/2026-07-02-phase1-foundation.md`
(16 tasks, kept in sync with all review-mandated fixes) → SDD ledger
`.superpowers/sdd/progress.md` (git-ignored scratch; per-task briefs/reports/diffs
live beside it).

## Where things stand

Branch `phase1-foundation` (tree clean; tip = see `git log`, 2026-07-03 session
added 8 commits: T13 fix batch, agency-source analysis + parser T17 with two fix
rounds, db teeth tests, plan syncs). Execution model: superpowers subagent-driven
development — fresh implementer per task, task-scoped review, fix rounds until
approved; Codex cross-checks at verification decision points. Suites:
**db 35/35, import 43/43 green**.

| Plan task | State |
|---|---|
| T1 toolchain, T2 harness, T3 schemas/roles, T4 entities, T5 slots/results, T6 PPL, T7 metric views, T8 trust.evidence, T9 RPCs | **complete + review-approved** (T2/5/7/8/9/11 after fix rounds) |
| T10 RLS/grants/seed users | **complete** — Codex GO recorded 2026-07-03 (round #4, `.superpowers/sdd/codex-go-recheck2-2026-07-03.md`) |
| T11 parser, T12 merge checklist | complete + approved |
| T13 import e2e | **complete** — fix batch landed + round-2 review Approved: re-run guard keyed (workbook_sha256, year) with `pg_advisory_xact_lock` serialization (`36f24dd`, `089b80f`), placement dedup key (show, producer, month) incl. NULL-producer semantics |
| T17 agency-schedule parser (added 2026-07-03) | **complete** — review Approved after 3 rounds (`3de235a`, `11ed8f5`, `503d1b3`): snapshot-aware parse, per-key latest-mention collapse (1,014 rows on real data), deterministic same-day tie-break with loud anomalies, entity streams into the T12 checklist lane; propose-only, zero DB writes |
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
enable_signup = false`.

**2026-07-03 flip sequence:** Codex round #3 (post-T13-fix, report
`.superpowers/sdd/codex-go-recheck-2026-07-03.md`) confirmed all four prior
findings fixed and the T13 fix range sound, but issued a fresh **NO-GO** on two
test-TEETH gaps (no TRUNCATE-block coverage on `broadcast_results`; evidence-hash
test didn't independently recompute `sha256(payload::text)` / chain linkage).
Both closed by **`cf5f350`** (mutation-tested: trigger disabled → tests fail).
Codex round #4 (narrow, report `.superpowers/sdd/codex-go-recheck2-2026-07-03.md`)
re-derived closure and ran the db suite itself (35/35): **VERDICT: GO.**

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

## Second data source onboarded 2026-07-03 (agency 편성 공유)

Owner supplied `TalkFile_루템 편성 공유.xlsx` (SHA-256 `7db343a6…39c39`; KakaoTalk
share; never committed) — an agency-side PPL schedule: 48 versioned snapshot
sheets, two product families, per-placement costs (비용) + agencies (대행사) +
explicit PPL→slot linkage the internal workbook lacks. Full analysis (structure,
alias map, quality traps, schema mapping, utilization plan):
**`docs/data-sources/2026-07-03-agency-schedule-analysis.md`**; numbers reproduce
via the committed instrument `import/profile_agency_workbook.py`. The T17 parser
produces the propose-only artifacts (`data/agency/`: placements CSV 1,014 rows,
merge checklist, anomalies CSV). **Real-data load + cross-source cost
reconciliation are T14-gated** — agenda items 5–6 below. NOTE: the original
Downloads copy of the workbook disappeared mid-session 2026-07-03; a SHA-verified
identical copy was used (path in `.superpowers/sdd/task-17-report.md`) — owner
should confirm where the canonical copy lives.

## User manual shipped 2026-07-03 (docs/MANUAL.md)

Korean, layered, no-emoji user manual for both executives: §0 router, §1 첫
만남 (truth-checked capability markers), §2 four trust promises, §3 data
journey narrated on the synthetic fixture broadcast with MEASURED slot_pnl
numbers (instrument: `import/measure_manual_example.py`, committed — rerun it
at any phase wrap to re-verify §3.5), §4 design reasoning, 부록 A 용어집 /
B FAQ / C operator procedures (flag-for-flag verified against the CLIs).
Production: spec `docs/superpowers/specs/2026-07-03-user-manual-design.md`,
plan `docs/superpowers/plans/2026-07-03-user-manual.md` (Claim-Source Table =
binding traceability), 7 SDD tasks + adversarial overclaim final review.
**Maintenance duty (definition-of-done addition): any user-facing behavior
change and every phase wrap updates MANUAL.md (markers, footer sha) in the
same change.** **OWNER-APPROVED 2026-07-03** (post final overclaim review + fix
wave 8793e90/74b1525). PDF export generated and delivered 2026-07-03 (16pp,
cover pinned to cdcb167; artifact NOT committed per spec — regenerate from
MANUAL.md via Chrome headless when needed). Also landed post-review:
parse_agency_schedule silent-drop fix (302058f — 118 real rows now surface as
loud unparseable_date anomalies; collapsed stays 1,014).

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
5. Agency-source questions (analysis doc §8): 비용 unit (만원?), 루템 identity,
   product mapping 알부민/PS/PS MAX/마그네슘 → canonical `biz.products`,
   cross-month package deals' `period_month` (interacts with item 4).
6. Agency real import + cross-source cost reconciliation sign-off (agency
   `collapsed` placements vs internal PPL amounts, per month) — rides this gate.

## Resume protocol (next session, in order)

1. `supabase start` if the stack is down (Docker Desktop installed via DMG
   workaround; first-run privileged helper already approved). Ports: REST 54321,
   DB `postgresql://postgres:postgres@127.0.0.1:54322/postgres`, Studio 54323.
   Local users: `user1@evidence-ledger.local` / `user2@…` (passwords
   `test-password-1/2` — LOCAL DEV ONLY).
2. `scripts/db_test.sh` → expect 35/35; `scripts/import_test.sh` → 43/43.
3. ~~T13 fix batch~~ done (`36f24dd`+`089b80f`). ~~Codex GO re-run~~ done
   (round #4 GO). ~~T17 agency parser~~ done (`3de235a`+`11ed8f5`+`503d1b3`).
4. Dispatch T15 (brief exists: `.superpowers/sdd/task-15-brief.md`), then T16
   implementation. Then T14 with the agenda above (real import — BOTH sources —
   + owner adjudications).
5. Final whole-branch review: most capable model + Codex, fed the
   Minor-findings roll-up in `.superpowers/sdd/progress.md` (includes: T17
   same-date tie anomaly is per-adjacent-pair (N−1) not all-pairwise — untested
   for 3+-way ties; reject/rollback path still untested e2e). Push updates to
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
