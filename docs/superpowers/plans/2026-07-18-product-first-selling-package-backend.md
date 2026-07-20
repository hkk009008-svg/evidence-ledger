# Product-First Selling Package Backend Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> `superpowers:subagent-driven-development` (recommended) or
> `superpowers:executing-plans` to implement this plan task-by-task. Steps use
> checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add the smallest server-owned contract that jointly evaluates one
selected product, real HS offers, and linked PPL/no-PPL alternatives and seals
one evidence-backed recommendation.

**Architecture:** Keep `ppl-offer-api-v1` and its current security/revision
machinery intact. Add immutable selling-case and HS-offer revisions in `biz`,
package scenarios/evaluations in private `decision`, and a stable RPC-only
`selling-package-api-v1` projection. The Windows PWA consumes the new adapter
beside the namespaced PPL adapter and performs no economics.

**Tech Stack:** PostgreSQL/Supabase migrations, Python/pytest DB tests,
PostgREST JSONB RPCs, React/TypeScript/Vite in the later Task-5 handoff.

**Contract pins:** `ppl-offer-api-v1`
`1c0f4f58632e14243f373c36abb3a78b08807cdd9dccd54eeb3cc8a16d5503a6`;
`selling-package-api-v1`
`cc4d6d552ae75afca04fd2a5e2bb2e92b26812192b0668408908af60a1cf086d`.

## Global Constraints

- Synthetic fixtures only; no workbook rows, owner values, credentials, or
  real offer amounts enter git.
- Preserve active-member/owner checks, RLS/grants, command receipts/replay,
  immutable revisions, shared reference clock, snapshot cutoff/hash, and
  evidence chain.
- `ppl-offer-api-v1` remains byte-for-byte unchanged.
- A contract hash mismatch blocks the task; no worker repairs it by editing a
  frozen contract and implementation together.
- No probability, quantile, causal-lift, autonomous purchase, provider, or
  client-side formula path.
- Gates B/C still own formula, rounding, risk, budget, and action values. Gate
  D still owns optional file import.
- Each task produces one local commit and receives a distinct non-author
  Operator review. No push, merge, deployment, or managed database effect.

---

## File structure

| Path | Responsibility |
|---|---|
| `supabase/migrations/20260718000100_selling_package_domain.sql` | selling-case/HS identities, revisions, links, receipts-backed owner commands |
| `supabase/migrations/20260718000200_selling_package_evaluation.sql` | manual package scenarios, sealed joint batches/items/winner, reads/evidence/history |
| `db/tests/test_selling_package_domain.py` | immutable domain, scope, replay, owner/member fences |
| `db/tests/test_selling_package_evaluation.py` | candidate enumeration, no-PPL, arithmetic binding, rank/winner/fail-closed behavior |
| `db/tests/test_selling_package_api.py` | exact v1 JSON shapes, pagination, evidence and history |
| `db/tests/test_selling_package_security.py` | grants/RLS/direct-write and sibling-surface checks |
| `scripts/measure_selling_package_decision.py` | persisted synthetic snapshot/result measurement; no formula selection |
| `tests/unit/test_measure_selling_package_decision.py` | measurement source/query and redaction pins |

## Task 1: Immutable selling case, HS offer, and PPL link domain

**Files:**

- Create: `supabase/migrations/20260718000100_selling_package_domain.sql`
- Create: `db/tests/test_selling_package_domain.py`
- Create: `db/tests/test_selling_package_security.py`
- Modify: `db/tests/test_rls_grants.py`

**Interfaces:**

- Consumes: `app.require_active_owner()`, command receipt/replay helpers,
  `app.ppl_reference_clock`, canonical `biz.products`, `biz.channels`, current
  PPL offer/deliverable revisions.
- Produces: `biz.create_selling_case(jsonb)`,
  `biz.revise_selling_case(jsonb)`, `biz.record_hs_offer_revision(jsonb)`,
  `biz.record_selling_package_candidate_links(jsonb)` and immutable current-head
  selectors used by Task 2.

- [ ] **Step 1: Write failing domain and security tests**

  Add synthetic tests named:

  ```text
  test_selling_case_create_replay_and_changed_payload_conflict
  test_selling_case_revision_requires_current_expected_head
  test_hs_offer_revision_is_complete_and_immutable
  test_noncanonical_hs_money_and_nullable_commission_tuple_fail_closed
  test_hs_offer_rejects_cross_product_or_cross_case_scope
  test_candidate_links_require_current_matching_ppl_scope
  test_server_not_client_owns_no_ppl_candidate
  test_nonowner_commands_fail_before_payload_cast
  test_direct_table_writes_and_private_schema_reads_are_denied
  ```

  Each success assertion must compare the complete returned JSON object. Each
  failure must assert the fixed public error code and confirm that no identity,
  revision, link, receipt, or evidence row was written.

- [ ] **Step 2: Run the red tests**

  Run:

  ```bash
  env -u GIT_INDEX_FILE .venv/bin/python -m pytest \
    db/tests/test_selling_package_domain.py \
    db/tests/test_selling_package_security.py -q
  ```

  Expected: collection succeeds and tests fail because the four RPCs and new
  tables do not exist. A connection or fixture error is not acceptable red.

- [ ] **Step 3: Implement the immutable domain and commands**

  Create stable identity/revision tables for:

  ```text
  biz.selling_cases
  biz.selling_case_revisions
  biz.hs_offers
  biz.hs_offer_revisions
  biz.selling_package_link_sets
  biz.selling_package_candidate_links
  ```

  Use the existing identity lock, contiguous revision, expected-head, actor
  receipt, monotonic timestamp, exact-json-key, owner-first authorization, and
  security-invoker head-view patterns. `hs_offer_revisions` stores every field
  in Selling Package API v1 section 5. A link resolves only current revisions
  for the same product/case and stores sorted unique deliverable IDs. There is
  no persisted client-authored no-PPL link.

  Public function signatures are exactly:

  ```sql
  create function biz.create_selling_case(p_command jsonb) returns jsonb;
  create function biz.revise_selling_case(p_command jsonb) returns jsonb;
  create function biz.record_hs_offer_revision(p_command jsonb) returns jsonb;
  create function biz.record_selling_package_candidate_links(p_command jsonb) returns jsonb;
  ```

  Revoke all table writes and private helper execution from `anon` and
  `authenticated`; grant execute on only the four wrappers to `authenticated`.

- [ ] **Step 4: Verify domain and sibling fences**

  Run:

  ```bash
  env -u GIT_INDEX_FILE .venv/bin/python -m pytest \
    db/tests/test_selling_package_domain.py \
    db/tests/test_selling_package_security.py \
    db/tests/test_membership_boundary.py \
    db/tests/test_rls_grants.py -q
  env -u GIT_INDEX_FILE git diff --check
  ```

  Expected: all focused tests pass; no direct table mutation or ungranted
  helper becomes reachable.

- [ ] **Step 5: Commit Task 1**

  ```bash
  env -u GIT_INDEX_FILE git add \
    supabase/migrations/20260718000100_selling_package_domain.sql \
    db/tests/test_selling_package_domain.py \
    db/tests/test_selling_package_security.py \
    db/tests/test_rls_grants.py
  env -u GIT_INDEX_FILE git commit -m "feat(decision): add selling package offer domain"
  ```

## Task 2: Joint scenarios, deterministic ranking, and sealed winner

**Files:**

- Create: `supabase/migrations/20260718000200_selling_package_evaluation.sql`
- Create: `db/tests/test_selling_package_evaluation.py`
- Create: `scripts/measure_selling_package_decision.py`
- Create: `tests/unit/test_measure_selling_package_decision.py`
- Modify: `db/tests/test_selling_package_security.py`

**Interfaces:**

- Consumes: Task-1 current revisions/links, existing approved formula/risk pair,
  PPL money/deliverable/constraint revisions, shared cutoff and evidence
  helpers.
- Produces: `biz.record_selling_package_manual_scenarios(jsonb)`,
  `biz.seal_selling_package_evaluation(jsonb)`, persisted immutable batch/item/
  winner rows, and a measurement script that reads persisted results only.

- [ ] **Step 1: Write failing calculation and sealing tests**

  Add synthetic tests named:

  ```text
  test_policy_inactive_creates_no_package_batch
  test_each_current_hs_offer_gets_exactly_one_no_ppl_candidate
  test_cross_vendor_ppl_links_generate_independent_joint_candidates
  test_withdrawn_expired_stale_and_out_of_window_revisions_are_excluded
  test_hard_fail_precedes_economics_and_unknown_yields_needs_info
  test_joint_calculation_binds_hs_and_ppl_costs_once
  test_null_economic_operand_yields_needs_info_not_partial_rank
  test_rank_and_winner_use_persisted_deterministic_tie_break
  test_package_owner_decision_records_intent_without_booking_or_spend
  test_no_actionable_candidate_persists_null_winner
  test_probability_and_quantile_outputs_are_absent
  test_future_revision_does_not_change_old_sealed_batch
  ```

  Pin one golden snapshot text and SHA-256 under the existing
  `pg-jsonb-text-v1` contract. Synthetic candidate values must make the PPL
  winner, no-PPL winner, fixed action/base/downside/cost/ID tie-break, and null
  ordering each observable in separate tests. Numeric JSON, exponent strings,
  `NaN`/infinity-like strings, negative zero, or a required null commission
  operand must never reach partial arithmetic. The owner-decision test asserts
  only the intent row and receipt are added: `biz.ppl_bookings` and every
  spend/effect surface remain unchanged.

- [ ] **Step 2: Run the red tests**

  ```bash
  env -u GIT_INDEX_FILE .venv/bin/python -m pytest \
    db/tests/test_selling_package_evaluation.py -q
  ```

  Expected: tests fail only because package scenario/evaluation surfaces are
  absent.

- [ ] **Step 3: Implement private scenario/evaluation state and wrappers**

  Add append-only private tables:

  ```text
  decision.selling_package_scenario_sets
  decision.selling_package_scenario_baselines
  decision.selling_package_scenario_values
  decision.selling_package_evaluation_batches
  decision.selling_package_evaluations
  decision.selling_package_evaluation_evidence
  ```

  Add `biz.selling_package_owner_decisions` as append-only member-readable
  outcome intent. Public function signatures are exactly:

  ```sql
  create function biz.record_selling_package_manual_scenarios(p_command jsonb) returns jsonb;
  create function biz.seal_selling_package_evaluation(p_command jsonb) returns jsonb;
  create function biz.record_selling_package_owner_decision(p_command jsonb) returns jsonb;
  ```

  The seal accepts no client cutoff, policy selector, action, score, rank, or
  winner. It generates current compatible tuples plus server-owned no-PPL,
  calculates every tuple under the active owner formula/risk pair, persists the
  contract's fixed action/base-profit/downside-profit/cost/time/ID tie-break
  keys, and marks exactly one winner or null. Null economic operands produce a
  fail-closed missing-information result and never partial arithmetic. Reuse
  existing formula/risk primitives; do not copy private policy values into SQL.
  `record_selling_package_owner_decision` appends intent only and has no branch,
  grant, or helper that inserts a booking or initiates spend.

- [ ] **Step 4: Add the persisted-result measurement instrument**

  `scripts/measure_selling_package_decision.py` accepts a database URL plus one
  synthetic evaluation batch ID and outputs only IDs, action/rank fields,
  snapshot hash, and consistency checks. It must not accept or calculate
  scenario inputs, choose a formula, select an action, or print source payloads.

  Unit tests statically pin its query sources to the immutable batch/item
  tables and verify credential/value redaction.

- [ ] **Step 5: Verify Task 2**

  ```bash
  env -u GIT_INDEX_FILE .venv/bin/python -m pytest \
    db/tests/test_selling_package_evaluation.py \
    db/tests/test_selling_package_security.py -q
  env -u GIT_INDEX_FILE .venv/bin/python -m pytest \
    tests/unit/test_measure_selling_package_decision.py -q
  env -u GIT_INDEX_FILE git diff --check
  ```

  Expected: focused DB and unit suites pass; the old PPL frozen API hash is
  unchanged.

- [ ] **Step 6: Commit Task 2**

  ```bash
  env -u GIT_INDEX_FILE git add \
    supabase/migrations/20260718000200_selling_package_evaluation.sql \
    db/tests/test_selling_package_evaluation.py \
    db/tests/test_selling_package_security.py \
    scripts/measure_selling_package_decision.py \
    tests/unit/test_measure_selling_package_decision.py
  env -u GIT_INDEX_FILE git commit -m "feat(decision): seal joint selling package winner"
  ```

## Task 3: Stable recommendation, evidence, and history RPCs

**Files:**

- Create: `db/tests/test_selling_package_api.py`
- Modify: `supabase/migrations/20260718000200_selling_package_evaluation.sql`
- Modify: `db/tests/test_selling_package_security.py`
- Modify: `ARCHITECTURE.md`

**Interfaces:**

- Consumes: Task-2 immutable batches/items/evidence and Task-1 revisions.
- Produces: the nine exact read RPCs in `selling-package-api-v1`.

- [ ] **Step 1: Write failing exact-shape API tests**

  Assert the complete keys, nullability, sort order, cursor filter binding,
  stale state, winner binding, evidence sections, included/excluded reasons,
  command recovery, and revision history for all nine read RPCs. Add explicit
  failures for extra
  keys, cross-member access, cursor reuse across filters, mutable-view reads,
  historical-shadow influence on rank, and a recommendation item that does not
  match its persisted evidence.

- [ ] **Step 2: Implement the nine stable reads**

  Add exactly:

  ```sql
  create function biz.get_selling_package_capabilities() returns jsonb;
  create function biz.get_selling_package_command_result(p_request jsonb) returns jsonb;
  create function biz.list_selling_products(p_request jsonb) returns jsonb;
  create function biz.list_selling_case_cards(p_request jsonb) returns jsonb;
  create function biz.list_hs_offer_cards(p_request jsonb) returns jsonb;
  create function biz.get_selling_package_scenario_requirements(p_request jsonb) returns jsonb;
  create function biz.get_selling_package_recommendation(p_request jsonb) returns jsonb;
  create function biz.get_selling_package_evidence(p_request jsonb) returns jsonb;
  create function biz.get_selling_package_revision_history(p_request jsonb) returns jsonb;
  ```

  All reads require active membership, use immutable/package-owned sources, and
  return fixed projections from Selling Package API v1. Command recovery is
  actor-scoped, takes the matching advisory lock, and returns only an applied
  stored envelope or confirmed absence for the closed seven-command inventory.
  Do not select from
  `biz.slot_pnl` or `biz.ppl_monthly`. `historical_shadow` may be empty in M1
  and can never feed calculation/rank columns.

- [ ] **Step 3: Run focused and cumulative verification**

  ```bash
  env -u GIT_INDEX_FILE .venv/bin/python -m pytest \
    db/tests/test_selling_package_api.py \
    db/tests/test_selling_package_domain.py \
    db/tests/test_selling_package_evaluation.py \
    db/tests/test_selling_package_security.py -q
  env -u GIT_INDEX_FILE .venv/bin/python scripts/ci_smoke.py
  env -u GIT_INDEX_FILE git diff --check
  ```

  Expected: all new surfaces pass, project smoke is OK, and the architecture
  update cites the commands that prove every changed inventory count.

- [ ] **Step 4: Commit Task 3**

  ```bash
  env -u GIT_INDEX_FILE git add \
    supabase/migrations/20260718000200_selling_package_evaluation.sql \
    db/tests/test_selling_package_api.py \
    db/tests/test_selling_package_security.py \
    ARCHITECTURE.md
  env -u GIT_INDEX_FILE git commit -m "feat(api): expose sealed selling package recommendation"
  ```

## Task 4: Independent review and Windows handoff

- [ ] Submit each exact commit range to a distinct non-author Operator model.
- [ ] Require GO on actual SQL/tests, not this plan or a green gate banner.
- [ ] After cumulative backend GO, update Task 5A so product-neutral primitives,
  environment validation, and toolchain land first; then implement separate
  closed `ppl-api.ts` and `selling-package-api.ts` adapters against their
  frozen hashes.
- [ ] Keep the four Windows workspaces and every calculation/rank/evidence fact
  backend-sealed.

## Accuracy follow-on, not an M1 activation shortcut

After the manual-scenario product works, create a separate reviewed plan for
explicit PPL/no-PPL exposure, verified delivery/final cost, settled result
revisions, stable source-version reconciliation, and settled-only comparable
features. Until that range is accepted, `historical_shadow` stays empty or
descriptive and cannot alter the M1 recommendation.
