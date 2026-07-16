# PPL Offer Decision Engine — Milestone 1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: use
> `superpowers:subagent-driven-development` to execute this plan task by task.
> Use `superpowers:test-driven-development` for every production change and
> `superpowers:verification-before-completion` before any completion claim.
> Start with `superpowers:using-git-worktrees`.

**Goal:** Ship a useful, Korean-first PPL offer comparison workflow using only
owner-confirmed offer terms and manual downside/base/upside scenarios. Owners can
create a choice set and, only if Gate D selects `manual_csv_xlsx`, import one;
they can revise offers, seal a deterministic comparison, and record the final
decision without any external provider, AI, or probability claim.

**Architecture:** Stable identities plus immutable revisions live in `biz`;
formula/risk/scenario/evaluation records live in a non-exposed `decision`
schema; `trust.evidence` seals imports and evaluations; authenticated owner-only
`biz.*` RPCs are the only client write path; security-invoker views serve
`biz`-only heads, while explicit member-checking read RPCs present private
`decision` records to a thin SwiftUI client. All calculation and action rules
execute in Postgres before the result is persisted and displayed.

**Tech Stack:** Supabase/Postgres migrations, pgcrypto, Python 3.14 with
psycopg/openpyxl, pytest, SwiftUI iOS 17+, supabase-swift, XcodeGen.

**Roadmap:**
`docs/superpowers/plans/2026-07-17-ppl-offer-decision-engine-roadmap.md`

**Dispatch gate:** This is the milestone master plan. **Only Task 0 is directly
executable from this file.** Tasks 1–6 are bounded specifications, not permission
for a fresh implementer to invent SQL/JSON/Swift details. Task 0 must first land
the frozen API/domain contract and six reviewed code-level child plans containing
exact DDL, function bodies/payloads, failing test bodies with expected failures,
implementation snippets, commands, and commit boundaries. Production dispatch
starts only after those artifacts pass spec and executability review.

**Analysis base:** `origin/main@36f55063a2d87312810e82db624b837289a4a382`
as observed 2026-07-17. At execution, fetch and use the then-current remote
head. The local checkout was three commits behind during analysis and is not an
authorized implementation base.

---

## Scope

### Included

- active two-member authorization boundary;
- one `direct_sales` choice set representing one vendor proposal and comparing
  every option in that proposal;
- immutable choice-set and offer revisions;
- one-to-many deliverables per offer/package;
- owner-confirmed inventory, timing, regulatory, promotion-overlap, operational,
  and measurement hard-constraint facts;
- explicit quote/VAT/cost fields;
- versioned, two-owner-approved formula and risk policy;
- owner-confirmed downside/base/upside scenarios;
- deterministic `BUY | NEGOTIATE | TEST | SKIP | NEEDS_INFO` posture;
- sealed evaluation snapshot before display;
- separate append-only owner decision and booking record;
- manual SwiftUI entry, plus signed CSV/XLSX import only when Gate D selects
  `manual_csv_xlsx`;
- Korean comparison/evidence UI; and
- synthetic-only committed tests and measurement examples.

### Excluded

- 라방바, Naver, Nielsen, RACOI, or any network connector;
- public or authenticated scraping;
- probability-of-profit, empirical quantiles, model distributions, or ML;
- retrospective recommendation artifacts in the dormant worktree;
- delivery/outcome attribution and causal lift claims;
- PDF/email/image/KakaoTalk extraction;
- LLM calculation, general chat, and portfolio optimization; and
- a second web/PWA write client.

## Global constraints

- Prefix git commands with `env -u GIT_INDEX_FILE`.
- Never commit real workbooks, quotes, screenshots, rates, budgets, loss limits,
  owner identifiers, or results. Real artifacts stay under gitignored `data/`
  or approved private storage.
- Never edit an applied migration; choose the next free timestamps if another
  lane lands migrations first.
- Every authenticated mutation is a fixed-search-path `SECURITY DEFINER` RPC,
  stamps `auth.uid()`/owner identity server-side, revokes `PUBLIC`, and grants
  only the intended signature to `authenticated`.
- Direct table writes by clients remain denied.
- Every new table/view/RPC gets member, non-member, anonymous, owner, and direct-
  write tests appropriate to its surface.
- Derived money is Postgres-owned. Swift and Python may display or transport
  results but may not independently reproduce business action rules.
- One independently authorized production slice equals one focused commit,
  followed by spec review, code-quality review, tests, and an independent
  read-only Codex verdict for auth, money, trust, or task GO. Task 3 is the
  explicit exception to a one-commit-per-number rule: Task 3A and Task 3B have
  separate authority and commit boundaries below.
- No push occurs without recorded GO and a separate owner authorization.

## Activation gates

Tasks 1 and 2 may build fail-closed infrastructure. After both have independent
spec and executability GO, Task 3A may build and locally commit only generic,
fail-closed policy/evaluation infrastructure. Task 3A contains no formula
document, private owner values, approval receipts, or live policy activation.
Task 3B remains blocked before formula documentation, private policy
configuration, two-owner approval, and live formula/risk activation until both
active owners have ruled on the following packet in one sitting:

1. Target metric: approve `incremental_settled_contribution` or name a precise
   replacement.
2. Commission rules: define the marginal contribution rate or per-settled-unit
   contribution for each supported commission model, plus decimal scale,
   rounding mode (`half_up | half_even | truncate`) and rounding point
   (`per_line | final_only`) before final KRW rounding.
3. Cost treatment: returns, cancellations, fixed fees, vendor/agency/production
   fees, set cost, stockouts, VAT, and package allocation.
4. Break-even: settled-sales denominator, settled-units denominator, or both.
5. Risk: downside limit, choice-set/monthly budget, experimental budget, risk
   reserve, whether manual scenarios can ever yield `BUY`, and whether an
   owner-approved `TEST` creates a constrained pilot booking. Choose the
   business timezone; M1 charges the full commitment to the `booked_at` calendar
   month, even when package deliverables span air months.
6. Action truth table: exact meanings of `BUY`, `NEGOTIATE`, `TEST`, `SKIP`, and
   `NEEDS_INFO` under manual evidence.
7. Initial formats: choose `manual_only` or `manual_csv_xlsx`. Two distinct
   current active owners must record the same ruling digest/status before the
   capability response makes either outcome effective; an implementer cannot
   choose it.

Record policy in symbolic committed docs and versioned database rows. Sensitive
values and representative real examples remain out of git. If a ruling is
missing, the engine must return `NEEDS_INFO`/policy-not-active, not a guessed
answer.

## Versioned API and command contract

Task 0 freezes the complete contract in
`docs/domain/ppl-offer-api-v1.md` before backend and iOS tasks split. All DB and
Swift contract tests refer to that document's golden request/response examples.

### Common command envelope

Every mutating RPC accepts exactly:

```json
{
  "schema_version": 1,
  "request_id": "lowercase-uuid",
  "expected_head_id": null,
  "body": {}
}
```

- `expected_head_id` is required for revision/decision commands and `null` only
  for create commands.
- Server-owned actor, timestamps, revision numbers, hashes, cutoff, action, and
  status keys are forbidden, not silently ignored.
- Unknown keys at every nesting level return a stable `PPL_UNKNOWN_FIELD` error.
- All mutation errors use documented stable codes beginning `PPL_`; constraint
  names and raw SQL are not the client contract.

The minimum stable error set is `PPL_SCHEMA_UNSUPPORTED`, `PPL_NOT_MEMBER`,
`PPL_NOT_OWNER`, `PPL_UNKNOWN_FIELD`, `PPL_FORBIDDEN_FIELD`,
`PPL_IDEMPOTENCY_CONFLICT`, `PPL_STALE_HEAD`, `PPL_STALE_EVALUATION`,
`PPL_POLICY_INACTIVE`, `PPL_INVALID_VAT`, `PPL_INVALID_SCENARIO`,
`PPL_MISSING_INFO`, `PPL_HARD_CONSTRAINT`, and `PPL_BUDGET_EXCEEDED`.
`PPL_PAYLOAD_LIMIT` is returned when a domain or page cardinality cap is
exceeded.

Every successful mutation returns:

```json
{
  "schema_version": 1,
  "request_id": "same-uuid",
  "replayed": false,
  "data": {},
  "warnings": [{"code": "PPL_WARNING_CODE", "field": null, "message_ko": "..."}]
}
```

The server serializes `(auth.uid(), operation, request_id)` and stores
`payload_sha256 = sha256(convert_to(request_jsonb::text,'UTF8'))` plus hash
contract version `pg-jsonb-text-v1` and the complete success envelope in an
append-only command receipt. This is semantic JSONB identity: whitespace and
object-key order do not matter, while array order and values do. Identical retry
returns that response with `replayed=true`; reuse of the UUID with different
canonical JSONB semantics returns `PPL_IDEMPOTENCY_CONFLICT`. A failure does not
create a success receipt. Pin the canonical text and digest with DB golden tests.

### Scalar and list encoding

- IDs are JSON integers within signed 64-bit range.
- Money and rates are strings matching
  `^-?(0|[1-9][0-9]*)(\.[0-9]+)?$`; exponent notation, leading plus, leading
  zeros, `-0`, NaN, and infinity are forbidden. Money fields use zero fractional
  digits after server rounding.
- Timestamps are RFC 3339 UTC strings with `Z`; dates are `YYYY-MM-DD`.
- Absence is JSON `null`, never an empty string or magic zero.
- Action types are distinct: `manual_policy_action` is the calculated five-state
  value; `owner_action` is a separate owner event.
- List requests use `{"schema_version":1,"limit":1..50,"after":null|string}`.
  The server owns an opaque cursor and orders by `created_at DESC, id DESC`.
  Responses contain `items` and `next_cursor`.

### Read surfaces

The version-1 read allowlist is:

```text
biz.get_ppl_decision_capabilities()    -> jsonb
biz.get_ppl_command_result(jsonb)      -> jsonb
biz.list_ppl_reference_data(jsonb)     -> jsonb
biz.get_ppl_scenario_requirements(jsonb) -> jsonb
biz.list_ppl_choice_set_cards(jsonb)   -> jsonb
biz.get_ppl_offer_comparison(jsonb)    -> jsonb
biz.get_ppl_offer_evidence(jsonb)      -> jsonb
biz.get_ppl_revision_history(jsonb)    -> jsonb
```

`get_ppl_decision_capabilities` returns `schema_version`, `feature_status`,
member role, `can_read`, `can_mutate`, and `can_approve_policy`. Reference-data
requests select one fixed kind (`product | eligible_slot | vendor | channel |
tv_show`) and return only IDs plus owner-visible labels/current revision;
implementation uses a static `CASE`, never dynamic SQL. Manual program entry may
use `KEEP_RAW` only after an owner checks an explicit box and supplies a reason.
History, scenario-requirement, comparison, and evidence requests all use the
bounded cursor envelope; no nested unpaged collection is returned. Scenario
requirements return the active formula version and, per target, required
metric/unit, rule ID, scale, rounding mode, rounding point, and whether input is
currently allowed; Swift never guesses a unit or rounding contract.

`get_ppl_command_result` accepts operation plus request UUID, acquires the same
actor/operation/request lock as mutations, and returns either the stored success
envelope or `confirmed_absent`; it can never reveal another actor's receipt.

V1 domain caps are 50 options per choice set, 20 targets per choice-set revision,
and 20 deliverables per offer revision; constraint codes are from the fixed
allowlist. Commands exceeding a cap return `PPL_PAYLOAD_LIMIT`. Read pages remain
limited to 50 and expose large evidence/history collections by section/cursor.

---

## Task 0: Bind the product amendment and execution base

**Files:**

- Create: `docs/superpowers/specs/2026-07-17-ppl-offer-decision-engine-design.md`
- Create: `docs/domain/ppl-offer-api-v1.md`
- Create: `docs/superpowers/plans/2026-07-17-ppl-offer-task1-auth.md`
- Create: `docs/superpowers/plans/2026-07-17-ppl-offer-task2-domain.md`
- Create: `docs/superpowers/plans/2026-07-17-ppl-offer-task3-engine.md`
- Create: `docs/superpowers/plans/2026-07-17-ppl-offer-task4-import.md`
- Create: `docs/superpowers/plans/2026-07-17-ppl-offer-task5-ios.md`
- Create: `docs/superpowers/plans/2026-07-17-ppl-offer-task6-acceptance.md`
- Modify: `DECISIONS.md`
- Modify: `README.md`
- Modify: `docs/MANUAL.md`
- Modify: `ARCHITECTURE.md`
- Modify: this plan's task checkboxes only as work completes

### Step 1: Create an isolated current-base worktree

- [x] Run `env -u GIT_INDEX_FILE git fetch origin`.
- [x] Confirm the shared checkout's unrelated `.vscode/` remains untouched.
- [x] Reconcile the two plan files with current `origin/main`. Because they were
      untracked when authored, execution requires either an owner-authorized
      docs-only planning commit or an explicit two-file transplant into the new
      branch; a worktree from `origin/main` alone will not contain them.
- [x] Detect whether the executor is already isolated. Prefer the platform's
      native worktree mechanism. For manual fallback, use a project-local
      `.worktrees/` only after adding it to `.gitignore` in an explicit prep
      commit; never create an unignored worktree directory.
- [x] Create branch `codex/ppl-offer-decision-m1` from the reconciled current
      remote plus planning artifact.
- [x] Bootstrap Python in the isolated tree. Reuse the root checkout's `.venv`
      only if its interpreter/dependency probe passes; otherwise create the
      ignored `.venv` and install both `requirements-dev.txt` and
      `import/requirements.txt` with Python 3.14 (repo floor remains 3.11).
- [x] Run the selected venv's `scripts/ci_smoke.py` in the worktree and capture
      output in the task ledger.
- [x] Inspect the current migration tail, `ARCHITECTURE.md` verification footer,
      and any commits newer than this plan; renumber migration filenames below
      if necessary before writing code.

### Step 2: Write the binding design amendment

- [x] State the narrow `direct_sales` purpose, five action codes, human final
      authority, lifecycle, evidence hierarchy, schema boundaries, revision
      semantics, and non-goals from the roadmap.
- [x] Explicitly say that broad chat/learning phases in the 2026-07-02 spec are
      deferred, not deleted.
- [x] Resolve the client decision in favor of the existing SwiftUI app for this
      milestone; CSV/XLSX is a trusted admin import lane, not a second product.
- [x] Include the formula/risk activation gates and fail-closed behavior.
- [x] Include the no-scraping/provider-disabled posture for this milestone.
- [x] Freeze `docs/domain/ppl-offer-api-v1.md`: every request/response key and
      type/nullability, command receipt/idempotency rules, cursor/order contract,
      canonical decimal grammar, stable errors/warnings, capability/reference
      DTOs, scenario metric/unit DTO, revision history, and golden JSON examples.
- [x] Expand Tasks 1–6 into the six named child plans. Each child plan must quote
      the frozen contract version/hash, provide exact table column types/checks/
      indexes and function signatures/bodies relevant to that slice, include
      complete red tests plus expected failure output, name every file/command,
      and leave no material schema or trust decision to the implementer.
- [x] Present the Activation Gates as one batched owner packet. Auth/domain child
      plans may be drafted fail-closed. Task 3A generic infrastructure may
      receive executability GO only after Tasks 1 and 2 each receive independent
      GO; Task 3B formula/private-policy/approval/activation work, Task 4 import,
      and active Task 5 workflow remain blocked on their applicable rulings.
- [x] Run an independent spec review and an executability review over each child
      plan. A production task remains blocked until both reviews return GO.

### Step 3: Append ADR-008

- [x] Append `ADR-008: Build the direct-sales PPL offer engine as an additive
      vertical slice` to `DECISIONS.md`; never edit prior ADRs.
- [x] Record alternatives: SwiftUI vertical slice, web/PWA, dormant-branch
      merge, and provider-first build.
- [x] Record consequences: one new client mutation area, private `decision`
      schema, explicit owner gates, and deferred chat/provider/model work.

### Step 4: Synchronize truth docs without claiming shipped behavior

- [x] In `README.md` and `ARCHITECTURE.md`, describe the approved next slice as
      planned until code lands.
- [x] In `docs/MANUAL.md`, add Korean `[예정]` and `[소유자 확정 전]` sections;
      do not mark the engine available.
- [x] Cite every factual inventory statement with its producing command.

### Step 5: Verify and commit

Run:

```bash
.venv/bin/python scripts/check_placeholders.py
.venv/bin/python scripts/ci_smoke.py
env -u GIT_INDEX_FILE git diff --check
env -u GIT_INDEX_FILE git diff --stat
```

- [x] Review the diff for accidental product-scope deletion or real-data text.
- [x] Commit only the named Task-0 truth/design/child-plan artifacts plus the two
      master planning files if transplanted/changed: `docs: bind PPL offer
      decision engine slice`.

---

## Task 1: Enforce active two-member authorization

**Files:**

- Create: `supabase/migrations/20260717000100_app_membership.sql`
- Create: `db/tests/test_membership_boundary.py`
- Modify: `db/tests/test_entry_write_path.py`
- Modify: `db/tests/test_rpcs.py`
- Modify: `db/tests/test_rls_grants.py`
- Modify: `db/tests/test_metric_views.py`
- Modify: `import/load_staging.py`
- Modify: `import/tests/test_load_staging.py`
- Modify: `scripts/seed_users.sh`
- Modify: `ARCHITECTURE.md`
- Modify: `OPERATIONS.md`

### Step 1: Write failing boundary tests

Add tests named for these behaviors:

- [ ] `test_active_owner_reads_existing_base_tables_and_views`
- [ ] `test_authenticated_nonmember_reads_zero_business_and_trust_rows`
- [ ] `test_authenticated_nonmember_reads_zero_rows_through_all_existing_views`
- [ ] `test_authenticated_nonmember_cannot_call_record_slot_or_record_result`
- [ ] `test_anonymous_cannot_read_or_execute`
- [ ] `test_direct_authenticated_table_writes_remain_denied`
- [ ] `test_third_active_member_is_rejected`
- [ ] `test_member_activation_is_serialized_under_concurrency`
- [ ] `test_trusted_postgres_import_path_still_works`
- [ ] `test_all_exposed_business_views_are_security_invoker`

Use synthetic UUIDs/emails only. Run the focused file and prove it fails for the
missing `app.members` boundary:

```bash
.venv/bin/python -m pytest db/tests/test_membership_boundary.py -q
```

### Step 2: Implement the non-exposed membership schema

In `20260717000100_app_membership.sql`:

- [ ] Create schema `app`; revoke table/function access from `anon`,
      `authenticated`, and `PUBLIC`, then grant `authenticated` only schema
      `USAGE` plus the predicate-function signatures needed by stored policies.
- [ ] Create `app.members(user_id uuid primary key, role text, active boolean,
      created_at, created_by, revoked_at, revoked_by)` with role restricted to
      `owner | viewer`.
- [ ] Add a transaction-advisory-lock trigger that permits at most two active
      rows, including concurrent activation attempts.
- [ ] Add `app.is_active_member()` and `app.is_active_owner()` as stable,
      fixed-search-path `SECURITY DEFINER` functions based on `auth.uid()`;
      grant only these predicate signatures to `authenticated`, because RLS
      policies need them while `app.members` itself remains unreadable.
- [ ] Add `app.require_active_member()` and `app.require_active_owner()` helpers
      that raise a stable Korean-safe error code/message; keep these ungranted
      and call them only inside reviewed definer RPCs.
- [ ] Ensure helper ownership and grants do not create a direct provisioning
      path for authenticated clients.

### Step 3: Replace permissive read policies and close view bypasses

- [ ] Drop the existing `read_authenticated` policies from every current `biz`
      and `trust` base table and recreate them with
      `USING (app.is_active_member())`.
- [ ] Set `biz.latest_results`, `biz.slot_pnl`, and `biz.ppl_monthly` to
      `security_invoker=true` (or recreate them with the equivalent posture if
      the current local Postgres version requires it).
- [ ] Keep SELECT grants to authenticated members; RLS performs row filtering.
- [ ] Modify `biz.record_slot(jsonb)` and `biz.record_result(jsonb)` in the new
      migration so both wrappers unconditionally require an active owner before
      writing. Preserve trusted postgres/import compatibility only through the
      separately named, ungranted `_record_slot_trusted(jsonb)` and
      `_record_result_trusted(jsonb)` helpers; null JWT is never authorization.
- [ ] Recreate from the terminal definitions, not an earlier migration body:
      preserve every validation, warning, target-quantity, near-duplicate, and
      commission-limit behavior from
      `20260708000200_entry_validations.sql` plus the current `record_result`.
      Keep `db/tests/test_rpcs.py` in the regression run.
- [ ] Revoke/grant function signatures explicitly after `CREATE OR REPLACE`.
- [ ] Route the 16 slot and one result validation-only calls in
      `db/tests/test_rpcs.py` through the ungranted trusted helpers. Keep public
      wrapper membership/owner behavior in the dedicated boundary/ACL tests.

### Step 4: Provision local membership safely

- [ ] Extend `scripts/seed_users.sh` to capture each newly created local auth
      UUID and insert exactly two active owner rows through the local postgres
      connection.
- [ ] Do not print passwords, service keys, or tokens.
- [ ] Make a repeated local run fail clearly or reconcile existing local users
      without creating a third member.
- [ ] Document local-only provisioning in `OPERATIONS.md`; production owner IDs
      are supplied out of band and never committed.

### Step 5: Verify

Run:

```bash
scripts/db_test.sh
scripts/import_test.sh
.venv/bin/python scripts/ci_smoke.py
env -u GIT_INDEX_FILE git diff --check
```

- [ ] Grep all policies, grants, functions, and views to confirm no sibling
      surface still uses `authenticated USING (true)` or a definer-view bypass.
- [ ] Obtain an independent read-only auth-posture review.
- [ ] Commit: `feat(auth): enforce active owner membership boundary`.

---

## Task 2: Add the revisioned offer domain and RPC write path

**Files:**

- Create: `supabase/migrations/20260717000200_ppl_offer_domain.sql`
- Create: `supabase/migrations/20260717000300_ppl_offer_write_path.sql`
- Create: `supabase/migrations/20260717000400_internal_ppl_source_guard.sql`
- Create: `db/tests/test_ppl_offer_domain.py`
- Create: `db/tests/test_ppl_offer_write_path.py`
- Create: `db/tests/test_ppl_offer_api_contract.py`
- Modify: `db/tests/test_metric_views.py`
- Modify: `db/tests/test_rls_grants.py`
- Modify: `ARCHITECTURE.md`

### Step 1: Write failing domain tests

Cover:

- [ ] one choice set is bound to one vendor and compares multiple options from
      that vendor; attaching another vendor's option is rejected;
- [ ] a vendor correction creates a new vendor revision and preserves the old
      name/contact row;
- [ ] only `direct_sales` can become evaluable in Milestone 1;
- [ ] a choice-set correction creates a new revision and preserves the old row;
- [ ] one head exists per choice set;
- [ ] an offer correction creates a new revision and preserves the old row;
- [ ] one head exists per offer option under concurrent revision attempts;
- [ ] lifecycle is append-only; a terminal booked/expired/cancelled choice set
      cannot accept another offer without an explicit owner reopen revision, and
      M1 permits at most one live booking per choice set;
- [ ] a package supports multiple deliverables/programs/air times;
- [ ] option/target/deliverable commands reject the V1 cardinality caps with
      `PPL_PAYLOAD_LIMIT`, and detail/evidence/history pages never return an
      unbounded nested collection;
- [ ] each revision chain has one root, unique/contiguous server-generated
      revision numbers, unique parent use, and same-identity supersession;
- [ ] target weights are either all absent or all positive and sum exactly to
      one; at most one target is primary; absent weights prohibit per-slot
      attribution;
- [ ] nonnegative money, KRW-only currency, ordered air/window times, and
      deliverable duration/exposure constraints reject invalid rows;
- [ ] VAT included/excluded/not-applicable tuples normalize consistently and
      cannot double count; `nonrecoverable_vat_amount` is between zero and
      `quoted_vat_amount`;
- [ ] `quote_vat_basis='unknown'` remains recordable but is not evaluable;
- [ ] each required hard-constraint fact records `pass | fail | unknown` plus
      source/owner confirmation;
- [ ] direct UPDATE/DELETE/TRUNCATE of vendor, choice-set, target, constraint,
      option, offer, and deliverable identity/revision bindings fails;
- [ ] non-owner members can read but cannot call mutation RPCs;
- [ ] caller-supplied actor, time, revision, hash, status, cutoff, or action keys
      are rejected as `PPL_FORBIDDEN_FIELD`;
- [ ] a stale `supersedes_id` loses the revision race cleanly; and
- [ ] identical idempotency retries replay one stored response while a changed
      payload under the same request UUID is rejected;
- [ ] current P&L views use an explicit positive internal-source allowlist.

Run:

```bash
.venv/bin/python -m pytest \
  db/tests/test_ppl_offer_domain.py \
  db/tests/test_ppl_offer_write_path.py \
  db/tests/test_ppl_offer_api_contract.py -q
```

### Step 2: Create stable identities and immutable revisions

Create these contracts in `biz`:

- [ ] `vendors`: stable canonical identity with unique immutable `vendor_key`.
- [ ] `vendor_revisions`: immutable name, vendor type, contact note, active
      state, revision number, supersedes ID, and server-stamped actor/time.
- [ ] `ppl_choice_sets`: stable identity with unique immutable
      `choice_set_key`, `vendor_id`, `product_id`, creator, and creation time.
- [ ] `ppl_choice_set_revisions`: `revision_no`, `supersedes_id`, title,
      `objective`, target-window start/end, decision deadline, choice-set budget,
      tighter optional downside limit, experimental permission, target-audience
      description, source reference, and server-stamped actor/time.
- [ ] `ppl_choice_set_targets`: revision-bound existing slot, optional weight,
      `primary_target`, and, for a future window without a slot, an explicit
      commission-model assumption; target rows or a complete window target are
      required for evaluation.
- [ ] `ppl_choice_set_events`: append-only `opened | revised | evaluating |
      negotiating | awaiting_info | declined | booked | expired | cancelled |
      reopened` events;
      current status is derived from the latest event, never updated in place.
- [ ] `ppl_offer_options`: stable identity bound to one vendor-bound choice set,
      with a unique owner-visible `option_key` per choice set.
- [ ] `ppl_offer_revisions`: `revision_no`, `supersedes_id`, quote expiry,
      source-visible `source_quoted_amount`, canonical VAT-exclusive
      `quoted_base_amount`, `quote_vat_basis`, `quoted_vat_amount`,
      `nonrecoverable_vat_amount`, agency/production/other cost, KRW currency,
      source document hash/reference, state, actor, and timestamp.
- [ ] `ppl_offer_deliverables`: revision-bound channel/program/raw title,
      proposed air start/end, placement mode, integration level, duration,
      exposure count, spoken/close-up/product-use flags, exclusivity, replay/OTT/
      clip rights, make-good/cancellation terms, guarantee text, and notes.
- [ ] `ppl_offer_constraint_facts`: revision-bound code, tri-state value,
      `scope_type='offer'|'target'|'deliverable'`, checked scope ID, source
      reference, confirmation reason, actor, and timestamp for
      `inventory_available`, `timing_operationally_usable`,
      `regulatory_approved`, `target_audience_fit`,
      `price_promotion_compatible`,
      `competing_promotion_clear`, `category_exclusivity_clear`,
      `required_deliverables_complete`, `make_good_refund_adequate`, and
      `outcome_measurable`.
- [ ] `app.command_receipts`: append-only actor/operation/request UUID,
      payload SHA-256, stored success envelope, and timestamp with a unique
      `(actor, operation, request_id)` key.
- [ ] `vendor_heads`, `ppl_choice_set_heads`, and `ppl_offer_heads` as
      security-invoker views defined by absence of a superseding revision.

Use numeric money columns, not floating point. `quoted_base_amount` is always
the VAT-exclusive normalized base. For `included`, require
`source_quoted_amount = quoted_base_amount + quoted_vat_amount`; for `excluded`,
require `source_quoted_amount = quoted_base_amount`; for `not_applicable`, both
VAT amounts are zero; `unknown` blocks evaluation. Do not place one ambiguous
program ID on the offer header.

For vendor, choice-set, and offer chains, enforce a partial unique root per
identity, unique `(identity_id, revision_no)`, unique non-null `supersedes_id`,
a same-identity parent constraint/trigger, and `revision_no = parent + 1` under
row lock. Current-head views are convenience only; Task 3 defines historical
as-of selectors separately.

### Step 3: Add append-only enforcement and RLS

- [ ] Add UPDATE/DELETE/TRUNCATE blockers for vendor revisions, vendor/choice/
      option identity bindings, choice-set revisions, targets, constraint facts,
      choice-set events, offer revisions, deliverables, and command receipts.
- [ ] Permit SELECT only to active members through RLS.
- [ ] Grant no authenticated INSERT/UPDATE/DELETE on tables.
- [ ] Add the new tables to the structural grant/RLS tests.

### Step 4: Add owner-only mutation RPCs

Implement these exact exposed signatures with fixed search paths:

```text
biz.create_ppl_vendor(jsonb)           -> jsonb
biz.revise_ppl_vendor(jsonb)           -> jsonb
biz.create_ppl_choice_set(jsonb)       -> jsonb
biz.revise_ppl_choice_set(jsonb)       -> jsonb
biz.record_ppl_offer_revision(jsonb)   -> jsonb
```

- [ ] `create_ppl_vendor` creates a stable vendor identity and first revision;
      `revise_ppl_vendor` locks/revises the head for name correction or
      deactivation rather than performing a hidden importer upsert.
- [ ] `create_ppl_choice_set` creates the identity, first revision, and target
      rows plus `opened` event in one transaction.
- [ ] `revise_ppl_choice_set` locks the current head, verifies
      `supersedes_id`, writes the next revision plus its complete target set and
      `revised`/explicit `reopened` event, and rejects implicit reopening of a
      terminal choice set.
- [ ] `record_ppl_offer_revision` creates an option when no option ID exists or
      locks/revises its current head; it writes all deliverables atomically.
- [ ] Every wrapper validates the versioned command envelope, requires active
      owner, executes through the command-receipt idempotency boundary, and then
      calls one ungranted private domain function. Define exact shared helpers
      `_record_ppl_vendor_revision`, `_record_ppl_choice_set_revision`, and
      `_record_ppl_offer_revision`; authenticated wrappers and the trusted file
      loader call the same helpers so Python never reimplements revision rules.
- [ ] Reject unknown payload keys and malformed JSON shapes rather than silently
      dropping them.
- [ ] Return the exact v1 IDs, revision numbers, and warnings; Task 2 never
      returns a calculated action or a `missing_fields` array. Missing critical
      fields are reported only by the Task-3 evaluation DTO after formula-bound
      validation, as frozen in the v1 API.
- [ ] Add member-readable `biz.list_ppl_reference_data(jsonb)` per the v1 API:
      bounded products (`id`, canonical name), eligible target slots (`id`,
      date/time/channel/product/commission model), current vendor heads (`id`,
      revision ID, vendor key/name), channels (`id`, canonical label), and TV
      shows/programs (`id`, canonical label plus channel ID). A viewer may read;
      only an owner may mutate.
- [ ] Add ungranted exact canonical resolvers for vendor key and existing
      product/channel/program aliases. Unknown vendor/product identities abort;
      an unknown program may proceed only when either the authenticated owner
      command or the signed import review explicitly records `KEEP_RAW`, the
      raw title, and a nonempty confirmation reason.

### Step 5: Harden current PPL source classification (Rule #13)

In `20260717000400_internal_ppl_source_guard.sql`:

- [ ] Recreate `biz.slot_pnl` and `biz.ppl_monthly` so internal arithmetic uses
      `source IN ('form','excel_import')` and the agency reconciliation column
      uses only `source='agency_excel_import'`.
- [ ] Preserve column names, order, grants, formulas, and current results.
- [ ] Preserve/set `security_invoker=true` on both recreated views so caller RLS
      remains effective.
- [ ] Add a structural test over `pg_get_viewdef` so a future source cannot enter
      accounting through a negative “everything except agency” filter.

### Step 6: Verify

Run:

```bash
scripts/db_test.sh
.venv/bin/python scripts/ci_smoke.py
env -u GIT_INDEX_FILE git diff --check
```

Historical applied migrations necessarily retain the old definition. The new
structural DB test must query `pg_get_viewdef` for the effective views and prove
the positive allowlist; do not treat a repo-wide text search over migration
history as the gate.

- [ ] Review every writer of the new fields and every sibling PPL surface.
- [ ] Obtain independent domain/RLS review.
- [ ] Commit: `feat(ppl): add revisioned offer domain`.

---

## Task 3: Add approved policies and the sealed deterministic engine

**Two authority boundaries:**

- **Task 3A — generic fail-closed infrastructure.** Dispatch only after Tasks 1
  and 2 each have independent spec and executability GO. It may implement,
  verify, independently review, and locally commit the closed policy schema,
  deterministic engine, concurrency controls, serializers, operations client,
  and synthetic tests. It must not create the formula document, supply private
  owner values, record owner approvals, or activate a live formula/risk pair.
- **Task 3B — approved formula and activation.** Stop until Gates B and C are
  answered. That separate authority permits the formula document, gitignored
  private policy configuration, two distinct active-owner approvals, and live
  pair activation. It never permits generated SQL or changes to the reviewed
  Task-3A trust/concurrency mechanics. Any tracked Task-3B artifact uses its own
  reviewed local commit; owner values, receipts, and activation rows remain
  operations data and never enter git.

The steps below describe both slices. Task 3A skips the Gate-B formula-document
step and lands only its named infrastructure files; Task 3B returns to that
step and the activation protocol after Gates B/C. Task 3 as a whole is GO only
after both boundaries complete and receive their required independent reviews.

**Files:**

- Task 3B create: `docs/domain/ppl-financial-formula-v1.md`
- Task 3A create: `supabase/migrations/20260717000500_decision_policy.sql`
- Task 3A create: `supabase/migrations/20260717000600_offer_evaluation.sql`
- Task 3A create: `scripts/configure_ppl_decision_policy.py`
- Task 3A create: `tests/unit/test_configure_ppl_decision_policy.py`
- Task 3A create: `db/tests/test_ppl_decision_policy.py`
- Task 3A create: `db/tests/test_ppl_offer_evaluation.py`
- Task 3A create: `db/tests/test_ppl_offer_cutoff.py`
- Task 3A create: `scripts/measure_ppl_offer_decision.py`
- Task 3A create: `tests/unit/test_ppl_offer_measurement.py`
- Task 3A modify: `db/tests/test_rls_grants.py`
- Task 3A modify: `ARCHITECTURE.md`

### Step 1: Write the symbolic formula document

- [ ] First locate prior durable owner rulings in `DECISIONS.md`,
      `docs/MANUAL.md`, the current Phase-2 handoff/progress artifacts, and the
      terminal migrations. Bind a still-valid ruling or record that Gate B/C
      explicitly supersedes it; do not re-ask or override silently.
- [ ] Record the owner-approved target metric and cost/commission semantics.
- [ ] Use variable names and synthetic examples only.
- [ ] State which values live in versioned database rows.
- [ ] State null behavior for absent/nonpositive denominators.
- [ ] State that manual scenarios have no probability interpretation.
- [ ] State the exact action truth table and `manual_buy_allowed` rule.
- [ ] Freeze the M1 structured formula-kind allowlist: `linear_rate` and/or
      `per_settled_unit`, plus `direct_campaign_contribution` only when the
      owners approve campaign-level manual contribution without per-slot
      attribution. Any other formula kind returns `NEEDS_INFO` and receives a
      separate plan rather than being encoded as arbitrary executable SQL.
- [ ] If Gate B selects a target metric/formula outside that allowlist, stop and
      amend the design/implementation plan before Task-3B private configuration
      or activation. If the ruling requires a Task-3A SQL change, preserve the
      reviewed infrastructure commit and authorize a separate focused plan,
      commit, and review rather than mutating it under Gate-B authority.
- [ ] Record decimal scale, intermediate/final rounding, and VAT normalization.

### Step 2: Write failing policy tests

Cover:

- [ ] no formula or risk policy becomes active without two distinct active-owner
      approvals;
- [ ] formula approval binds the exact immutable rule-set digest, including each
      rule's scale, rounding mode, and rounding point;
- [ ] absent or invalid rounding mode/point prevents approval/activation and
      makes scenario requirements and evaluation fail closed;
- [ ] a viewer/non-member cannot create or approve policy rows;
- [ ] a revoked active owner causes live evaluation to fail closed until the
      membership/policy state is reconciled;
- [ ] one serialized activation event selects exactly one current formula and
      one current risk policy; concurrent activation cannot yield two currents;
- [ ] every target/scenario binds one approved formula rule and metric unit;
- [ ] risk reserve, budgets, and loss limits are explicit and nonnegative;
- [ ] UPDATE/DELETE/TRUNCATE is blocked for formula/risk rows, rules, approvals,
      activation events, scenario sets/values, batches/evaluations, owner
      decisions, and bookings;
- [ ] sensitive policy values are data, not migration constants; and
- [ ] old policy versions remain queryable and immutable.

### Step 3: Create private policy and scenario tables

Create schema `decision`, keep it out of `supabase/config.toml` exposed schemas,
and revoke direct client access. Add:

- [ ] `formula_versions` with unique version label and the approved formula-doc
      SHA-256, plus immutable `formula_commission_rules` with structured formula
      kind, metric unit, numeric parameters, scale, rounding mode, and versioned
      `rounding_point` restricted to `per_line | final_only`;
- [ ] `formula_approvals` by distinct active owners, each binding the formula
      version and exact immutable rule-set digest so no approved rule or
      rounding contract can change underneath an approval;
- [ ] `risk_policies` with explicit choice/month budgets, downside limit,
      experimental budget, `risk_reserve_amount`, `manual_buy_allowed`, business
      timezone, and fixed M1 `booked_at` calendar-month budget basis;
- [ ] `risk_policy_approvals` by distinct active owners;
- [ ] append-only `policy_pair_activation_events`, each selecting one already-
      approved formula version and one already-approved risk policy atomically
      under a transaction advisory lock;
- [ ] `manual_scenario_sets`, one immutable set per offer revision/input version,
      binding formula version, scenario grain, overall uncertainty rationale,
      owner, and capture time;
- [ ] `manual_scenario_baselines`, one per target/formula rule in target-line
      mode or one campaign row in direct-contribution mode, binding the
      without-PPL counterfactual method, evidence/source reference, assumption
      rationale, metric, and unit;
- [ ] `manual_scenario_values`, exactly `downside | base | upside` per target and
      formula rule, storing one metric/unit and owner-confirmed incremental value;
      require the same target/unit set in all three scenarios and monotonic
      `downside <= base <= upside`; and
- [ ] parameterized private as-of vendor/choice/offer/scenario/policy selectors:
      a candidate has `created_at <= cutoff` and no same-identity successor with
      `created_at <= cutoff`. Never filter a current-head view to reconstruct
      history.

Budget precedence is fixed: an optional choice-set budget/downside value may
only tighten, never loosen, the active policy; the effective cap is the least
non-null value. Full and pilot bookings both consume the total monthly cap;
pilot bookings also consume the experimental sub-cap. Evaluation reports spend
as of its server cutoff and tests `booked spend + candidate all-in cost` against
the cap. Booking rechecks current committed spend under a policy/month lock;
there is no separate reservation state in M1. A cross-month package consumes one
commitment month derived from server-stamped `booked_at` in the policy timezone;
air-month allocation/reporting is deferred with accounting linkage.

`downside_loss = greatest(0, -downside_profit)`. `BUY` requires it at or below
the effective downside cap. `TEST` requires it at or below both that cap and the
remaining experimental budget. Above-cap economics yield `NEGOTIATE` only when
the scenario ceiling proves a lower quote can cure the breach; otherwise they
yield `SKIP`.

Scenario grain is also fixed by the approved Gate B mode. Complete positive
target weights enable target-line sales/units scenarios and target-specific
formula rules. If a multi-target choice set has no approved weights, per-slot
attribution is prohibited and only an approved
`direct_campaign_contribution` scenario may be used; target-level break-even is
`NULL`. Mixing the two modes in one set is rejected.

Add an owner-only RPC:

```text
biz.record_ppl_manual_scenarios(jsonb) -> jsonb
```

It must stamp the owner, reject unknown keys, preserve prior sets, and prevent a
scenario captured after the evaluation cutoff from entering that evaluation.

Add five owner-only policy signatures for the gated operational path:

```text
biz.create_ppl_formula_version(jsonb)  -> jsonb
biz.approve_ppl_formula_version(jsonb) -> jsonb
biz.create_ppl_risk_policy(jsonb)      -> jsonb
biz.approve_ppl_risk_policy(jsonb)     -> jsonb
biz.activate_ppl_policy_pair(jsonb)    -> jsonb
```

- [ ] `scripts/configure_ppl_decision_policy.py` reads a gitignored JSON input,
      authenticates one owner at a time with credentials supplied only through
      environment/interactive input, and calls these RPCs; it never connects as
      service role or writes tables directly.
- [ ] Creation, approval, and activation use the versioned idempotent command
      envelope and are auth-stamped. Two approvals make each side eligible;
      `activate_ppl_policy_pair` requires both exact IDs, appends one event, and
      atomically supersedes the prior pair. Initial activation supplies both;
      changing one side explicitly copies the unchanged approved ID into the new
      pair. No half-active state exists. One session cannot approve twice under a
      caller-supplied identity.
- [ ] Unit/DB tests use synthetic owner tokens and policy values.

### Step 4: Write failing calculation and cutoff tests

Use synthetic offers and owner policy rows. Pin at least these cases:

- [ ] explicit all-in cost adds base quote, nonrecoverable VAT, agency fee,
      production cost, and other cost exactly once;
- [ ] recoverable VAT does not enter all-in cost;
- [ ] included/excluded/not-applicable VAT tuples yield the same normalized
      result when economically equivalent and inconsistent tuples are rejected;
- [ ] unknown VAT, price, target, deliverable, formula, risk, or scenario yields
      `NEEDS_INFO` and named missing fields;
- [ ] every critical constraint `unknown` yields `NEEDS_INFO`; `fail`, expired,
      withdrawn, or operationally unusable yields `SKIP` before economics;
- [ ] zero/nonpositive contribution denominator yields `NULL` break-even, never
      zero or division failure;
- [ ] multi-target scenario contribution sums target-specific approved rules;
      a mixed-denominator batch reports
      `required_contribution_to_break_even = all_in_cost` but leaves sales/units
      break-even fields `NULL` with reason `mixed_denominators`;
- [ ] mixed sales/units, absent baseline/counterfactual evidence, non-monotonic
      scenarios, or a scenario bound to the wrong formula version is rejected;
- [ ] downside/base/upside profit is contribution minus all-in cost;
- [ ] `downside_loss = greatest(0, -downside_profit)` is zero for nonnegative
      downside profit, passes exactly at the effective cap, and fails one KRW
      over it; Gate C must explicitly amend this formula if another definition
      is desired before Task-3B activation, and any resulting infrastructure
      change requires separate plan/commit/review authority;
- [ ] scenario ceiling subtracts non-quote costs and explicit risk reserve and is
      floored at zero;
- [ ] probability and quantile columns remain `NULL` in manual mode;
- [ ] `BUY` is impossible when `manual_buy_allowed=false`;
- [ ] `TEST` requires enabled experimental budget and downside within it;
- [ ] the effective choice-set budget/downside cap is the stricter of the
      revision override and active policy; the monthly cap includes prior
      full/pilot bookings in the policy's declared business timezone/month;
- [ ] evaluation uses booked spend as of cutoff, while booking locks the
      policy/month and rechecks current spend to prevent two-owner overspend;
- [ ] a package with deliverables in multiple air months consumes exactly one
      monthly budget in the server `booked_at` month/timezone;
- [ ] “strategic usefulness” text cannot bypass a hard constraint;
- [ ] quote above a positive ceiling yields `NEGOTIATE` when all other hard
      constraints pass;
- [ ] impossible economics yields `SKIP`;
- [ ] live cutoff is server-stamped at transaction start and any client cutoff
      key is rejected;
- [ ] future offer/scenario/policy/internal-result rows are excluded by cutoff;
- [ ] historical-head selection uses “created by cutoff and no successor created
      by cutoff”; after a later revision, resealing through an ungranted test
      helper at the original cutoff reproduces the original heads;
- [ ] a sealed batch remains unchanged after later revisions;
- [ ] a batch is stale for owner action when any choice, offer, scenario, or
      active policy head changed after sealing;
- [ ] calculated action and owner action are distinct; calculated `BUY` alone
      never creates a booking;
- [ ] owner `accept_buy` creates one full booking only from current calculated
      `BUY`, and owner `accept_test` creates one pilot booking only from current
      calculated `TEST`; other owner actions create none;
- [ ] hash, reason codes, missing fields, exact revision IDs, and version IDs are
      stable on replay.
- [ ] synthetic tie/boundary cases pin all allowed rounding modes, negative and
      positive values, `per_line` versus `final_only`, final KRW output, and an
      exact-threshold case where the configured rounding changes the action;

Run the focused tests and capture the expected failures:

```bash
.venv/bin/python -m pytest \
  db/tests/test_ppl_decision_policy.py \
  db/tests/test_ppl_offer_evaluation.py \
  db/tests/test_ppl_offer_cutoff.py -q
```

### Step 5: Implement the deterministic formulas

The SQL implementation must follow the approved document. Unless the owner gate
changes the target, the symbolic contract is:

```text
all_in_cost
  = quoted_base_amount
  + nonrecoverable_vat_amount
  + agency_fee
  + production_cost
  + other_cost

scenario_contribution
  = sum over target lines (
      target_incremental_settled_sales * target_approved_marginal_rate
      OR
      target_incremental_settled_units * target_approved_contribution_per_unit
    )
    OR one owner-confirmed direct campaign contribution when target allocation
       is intentionally unavailable and that formula kind is approved

scenario_profit = scenario_contribution - all_in_cost

downside_loss = greatest(0, -downside_profit)

break_even_incremental_settled_sales
  = all_in_cost / approved_marginal_contribution_rate

break_even_incremental_settled_units
  = all_in_cost / approved_contribution_per_settled_unit

scenario_based_quote_ceiling
  = greatest(
      0,
      downside_contribution
      - non_quote_costs
      - risk_reserve_amount
    )
```

Use `NULL` for an unavailable/nonpositive denominator. Do not introduce an
unapproved fallback formula. A single sales/units break-even is available only
when all target lines share the applicable denominator; otherwise return the
distinct `required_contribution_to_break_even = all_in_cost`, keep denominator-
specific break-even fields `NULL`, and add `mixed_denominators`. Apply the
approved decimal scale/rounding exactly where the formula document specifies it.

### Step 6: Seal before display

Create:

- [ ] `decision.evaluation_batches` with choice-set revision, formula/risk
      version, cutoff, evidence mode, input snapshot JSON (including every
      applied formula rule's scale, rounding mode, and rounding point), SHA-256,
      creator/time;
- [ ] `decision.offer_evaluations` with exact offer/scenario revisions, costs,
      break-even, scenario results, ceiling, action, reason/missing/confounder
      arrays, and nullable probability/quantile fields;
- [ ] `biz.ppl_owner_decisions` as append-only owner actions referencing a sealed
      batch and selected offer revision, with `owner_action` restricted to
      `accept_buy | accept_test | negotiate | decline | request_info | override`;
- [ ] `biz.ppl_bookings` with `booking_mode='full'|'pilot'`, created atomically
      only for compatible current `accept_buy`/`accept_test`, referencing the
      exact accepted offer and policy versions, with one live booking allowed
      per choice set in M1; and
- [ ] member-checking, fixed-search-path presentation RPCs with numeric values
      exposed as canonical decimal strings for Swift:

```text
biz.list_ppl_choice_set_cards(jsonb)   -> jsonb
biz.get_ppl_offer_comparison(jsonb)    -> jsonb
biz.get_ppl_offer_evidence(jsonb)      -> jsonb
biz.get_ppl_revision_history(jsonb)    -> jsonb
biz.get_ppl_decision_capabilities()    -> jsonb
biz.get_ppl_command_result(jsonb)      -> jsonb
biz.get_ppl_scenario_requirements(jsonb) -> jsonb
```

These read functions may be `SECURITY DEFINER` only because they begin with an
explicit active-member check, accept bounded/filter-only parameters, select a
fixed column set, and never execute dynamic SQL. Do not solve cross-schema reads
by granting `authenticated` direct access to `decision` tables.

Implement exact RPCs:

```text
biz.seal_ppl_offer_evaluation(jsonb) -> jsonb
biz.record_ppl_owner_decision(jsonb) -> jsonb
```

`seal_ppl_offer_evaluation` must lock the choice set, select only as-of-cutoff
heads using the historical selector, choose the one current activated policy
pair, validate critical facts and budgets, stamp `decision_cutoff_at` from
`transaction_timestamp()` (never the client), insert the batch and every offer
result, append trust evidence, and only then return the persisted presentation.
A deliberate re-evaluation uses a new request UUID and creates a new batch; a
retry uses the original UUID and replays the original batch.

Put cutoff-taking logic in one ungranted private
`decision._seal_ppl_offer_evaluation_at(...)` function. The public wrapper alone
supplies `transaction_timestamp()`; postgres tests may call the private function
with a fixed synthetic cutoff. Do not expose a client-selectable cutoff RPC.

- [ ] In this task's migration, extend the `trust.evidence.kind` constraint with
      `ppl_offer_evaluation` before the sealing RPC can append that evidence.
- [ ] Define the Milestone-1 canonical snapshot as UTF-8
      `input_snapshot::jsonb::text`, hash it with pgcrypto SHA-256, and pin exact
      key ordering, numeric rendering, and digest in DB tests. Do not label it
      RFC 8785; a later cross-runtime contract may replace it by version.

`record_ppl_owner_decision` must require a reason and a batch whose choice-set,
offer, scenario, formula, and risk bindings are all still current. A negotiated
price creates a new offer revision, its scenarios are explicitly reconfirmed for
that revision, and a new batch is sealed before any owner acceptance. Do not
duplicate a different “final price” on the decision row.

The calculated type is `manual_policy_action`; it is never owner approval.
Compatible owner actions are:

- calculated `BUY` -> `accept_buy` may create a full booking;
- calculated `TEST` -> `accept_test` may create a pilot booking when Gate C and
  the experimental budget allow it;
- calculated `NEGOTIATE` -> `negotiate` creates no booking;
- calculated `SKIP` -> `decline` creates no booking;
- calculated `NEEDS_INFO` -> `request_info` creates no booking.

An owner may always choose a stricter non-booking action. A more permissive
choice is recorded as `override` with reason but creates no booking; inputs or
policy must be revised and re-evaluated first. Booking creation locks the active
risk-policy/month, rechecks choice-set/monthly/experimental budgets, inserts the
owner decision and booking in the same transaction, and is idempotent. Neither
full nor pilot booking writes `ppl_placements` or `ppl_allocations` in M1.

Every seal/decision/booking appends the matching choice-set lifecycle event.
`negotiate` and `request_info` remain nonterminal (`negotiating`/
`awaiting_info`) and require revised facts plus a fresh seal. `decline`,
`expired`, `cancelled`, and `booked` are terminal; only an explicit owner
`reopened` choice-set revision can resume a non-booked terminal set. Expired or
cancelled options cannot be booked, and a unique live-booking constraint plus
row lock prevents two accepted options in the same choice set.

All new private-policy/scenario/evaluation/decision/booking tables receive
explicit UPDATE/DELETE/TRUNCATE blockers and structural tests. `biz` owner
decisions/bookings are SELECT-visible only to active members under RLS; clients
receive no direct writes. `decision` tables remain unexposed/ungranted and are
reachable only through the reviewed functions.

### Step 7: Add the committed measurement instrument

- [ ] `scripts/measure_ppl_offer_decision.py` accepts a DB DSN plus a synthetic
      or gitignored input description and prints canonical JSON containing the
      policy/formula versions, snapshot hash, inputs, and result.
- [ ] Unit tests run it against synthetic fixtures and assert exact output.
- [ ] No real business values or generated real output enter git.

### Step 8: Verify and respect both commit boundaries

For Task 3A, run before any owner policy values are supplied:

```bash
scripts/db_test.sh
.venv/bin/python -m pytest \
  tests/unit/test_configure_ppl_decision_policy.py \
  tests/unit/test_ppl_offer_measurement.py -q
.venv/bin/python scripts/ci_smoke.py
env -u GIT_INDEX_FILE git diff --check
```

- [ ] Review Postgres decimal/rounding behavior and every action branch.
- [ ] Review the time cutoff with deliberately inserted future rows.
- [ ] Stage only the Task-3A files named above, explicitly excluding
      `docs/domain/ppl-financial-formula-v1.md`, private owner values, approval
      receipts, and activation data. Commit locally as
      `feat(decision): add fail-closed PPL engine infrastructure`.
- [ ] Obtain independent money-math, cutoff, hash, and RLS verification over the
      exact Task-3A commit.
- [ ] Stop Task 3B until Gates B/C are answered. Then author and hash the formula
      document and prepare policy values only through gitignored operations
      input; do not approve or activate yet.
- [ ] Stage only `docs/domain/ppl-financial-formula-v1.md` for the separately
      authorized Task-3B tracked change and commit locally as
      `docs(decision): bind approved PPL financial formula`. Private values,
      receipts, and activation rows remain untracked operations data.
- [ ] Independently verify the exact Task-3B formula-doc commit and gitignored
      configuration against the recorded rulings. Only after GO, obtain two
      distinct active-owner approvals and activate the exact pair.
- [ ] Run the Task-3A suite again plus the gitignored owner-value acceptance
      packet. Independently verify the approval digests and activation evidence.
- [ ] Mark Task 3 committed GO only after both local commits and all required
      independent reviews are GO. Stop before push/merge or Task 4.

---

## Task 4: Add signed CSV/XLSX offer import

**Owner gate:** This task has two terminal Gate-D outcomes. Effective
`manual_only` records `SKIPPED-NOT-APPLICABLE`, creates none of the files below,
and creates no Task-4 commit. Effective `manual_csv_xlsx` requires the canonical
column mapping below plus Tasks 1–3 committed GO before dispatch. In either
case, two matching current-active-owner ruling receipts and the resulting
capability status—not this prose—bind the outcome.

**Files:**

- Create: `import/ppl_offers/__init__.py`
- Create: `import/ppl_offers/contracts.py`
- Create: `import/ppl_offers/parse.py`
- Create: `import/ppl_offers/review.py`
- Create: `import/ppl_offers/load.py`
- Create: `import/ppl_offers/cli.py`
- Create: `scripts/approve_ppl_offer_import.py`
- Create: `tests/unit/test_approve_ppl_offer_import.py`
- Create: `import/tests/make_ppl_offer_fixture.py`
- Create: `import/tests/test_ppl_offer_parse.py`
- Create: `import/tests/test_ppl_offer_review.py`
- Create: `import/tests/test_ppl_offer_import.py`
- Create: `import/tests/test_ppl_offer_cli.py`
- Create: `supabase/migrations/20260717000700_ppl_offer_import_evidence.sql`
- Modify: `OPERATIONS.md`

### Step 1: Freeze the input contract

Use one row per deliverable. Repeated option-level fields must match across all
rows for the same `choice_set_key + option_key`:

```text
choice_set_disposition, choice_set_key, expected_choice_head_id, option_key,
vendor_key, vendor_name_ko, product_name_ko,
objective, decision_deadline, target_window_start, target_window_end,
source_quoted_amount, quoted_base_amount, quote_vat_basis, quoted_vat_amount,
nonrecoverable_vat_amount, agency_fee, production_cost, other_cost,
currency, offer_expiry, channel_code, program_title_raw,
proposed_air_start, proposed_air_end, placement_mode, integration_level,
duration_seconds, exposure_count, product_used_by_cast, brand_name_spoken,
close_up_guaranteed, replay_included, ott_included, online_clip_included,
clip_usage_rights, make_good_terms, cancellation_terms, source_ref
```

The normalized signed review also carries every required hard-constraint code and
tri-state values, source/confirmation reasons, resolved vendor/product/channel/
program IDs (or explicit `KEEP_RAW` program ruling), target IDs/weights, and the
formula-independent baseline metadata needed by later scenario entry.

- [ ] Document accepted enums, blank/null handling, KRW integer parsing, date
      timezone, and repeated-field consistency.
- [ ] Reject formulas/macros, hidden rows/sheets carrying data, merged-cell
      ambiguity, unsupported currencies, and unknown required headers loudly.
- [ ] Never infer VAT or missing price terms.

### Step 2: Write failing parser and review tests

Test synthetic CSV and programmatically generated XLSX fixtures for:

- [ ] equivalent normalized output across both formats;
- [ ] package grouping with multiple deliverables;
- [ ] exact integer money and timezone parsing;
- [ ] duplicate option rows with conflicting quote fields;
- [ ] an unknown vendor key or product/channel alias is loud and always blocks
      load; an unknown program blocks unless the auth-stamped signed review
      supplies `KEEP_RAW`, preserves the raw title, and gives a nonempty reason;
      test both program branches. Choice-set disposition is exact: `CREATE`
      requires an unused key, `EXISTING` requires a matching current head and
      adds options without changing the set, and `REVISE` requires the signed
      expected head;
- [ ] unknown/duplicate headers and extra populated sheets;
- [ ] malformed enums, dates, formulas, hidden data, and negative amounts;
- [ ] complete anomaly accounting with source row references;
- [ ] unsigned review rejection;
- [ ] a caller-supplied approver cell/CLI value is ignored and cannot prove
      approval;
- [ ] load requires an auth-stamped approval row whose source/review hashes
      match the exact bytes;
- [ ] workbook hash re-run guard and concurrent import serialization;
- [ ] one-transaction rollback on any rejected row; and
- [ ] no direct writes to accounting PPL tables.

Run and capture the expected failures:

```bash
.venv/bin/python -m pytest \
  import/tests/test_ppl_offer_parse.py \
  import/tests/test_ppl_offer_review.py \
  import/tests/test_ppl_offer_import.py -q
```

### Step 3: Implement pure parsing and owner review

- [ ] Keep parsing pure: no DB or network access.
- [ ] `--propose-only` writes a gitignored review CSV containing normalized
      option/deliverable fields, warnings, source rows, and a blank owner
      decision column.
- [ ] Accept only explicit `ACCEPT`, `REJECT`, or `CORRECT` review decisions;
      corrections must include the corrected canonical field/value and reason.
- [ ] Re-parse the source and verify its SHA-256 immediately before load so a
      signed review cannot be replayed against changed bytes.
- [ ] Resolve existing product/channel/program aliases with the same canonical
      helpers used by production. Resolve vendors only by immutable
      `vendor_key`; never upsert by display name. The signed normalized review
      contains stable canonical IDs, not just raw names.
- [ ] Vendor creation/revision is a separate owner command before review. An
      ordinary offer import never mutates a vendor; after a new vendor is
      created, regenerate and re-approve the normalized review.

### Step 4: Persist proof of owner review

- [ ] Add append-only import-approval records keyed by source SHA-256, normalized
      review SHA-256, schema version, and `auth.uid()`.
- [ ] Add owner-only idempotent
      `biz.approve_ppl_offer_import(jsonb) -> jsonb`; it accepts hashes and
      review metadata, never a caller-supplied approver identity.
- [ ] `scripts/approve_ppl_offer_import.py` authenticates the reviewing owner
      from environment/interactive credentials, recomputes both hashes locally,
      calls the approval RPC, and prints only the approval ID/hashes.
- [ ] A changed source or review requires a new approval; inactive/non-owner
      users cannot approve.

### Step 5: Implement the one-transaction loader

- [ ] Acquire an advisory lock keyed by source SHA-256 before the re-run check.
- [ ] Require the persisted approval ID and verify its exact source/review hashes
      plus current active-owner status; never trust a reviewer cell or CLI UUID.
- [ ] In one transaction, apply the signed choice-set disposition: call
      `_record_ppl_choice_set_revision` only for `CREATE`/`REVISE`, verify but do
      not revise for `EXISTING`, and call `_record_ppl_offer_revision` for every
      accepted option. Never call the vendor revision helper from ordinary offer
      import. Do not impersonate a client, write domain tables ad hoc, or
      reproduce revision/race rules in Python.
- [ ] Append new `trust.evidence` kinds for offer import root, signed review, and
      import report; extend the kind constraint through the new migration.
- [ ] Bind source hash, review hash, normalized row counts, every anomaly, exact
      inserted revision IDs, actor, and timestamp.
- [ ] Roll back every domain and evidence row if any option fails.
- [ ] Store only a safe basename/private object reference, never a developer's
      absolute local path.

### Step 6: Verify

Run:

```bash
scripts/import_test.sh
scripts/db_test.sh
.venv/bin/python -m pytest tests/unit/test_approve_ppl_offer_import.py -q
.venv/bin/python scripts/ci_smoke.py
env -u GIT_INDEX_FILE git status --short
env -u GIT_INDEX_FILE git diff --check
```

- [ ] Confirm generated real/review files are ignored and absent from the diff.
- [ ] Obtain independent parser, transaction, R-DATA, and evidence review.
- [ ] Commit: `feat(import): add signed PPL offer file lane`.

---

## Task 5: Add the Korean SwiftUI comparison workflow

**Dependency:** Task 3 must be committed GO and Gate D must have a terminal
effective disposition. Under `manual_only`, the recorded Task-4
`SKIPPED-NOT-APPLICABLE` outcome satisfies the format dependency and Task 5 may
proceed without a Task-4 commit. Under `manual_csv_xlsx`, Task 4 must be
committed GO first.

**Files:**

- Create: `ios/EvidenceLedger/Sources/Models/CanonicalDecimal.swift`
- Create: `ios/EvidenceLedger/Sources/Models/PplDecisionWire.swift`
- Create: `ios/EvidenceLedger/Sources/Features/PPLDecision/PplDecisionAPI.swift`
- Create: `ios/EvidenceLedger/Sources/Features/PPLDecision/PplDecisionModel.swift`
- Create: `ios/EvidenceLedger/Sources/Features/PPLDecision/PplDraftValidation.swift`
- Create: `ios/EvidenceLedger/Sources/Features/PPLDecision/PplPendingCommandJournal.swift`
- Create: `ios/EvidenceLedger/Sources/Features/PPLDecision/PplDecisionViews.swift`
- Create: `ios/EvidenceLedger/Tests/PplDecisionDecodingTests.swift`
- Create: `ios/EvidenceLedger/Tests/PplDecisionModelTests.swift`
- Create: `ios/EvidenceLedger/Tests/PplDecisionPresentationTests.swift`
- Create: `ios/EvidenceLedger/Tests/PplDraftValidationTests.swift`
- Create: `ios/EvidenceLedger/Tests/PplPendingCommandTests.swift`
- Modify: `ios/EvidenceLedger/Sources/EvidenceLedgerApp.swift`

Do not modify `SlotPnl.swift`, `AppConfig.swift`, `Config.plist`,
`Config.sample.plist`, `Info.plist`, `Supa.swift`, or `project.yml`. XcodeGen's
existing recursive `Sources` and `Tests` entries include every file above, so a
worker has no project-file judgment to make.

### Step 1: Write failing model/presentation tests

Cover:

- [ ] every golden request/response in `ppl-offer-api-v1.md` decodes to the
      matching Swift DTO, and unsupported `schema_version` fails closed;
- [ ] canonical decimal strings decode without a `Double` round trip;
- [ ] legacy compact KRW formatting preserves current behavior, while decision
      money uses Decimal-only exact `#,##0원` as the primary display/input;
- [ ] amounts immediately below/at/above a ceiling remain visually distinct and
      no formatter converts through `Double`;
- [ ] all five action codes render distinct Korean labels;
- [ ] `NEEDS_INFO` is a successful abstention state, not a transport error;
- [ ] manual mode never renders probability, confidence interval, or empirical
      quantile language;
- [ ] unknown enum/schema, malformed decimal, absent hash/version/revision
      binding, or unsealed record fails closed as `검증 실패` with no money;
- [ ] owner decision is visually distinct from calculated posture;
- [ ] capabilities distinguish viewer, owner, nonmember/revoked, unsupported
      schema, and genuinely empty list states;
- [ ] required fields, integer KRW, VAT tuple, dates, target weights,
      deliverables, hard-constraint facts, scenario metric/unit/ordering, and
      stale-head rules mirror server validation; an invalid draft calls no RPC;
- [ ] a lost response/retry reuses the same request UUID, reconciles the stored
      response, survives model/app recreation from the protected exact-envelope
      journal, and never issues a fresh mutation UUID;
- [ ] old offer/evaluation revisions remain inspectable; and
- [ ] accessibility labels expose action, scenario, amount, and provenance.

### Step 2: Implement the API protocol and bounded reads

- [ ] Define `PplDecisionFetching`/`PplDecisionMutating` protocols for mocks.
- [ ] Read `biz`-only heads through security-invoker views and use every read RPC
      in the v1 contract for capabilities, bounded references, scenario unit,
      list/detail/evidence, and revision history.
- [ ] Use bounded keyset or explicit range pages below PostgREST's configured
      row cap; do not copy the current unbounded broadcast `.select()` shape.
- [ ] Call only this reviewed workflow allowlist:
      `create_ppl_vendor`, `create_ppl_choice_set`,
      `revise_ppl_vendor`, `revise_ppl_choice_set`,
      `record_ppl_offer_revision`,
      `record_ppl_manual_scenarios`, `seal_ppl_offer_evaluation`, and
      `record_ppl_owner_decision`, plus the read RPCs
      `get_ppl_decision_capabilities`, `get_ppl_command_result`,
      `list_ppl_reference_data`,
      `get_ppl_scenario_requirements`, `list_ppl_choice_set_cards`,
      `get_ppl_offer_comparison`, `get_ppl_offer_evidence`, and
      `get_ppl_revision_history`. Policy creation/approval stays in the owner-
      gated operations script, not the ordinary app flow.
- [ ] Keep provider, service-role, formula, and AI secrets off-device.

### Step 3: Implement model state and failures

- [ ] Use `@MainActor @Observable` with explicit idle/loading/empty/loaded/failure
      states and request-generation protection against stale responses.
- [ ] Mirror existing cancellation behavior: suppress `CancellationError` and
      `URLError.cancelled` without discarding previously accepted content.
- [ ] Generate one request UUID per deliberate user command and keep a small,
      versioned pending-command journal containing the exact request envelope,
      operation, request UUID, and a local SHA-256 of the persisted bytes (no
      credentials or response). Store it with iOS complete file protection and
      purge it after confirmation. On launch/timeout/cancel, show `결과 확인 중`,
      call `get_ppl_command_result`; consume the stored response when applied or
      resubmit the exact envelope when `confirmed_absent`. Never generate a new
      UUID for a retry.
- [ ] Let the root auth stream remain authoritative; feature models never set
      login state.
- [ ] Map server reason/missing codes; do not infer a more favorable action.
- [ ] Offline/transport failure offers honest retry and no unversioned business-
      data cache in Milestone 1.

### Step 4: Build the owner flow

The third tab is `PPL 판단`. After login, the capability RPC—not a local guess—
controls visibility and mutation affordances. Owners may mutate; viewers are
read-only; nonmember/revoked/unsupported-schema states fail closed and are not
rendered as an empty list.

If the deployed backend lacks the capability function or reports a lower
feature version, preserve the existing two-tab app and show no partially wired
decision UI.

1. list bounded choice sets and status;
2. choose bounded canonical product, vendor head, and eligible target references;
3. create/revise one vendor-bound choice set and its multiple options/
   deliverables/hard-constraint facts using bounded channel/program pickers;
   unknown program text requires explicit owner `KEEP_RAW` confirmation/reason;
4. fetch scenario requirements, display the exact formula-bound sales-or-units
   metric per target, and enter confirmed monotonic downside/base/upside inputs
   plus baseline/counterfactual evidence;
5. request a sealed comparison;
6. show quote/all-in cost, three scenario rows, break-even, scenario ceiling,
   missing fields, warnings, reasons, formula/risk versions, cutoff, hash, and
   exact revisions; and
7. record the owner's separate decision and reason.

- [ ] Label the engine output `계산 결과` and the user action `소유자 결정`.
- [ ] Show exact KRW first for quote/all-in/scenario profit/B.E.P./ceiling;
      compact Korean text may appear only as secondary context.
- [ ] After negotiation require: new offer revision -> explicit scenario
      reconfirmation for that revision -> new sealed batch -> compatible owner
      action. Disable owner acceptance and make no decision RPC call while a
      batch is stale.
- [ ] Render calculated `BUY`/`TEST` as an engine posture, never as a completed
      purchase. Only returned owner decision/booking state receives an approved
      label.
- [ ] Do not show external market/comparable sections in this milestone.
- [ ] Do not create or edit accounting placements/allocations from Swift.

### Step 5: Verify

Run:

```bash
cd ios/EvidenceLedger && xcodegen generate
cd ../..
SIM_DEVICE="iPhone 17 Pro" scripts/ci_local.sh
rg -n '\.(insert|update|delete|upsert)\(' ios/EvidenceLedger/Sources
rg -n '\.rpc\(' ios/EvidenceLedger/Sources
env -u GIT_INDEX_FILE git check-ignore -v ios/EvidenceLedger/Sources/Config.plist
.venv/bin/python scripts/ci_smoke.py
env -u GIT_INDEX_FILE git diff --check
```

- [ ] The direct-mutation grep must remain empty; RPC calls must match the
      reviewed allowlist.
- [ ] Obtain independent Swift contract, cancellation, fail-closed, and Korean
      truthfulness review.
- [ ] Commit: `feat(ios): add PPL offer comparison workflow`.

---

## Task 6: Prove the end-to-end milestone and synchronize truth

**Dependency:** Tasks 1, 2, 3, and 5 must be committed GO and Gate D must have a
terminal effective disposition. `manual_only` requires the recorded Task-4
`SKIPPED-NOT-APPLICABLE` outcome, no Task-4 commit, and acceptance proof that
the import RPC, production files, and UI surface are absent. `manual_csv_xlsx`
requires Task 4 committed GO and the signed-file/manual-command parity path.

**Files:**

- Create: `scripts/extract_ppl_offer_api_golden.py`
- Create: `scripts/build_ppl_swift_fixture_bridge.py`
- Create: `tests/unit/test_ppl_offer_api_golden.py`
- Create: `tests/unit/test_ppl_swift_fixture_bridge.py`
- Create: `tests/fixtures/ppl_offer_api_v1/normal-command.json`
- Create: `tests/fixtures/ppl_offer_api_v1/normal-response.json`
- Create: `tests/fixtures/ppl_offer_api_v1/replay-response.json`
- Create: `tests/fixtures/ppl_offer_api_v1/empty-read.json`
- Create: `tests/fixtures/ppl_offer_api_v1/stale-head-error.json`
- Create: `tests/fixtures/ppl_offer_api_v1/policy-inactive-error.json`
- Create: `tests/fixtures/ppl_offer_api_v1/unknown-field-error.json`
- Create: `tests/fixtures/ppl_offer_api_v1/payload-limit-error.json`
- Create: `tests/fixtures/ppl_offer_api_v1/confirmed-absent.json`
- Create: `tests/fixtures/ppl_offer_api_v1/comparison-missing-scenario.json`
- Create: `db/tests/test_ppl_offer_m1_e2e.py`
- Create: `import/tests/test_ppl_offer_contract_parity.py`
- Create: `ios/EvidenceLedger/Tests/PplDecisionContractParityTests.swift`
- Modify: `ARCHITECTURE.md`
- Modify: `OPERATIONS.md`
- Modify: `docs/MANUAL.md`
- Modify: `README.md`
- Modify: `docs/superpowers/plans/2026-07-17-ppl-offer-decision-engine-milestone1.md`
- Create under gitignored scratch only:
  `.superpowers/sdd/ppl-offer-decision-m1-2026-07-17.md`

### Step 1: Run a synthetic end-to-end acceptance

On a reset local stack:

- [ ] provision two active synthetic local owners;
- [ ] verify a third authenticated account sees no business rows;
- [ ] create one vendor-bound direct-sales choice set with three options,
      including one single-deliverable option and one package option;
- [ ] correct one quote through a new revision;
- [ ] record and explicitly activate synthetic formula/risk versions with two
      approvals;
- [ ] enter complete hard-constraint and baseline-bound three-scenario sets in
      the formula-required metric/unit;
- [ ] seal an evaluation and retain its server-returned cutoff;
- [ ] retry the same request UUID and prove it replays one batch;
- [ ] insert a later revision and prove the persisted batch stays unchanged and
      a test-only as-of reseal at the original cutoff selects the old head;
- [ ] display the comparison in iOS;
- [ ] prove the stale batch cannot create a decision/booking, reconfirm scenarios
      and reseal, then record a compatible owner decision and reason;
- [ ] for the Gate-C choice, prove full BUY or pilot TEST booking is atomic,
      idempotent, and budget-locked;
- [ ] prove no accounting allocation was created; and
- [ ] replay the measurement tool and match snapshot/result hashes.

Persist command/output evidence in the gitignored task ledger, not synthetic
claims copied from memory.

### Step 2: Run all gates fresh

```bash
scripts/db_test.sh
scripts/import_test.sh
.venv/bin/python -m pytest tests/unit -q
SIM_DEVICE="iPhone 17 Pro" scripts/ci_local.sh
.venv/bin/python scripts/ci_smoke.py
env -u GIT_INDEX_FILE git diff --check
env -u GIT_INDEX_FILE git status --short --branch
```

- [ ] Check that test inventory only grows intentionally.
- [ ] Inspect `git diff`/`git show --stat` for scope and R-DATA violations.
- [ ] Confirm no provider URL, cookie, credential, real quote, or real risk value
      appears in tracked files.
- [ ] Confirm `app` and `decision` remain absent from PostgREST exposed schemas.
- [ ] Confirm only approved `biz.*` RPCs are executable by authenticated owners.
- [ ] Confirm viewer capability is read-only and nonmember/revoked state is not
      confused with an empty choice-set list.

### Step 3: Independent verification

- [ ] Launch a fresh read-only Codex verification of the complete task range.
- [ ] Require explicit verdicts for spec compliance, RLS/grants/view bypass,
      revision concurrency, formula/action math, cutoff leakage, evidence hash,
      import atomicity, R-DATA, and Swift fail-closed behavior.
- [ ] Record GO/NITS/FAIL and exact file:line evidence in the scratch ledger.
- [ ] Fix NITS/FAIL in a new focused commit and re-verify only the changed range.
- [ ] Confirm the verifier process has exited.

### Step 4: Update owner-facing truth

- [ ] Mark only actually shipped screens `[사용 가능]` in `docs/MANUAL.md`.
- [ ] Keep provider, probability, comparable, outcome, chat, and model sections
      `[예정]`.
- [ ] Document provisioning, policy activation, signed import, recovery, and
      troubleshooting in `OPERATIONS.md`.
- [ ] Update `ARCHITECTURE.md` topology, write/read paths, invariants, and exact
      fresh verification evidence.
- [ ] Update `README.md` quick start without presenting a recommendation as an
      automated purchase decision.

### Step 5: Completion boundary

- [ ] Commit: `docs: close PPL offer decision milestone 1`.
- [ ] Stop before push and request the separate owner push/PR authorization.
- [ ] Do not begin a provider adapter from this plan. Milestone 2 receives a new
      detailed plan after the owners review the useful internal workflow.

---

## Milestone 1 acceptance contract

Milestone 1 is GO only when all of the following are demonstrated from a fresh
local stack:

- exactly the two active owners can read commercial rows;
- only owners can call mutation/evaluation/decision RPCs;
- offer and choice-set corrections preserve immutable history;
- one vendor-bound choice set compares every option in that proposal, including
  multi-deliverable packages;
- all quote/VAT/cost inputs are explicit;
- all critical hard constraints are revision-bound with owner/source evidence;
- formula and risk versions have two distinct active-owner approvals and one
  serialized current activation each;
- manual scenarios never produce probability language or values;
- scenario metric/unit, baseline, target rule, monotonicity, scale, rounding
  mode, and rounding point are bound to the active formula;
- action reasons are deterministic, versioned, and visible;
- retrying a mutation cannot duplicate a revision, evaluation, decision, or
  booking;
- every displayed result was sealed before display and is replayable by hash;
- cutoff tests reconstruct historical heads and exclude future facts;
- owner decision is separate from engine posture;
- stale batches cannot be decided/booked, and compatible full/pilot bookings
  recheck budgets atomically;
- no external provider or market claim is involved;
- no quote/market row enters `ppl_allocations` or current P&L by accident;
- committed artifacts contain synthetic data only; and
- DB, import, unit, iOS, smoke, independent review, and diff checks are green.
