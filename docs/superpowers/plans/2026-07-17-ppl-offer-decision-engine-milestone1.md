# PPL Offer Decision Engine — Milestone 1 Dispatch Plan

> **For agentic workers:** use `superpowers:subagent-driven-development` for
> each bounded task, `superpowers:test-driven-development` before production
> changes, and `superpowers:verification-before-completion` before any GO claim.
> Work only in the authorized isolated worktree and prefix git commands with
> `env -u GIT_INDEX_FILE`.

**Status:** Reconciled through the reviewed Tasks 1–5 and product-first backend
slices. Gate D is accepted as `manual_only`, so Task 4 is
`SKIPPED-NOT-APPLICABLE`; the Task 6 synthetic local-acceptance candidate is
green and awaits immutable Operator2 review. Real owner values, runtime policy
activation, managed deployment, physical installation, and publication remain
separately gated below.

**Goal:** Deliver a Korean-first product-selling decision: select a product,
compare real offered home-shopping slots, compare a linked PPL placement or
explicit no-PPL for each slot, and seal one deterministic
`BUY | NEGOTIATE | TEST | SKIP | NEEDS_INFO` package recommendation on the
server. The existing PPL offer engine remains a reusable sub-contract. The
owners' separate decision stays final; the program never buys autonomously.

**Authoritative backend:** Postgres/Supabase owns authorization, immutable
revisions, receipts, calculations, policy, evidence, and decisions. Ordinary
clients use only the closed RPC contract. No client calculates a business
result or writes a PPL table/view directly.

**Milestone client:** one static React/TypeScript/Vite PWA intended for a later
Windows-laptop installation and managed-Supabase connection. The local
candidate caches only static assets and a nonbusiness offline shell; it is not
deployed or physically installed. The retained iOS tree is archived,
unsupported historical reference and receives no new PPL workflow.

**Frozen contract:** `docs/domain/ppl-offer-api-v1.md`, SHA-256
`1c0f4f58632e14243f373c36abb3a78b08807cdd9dccd54eeb3cc8a16d5503a6`.
**Additive contract:** `docs/domain/selling-package-api-v1.md`, SHA-256
`cc4d6d552ae75afca04fd2a5e2bb2e92b26812192b0668408908af60a1cf086d`.
Every dependent backend/PWA task pins both applicable values. A mismatch blocks
dispatch until the changed API and its dependent plans are reviewed together.

**Binding designs:**

- `docs/superpowers/specs/2026-07-17-ppl-offer-decision-engine-design.md`
- `docs/superpowers/specs/2026-07-17-ppl-offer-windows-pwa-design.md`
- `docs/superpowers/specs/2026-07-18-product-first-selling-package-design.md`
- `docs/domain/selling-package-api-v1.md`
- `docs/superpowers/plans/2026-07-18-product-first-selling-package-backend.md`
- ADR-008 through ADR-011 in `DECISIONS.md`

---

## 1. Included and excluded scope

### Included

- at-most-two active-member boundary and owner-only mutation;
- vendor, choice-set, option, offer, deliverable, constraint, scenario,
  evaluation, decision, and booking identities with immutable revisions;
- exact quote/VAT/cost fields and owner-confirmed scenario inputs;
- owner-approved, versioned formula and risk policy;
- deterministic five-action output and separate owner action;
- server-sealed snapshots, hashes, reasons, missing fields, warnings, and
  evidence before display;
- revisioned real HS offers and joint
  `(product, HS offer, PPL offer | no-PPL)` package evaluations;
- one persisted winner plus deterministic ranked alternatives;
- manual PWA entry;
- signed CSV/XLSX only if Gate D selects that branch;
- bounded cursor pagination on every collection; and
- synthetic-only committed tests and examples.

### Excluded

- 라방바, Naver, Nielsen, RACOI, or any provider/network connector;
- public or authenticated scraping, cookie replay, CAPTCHA/paywall bypass;
- AI extraction, PDF, email, image, or KakaoTalk ingestion;
- probability, empirical quantiles, causal-lift, model, or confidence claims;
- general chat, autonomous purchase, and portfolio optimization;
- offline business data, authenticated-response caching, or a local Windows
  database;
- an iOS PPL decision workflow or second PPL product client;
- real business data, owner values, credentials, or provider secrets in git;
- deployment, managed-project mutation, physical-device claims, push, or merge
  without separate authority.

Settled `biz.broadcast_results` remain authoritative outcomes. They are not an
M1 prospective calculator input or historical selector. A later attribution,
baseline, or learning model requires a separate reviewed design and timestamp
protocol.

---

## 2. Authority, data, and commit rules

1. User/owner authority is final. A plan does not grant an owner ruling.
2. Real business data never enters git. Only synthetic fixtures are committed.
3. Every ordinary mutation is an authenticated, fixed-search-path,
   `SECURITY DEFINER` RPC. Direct table writes remain denied.
4. `app` and `decision` remain absent from PostgREST exposed schemas.
5. Every immutable reference writer crosses the shared transaction barrier
   before receiving its persistent observed wall-clock stamp. The clock fails
   closed on regression/stall and never synthesizes a future timestamp.
6. A public seal crosses that barrier before taking its cutoff. Cursor
   continuation keeps the original snapshot and never reacquires the barrier.
7. One reviewed implementation task produces one local commit. Task 3 is split
   into 3A and 3B. Task 5 is split into four sequential commits, 5A–5D.
8. Each commit receives fresh tests, scope/R-DATA inspection, spec review,
   code-quality/executability review, and independent read-only verification
   where required by AGENTS.md.
9. No push or merge occurs in this plan.

---

## 3. Activation gates

### Gates B and C — formula plus risk/action policy

Task 3A may build generic fail-closed infrastructure without owner values.
Task 3B remains blocked until the selected quorum approves one versioned packet
covering formula metric/units, commission, VAT/cost/returns, package allocation,
rounding, break-even, timezone, budgets, downside limits, reserve, manual BUY,
pilot TEST booking, and the complete ordered five-action truth table. Legacy
`two_owner_v1` requires two current owners; the selected one-user product uses
`single_owner_v1` and exactly one current owner through the reviewed owner-
settings draft flow. Neither branch is activated by this plan.

Private values, approval receipts, actor IDs, and activation evidence stay in
the database or gitignored owner evidence. They are never copied into a commit.

### Gate D — initial input format

The effective ruling follows the same closed quorum version. The selected
one-user product has an accepted `manual_only` disposition; legacy
`two_owner_v1` retains its two-distinct-owner compatibility rule:

- `manual_only`: Task 4 ends as `SKIPPED-NOT-APPLICABLE`; no Task-4 production
  file or commit exists.
- `manual_csv_xlsx`: Task 4 may execute only after the fields required by the
  approved formula/scenario contract are frozen and Tasks 1–3 are GO.

An implementer cannot infer the branch from this plan.

### Gate E — provider acquisition

Disabled for M1. No provider URL, file adapter, schedule collector, credential,
or market-data schema is authorized.

---

## 4. Task state and dispatch map

| Task | State | Binding child plan | Local commit boundary |
|---|---|---|---|
| 0 — contract/design | Complete and reconciled | this plan + two designs + API | planning commits already recorded |
| 1 — membership/auth | Reviewed GO at `9a50d8e` | `2026-07-17-ppl-offer-task1-auth.md` | one existing commit; do not rewrite |
| 2 — revisioned domain | Complete at `19f5c4f` | `2026-07-17-ppl-offer-task2-domain.md` | one reviewed local commit |
| 3A — generic engine | Complete at `a93d071`; policy-inert | `2026-07-17-ppl-offer-task3-engine.md` | one reviewed infrastructure commit |
| 3B — formula/policy | Runtime activation blocked on Gates B/C; `single_owner_v1` support is implemented without private values | same Task-3 plan + owner-settings plan | separately authorized private owner action; no activation commit |
| 3P — product-first package | Docs-contract GO; separately routed implementation may remain policy-inert | `2026-07-18-product-first-selling-package-backend.md` | three reviewed local commits |
| 4 — signed import | `SKIPPED-NOT-APPLICABLE` under accepted `manual_only`; production surface absent | `2026-07-17-ppl-offer-task4-import.md` | no Task-4 production commit |
| 5A — web foundation/wire | Reviewed local implementation complete | `2026-07-17-ppl-offer-task5-windows-pwa.md` | reviewed local commits through `6782538` |
| 5B — session/recovery | Reviewed local implementation complete | same Task-5 plan | reviewed local commit `edd148f` |
| 5C — workflow/UI | Reviewed local implementation complete | same Task-5 plan | reviewed local commit `ef4f42a` |
| 5D — PWA/security/CI | Reviewed local implementation complete | same Task-5 plan | reviewed local commit `1716176` |
| 6 — local acceptance | Director synthetic candidate green; immutable Operator2 review pending | `2026-07-17-ppl-offer-task6-acceptance.md` | one local acceptance commit only |

The detailed child plan, not this summary, owns exact DDL, test bodies, files,
wire decoders, and implementation commands.

### 2026-07-18 reconciliation checkpoint

- Task 2 is durably complete at
  `19f5c4ff24e95ef3768bbf0fb242b2de4d43f33c`; Task 3A is durably complete at
  `a93d07196dd8622d753cdd5f8617af7df29eb1cf` and remains fail-closed without
  separately authorized owner policy approval and activation.
- The recorded backend checkpoint is DB `433 passed`, import `126 passed`,
  unit `91 passed`, project smoke `OK`, and clean architecture and operations
  anchor checks. These are the checkpoint results; the cumulative independent
  review reruns the full suites against the submitted truth-sync head.
- The frozen API SHA-256 remains
  `1c0f4f58632e14243f373c36abb3a78b08807cdd9dccd54eeb3cc8a16d5503a6`.
  The independently reviewed additive API SHA-256 is
  `cc4d6d552ae75afca04fd2a5e2bb2e92b26812192b0668408908af60a1cf086d`.
  The exact Task-3A range
  `e1c74d683ead132eb3e98e230195c47c7b18c7d1..a93d07196dd8622d753cdd5f8617af7df29eb1cf`
  contains 12 paths, with clean diff and staged scope at the checkpoint.
- Task 3B remains blocked on Gates B/C and Task 4 remains blocked on Gate D.
  Task 5A's lockfile, local dependency graph, and additive contract are accepted;
  its narrowed two-adapter work is ready for a separate implementation route.

---

## 5. Task 0 — design and execution base

Completed planning history:

- `b9547db` — bind the PPL offer decision-engine slice;
- `35f0b8e` — approve the Windows-PWA client pivot;
- `b2081e5` — reconcile API/cutoff and backend Tasks 1–4;
- the reviewed PWA-plan reconciliation commit updates ADR-010, this master,
  Task 5, Task 6, README/manual/architecture/operations, and the client-specific
  parts of the design and roadmap.

Task 0 authorizes no production SQL, Python, web code, deployment, provider, or
real-data action.

---

## 6. Task 1 — active membership boundary

Reviewed implementation commit: `9a50d8e`.

Do not rewrite it while implementing later tasks. Its active-member/viewer/
owner/nonmember behavior, view bypass closure, trusted importer split, and
existing iOS behavior remain regression requirements for every later task.

---

## 7. Task 2 — revisioned domain and exact write path

Execute only
`docs/superpowers/plans/2026-07-17-ppl-offer-task2-domain.md`.

Required result:

- ten immutable `biz` domain tables and three security-invoker head views;
- private actor-scoped success receipts and persistent reference watermark;
- five owner command RPCs plus recovery/reference reads;
- server-stamped reference timestamps and global-first writer order;
- exact frozen errors, limits, decimal/ID rules, keyset cursors, and lowest-ID
  program/channel tie-break;
- positive internal/agency source classification without arithmetic change;
- RLS/grant/direct-write/view-bypass and writer-inventory tests; and
- no formula, risk, import, client, provider, seed, or real-data activation.

Run the child plan's RED/GREEN sequence against per-test scratch databases.
Before commit, run the focused Task-2 tests, full DB/import suites, project
smoke, privacy/scope checks, and independent review. Stage only the child plan's
named implementation/truth paths and commit once.

---

## 8. Task 3 — deterministic engine

Execute only
`docs/superpowers/plans/2026-07-17-ppl-offer-task3-engine.md`.

### 3A — authorized generic infrastructure after Task 2 GO

Build versioned schemas, validations, generic calculator/action interpreter,
sealed snapshots/evidence, read presentations, lifecycle commands, lock/cutoff
proofs, and the complete synthetic five-action baseline. Include allowed BUY
full-booking success and late-failure atomic rollback.

Exclude the formula document, owner values, approval receipts, live policy
configuration, and activation. One reviewed local infrastructure commit only.

### 3B — blocked owner-policy work

Do not create the formula document or perform any policy approval/activation
until Gates B/C authorize it. When authorized, keep the public formula document
symbolic/synthetic, keep values/receipts private, verify both distinct owners,
and synchronize the manual in a separate reviewed truth commit after the
operation. Do not infer GO from table/document existence.

---

## 9. Task 4 — conditional signed CSV/XLSX lane

Execute only
`docs/superpowers/plans/2026-07-17-ppl-offer-task4-import.md` after an effective
Gate-D `manual_csv_xlsx` ruling. The fixed 59-column contract, signed review,
exact program/channel mapping, full scenario coverage, global-first transaction
order, evidence, atomic rollback, concurrency, and R-DATA rules are binding.

Under `manual_only`, record the skip and prove the production import surface is
absent; create no Task-4 commit.

---

## 10. Task 5 — Windows PWA, four reviewed slices

Execute only
`docs/superpowers/plans/2026-07-17-ppl-offer-task5-windows-pwa.md`.

- **5A:** exact Node 22.12+ stack, lockfile, environment validation, branded
  wire primitives, strict decoders, and literal eight-read/eight-command RPC
  adapter. No direct `.from()` PPL access.
- **5B:** session-storage auth, capability gate, synchronous business-state
  clearing, actor-scoped metadata-only recovery, same-UUID memory-only retry,
  and body-lost retirement.
- **5C:** bounded Korean workflow, immutable-snapshot pagination, exact server
  presentation, separate calculation/owner-decision surfaces, and keyboard/
  assistive accessibility.
- **5D:** manifest/icons, manual generated-asset service worker, network-first
  navigation, static-only cache, offline fail-closed behavior, CSP/privacy
  scans, production preview, Playwright, and CI.

Each slice used TDD and independent review before the next.
No path under `ios/` may change. No host, deployment, managed Auth change, user
provisioning, or physical Windows claim is part of Task 5.

---

## 11. Task 6 — local milestone acceptance

Execute only
`docs/superpowers/plans/2026-07-17-ppl-offer-task6-acceptance.md`.

Task 6 extracts the ten golden API fixtures, proves scratch-DB end-to-end and
Gate-D branch behavior, proves DB-to-web strict-decoder parity, runs all web/
database/import/governance gates, inspects cache/privacy artifacts, and
synchronizes truthful documentation. It contains no Swift bridge, Xcode,
simulator, or iOS mutation.

Task 6 may award **local implementation GO** only. Manual status remains
`[개발 중]` or `[로컬 검증 완료·활성화 전]`, never `[사용 가능]`.
The current candidate has completed the synthetic local gates and remains
subject to immutable non-author Operator2 review.

---

## 12. Separate owner-authorized activation task

Activation is not a step in this plan. It requires a new explicit owner packet
to:

1. choose the HTTPS static host and exact production origin;
2. deploy the reviewed build and configure response security headers;
3. disable managed self-signup and anonymous auth and set redirect allowlists;
4. provision/verify exactly one approved managed owner account and one
   persistent session;
5. run managed-project owner/viewer/nonmember tests using synthetic or approved
   data;
6. install/relaunch/update/logout the deployed PWA in physical Edge on the
   Windows laptop; and
7. approve rollback, backup, monitoring, and support procedures.

Local GO does not authorize any item above.

---

## 13. Common verification boundary

Every task records exact commands/output in the gitignored progress ledger.
Use the worktree's configured interpreter; if `.venv` is absent, the currently
verified root interpreter may run the same repository command from this
worktree.

Minimum closeout, extended by each child plan:

```bash
PYTHONDONTWRITEBYTECODE=1 \
  /Users/hyungkoookkim/evidence-ledger/.venv/bin/python scripts/ci_smoke.py
env -u GIT_INDEX_FILE git diff --check
env -u GIT_INDEX_FILE git status --short --branch
env -u GIT_INDEX_FILE git diff --cached --name-status
```

For implementation tasks also run the exact focused suite, full affected
suites, RLS/grant or web privacy gates, and a fresh independent review of the
actual diff. Inspect staged scope for `data/`, `*.xlsx`, credentials, owner
values, provider URLs, generated browser artifacts, and unrelated WIP before
every commit.

Stop at the first unmet owner gate, failed independent review, contract-hash
mismatch, default-database/managed-project side effect, or scope expansion.
