# Selling Package API v1

**Contract ID:** `selling-package-api-v1`

This additive contract exposes the product-first HS plus PPL/no-PPL decision.
It does not modify `ppl-offer-api-v1`.

## 1. Transport rules

- All ordinary access is through `biz` RPCs. The Windows client does not read
  package tables or mutable P&L views directly.
- Commands use the existing exact envelope keys
  `schema_version`, `request_id`, `expected_head_id`, and `body`.
- Reads use an exact `p_request` object. Commands use an exact `p_command`
  object. Capabilities receives no argument object.
- `schema_version` is exactly `1`; IDs are positive safe integers on the
  JavaScript client; UUID, UTC timestamp, date, SHA-256, canonical decimal,
  cursor, redacted-error, replay, cutoff, and pagination rules are inherited
  from `ppl-offer-api-v1`.
- Every response is exact-key decoded. A contract change creates a new contract
  identifier or schema version; it does not silently broaden v1.
- All money is a canonical KRW decimal string. The client never converts it to
  a JavaScript number.
- Authentication-first, exact-key rejection, command-envelope, warning,
  receipt/replay, PostgREST-error, reason/missing-field, and cursor rules are
  inherited from `ppl-offer-api-v1` §§1.2–3. Shared platform failures retain
  their documented `PPL_*` codes; the error `hint` is
  `selling-package-api-v1`. A package implementation may not add a caller-visible
  code, warning, reason, or missing-field value without revising this contract.

### 1.1 Package vocabulary additions

The package adapter accepts the inherited PPL warning/reason/missing values plus
only these additions:

```text
warnings:
SP_WARNING_MISSING_OPTIONAL_HS_TERM
SP_WARNING_HISTORICAL_SHADOW_ONLY

reason_codes:
hs_offer_draft
hs_commission_unmapped
hs_ppl_timing_incompatible
no_ppl_baseline
historical_shadow_only

missing_fields:
missing_sale_price
missing_unit_or_set_cost
missing_available_units
missing_hs_commission_mapping
missing_hs_fee
missing_hs_settlement_terms
missing_hs_returns_terms
missing_hs_cancellation_terms
missing_hs_make_good_terms
missing_hs_inventory_terms
missing_hs_source
missing_ppl_timing
missing_package_scenario
```

Warnings retain the inherited exact `code`, `field`, `message_ko` object.
Package reason arrays are sorted unique strings. Package missing-field objects
retain exact `code`, `path`, and `scope_id`; they never carry a guessed value.

## 2. Literal RPC inventory

Reads:

```text
get_selling_package_capabilities
get_selling_package_command_result
list_selling_products
list_selling_case_cards
list_hs_offer_cards
get_selling_package_scenario_requirements
get_selling_package_recommendation
get_selling_package_evidence
get_selling_package_revision_history
```

Commands:

```text
create_selling_case
revise_selling_case
record_hs_offer_revision
record_selling_package_candidate_links
record_selling_package_manual_scenarios
seal_selling_package_evaluation
record_selling_package_owner_decision
```

The PWA keeps this inventory in a `selling-package-api.ts` adapter. The PPL
adapter independently keeps the frozen eight-read/eight-command PPL inventory.
Source checks permit no dynamic RPC name and no package RPC outside those two
adapters.

### 2.1 Command head and success rules

Every command uses the inherited exact envelope. `expected_head_id` is binding:

| Operation | Rule |
|---|---|
| `create_selling_case` | null |
| `revise_selling_case` | current `body.selling_case_revision_id` |
| `record_hs_offer_revision` | null for create; current `body.hs_offer_revision_id` for revise |
| `record_selling_package_candidate_links` | `body.prior_link_set_id`, null only for the first set |
| `record_selling_package_manual_scenarios` | `body.prior_scenario_set_id`, null only for the first set |
| `seal_selling_package_evaluation` | current `body.selling_case_revision_id` |
| `record_selling_package_owner_decision` | `body.evaluation_batch_id` |

Successful `data` objects have exactly:

| Operation | Exact data keys |
|---|---|
| create/revise selling case | `selling_case_id`, `selling_case_revision_id` |
| record HS offer revision | `hs_offer_id`, `hs_offer_revision_id` |
| record candidate links | `link_set_id`, `link_count`, `generated_no_ppl_count` |
| record package scenarios | `scenario_set_id`, `candidate_count`, `value_count` |
| seal package evaluation | `evaluation_batch_id`, `winner_package_evaluation_id`, `candidate_count` |
| record owner decision | `owner_decision_id`, `evaluation_batch_id`, `package_evaluation_id` |

All IDs are positive int64 values except nullable
`winner_package_evaluation_id` and the conditionally nullable owner-decision
`package_evaluation_id`; counts are nonnegative safe integers. Receipts
store this complete success envelope under the exact package operation string.

## 3. Capabilities

`get_selling_package_capabilities()` returns the inherited read envelope. Its
`data` object has exactly:

```json
{
  "contract_id": "selling-package-api-v1",
  "feature_status": "design_only",
  "member_state": "owner",
  "can_read": true,
  "can_mutate": false,
  "ppl_contract_id": "ppl-offer-api-v1",
  "active_formula_version_id": null,
  "active_risk_policy_id": null,
  "active_policy_activation_id": null,
  "owner_ruling_required": true
}
```

`feature_status` is `design_only | policy_inactive | active`. Before the
reviewed migrations exist it is `design_only`. Without an approved active
formula/risk pair it is `policy_inactive`; sealing creates no batch.
`member_state` is `owner | viewer | nonmember | revoked`. Nonmembers and revoked
members receive the same exact data keys; both booleans are false and all three
active IDs are null. `contract_id` and `ppl_contract_id` are the exact literals
shown; `owner_ruling_required` is boolean. A viewer may read but cannot mutate.
`can_mutate` is true only for an active owner when the package surface exists;
it does not imply policy activation, booking, spend, or deployment authority.

### 3.1 Command recovery

`get_selling_package_command_result(p_request jsonb)` accepts exactly
`schema_version`, `operation`, and `request_id`. `operation` must be one of the
seven selling-package command strings in §2. It takes the same
actor/operation/request advisory lock as the command and may read only the
authenticated actor's receipt.

An applied response has exactly the inherited read envelope with
`data.state="applied"` and `data.response` equal to the stored command envelope,
with only its top-level `replayed` field changed to `true`. An absent response
has `data.state="confirmed_absent"` and `data.response=null`. A timeout,
transport failure, malformed result, or unknown state remains unresolved. The
client may resubmit only the exact retained command object with the same UUID;
it never synthesizes success or a replacement UUID.

## 4. Selling case

`list_selling_products(p_request jsonb)` accepts exactly `schema_version`,
`query` (text 1..100 or null), `limit`, and `after`. Its `data` has exactly
`snapshot_at`, `items`, and `next_cursor`. Each item has exactly `product_id`,
`name_ko`, and `created_at`. It reads only canonical `biz.products` rows and
orders by the inherited stable cursor tuple.

`list_selling_case_cards(p_request jsonb)` accepts exactly `schema_version`,
`product_id` (int64 or null), `query` (text 1..100 or null), `limit`, and
`after`. Its `data` has exactly `snapshot_at`, `items`, and `next_cursor`. Each
current-head item has exactly:

```text
selling_case_id, selling_case_revision_id, case_key, product_id,
product_name_ko, title, sale_price, unit_or_set_cost, available_units,
promotion_description, other_constraints, decision_deadline, source_ref,
confirmation_reason,
revision_reason, latest_link_set_id, latest_scenario_set_id,
latest_evaluation_batch_id, created_at
```

The three `latest_*` IDs are positive int64 or null and are display/recovery
pointers only; every command still revalidates the current server head.

The list does not infer a case from historical broadcasts or PPL allocations.

`create_selling_case.body` has exactly:

| Key | Type |
|---|---|
| `case_key` | key string |
| `product_id` | int64 |
| `title` | text 1..120 |
| `sale_price` | nonnegative canonical decimal |
| `unit_or_set_cost` | nonnegative canonical decimal |
| `available_units` | positive integer or null |
| `promotion_description` | text 1..500 or null |
| `other_constraints` | text 1..1000 or null |
| `decision_deadline` | UTC timestamp or null |
| `source_ref` | text 1..500 or null |
| `confirmation_reason` | text 1..500 |

`revise_selling_case.body` adds `selling_case_id`,
`selling_case_revision_id`, and `revision_reason`; it omits immutable
`case_key` and `product_id`. Every correction creates a new immutable revision.

## 5. Home-shopping offer revision

`record_hs_offer_revision.body` has exactly:

| Key | Type |
|---|---|
| `mode` | `create | revise` |
| `selling_case_id` | int64 |
| `hs_offer_id` | int64 or null |
| `hs_offer_revision_id` | int64 or null |
| `offer_key` | key string |
| `channel_id` | int64 |
| `proposed_start` | UTC timestamp |
| `proposed_end` | UTC timestamp later than start |
| `quote_expiry` | date or null |
| `commission_model` | `정률 | 반특 | 완특 | 직매입 | 반반특 | 정액` |
| `commission_rate` | nonnegative canonical decimal or null |
| `fixed_fee` | nonnegative canonical decimal or null |
| `per_settled_unit_fee` | nonnegative canonical decimal or null |
| `settlement_days` | integer 0..365 or null |
| `returns_terms` | text 1..500 or null |
| `cancellation_terms` | text 1..500 or null |
| `make_good_terms` | text 1..500 or null |
| `inventory_terms` | text 1..500 or null |
| `exclusivity_terms` | text 1..500 or null |
| `other_terms` | text 1..1000 or null |
| `state` | `draft | confirmed | withdrawn | expired` |
| `source_document_sha256` | SHA-256 or null |
| `source_ref` | text 1..500 or null |
| `confirmation_reason` | text 1..500 |
| `revision_reason` | text 1..500 |

Create mode requires null IDs and a new key. Revise mode requires both current
IDs and the same key. Commission tuples are structurally validated by the
active Gate-B formula mapping; an unknown or incomplete mapping is recordable
but cannot be evaluated.

`list_hs_offer_cards(p_request jsonb)` accepts exactly `schema_version`,
`selling_case_revision_id`, `state` (the lifecycle enum above or null), `limit`,
and `after`. Its `data` has exactly `selling_case_id`,
`selling_case_revision_id`, `snapshot_at`, `items`, and `next_cursor`. Each
current-head item has exactly the identity fields `hs_offer_id` and
`hs_offer_revision_id`, every §5 body field except `mode`, `hs_offer_id`, and
`hs_offer_revision_id`, plus `created_at`. Server order is preserved; a client
does not rank these cards.

## 6. PPL/no-PPL candidate links

`record_selling_package_candidate_links.body` has exactly:

| Key | Type |
|---|---|
| `selling_case_revision_id` | int64 |
| `prior_link_set_id` | int64 or null |
| `links` | array 0..200 |
| `confirmation_reason` | text 1..500 |

Each link has exactly:

| Key | Type |
|---|---|
| `client_ref` | unique key inside command |
| `hs_offer_revision_id` | int64 |
| `ppl_choice_set_revision_id` | int64 |
| `ppl_offer_revision_id` | int64 |
| `ppl_deliverable_ids` | nonempty sorted unique int64 array |
| `source_ref` | text 1..500 or null |

The server validates product, time-window, current-head, scope, and deliverable
ownership. It generates one no-PPL candidate for every current confirmed HS
offer revision; no client link represents no-PPL.

## 7. Manual package scenarios

`record_selling_package_manual_scenarios.body` has exactly:

| Key | Type |
|---|---|
| `selling_case_revision_id` | int64 |
| `prior_scenario_set_id` | int64 or null |
| `formula_version_id` | int64 |
| `scenario_mode` | exactly `owner_manual_package` in v1 |
| `baselines` | array 1..400 |
| `values` | array 3..1200 |
| `confirmation_reason` | text 1..500 |

Each baseline has exactly `client_ref`, `hs_offer_revision_id`, nullable
`ppl_offer_revision_id`, `ppl_mode`, `formula_rule_id`, `metric_code`,
`unit_code`, `source_ref`, and `assumption_rationale`. `ppl_mode` is
`ppl | no_ppl` and must agree with nullability. Each value has exactly
`baseline_client_ref`, `scenario`, and `value`; one `downside`, `base`, and
`upside` canonical decimal is required per baseline. The active formula defines
whether values represent sales, units, contribution, or another approved
metric. v1 does not accept probability.

`get_selling_package_scenario_requirements(p_request jsonb)` accepts exactly
`schema_version`, `selling_case_revision_id`, `limit`, and `after`. Its `data`
has exactly `feature_status`, `formula_version_id`, `risk_policy_id`,
`policy_activation_id`, `snapshot_at`, `items`, and `next_cursor`. Each item has
exactly `candidate_ref`, `hs_offer_revision_id`, `ppl_offer_revision_id`,
`ppl_mode`, and `rules`. Each rule has exactly `formula_rule_id`, `metric_code`,
`unit_code`, `input_allowed`, and `blocked_reason_code`. The server supplies
candidate/rule identity; the client supplies only owner scenario values and
rationale.

`feature_status` uses §3; the three policy IDs are positive int64 or null and
are all non-null only when active. `candidate_ref` is a key string; HS revision
is int64; PPL revision is int64 or null exactly by `ppl_mode`. `rules` is a
nonempty array. `formula_rule_id`, `metric_code`, and `unit_code` are non-null
positive-int64/key strings only when `input_allowed=true`; then
`blocked_reason_code` is null. When input is blocked, those three values are
null and `blocked_reason_code` is one closed inherited/package reason string.

## 8. Seal and recommendation

`seal_selling_package_evaluation.body` has exactly `selling_case_id` and
`selling_case_revision_id`. It accepts no client cutoff, formula selector,
score, action, rank, or winner.

At one server cutoff the backend:

1. selects current confirmed HS and linked PPL revisions;
2. adds no-PPL for every HS candidate;
3. validates hard constraints and active formula/risk policy;
4. calculates every feasible tuple;
5. assigns deterministic action, reason codes, missing fields, score and rank;
6. persists the complete snapshot and evidence; and
7. persists one winner, or null when no candidate is actionable.

`get_selling_package_recommendation(p_request jsonb)` accepts exactly
`schema_version`, `evaluation_batch_id`, `limit`, and `after`. Paging never
changes the sealed batch or server order.

`get_selling_package_recommendation` returns `data` with exactly:

| Key | Type |
|---|---|
| `evaluation_batch_id` | int64 |
| `selling_case_id` | int64 |
| `selling_case_revision_id` | int64 |
| `formula_version_id` | int64 |
| `risk_policy_id` | int64 |
| `policy_activation_id` | int64 |
| `decision_cutoff_at` | UTC timestamp |
| `snapshot_at` | UTC timestamp |
| `snapshot_sha256` | SHA-256 |
| `snapshot_hash_contract` | exactly `pg-jsonb-text-v1` |
| `stale` | boolean |
| `winner` | winner object or null |
| `items` | array 0..`limit` |
| `next_cursor` | cursor string or null |

`winner` is null or has exactly `package_evaluation_id`, `rank`,
`hs_offer_revision_id`, nullable `ppl_offer_revision_id`, `ppl_mode`
(`ppl | no_ppl`), and `manual_policy_action`.

Winner IDs and rank are positive int64/safe integers as applicable;
`ppl_offer_revision_id` is null exactly for no-PPL, and
`manual_policy_action` uses the enum below.

Every item has exactly the named keys below and these types:

```text
package_evaluation_id, rank, hs_offer_revision_id, ppl_offer_revision_id,
ppl_mode, hs_channel_id, hs_start, hs_end, ppl_channel_id, ppl_program_id,
ppl_start, ppl_end, ppl_timing_hours, hs_commission_amount, hs_fixed_fee,
ppl_all_in_cost, total_committed_cost, downside_contribution,
base_contribution, upside_contribution, downside_profit, base_profit,
upside_profit, required_contribution_to_break_even,
scenario_based_quote_ceiling, manual_policy_action,
reason_codes, missing_fields, evidence_grade, tie_break
```

| Keys | Type and nullability |
|---|---|
| `package_evaluation_id`, `hs_offer_revision_id`, `hs_channel_id` | positive int64 |
| `rank` | positive safe integer |
| `ppl_offer_revision_id`, `ppl_channel_id` | positive int64 for PPL; null for no-PPL |
| `ppl_program_id` | positive int64 or null for a reviewed keep-raw program; null for no-PPL |
| `ppl_mode` | `ppl | no_ppl` |
| `hs_start`, `hs_end` | UTC timestamp |
| `ppl_start`, `ppl_end` | UTC timestamp for PPL; null for no-PPL |
| `ppl_timing_hours` | canonical decimal for PPL; null for no-PPL |
| `hs_commission_amount`, `hs_fixed_fee`, `total_committed_cost` | canonical decimal or null |
| `ppl_all_in_cost` | canonical decimal or null for incomplete PPL; exactly `"0"` for no-PPL |
| contribution/profit, break-even, and ceiling fields | canonical decimal or null when required inputs are missing |
| `manual_policy_action` | closed calculated-action enum below |
| `reason_codes` | sorted unique inherited/package reason strings |
| `missing_fields` | sorted unique inherited/package missing-field objects |
| `evidence_grade` | `verified_source | owner_confirmed | descriptive_only | incomplete` |
| `tie_break` | exact object below |

For `ppl_mode=no_ppl`, every PPL identity/time field is null and
`ppl_all_in_cost` is `"0"`. For `ppl_mode=ppl`, only a reviewed keep-raw program
ID and an incomplete all-in cost may be null as specified above. Probability
and quantile fields do not exist in this v1 response.

`manual_policy_action` is exactly `BUY | NEGOTIATE | TEST | NEEDS_INFO | SKIP`.
Only `BUY`, `NEGOTIATE`, and `TEST` are winner-eligible; these remain calculated
postures rather than booking authority.

`tie_break` has exactly `action_precedence`, `base_profit`,
`downside_profit`, `total_committed_cost`, `hs_start`,
`hs_offer_revision_id`, and `ppl_offer_revision_id_or_zero`. It is persisted
evidence, not a client instruction to sort. `action_precedence` is exactly
`1=BUY`, `2=NEGOTIATE`, `3=TEST`, `4=NEEDS_INFO`, `5=SKIP`; profit values sort
higher first, cost sorts lower first, time sorts earlier first, and IDs sort
lower first. Null profit or cost sorts after every non-null value. Rank is ascending
from `1`; ties are impossible after the final revision-ID keys. The client
preserves the returned order.

Tie-break types are: integer 1..5 for `action_precedence`; canonical decimal or
null for both profit values and total cost; UTC timestamp for `hs_start`;
positive int64 for `hs_offer_revision_id`; and integer 0..int64-max for
`ppl_offer_revision_id_or_zero`, where zero means no-PPL. A winner-eligible item
has non-null base/downside profit and total cost.

## 9. Evidence and history

`get_selling_package_evidence(p_request jsonb)` accepts exactly
`schema_version`, `evaluation_batch_id`, `package_evaluation_id` (int64 or
null), `section`, `limit`, and `after`. `section` is one of
`input_bindings | hs_terms | ppl_terms | constraints | scenarios | historical_shadow | calculation | ranking`.
Its `data` has exactly `evaluation_batch_id`, `package_evaluation_id`, `section`,
`snapshot_at`, `items`, and `next_cursor`. Every item has exactly:

```text
evidence_item_id, fact_key, display_value, entity_kind, entity_id,
revision_id, source_ref, evidence_id, disposition, reason_code, cutoff_at,
evidence_grade
```

`display_value`, `revision_id`, `source_ref`, and `evidence_id` may be null.
`disposition` is `included | excluded`; an excluded item requires a non-null
reason code. This projection exposes reviewed facts and bindings, never a raw
source-row object.

Evidence item types are:

| Key | Type |
|---|---|
| `evidence_item_id`, `entity_id` | positive int64 |
| `fact_key` | key string |
| `display_value` | text or null |
| `entity_kind` | `selling_case | hs_offer | ppl_offer | ppl_deliverable | formula | risk_policy | scenario | historical_row | calculation | ranking` |
| `revision_id`, `evidence_id` | positive int64 or null |
| `source_ref` | text 1..500 or null |
| `disposition` | `included | excluded` |
| `reason_code` | inherited/package reason string or null; required when excluded |
| `cutoff_at` | UTC timestamp |
| `evidence_grade` | `verified_source | owner_confirmed | descriptive_only | incomplete` |

`historical_shadow` is non-actionable in v1. It may cite descriptive settled
comparables but cannot change action, score, rank, or winner.

Revision history covers `selling_case | hs_offer | candidate_links | scenario |
evaluation | owner_decision`.
`get_selling_package_revision_history(p_request jsonb)` accepts exactly
`schema_version`, `selling_case_id`, `kind`, `limit`, and `after`. Its `data`
has exactly `selling_case_id`, `kind`, `snapshot_at`, `items`, and
`next_cursor`. Each normalized item has exactly `history_item_id`, `kind`,
`entity_id`, `revision_id`, `supersedes_revision_id`, `state`, `reason`,
`actor_id`, and `recorded_at`; the three revision/state/reason fields are null
when inapplicable. Owner decisions remain append-only and never rewrite the
sealed winner.

History IDs are positive int64 except nullable `revision_id` and
`supersedes_revision_id`; `kind` is the requested history enum; `state` is a key
string or null; `reason` is text 1..500 or null; `actor_id` is a canonical UUID;
and `recorded_at` is a UTC timestamp.

## 10. Owner action and effects

`record_selling_package_owner_decision.body` has exactly `selling_case_id`,
`selling_case_revision_id`, `evaluation_batch_id`, `package_evaluation_id`,
`owner_action`, and `reason`. Owner action is
`accept | negotiate | test | skip | request_info`; reason is text 1..500.
`package_evaluation_id` is required for accept/negotiate/test and may be null
only for skip/request_info. The server binds the current sealed batch and, when
present, an evaluation belonging to it. It records intent only.
Booking, spend, provider contact, deployment, and managed database operations
remain separately authorized external effects.
