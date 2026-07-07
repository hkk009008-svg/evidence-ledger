# HANDOFF — Phase 1 (2026-07-02; rewritten 2026-07-03 late session — T15/T16 complete, final review + fix waves landed, T14 owner gate is the next stop)

**Remote:** https://github.com/hkk009008-svg/evidence-ledger (PRIVATE; owner-authorized
creation). Branches `main` (spec baseline) and `phase1-foundation` (all work).
(2026-07-07 wrap: `main` is the WORKING BASE — @ d3d817f it carries all
Phase-1 work + the real-import change, PR #8, main-push CI run 28842071079
success; branch new work from main. phase1-foundation is retired at db47dd1,
one doc commit ahead of what merged — fold that handoff fix in whenever it
next merges.)

**UPDATE (2026-07-07):** the phase1-foundation → main merge this handoff frames
as a future step (resume step 4 below) LANDED 2026-07-04 at a5fb526 ("merge:
Phase 1 + governance"), and that merge already carries T14 agenda items 2
(cb0909b), 6's load-lane build (d87f2eb, merged 731866c with ADR-002
source-aware views), and 7 (e388576) — verified via
`git merge-base --is-ancestor <sha> a5fb526` for each. `main` is therefore no
longer the bare spec baseline. Work continues post-merge on `phase1-foundation`
(governance-binding fills 26262ce, 8dcfe5c). Still owner-gated: agenda items
1/3/4/5, item 6's real-data import + reconciliation sign-off, and the workbook
location question. Dated notes on the affected items below.
(NOTE: phase1-foundation's db47dd1 — not yet merged here — narrows this list:
item 5 was adjudicated 2026-07-04, decisions encoded in d87f2eb's body.)

**UPDATE (2026-07-07 afternoon): T14 item 1 is DONE — real internal import
landed.** Owner signed the merge checklist (data/merges.csv, 99 rows all
decided, 12:49) and the signed import completed against the live default DB
after three owner-adjudicated real-data blockers were fixed in one change:
negative 순주문 allowed (ADR-004, migration 20260707000100 — 16 returns-netting
rows), NULL commission_model allowed (ADR-005, migration 20260707000200 +
loader blank→NULL — 15 future-schedule rows + 1 past), and non-numeric PPL금액
annotation cells coerced loudly with the row kept (owner ruling recorded in
.superpowers/sdd/FINDING-ppl-amount-annotation-2026-07-07.md; parser-side).
Result: `완료: slots=443 results=421 warnings=119 diffs=400`; evidence chain
verified 0 breaks; import_root binds workbook sha 50d762fd… (the workbook was
updated 2026-07-07 13:01 — 443 emitted rows, superseding the earlier 437-row
profile). The 400 operating_profit reconciliation diffs are checkpoint 2's
designed artifact — owner readout pending (rides the cross-source
reconciliation step). Fixture data was wiped before the run (owner-authorized;
append-only fence re-verified live afterward); auth users untouched;
entered_by=owner1. Remaining owner-gated queue: agency checklist → real agency
load → cross-source reconciliation readout (비용 월 question), T16 Step 6
acceptance (now unblocked — real data live in the default DB).

**UPDATE (2026-07-07 evening → 2026-07-08 00:xx): the remaining queue is
CLOSED — T14 is done end-to-end.** Agency checklist (290 rows) was signed after
a two-lane adversarial verification (Claude 108-agent workflow + Codex;
.superpowers/sdd/agency-checklist-verification-2026-07-07.md) and four
owner-ruled loader seams (ADR-006, commit c184878: company_raw memo whitelist,
channel-less costed rows loud-keep, weekday-mismatch loud-keep + alias refresh,
product placeholders). The signed agency load landed 18:04 KST (placements=415,
allocations=165, 62 channel-less loud-keeps; evidence ids 13–15, chain 0
breaks) and the cross-source reconciliation readout instrument landed as
import/measure_cross_source_reconciliation.py (1f1b7c2, published to
origin/main). T16 Step 6 acceptance: owner ACCEPTED the non-interactive
evidence (2026-07-08 session; artifacts
.superpowers/sdd/t16-real-data-acceptance-2026-07-07.md) — literal simulator
tap-through remains available any time but is no longer gating. Next durable
step: Phase 2 planning from published main.

**Read first:** spec `docs/superpowers/specs/2026-07-02-evidence-ledger-design.md`
(approved by owner) → plan `docs/superpowers/plans/2026-07-02-phase1-foundation.md`
(kept in sync with all review-mandated fixes; NOTE: a structural corruption —
T17 pasted inside T16 Step 7's fence — was repaired in f0fb669) → SDD ledger
`.superpowers/sdd/progress.md` (git-ignored scratch; per-task briefs/reports/diffs
live beside it).

## Where things stand

All Phase-1 implementation tasks are COMPLETE and review-approved. Suites:
**db 37/37, import 64/64, iOS 6/6** (counts grew through the session: auth
posture probes +2, final-review fix tests +13, KRW tests +3).

| Plan task | State |
|---|---|
| T1–T13, T17 | complete + review-approved (see ledger for fix-round detail) |
| T15 iOS scaffold | **complete** — c0ebc80 + review fix 3a0adef (session-driven auth: .signedOut flips isAuthenticated); 3-lens review + re-review approved; interactive login verified on iPhone 17 Pro sim |
| T16 read-only browse | **complete** — 2810c08; 3-lens review incl. live-integration payload check approved; browse/detail/PPL verified live on sim with fixture data |
| Final whole-branch review | **done** — Codex (148k tokens) + 5-lens workflow (12 agents, 945k tokens). Runtime unanimously green. 4 import defects + 2 display must-fixes confirmed → fix waves 335b9ec (ios, re-review APPROVED) + 548d07b (import, re-review + narrow Codex GO-flip: check ledger tail for final verdicts) + docs 428ad42 |
| T14 real import | **DONE end-to-end 2026-07-07** — internal lane (PR #8 @ d3d817f) + agency lane (ADR-006 seams, signed load 18:04, evidence ids 13–15; published @ 1f1b7c2) |
| T16 Step 6 acceptance run | **ACCEPTED 2026-07-08** — owner accepted the non-interactive evidence (REST 2-user login, slot_pnl 443, ppl_monthly 12, XCTest 7/7; .superpowers/sdd/t16-real-data-acceptance-2026-07-07.md) |

## Trust surface (verified state)

- Codex final review independently re-ran suites, probed auth (wrong-password →
  `invalid_credentials`, signup → `signup_disabled`), audited iOS write surface
  (zero mutation calls). db-trust lens live-probed ALL signup vectors (email/
  anonymous/phone/OTP/admin-invite — closed) and hammered the evidence chain
  (6 writers × 240 rows, zero forks).
- **Auth regression fixed 2026-07-03 (2a78ec4):** ea1aec7's `[auth.email]
  enable_signup = false` maps to GOTRUE_EXTERNAL_EMAIL_ENABLED and killed
  password LOGIN (422 email_provider_disabled), invisible until T15's curl
  check. Fix: top-level `[auth] enable_signup = false` carries the no-self-signup
  posture; `[auth.email] enable_signup = true` restores the provider. Pinned by
  seeding-independent posture tests (db/tests/test_auth_posture.py).
- **Evidence binding hardened (548d07b):** import evidence no longer truncates
  (caps removed) AND report CSVs' sha256 are bound into the hash-chained
  payloads (`report_files` map); CSVs written inside the txn.
- **Both parsers now drop loudly (548d07b):** agency `missing_date` kind closes
  the 302058f residual hole; internal parser gained its first anomaly channel
  (missing_required_field/unparseable_date + scan/emit/drop accounting into
  import_root evidence).

## Standing directives (user-principal)

1. **"For every important verification utilize Codex"** — codex-cli 0.142.3 at
   `~/.local/bin/codex`, `codex exec --sandbox read-only`. After any codex
   background run, verify the process actually exited (one zombied 2026-07-02).
2. Ask the owner at every stage what's needed (T14 gate is the mandatory stop).
3. **Opus for implementation** (2026-07-03): every implementer/fix subagent
   dispatches on opus.
4. **Maximum parallel workflows** (2026-07-03): fan out all independent work
   concurrently (fixers on disjoint trees with explicit-path staging +
   index.lock retry; reviews pipeline per-item; Codex + docs alongside code).
   Serialize only true conflicts (same files, one Simulator, contending DB
   suites).

## T14 owner-gate agenda (batch these — don't drip questions)

1. Merge-checklist sign-off (`data/merges.csv` after `--propose-only` run) +
   reconciliation-diff adjudication (checkpoint 2 — may force a formula
   migration + re-import).
2. `entity_aliases.entity_id` has no FK (polymorphic over 4 tables) — orphaned
   alias resolves to a dangling id (contained by downstream FKs at record_slot).
   Options: validation trigger / append-only entity rule / accept.
   LANDED 2026-07-04: the validation-trigger option shipped (cb0909b) —
   dangling entity_id now fails loud.
3. Spec §9 "rate bounds per commission model" narrowed to flat
   `commission_rate ≤ 1` — per-model bounds are a business-rule decision.
4. Formula-hypothesis items: 정액 NULL P&L rows, net-basis B.E.P vs gross
   target, `ppl_monthly` air-vs-pay month. **Briefing note:** payment-timing
   lag produces documented phantom ±diff row pairs in PPL 월별 — semantics, not
   data errors; owner must know before reading the reconciliation.
5. Agency-source questions (analysis doc §8): 비용 unit (만원?), 루템 identity,
   product mapping 알부민/PS/PS MAX/마그네슘 → canonical `biz.products`,
   cross-month package deals' `period_month` (interacts with item 4).
6. Agency real import + cross-source cost reconciliation sign-off. NOTE: no
   agency→DB load path exists yet by design (T17 is propose-only) — building
   the load lane is part of this item once adjudicated.
   UPDATE 2026-07-04: the load lane is BUILT (d87f2eb; merged 731866c with
   ADR-002 source-aware views) — the real-data import + reconciliation
   sign-off remains owner-gated.
7. **Provenance footer contradiction (from final review):** spec prose wants
   `source`/`entered_by` on the detail screen; shipped footer is the §4.1
   disclaimer; `biz.slot_pnl` doesn't project those columns. Either extend the
   Task-7 view + SlotPnl + footer, or amend the spec.
   LANDED 2026-07-04: the extend option shipped (e388576) — slot_pnl projects
   source/entered_by and the detail footer renders provenance.

Also: confirm where the canonical agency workbook (`TalkFile_루템 편성 공유.xlsx`,
SHA-256 `7db343a6…39c39`) lives — the Downloads copy disappeared 2026-07-03.

## Accepted-Minor roll-up (final review, cross-cutting seat's triage)

All triaged accept_documented — full 21-item list with reasons in the ledger.
Notable: TRUNCATE fence asymmetry on non-immutable tables (privilege posture
covers), PostgREST max_rows=1000 future truncation, channels name_ko=code
cosmetic seeding, KRW 억-boundary rendering gap (99,995,000–99,999,999 →
"10000만원"), checklist CSV Korean-Excel re-save encoding, planned-slot detail
section titled "결과 (잠정)", AppConfig force-unwrap generic crash messages,
month labels "2026년 01월", empty-state/loading polish.

## Resume protocol (next session, in order)

1. `supabase start` if down (Docker via DMG workaround). Ports: REST 54321,
   DB `postgresql://postgres:postgres@127.0.0.1:54322/postgres`, Studio 54323.
   Users: `user1@evidence-ledger.local` / `user2@…` (`test-password-1/2`,
   LOCAL DEV ONLY). **`supabase db reset` silently wipes auth.users** — re-seed
   via `scripts/seed_users.sh` (posture tests are seeding-independent by design).
2. `scripts/db_test.sh` → 37/37; `scripts/import_test.sh` → 64/64;
   `SIM_DEVICE="iPhone 17 Pro" scripts/ci_local.sh` for the full lane (no plain
   "iPhone 17" device exists on this machine).
3. T14 owner gate (agenda above) — includes the T16 Step 6 acceptance run and
   possibly a formula migration + re-import, then the agency load lane
   (lane BUILT 2026-07-04, d87f2eb — what rides here now is its real-data run).
4. After T14: merge decision for phase1-foundation → main
   (superpowers:finishing-a-development-branch), then Phase 2 planning.
   DONE 2026-07-04, ahead of the full T14 gate: merged at a5fb526 (see UPDATE
   at top). Remaining after T14: Phase 2 planning.

## Environment cautions

- **User-interrupting the main conversation can kill in-flight background
  agents silently** (import fixer died at 18:58 2026-07-03 with complete green
  work in the tree; salvaged by controller after owner approval — check
  `git status` + suites before assuming loss).
- Simulator typing drops characters — use clipboard paste (cmd+v) for
  credentials. xcodebuild test may boot a second simulator instance; shut down
  duplicates before interactive work (`xcrun simctl list devices | grep Booted`).
- The harness action-safety classifier can block stack restarts (shared infra)
  — owner runs `supabase stop && supabase start` or grants inline.
- `.superpowers/` is git-excluded — recover from `git log` + this handoff.
- Real workbook: `~/Desktop/Homes/홈쇼핑분석.xlsx` (year 2026 verified). NEVER
  commit real data (`data/`, `*.xlsx` gitignored).
- Apple Developer enrollment still pending (T16 device install → 7-day free
  provisioning; Simulator path fine).
