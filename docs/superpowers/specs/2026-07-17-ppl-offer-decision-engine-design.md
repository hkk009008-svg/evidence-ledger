# PPL Offer Decision Engine — Milestone 1 Design Amendment

**Status:** Approved planning amendment; runtime implementation is not shipped.

**Parent design:**
`docs/superpowers/specs/2026-07-02-evidence-ledger-design.md`

**Wire contract:** `docs/domain/ppl-offer-api-v1.md`

## 1. Decision and narrow purpose

The next bounded product slice is a direct-sales PPL offer comparison workflow.
It lets an authenticated owner record one vendor proposal as one choice set,
preserve revisions of every option and promised deliverable, enter owner-
confirmed manual scenarios, request a deterministic server-sealed comparison,
and separately record the human decision.

Milestone 1 supports only `direct_sales` evaluation. `brand_awareness` and
`hybrid` may be recorded for history, but the engine abstains because no owner-
approved non-financial valuation policy exists. It never invents a monetary
value for exposure, audience, buzz, strategic usefulness, a refund, or a
make-good.

The calculated posture vocabulary is fixed at `BUY`, `NEGOTIATE`, `TEST`,
`SKIP`, and `NEEDS_INFO`. These are transparent calculation states, not purchase
authority. Only a separate append-only owner action can create a booking, and
only after the server rechecks current revisions, policy, and budgets. The human
owners retain final commercial authority.

Broad grounded chat, learning, prediction grading, recommendation calibration,
and the other phases in the 2026-07-02 design are deferred, not deleted. This
vertical slice adds a bounded decision workflow without superseding the parent
design's trust fences or long-term phases.

## 2. Verified starting point

Task 0 is documentation only. The current runtime contains no PPL-offer,
command-receipt, formula-version, risk-policy, or manual-policy-action production
surface:

```text
$ rg -n -i 'ppl_offer|command_receipts|manual_policy_action|decision_cutoff|formula_versions|risk_policies' supabase db scripts import ios tests
[no output; exit 1]
```

The migration source currently has 16 files and its terminal filename is
`20260708000200_entry_validations.sql`:

```text
$ find supabase/migrations -maxdepth 1 -name '*.sql' -print | wc -l
      16
$ find supabase/migrations -maxdepth 1 -name '*.sql' -print | sort | tail -1
supabase/migrations/20260708000200_entry_validations.sql
```

The current iOS sources contain no RPC or direct mutation call:

```text
$ rg -n '\.(rpc|insert|update|delete|upsert)\(' ios/EvidenceLedger/Sources
[no output; exit 1]
```

These commands were run from `codex/ppl-offer-decision-m1` at
`2b6f3c6242ed87918a4dde17a7db8e887a6020fd` on 2026-07-17. Runtime work below
is therefore planned, never described as available.

## 3. Product surface

The only new Milestone-1 product client is the installable, internet-required
Windows PWA bound by
`docs/superpowers/specs/2026-07-17-ppl-offer-windows-pwa-design.md`. After
backend capability detection, it may expose Korean bounded reference selection,
manual offer/scenario entry, sealed comparison, evidence/history, and a distinct
owner-decision action. It performs no direct PPL table/view read and uses only
the frozen ordinary-workflow RPC allowlist. If the capability RPC is absent or
unsupported, it exposes no partial PPL workflow.

The existing SwiftUI app retains its current broadcast and monthly-PPL screens
but receives no new PPL decision work in this milestone. This client pivot does
not change the frozen server wire or its documented legacy Swift transport
profile.

CSV/XLSX is a trusted administration lane, not a second product and not a client
write API. Whether that lane is activated is an owner Gate-D decision. The
ordinary PWA receives no table/view access, service-role credential, provider
credential, model secret, formula implementation, or business-calculation code.

Milestone 1 has no provider, network-acquisition, public collection, authenticated
scraping, cookie replay, CAPTCHA bypass, paywall bypass, AI extraction, PDF,
email, image, KakaoTalk, market-data, probability, or predictive-model path.
Provider posture is disabled, not silently stubbed.

## 4. Authority and evidence hierarchy

When sources disagree, authority is ordered as follows:

1. Settled internal home-shopping results are authoritative outcomes.
2. An owner-confirmed vendor document revision is authoritative for quoted PPL
   terms.
3. An owner-verified delivery revision is authoritative for what aired.
4. Licensed external data, in a later separately approved milestone, is only
   contextual market evidence.
5. Trend ratios are contextual indicators, never sales or absolute demand.
6. Machine-extracted fields are provisional until an owner confirms every
   financial and contractual field.

M1 records item 2 and owner-entered manual scenarios for prospective offer
calculation. Item 1 remains the authoritative settled outcome record but is not
an M1 calculator input or snapshot selector; using it for a later baseline,
attribution, or learning model requires a separate reviewed design. Quote facts
never enter `biz.ppl_allocations`; external/provider facts do not exist in this
milestone. Existing P&L arithmetic must classify internal allocations positively
as `source IN ('form','excel_import')` and agency reconciliation exactly as
`source='agency_excel_import'` before new PPL-adjacent sources are introduced.

## 5. Domain and schema boundaries

### 5.1 `app` — private authorization and receipts

`app` remains outside PostgREST exposed schemas. It holds the at-most-two active
member registry, fixed membership predicates, ungranted require helpers, and
actor-scoped command receipts. A receipt is never table-readable by a client;
`get_ppl_command_result` returns only the current actor's success or
`confirmed_absent` while holding the same command lock.

Every exposed mutation checks active-owner status before inspecting or casting
the JSON payload. An authenticated call with no usable `sub` claim is not a
trusted import. Existing local import compatibility moves to explicitly
ungranted trusted helpers; null auth identity is never itself authorization.

### 5.2 `biz` — member-readable identities, immutable revisions, and RPCs

`biz` holds stable vendor, choice-set, and option identities; immutable vendor,
choice-set, and offer revisions; revision-bound targets, deliverables, hard-
constraint facts, lifecycle events; and later append-only owner decisions and
bookings. One choice set belongs to one vendor and product; every option in that
set inherits that vendor. A package may contain multiple deliverables, so
program/channel/time promises live on deliverables rather than one offer header.

Each revision chain has one root, one use per parent, the same stable identity
on both sides, a server-generated contiguous revision number, and one current
head defined by absence of a successor. Corrections add rows; clients cannot
update, delete, truncate, or directly insert. An identity-row lock plus explicit
expected-head comparison turns a revision race into `PPL_STALE_HEAD`.

All current exposed `biz` views, including nested `latest_results`,
`slot_pnl`, and `ppl_monthly`, use invoker security so base-table RLS remains
effective. New `biz`-only head views do the same. Cross-schema presentations use
fixed, member-checking definer RPCs rather than granting the client access to
private tables.

### 5.3 `decision` — private policy, scenarios, and sealed evaluations

`decision` remains outside exposed schemas and has no client table grants. It
holds immutable formula/risk versions, exact two-owner approvals, serialized
pair activation events, manual scenario baselines/values, evaluation batches,
per-offer evaluations, and table-specific as-of selectors.

No migration contains a guessed active formula, rate, risk amount, timezone,
package allocation, action truth table, or rounding rule. After Tasks 1 and 2
receive independent reviewed GO, Task 3A may land one reviewed local commit of
generic policy/evaluation infrastructure. Before Gate B/C, that commit contains
no formula document or private owner values; policy creation/approval structures
exist fail-closed, there is no active pair, scenario requirements remain
disabled, and sealing returns `PPL_POLICY_INACTIVE` without creating a batch.
Task 3B remains separately blocked on Gates B/C for the formula document,
gitignored private policy configuration, two-owner approval, and live pair
activation.

### 5.4 `trust` — import and evaluation evidence

New import/evaluation evidence kinds extend the existing append-only hash chain.
An evaluation transaction selects the server cutoff and as-of rows, calculates,
inserts the exact snapshot and per-offer results, appends evidence, and only then
returns a presentation derived from persisted rows. A trusted file load first
finishes pure parsing and owner-review validation, then performs every domain
and evidence write in one transaction; any reject rolls back all of it.

## 6. Revision, cutoff, snapshot, and replay contract

Current-head views are presentation conveniences, never historical selectors.
Task 3 defines a separate selector per table because time columns differ:
vendor/choice/offer/scenario rows use their immutable `created_at`; policy pair
activation uses `activated_at`; booking spend uses server `booked_at`. A
candidate is at or before the cutoff and has no same-identity successor at or
before that cutoff. Legacy settled `broadcast_results` remain authoritative
outcome data, but they are not calculator inputs or snapshot selectors in M1;
binding them into a later decision model requires a separate reviewed plan and
the same commit-stable writer protocol.

The public seal RPC rejects every client cutoff. After acquiring the shared
transaction serialization barrier, it calls the private monotonic wall-clock
stamp helper and supplies that observed server timestamp as the cutoff. The
helper persists one watermark, returns only a real wall-clock value strictly
greater than the prior watermark, and fails closed rather than synthesizing a
future time if the clock stalls or regresses. Only an ungranted database-test
helper may accept a fixed synthetic cutoff. A sealed batch remains immutable
after later revisions; a later owner action fails if the exact choice, offer,
scenario, formula, risk, or activation binding is no longer current.

The complete M1 snapshot is JSONB with deterministic arrays. It includes the
contract/hash labels, cutoff, exact identity/revision IDs, all raw quote/cost
inputs, constraint facts, target/deliverable bindings, formula rule IDs and
rounding metadata, approvals/activation IDs, scenario/baseline/value IDs,
booked-spend inputs, outputs, reasons, missing fields, and warnings. Arrays sort
by the stable rules in the Task-3 child plan. Snapshot bytes are UTF-8
`input_snapshot::jsonb::text`; SHA-256 contract is `pg-jsonb-text-v1`, not RFC
8785. Golden database tests pin the exact text and digest.

Command replay is separate but uses the same labeled representation. The server
serializes actor/operation/request UUID, compares the semantic JSONB digest,
executes once, and stores the complete success envelope in the same transaction.
Identical retry changes only `replayed`; changed semantic payload conflicts;
failure leaves no success receipt. Each client follows its reviewed transport
profile. The Windows PWA keeps the exact envelope in memory only, persists only
actor-scoped operation/request/time metadata, and resolves ambiguity through
the recovery RPC; it never reuses a UUID after the body is lost unless recovery
first proves the original was absent and the owner explicitly retires it. The
legacy Swift profile remains documented in the frozen API but is not implemented
as part of this PWA milestone.

## 7. Financial and risk boundary

M1 stores source-visible quote, VAT-exclusive base, quoted VAT,
nonrecoverable VAT, agency fee, production cost, and other cost separately.
`included`, `excluded`, and `not_applicable` VAT tuples must be internally
consistent; `unknown` is recordable but not evaluable. No VAT rate is inferred.
A negotiated amount is a new explicit offer revision, including a newly
confirmed VAT tuple; prose does not mutate money.

The existing `biz.slot_pnl` formula and entry plausibility caps are not the PPL
offer formula. Existing owner rulings about historical negative net results or
unsettled commission models do not answer prospective returns, marginal
contribution, fixed-fee treatment, package allocation, break-even, rounding,
budget, downside, or action semantics. The engine must not reuse them by
analogy.

Manual downside/base/upside values have no probability meaning. Probability and
quantile fields remain null. Unknown VAT, missing required terms, missing formula
mapping, unresolved denominator/allocation, or missing active policy cannot be
upgraded by strategy text. A calculated action never purchases.

## 8. Lifecycle

```text
vendor-bound choice-set revision
  -> immutable offer revisions and deliverables
  -> owner-confirmed manual scenarios
  -> server-sealed evaluation batch
  -> displayed comparison and evidence
  -> append-only owner decision
  -> optional compatible booking
  -> later delivery revision and settled outcome linkage (deferred)
```

`negotiate` and `request_info` are nonterminal and require revised facts,
explicit scenario reconfirmation for the new offer revision, and a fresh seal.
`declined`, `expired`, `cancelled`, and `booked` are terminal. An explicit owner
reopen revision may resume a declined/expired/cancelled set; a booked set does
not reopen in M1. Neither a full nor pilot booking writes an accounting placement
or allocation in M1.

## 9. One batched owner activation packet

Task 0 records one packet; it does not answer it. The owners must answer the
applicable lines together and the answers must be persisted as private owner
evidence plus versioned policy/format records. Sensitive values and real examples
stay out of git.

### Gate B — financial formula

1. Select the target metric and the exact rule for every supported commission
   model, including null/unsettled terms.
2. Decide whether scenario inputs are already net of returns/cancellations and
   how returns, cancellations, slot fixed fee, vendor fee, set cost, stockout,
   agency/production/other costs, VAT, refund/make-good, package allocation, and
   timing enter or do not enter each formula.
3. Choose sales, units, both, or campaign contribution for break-even; decide
   multi-target cost allocation or explicitly prohibit target-level break-even.
4. Fix decimal scale, allowed rounding mode, rounding point, final-KRW rounding,
   unit rounding, negative-value handling, and whether threshold comparisons use
   pre- or post-rounded values.

### Gate C — risk and action policy

5. Set downside, choice-set, monthly, and experimental limits; risk reserve;
   business timezone; the commitment-month rule; manual BUY permission; and
   pilot-booking permission.
6. Approve one complete ordered truth table for all five calculated actions,
   including inactive policy, stale/expired/withdrawn offer, hard fail, unknown/
   missing facts, invalid scenarios, every budget, downside, ceiling, manual-BUY,
   and non-financial strategy text.

### Gate D — initial formats

7. Choose the initial input surface: Windows-PWA manual form only or that form plus the
   exact CSV/XLSX contract in the Task-4 child plan. PDF, email, image,
   KakaoTalk, and AI extraction remain excluded either way.

The binding wire disposition is effective only after two distinct current
active owners record the same ruling digest/status and capability reports
`manual_only` or `manual_csv_xlsx` rather than `owner_ruling_required`.
`manual_only` records Task 4 exactly `SKIPPED-NOT-APPLICABLE`, creates no Task-4
file or commit, and allows Task 5 to proceed once Task 3 is GO.
`manual_csv_xlsx` activates the file-lane dependency: Task 4 must reach committed
GO before Task 5 proceeds. Neither branch lets an implementer infer the ruling.

Gate E provider acquisition is disabled for this milestone and is not part of
this packet. A future provider milestone requires a separate rights record and
plan.

## 10. Fail-closed dispatch state

- Task 1 is reviewed GO at local commit `9a50d8e`. Task 2 has independent plan
  GO and is the next dispatchable implementation task; its production result is
  not GO until its own tests and reviews complete.
- Task 3A generic fail-closed infrastructure is dispatchable only after Task 2
  receives reviewed implementation GO. It may receive one
  reviewed local infrastructure commit, with no formula document, private owner
  values, approval receipts, or activation. Task 3B remains dispatch-blocked on
  Gate B and Gate C; those rulings separately authorize the formula document,
  gitignored private policy configuration, two distinct active-owner approvals,
  and live pair activation. Task 3 as a whole is not GO until both slices pass
  independent review.
- Task 4 is conditional on Gate D. `manual_only` terminates it as the recorded
  `SKIPPED-NOT-APPLICABLE` outcome with no Task-4 commit. `manual_csv_xlsx`
  dispatches it only after the formula/scenario fields required by the file lane
  are frozen, and that branch must obtain committed GO.
- Task 5A foundation/wire is dispatchable after Task 2 reviewed GO. Tasks
  5B–5D remain blocked on Task 3 GO and a terminal Gate-D disposition. Under
  `manual_only`, the recorded Task-4 skip satisfies the format dependency;
  under `manual_csv_xlsx`, Task 4 committed GO is additionally required. No
  active workflow is claimed before those gates.
- Task 6 is blocked on Tasks 1, 2, 3, and 5 committed GO plus the terminal
  Gate-D disposition. Its `manual_only` branch requires the recorded Task-4
  skip and proves every file-import production surface absent; its
  `manual_csv_xlsx` branch requires Task 4 committed GO and exercises import
  parity. Documentation alone satisfies neither branch.

Each independently authorized production slice gets exactly one commit,
followed by independent spec and executability/code-quality review and the
repo's required fresh verification. Task 3 is explicitly two slices: one
Task-3A infrastructure commit and one separately authorized Task-3B formula-doc
commit when Gates B/C permit it; private values, approval receipts, and live
activation remain untracked operations data. Task 5 is explicitly four
sequential reviewed slices (5A foundation/wire, 5B session/recovery, 5C
workflow/UI, and 5D installability/security/CI), each with its own local commit.
Task 0 itself creates no production SQL, Python, product-client, provider, or
real-data path.

## 11. Non-goals

- autonomous buying or portfolio optimization;
- cross-vendor comparison groups beyond one vendor-bound choice set;
- empirical probability, quantile, model, causal-lift, or confidence claims;
- provider, scraping, market lake, trend, competitor-sales, or licensed-feed
  acquisition;
- PDF/email/image/chat extraction or model-written financial fields;
- a second PPL product client, an iOS PPL workflow, or an offline business-data
  mode;
- accounting placement/allocation creation from a quote or booking;
- delivery/outcome attribution, comparables, or learning-loop activation; and
- deleting the parent design's chat/learning phases.
