# PPL offer API contract v1

**Contract identifier:** `ppl-offer-api-v1`

**Status:** Binding wire contract for the planned Milestone-1 vertical slice.
No runtime endpoint described here exists merely because this document exists.
Task 1 and Task 2 may implement fail-closed authorization and domain surfaces
after review. Calculation, import, and iOS activation remain subject to the
owner gates listed in the design amendment.

This document freezes the boundary shared by Postgres, the trusted Python
administration lane, and the existing SwiftUI app. A consumer must reject an
unknown schema version, enum, error code, warning code, reason code, missing
field code, or response key. A server must reject unknown or forbidden request
keys instead of ignoring them.

## 1. Normative conventions

The words MUST, MUST NOT, REQUIRED, SHALL, SHALL NOT, SHOULD, SHOULD NOT, and MAY
are normative. JSON examples use synthetic identifiers and values only.

### 1.1 RPC signatures and argument names

Every function is in schema `biz`. `get_ppl_decision_capabilities()` is the only
zero-argument function. Every other function has exactly one `jsonb` argument
with the exact argument name below.

| Operation string | SQL signature | Kind | Task owner |
|---|---|---|---|
| `get_ppl_decision_capabilities` | `biz.get_ppl_decision_capabilities() returns jsonb` | read | Task 3; fail-closed shell may land earlier only by plan amendment |
| `get_ppl_command_result` | `biz.get_ppl_command_result(p_request jsonb) returns jsonb` | read/recovery | Task 2 |
| `list_ppl_reference_data` | `biz.list_ppl_reference_data(p_request jsonb) returns jsonb` | read | Task 2 |
| `get_ppl_scenario_requirements` | `biz.get_ppl_scenario_requirements(p_request jsonb) returns jsonb` | read | Task 3 |
| `list_ppl_choice_set_cards` | `biz.list_ppl_choice_set_cards(p_request jsonb) returns jsonb` | read | Task 3 |
| `get_ppl_offer_comparison` | `biz.get_ppl_offer_comparison(p_request jsonb) returns jsonb` | read | Task 3 |
| `get_ppl_offer_evidence` | `biz.get_ppl_offer_evidence(p_request jsonb) returns jsonb` | read | Task 3 |
| `get_ppl_revision_history` | `biz.get_ppl_revision_history(p_request jsonb) returns jsonb` | read | Task 3 |
| `create_ppl_vendor` | `biz.create_ppl_vendor(p_command jsonb) returns jsonb` | command | Task 2 |
| `revise_ppl_vendor` | `biz.revise_ppl_vendor(p_command jsonb) returns jsonb` | command | Task 2 |
| `create_ppl_choice_set` | `biz.create_ppl_choice_set(p_command jsonb) returns jsonb` | command | Task 2 |
| `revise_ppl_choice_set` | `biz.revise_ppl_choice_set(p_command jsonb) returns jsonb` | command | Task 2 |
| `record_ppl_offer_revision` | `biz.record_ppl_offer_revision(p_command jsonb) returns jsonb` | command | Task 2 |
| `record_ppl_manual_scenarios` | `biz.record_ppl_manual_scenarios(p_command jsonb) returns jsonb` | command | Task 3 |
| `create_ppl_formula_version` | `biz.create_ppl_formula_version(p_command jsonb) returns jsonb` | command | Task 3 operations only |
| `approve_ppl_formula_version` | `biz.approve_ppl_formula_version(p_command jsonb) returns jsonb` | command | Task 3 operations only |
| `create_ppl_risk_policy` | `biz.create_ppl_risk_policy(p_command jsonb) returns jsonb` | command | Task 3 operations only |
| `approve_ppl_risk_policy` | `biz.approve_ppl_risk_policy(p_command jsonb) returns jsonb` | command | Task 3 operations only |
| `activate_ppl_policy_pair` | `biz.activate_ppl_policy_pair(p_command jsonb) returns jsonb` | command | Task 3 operations only |
| `record_ppl_initial_format_ruling` | `biz.record_ppl_initial_format_ruling(p_command jsonb) returns jsonb` | command | Task 3 operations only; Gate D |
| `seal_ppl_offer_evaluation` | `biz.seal_ppl_offer_evaluation(p_command jsonb) returns jsonb` | command | Task 3 |
| `record_ppl_owner_decision` | `biz.record_ppl_owner_decision(p_command jsonb) returns jsonb` | command | Task 3 |
| `approve_ppl_offer_import` | `biz.approve_ppl_offer_import(p_command jsonb) returns jsonb` | command | Task 4 operations only |

There is no public provider, model, scraping, market-data, placement, allocation,
or arbitrary-SQL RPC in v1.

### 1.2 Authentication order

Except for the capability function, every public function MUST perform its
active-member or active-owner check as its first executable statement. It MUST
not inspect a JSON key, cast a JSON value, resolve an entity, acquire a domain
lock, or query commercial rows first. A caller executing as `authenticated`
with no usable `sub` claim is not a trusted importer and receives
`PPL_NOT_MEMBER`.

The capability function may inspect only `auth.uid()` and `app.members`; it
returns no commercial data to a nonmember or revoked member. Anonymous callers
have no EXECUTE grant. Trusted local imports use separate ungranted helpers and
never infer trust merely from a null `auth.uid()`.

### 1.3 Scalars

| Logical type | JSON encoding | Required validation |
|---|---|---|
| `int64` | JSON integer | `1` through `9223372036854775807` for IDs; no string IDs and no fractional values |
| `uuid` | lowercase JSON string | RFC 4122 canonical lowercase form, for example `11111111-1111-4111-8111-111111111111` |
| `decimal` | JSON string | `^-?(0|[1-9][0-9]*)(\.[0-9]+)?$`; leading `+`, exponent notation, leading zeroes, `-0`, NaN, and infinity are invalid |
| rounded KRW money | JSON string | canonical decimal grammar with zero fractional digits and at most 18 integer digits, excluding a leading minus sign |
| timestamp | JSON string | RFC 3339 UTC, exactly `YYYY-MM-DDTHH:MM:SS[.fraction]Z`; offsets other than `Z` are rejected |
| date | JSON string | exactly `YYYY-MM-DD` |
| SHA-256 | lowercase JSON string | exactly 64 hexadecimal characters |
| absence | JSON null | empty strings and magic zeroes never mean absence |

Text is UTF-8, MUST contain no NUL, and is length-limited after Unicode scalar
decoding. Keys use these limits: `vendor_key`, `choice_set_key`, and `option_key`
match `^[a-z][a-z0-9_-]{0,63}$`; labels/titles are 1..120 characters; reasons,
references, terms, and notes are 1..500 characters when non-null; a free-text
description is at most 1,000 characters. The server does not normalize or
silently trim keys. Leading or trailing whitespace in a non-null text field is
invalid.

### 1.4 Recursive key rejection

At every object level, the implementation computes `object_keys - allowlist`.
The lexicographically first unknown path raises `PPL_UNKNOWN_FIELD`. Server-owned
fields at any depth raise `PPL_FORBIDDEN_FIELD` even if they are also unknown.
Forbidden leaf names are:

```text
actor actor_id user_id owner_id created_by entered_by approved_by
created_at entered_at approved_at revision_no payload_sha256 snapshot_sha256
chain_hash content_sha256 decision_cutoff_at manual_policy_action owner_action
booking_id status replayed source request_hash
```

The server may explicitly allow a same-spelled domain field only where this
document lists it; `source_ref` and `source_document_sha256` are allowed source
evidence fields, while `source`, `source_document_hash`, and `snapshot_sha256`
remain forbidden.

### 1.5 Command envelope and command-specific head rule

Every command body is exactly:

```json
{
  "schema_version": 1,
  "request_id": "11111111-1111-4111-8111-111111111111",
  "expected_head_id": null,
  "body": {}
}
```

Envelope keys are required; no additional key is allowed. The command-specific
meaning of `expected_head_id` is binding:

| Operation | `expected_head_id` rule |
|---|---|
| `create_ppl_vendor` | MUST be null |
| `revise_ppl_vendor` | MUST equal the current `vendor_revision_id` named in `body.vendor_revision_id` |
| `create_ppl_choice_set` | MUST be null |
| `revise_ppl_choice_set` | MUST equal the current `choice_set_revision_id` named in `body.choice_set_revision_id` |
| `record_ppl_offer_revision` with `body.mode=create` | MUST be null; `body.option_id` and `body.offer_revision_id` MUST be null |
| `record_ppl_offer_revision` with `body.mode=revise` | MUST equal both the current offer revision and `body.offer_revision_id`; `body.option_id` is required |
| `record_ppl_manual_scenarios` | MUST equal `body.offer_revision_id`, which MUST still be the option head |
| `create_ppl_formula_version` | MUST be null |
| `approve_ppl_formula_version` | MUST equal `body.formula_version_id`; approval binds that immutable row and digest |
| `create_ppl_risk_policy` | MUST be null |
| `approve_ppl_risk_policy` | MUST equal `body.risk_policy_id`; approval binds that immutable row and digest |
| `activate_ppl_policy_pair` | MUST be null for the first activation; otherwise MUST equal the current activation event ID |
| `record_ppl_initial_format_ruling` | MUST be null |
| `seal_ppl_offer_evaluation` | MUST equal `body.choice_set_revision_id`, which MUST still be the choice-set head |
| `record_ppl_owner_decision` | MUST equal `body.evaluation_batch_id`; current-binding checks still run and may raise `PPL_STALE_EVALUATION` |
| `approve_ppl_offer_import` | MUST be null |

A non-null head is an `int64`. A mismatch is `PPL_STALE_HEAD`, except a no-longer
current sealed batch is `PPL_STALE_EVALUATION`.

### 1.6 Success envelope and idempotency

Every successful command returns exactly:

```json
{
  "schema_version": 1,
  "request_id": "11111111-1111-4111-8111-111111111111",
  "replayed": false,
  "data": {},
  "warnings": []
}
```

`warnings` is ordered by `code ASC, field ASC NULLS FIRST, message_ko ASC`. A
warning item has exactly `code`, `field`, and `message_ko`; `field` is a JSON
Pointer string or null. Warning codes are limited to:

```text
PPL_WARNING_KEEP_RAW_PROGRAM
PPL_WARNING_MISSING_OPTIONAL_TERM
PPL_WARNING_POLICY_INACTIVE
PPL_WARNING_STALE_DISPLAY_ONLY
PPL_WARNING_UNSUPPORTED_OBJECTIVE
```

The receipt identity is `(auth.uid(), operation, request_id)`. Before executing
the domain command, the wrapper takes
`pg_advisory_xact_lock(hashtextextended(auth.uid()::text || ':' || operation || ':' || request_id::text, 0))`.
It computes
`payload_sha256 = encode(digest(convert_to(p_command::jsonb::text,'UTF8'),'sha256'),'hex')`
and records hash contract `pg-jsonb-text-v1`. JSON object-key order and whitespace
therefore do not affect identity; array order and values do.

The receipt stores the complete successful envelope with `replayed=false` in the
same transaction as domain rows. An identical retry returns the stored envelope
with only top-level `replayed` changed to true. A changed semantic payload under
the same identity raises `PPL_IDEMPOTENCY_CONFLICT`. A failed transaction stores
no success receipt. Receipts have RLS enabled but no client table policy or
table grant; only actor-scoped `get_ppl_command_result` can read them.

## 2. Error, reason, and missing-field contracts

### 2.1 PostgREST error wire

Every expected error is raised with `message=<PPL code>`, `detail=<compact JSON
string>`, and `hint=ppl-offer-api-v1`. PostgREST returns exactly this shape:

```json
{
  "code": "P0001",
  "details": "{\"code\":\"PPL_UNKNOWN_FIELD\",\"detail\":null,\"message_ko\":\"허용되지 않은 필드입니다.\",\"path\":\"/body/extra\"}",
  "hint": "ppl-offer-api-v1",
  "message": "PPL_UNKNOWN_FIELD"
}
```

`details` is a JSON-encoded object with exactly `code`, `detail`, `message_ko`,
and `path`, emitted by `jsonb_build_object(... )::text`; clients MUST decode it
once. `detail` is null or a documented non-sensitive token/string map. `path` is
null or a JSON Pointer. No constraint name, SQL text, table name, stack trace, or
raw payload may appear.

Authorization uses SQLSTATE `42501` and HTTP 403. Every other expected v1 error
uses SQLSTATE `P0001` and HTTP 400. Unmapped internal failures are logged
server-side and exposed as `PPL_INTERNAL` with null detail/path; they never leak
raw SQL. Swift branches on `details.code`, verifies it equals `message`, and
rejects an unknown code as a transport-contract failure.

| PPL code | Meaning |
|---|---|
| `PPL_SCHEMA_UNSUPPORTED` | `schema_version` is not integer `1` |
| `PPL_NOT_MEMBER` | no active member for authenticated `auth.uid()` |
| `PPL_NOT_OWNER` | active member exists but role is not owner |
| `PPL_UNKNOWN_FIELD` | request contains an unrecognized key |
| `PPL_FORBIDDEN_FIELD` | request tries to supply server-owned state |
| `PPL_INVALID_TYPE` | wrong JSON type or scalar grammar |
| `PPL_INVALID_ENUM` | unknown enum/action/reason/warning value |
| `PPL_DUPLICATE_KEY` | a request repeats a natural key that must be unique within its closed object or array |
| `PPL_DIGEST_MISMATCH` | an approval or activation digest does not match the immutable object named by the request |
| `PPL_SCOPE_MISMATCH` | a referenced target, deliverable, rule, or revision does not belong to the named aggregate |
| `PPL_INCOMPATIBLE_ACTION` | the requested owner action is not compatible with the sealed calculated action |
| `PPL_INVALID_CURSOR` | cursor prefix, base64, JSON, digest, surface, filter, timestamp, or sort tuple is invalid |
| `PPL_IDEMPOTENCY_CONFLICT` | same actor/operation/request UUID with different semantic JSONB |
| `PPL_STALE_HEAD` | expected mutable aggregate head is no longer current |
| `PPL_STALE_EVALUATION` | sealed batch no longer binds current facts/policy |
| `PPL_POLICY_INACTIVE` | no fully approved active formula/risk pair; no batch is created |
| `PPL_INVALID_VAT` | explicit VAT tuple is inconsistent |
| `PPL_INVALID_SCENARIO` | scenario set violates the active formula-bound structure |
| `PPL_MISSING_INFO` | a command requires absent critical information |
| `PPL_HARD_CONSTRAINT` | command cannot perform the requested transition because a hard constraint failed |
| `PPL_BUDGET_EXCEEDED` | booking-time locked budget recheck fails |
| `PPL_PAYLOAD_LIMIT` | file/domain/page cap exceeded |
| `PPL_NOT_FOUND` | requested member-visible resource does not exist |
| `PPL_INVALID_TRANSITION` | lifecycle or owner-action transition is not allowed |
| `PPL_IMPORT_NOT_APPROVED` | import approval is missing, changed, inactive, or actor-invalid |
| `PPL_INTERNAL` | non-contract server failure, with no sensitive detail |

### 2.2 Reason and missing-field values

`reason_codes` and `missing_fields` are deduplicated and sorted ascending. Every
missing-field item has exactly `code`, `path`, and `scope_id` (`int64|null`).
Allowed reason codes are:

```text
policy_inactive unsupported_objective offer_expired offer_withdrawn
hard_constraint_failed hard_constraint_unknown missing_critical_term
invalid_vat invalid_scenario mixed_denominators denominator_unavailable
choice_budget_exceeded monthly_budget_exceeded experimental_budget_unavailable
experimental_budget_exceeded downside_cap_exceeded quote_above_ceiling
manual_buy_disabled no_quote_curable_path calculation_available
```

Allowed missing-field codes are:

```text
missing_active_formula missing_active_risk_policy missing_offer_amount
missing_vat_basis missing_non_quote_cost missing_target missing_deliverable
missing_constraint missing_formula_rule missing_scenario missing_baseline
missing_metric_unit missing_owner_confirmation missing_denominator
missing_budget_ruling missing_action_ruling
```

The fixed hard-constraint code allowlist is:

```text
inventory_available timing_operationally_usable regulatory_approved
target_audience_fit price_promotion_compatible competing_promotion_clear
category_exclusivity_clear required_deliverables_complete
make_good_refund_adequate outcome_measurable
```

An active policy plus unknown/missing critical facts may seal a successful
`NEEDS_INFO` evaluation. Absence of an active approved policy pair is instead
`PPL_POLICY_INACTIVE` and creates no evaluation.

## 3. Pagination

Every paged request has required keys `schema_version`, `limit`, and `after`.
`limit` is an integer 1..50. `after` is null for the first page and a cursor
string thereafter. Surface-specific filter keys are also required even when
their values are null.

Every page is ordered by a surface-defined `sort_created_at DESC, id DESC`;
surface queries alias their immutable timestamp to `sort_created_at`. A cursor
body is the exact JSONB value:

```json
{"filter_sha256":"<64 lowercase hex>","last_created_at":"2026-01-02T03:04:05Z","last_id":101,"snapshot_at":"2026-01-02T03:05:00Z","surface":"list_ppl_choice_set_cards","v":1}
```

The cursor string is:

```text
ppl1.<base64url-no-pad(UTF8(cursor_body::jsonb::text))>.<sha256-hex(UTF8(cursor_body::jsonb::text))>
```

`filter_sha256` is SHA-256 of UTF-8 `filters::jsonb::text`. Unless a
surface-specific section defines a narrower object, `filters` contains all
request keys except `schema_version`, `limit`, and `after`. The reference-data
surface explicitly uses its nested `filters` object and binds `kind` through
the cursor `surface` field. The server validates prefix, base64url grammar,
body keys/types, body digest, exact
surface, exact filter digest, `snapshot_at <= transaction_timestamp()`, and the
sort tuple before querying. The digest is corruption detection, not an
authorization mechanism; membership and fixed predicates remain authoritative.

First-page `snapshot_at` is server-stamped. Every later page uses the cursor's
snapshot and selects immutable/as-of rows at or before it. The continuation
predicate is `(sort_created_at, id) < (last_created_at, last_id)`. `next_cursor`
is null when fewer than `limit + 1` rows remain; items never contain a cursor.
An empty first page is successful with `items=[]`, a non-null `snapshot_at`, and
`next_cursor=null`.

## 4. Read DTOs

All read responses have exactly `schema_version`, `data`, and `warnings`.
Warnings use §1.6. Reads are not command-receipted and do not return
`request_id` or `replayed`.

### 4.1 Capabilities

`get_ppl_decision_capabilities()` returns `data` with exactly:

| Key | Type |
|---|---|
| `contract_version` | string, exactly `ppl-offer-api-v1` |
| `feature_status` | `infrastructure_only | policy_inactive | active` |
| `member_state` | `owner | viewer | nonmember | revoked` |
| `can_read` | boolean |
| `can_mutate` | boolean |
| `can_approve_policy` | boolean |
| `active_formula_version_id` | int64 or null |
| `active_risk_policy_id` | int64 or null |
| `active_policy_activation_id` | int64 or null |
| `initial_format_status` | `owner_ruling_required | manual_only | manual_csv_xlsx` |

For nonmember/revoked, all capabilities are false and all IDs are null. Before
Gate B/C, feature status is `policy_inactive`; before Gate D,
`initial_format_status=owner_ruling_required`. If the RPC itself is absent, iOS
keeps the existing two-tab UI; it does not infer an empty PPL decision list.

### 4.2 Command recovery

Request keys for `get_ppl_command_result(p_request jsonb)` are exactly:

```json
{"schema_version":1,"operation":"create_ppl_vendor","request_id":"11111111-1111-4111-8111-111111111111"}
```

`operation` must be one of the command operation strings in §1.1. The function
takes the same actor/operation/request advisory lock as the command and can read
only a receipt whose actor equals `auth.uid()`.

Found response:

```json
{"schema_version":1,"data":{"state":"applied","response":{"schema_version":1,"request_id":"11111111-1111-4111-8111-111111111111","replayed":true,"data":{},"warnings":[]}},"warnings":[]}
```

Absent response:

```json
{"schema_version":1,"data":{"state":"confirmed_absent","response":null},"warnings":[]}
```

`confirmed_absent` permits resubmission of the exact persisted envelope with the
same request UUID. A timeout or transport failure while recovery is itself
unknown remains unresolved and MUST NOT synthesize success or a new UUID.

### 4.3 Reference data

Request keys are exactly `schema_version`, `kind`, `filters`, `limit`, `after`.
`kind` is `product | eligible_slot | vendor | channel | tv_show`. `filters` has
exactly `query` (`string 1..100|null`) and `channel_id` (`int64|null`).
`channel_id` may be non-null only for `eligible_slot` and `tv_show`.

Each item has exactly these keys; inapplicable values are null:

```json
{"id":11,"revision_id":null,"key":"demo_key","label_ko":"합성 항목","channel_id":null,"product_id":null,"slot_at":null,"commission_model":null}
```

`revision_id` is non-null only for a vendor head. `key` is a channel code or
vendor key when applicable. `slot_at` and `commission_model` are populated only
for eligible slots. Data has exactly `kind`, `snapshot_at`, `items`, and
`next_cursor`. Dispatch uses a static SQL `CASE`; dynamic SQL is forbidden.

### 4.4 Scenario requirements

Request keys are exactly `schema_version`, `choice_set_revision_id`,
`offer_revision_id`, `limit`, and `after`. Data has exactly:

```json
{
  "feature_status":"policy_inactive",
  "formula_version_id":null,
  "formula_label":null,
  "scenario_mode":null,
  "counterfactual_method":null,
  "scenario_input_scale":null,
  "snapshot_at":"2026-01-02T03:05:00Z",
  "items":[],
  "next_cursor":null
}
```

When active, `scenario_mode` is `target_lines | direct_campaign_contribution`.
When active, `counterfactual_method` is the exact §5.4 method selected by the
owners and `scenario_input_scale` is an integer `0..12`. All three values come
from the same immutable active formula version; they are null together when the
feature is not active and are never server defaults.
Each item has exactly:

```json
{"target_id":301,"slot_id":401,"rule_id":501,"commission_model":"정률","formula_kind":"linear_rate","metric_code":"incremental_settled_sales","unit_code":"krw","scale":6,"rounding_mode":"half_up","rounding_point":"final_only","input_allowed":true,"blocked_reason_code":null}
```

The listed metric/formula/action/rounding examples are wire examples, not owner
rulings. Until Gate B/C records the exact allowed values, the only lawful
response is the policy-inactive shape and scenario entry is disabled.

### 4.5 Choice-set cards

Request keys are exactly `schema_version`, `statuses`, `limit`, and `after`.
`statuses` is null or a deduplicated lexicographically sorted array from
`opened | revised | evaluating | negotiating | awaiting_info | declined |
booked | expired | cancelled | reopened`, maximum 10. Null disables the
filter; an empty array is valid and matches no cards.

Each item has exactly:

```json
{"choice_set_id":101,"choice_set_revision_id":102,"choice_set_key":"choice_demo","title":"합성 제안 비교","vendor_id":201,"vendor_revision_id":202,"vendor_name_ko":"합성 공급자","product_id":301,"product_name_ko":"합성 상품","objective":"direct_sales","lifecycle_status":"opened","option_count":2,"latest_batch_id":null,"latest_manual_policy_action":null,"latest_owner_action":null,"decision_deadline":"2026-12-31T03:00:00Z","created_at":"2026-01-02T03:04:05Z"}
```

`option_count` is 0..50. Action values are null or the enums defined below.
Data has exactly `snapshot_at`, `items`, and `next_cursor`.

### 4.6 Comparison

Request keys are exactly `schema_version`, `evaluation_batch_id`, `limit`, and
`after`. Data has exact batch keys `evaluation_batch_id`, `choice_set_id`,
`choice_set_revision_id`, `formula_version_id`, `risk_policy_id`,
`policy_activation_id`, `decision_cutoff_at`, `snapshot_sha256`,
`snapshot_hash_contract`, `evidence_mode`, `stale`, `owner_decision`,
`snapshot_at`, `items`, and `next_cursor`.

`snapshot_hash_contract` is exactly `pg-jsonb-text-v1`; `evidence_mode` is
`manual_scenarios`. `owner_decision` is null or an object with exactly
`owner_decision_id`, `owner_action`, `reason`, `created_at`, and `booking`
(`booking_id`, `booking_mode`, `created_at` or null).

Each offer item has exactly:

```json
{
  "offer_evaluation_id":701,
  "option_id":601,
  "option_key":"option_demo",
  "offer_revision_id":602,
  "scenario_set_id":null,
  "quoted_base_amount":"1000",
  "nonrecoverable_vat_amount":"0",
  "agency_fee":"0",
  "production_cost":"0",
  "other_cost":"0",
  "all_in_cost":"1000",
  "downside_contribution":null,
  "base_contribution":null,
  "upside_contribution":null,
  "downside_profit":null,
  "base_profit":null,
  "upside_profit":null,
  "downside_loss":null,
  "required_contribution_to_break_even":null,
  "break_even_incremental_settled_sales":null,
  "break_even_incremental_settled_units":null,
  "scenario_based_quote_ceiling":null,
  "manual_policy_action":"NEEDS_INFO",
  "reason_codes":["missing_critical_term"],
  "missing_fields":[{"code":"missing_scenario","path":"/scenarios","scope_id":602}],
  "probability_of_profit":null,
  "quantile_low":null,
  "quantile_high":null,
  "created_at":"2026-01-02T03:04:05Z"
}
```

All money/metric values are canonical decimal strings or null. Manual mode
requires every probability/quantile value to be null. `manual_policy_action` is
`BUY | NEGOTIATE | TEST | SKIP | NEEDS_INFO`; it is never an owner decision.
`scenario_set_id` is null if and only if `manual_policy_action=NEEDS_INFO` and
`missing_fields` contains a `missing_scenario` item. It is non-null for every
other item, including a `NEEDS_INFO` item caused only by another missing field.

### 4.7 Evidence sections

Request keys are exactly `schema_version`, `evaluation_batch_id`, `section`,
`limit`, and `after`. `section` is `input_bindings | constraints | scenarios |
ledger`. Data has exactly `evaluation_batch_id`, `section`, `snapshot_at`,
`items`, and `next_cursor`.

Each item has exactly:

```json
{"id":801,"kind":"offer_revision","revision_id":602,"scope_id":601,"code":null,"value_text":null,"source_ref":"synthetic://offer","confirmed_by_member":true,"confirmed_at":"2026-01-02T03:00:00Z","content_sha256":null,"chain_hash":null,"created_at":"2026-01-02T03:00:00Z"}
```

`kind` is `vendor_revision | choice_set_revision | offer_revision | target |
deliverable | constraint | formula_rule | risk_policy | scenario_baseline |
scenario_value | booking_spend | trust_evidence`. `source_ref` is owner-visible;
no owner UUID is returned. `content_sha256`/`chain_hash` are populated only for
ledger items. There is no generic recursive payload field.

### 4.8 Revision history

Request keys are exactly `schema_version`, `entity_type`, `entity_id`, `limit`,
and `after`. `entity_type` is `vendor | choice_set | offer | scenario |
evaluation | owner_decision | booking`. Each item has exactly:

```json
{"id":901,"revision_no":1,"supersedes_id":null,"reason":"합성 최초 기록","state":"confirmed","source_ref":"synthetic://history","snapshot_sha256":null,"created_at":"2026-01-02T03:00:00Z","created_by_member":true}
```

For append-only events without a revision number, `revision_no` and
`supersedes_id` are null. Data has exactly `entity_type`, `entity_id`,
`snapshot_at`, `items`, and `next_cursor`.

### 4.9 Normative closed read schemas

The examples in §§4.1–4.8 are fixtures, not substitutes for schemas. The
following tables are normative. Every object contains exactly the listed keys;
every listed key is present even when its value is null. `Nullable=no` means a
JSON null is forbidden. Arrays are JSON arrays and objects are JSON objects.

Every read response uses this outer object:

| Key | Type | Nullable | Conditions |
|---|---|---:|---|
| `schema_version` | integer, exactly `1` | no | always |
| `data` | operation-specific object below | no | always |
| `warnings` | array of warning objects | no | always; sorted per §1.6 |

Every warning object has exactly:

| Key | Type | Nullable | Conditions |
|---|---|---:|---|
| `code` | warning-code enum from §1.6 | no | always |
| `field` | JSON Pointer string | yes | null only when no single field caused the warning |
| `message_ko` | UTF-8 text, 1..500 characters | no | always |

Every paged read data object uses `snapshot_at` (UTC timestamp, non-null),
`items` (array, non-null, 0..`limit` items), and `next_cursor` (string or null).
`next_cursor` is non-null if and only if the server fetched a `limit + 1` row.

#### Capability data

| Key | Type | Nullable | Conditions |
|---|---|---:|---|
| `contract_version` | string, exactly `ppl-offer-api-v1` | no | always |
| `feature_status` | `infrastructure_only \| policy_inactive \| active` | no | always |
| `member_state` | `owner \| viewer \| nonmember \| revoked` | no | always |
| `can_read` | boolean | no | false for nonmember/revoked |
| `can_mutate` | boolean | no | true only for an active owner; clients also gate decision writes on `feature_status=active` and a resolved initial format |
| `can_approve_policy` | boolean | no | true only for an active owner; policy operations remain operations-only |
| `active_formula_version_id` | int64 | yes | non-null only with an active formula |
| `active_risk_policy_id` | int64 | yes | non-null only with an active risk policy |
| `active_policy_activation_id` | int64 | yes | non-null only when both active IDs are non-null |
| `initial_format_status` | `owner_ruling_required \| manual_only \| manual_csv_xlsx` | no | always |

#### Command-recovery data and nested response

| Key | Type | Nullable | Conditions |
|---|---|---:|---|
| `state` | `applied \| confirmed_absent` | no | always |
| `response` | command-success envelope | yes | non-null iff `state=applied` |

The nested command-success envelope has exactly:

| Key | Type | Nullable | Conditions |
|---|---|---:|---|
| `schema_version` | integer, exactly `1` | no | always |
| `request_id` | lowercase UUID string | no | equals the recovery request UUID |
| `replayed` | boolean, exactly `true` | no | recovery never returns false |
| `data` | success-data object for `operation` | no | schema is fixed in §5.8 |
| `warnings` | array of warning objects | no | stored warning order from §1.6 |

#### Reference-data data, filters, and items

The `filters` request object has exactly:

| Key | Type | Nullable | Conditions |
|---|---|---:|---|
| `query` | text, 1..100 characters | yes | literal case-insensitive substring filter when non-null |
| `channel_id` | int64 | yes | may be non-null only for `eligible_slot` and `tv_show` |

Reference data has exactly:

| Key | Type | Nullable | Conditions |
|---|---|---:|---|
| `kind` | `product \| eligible_slot \| vendor \| channel \| tv_show` | no | echoes request |
| `snapshot_at` | UTC timestamp | no | pagination snapshot |
| `items` | array of reference-item objects | no | 0..`limit` |
| `next_cursor` | cursor string | yes | §3 |

Every reference item has exactly:

| Key | Type | Nullable | Conditions |
|---|---|---:|---|
| `id` | int64 | no | identity for the requested kind |
| `revision_id` | int64 | yes | non-null exactly for `vendor` and identifies its as-of head revision |
| `key` | string | yes | channel code for `channel`, vendor key for `vendor`, otherwise null |
| `label_ko` | text, 1..120 characters | no | owner-visible label |
| `channel_id` | int64 | yes | non-null for `eligible_slot`; for `tv_show`, null when its legacy broadcaster text has no exact channel match, otherwise the lowest channel ID among exact `name_ko`/`code` matches; every producer and consumer uses this deterministic tie-break |
| `product_id` | int64 | yes | non-null exactly for `eligible_slot` |
| `slot_at` | UTC timestamp | yes | `eligible_slot` with a non-null start time; otherwise null |
| `commission_model` | `정률 \| 반특 \| 완특 \| 직매입 \| 반반특 \| 정액` | yes | non-null exactly for `eligible_slot` |

Reference cursors use surface
`list_ppl_reference_data:<kind>`, for example
`list_ppl_reference_data:vendor`. The filter digest is over the exact
`filters::jsonb::text`; changing `kind` is independently rejected by the
surface check.

#### Scenario-requirements data and items

| Key | Type | Nullable | Conditions |
|---|---|---:|---|
| `feature_status` | `infrastructure_only \| policy_inactive \| active` | no | always |
| `formula_version_id` | int64 | yes | non-null iff `feature_status=active` |
| `formula_label` | key string | yes | non-null iff `formula_version_id` is non-null |
| `scenario_mode` | `target_lines \| direct_campaign_contribution` | yes | non-null iff `feature_status=active` |
| `counterfactual_method` | `owner_manual_without_ppl \| matched_internal \| pre_post_window \| other_owner_approved` | yes | non-null iff `feature_status=active` |
| `scenario_input_scale` | integer 0..12 | yes | non-null iff `feature_status=active` |
| `snapshot_at` | UTC timestamp | no | pagination snapshot |
| `items` | array of scenario-requirement items | no | empty unless active |
| `next_cursor` | cursor string | yes | §3 |

Every scenario-requirement item has exactly:

| Key | Type | Nullable | Conditions |
|---|---|---:|---|
| `target_id` | int64 | yes | null only in `direct_campaign_contribution` mode |
| `slot_id` | int64 | yes | nullable target binding |
| `rule_id` | int64 | no | active formula rule |
| `commission_model` | current commission-model enum | yes | nullable only for a direct-campaign rule |
| `formula_kind` | `linear_rate \| per_settled_unit \| direct_campaign_contribution` | no | always |
| `metric_code` | key string | no | owner-approved formula value |
| `unit_code` | key string | no | owner-approved formula value |
| `scale` | integer 0..12 | no | always |
| `rounding_mode` | `half_up \| half_even \| truncate` | no | always |
| `rounding_point` | `per_line \| final_only` | no | always |
| `input_allowed` | boolean | no | always |
| `blocked_reason_code` | reason-code enum from §2.2 | yes | null iff this input is not blocked |

#### Choice-set-card data and items

Card data has exactly `snapshot_at`, `items`, and `next_cursor` with the common
paged types above. Every card item has exactly:

| Key | Type | Nullable | Conditions |
|---|---|---:|---|
| `choice_set_id` | int64 | no | always |
| `choice_set_revision_id` | int64 | no | as-of head |
| `choice_set_key` | key string | no | always |
| `title` | text, 1..120 | no | always |
| `vendor_id` | int64 | no | always |
| `vendor_revision_id` | int64 | no | as-of vendor head |
| `vendor_name_ko` | text, 1..120 | no | always |
| `product_id` | int64 | no | always |
| `product_name_ko` | text, 1..120 | no | always |
| `objective` | `direct_sales \| brand_awareness \| hybrid` | no | always |
| `lifecycle_status` | lifecycle enum from §4.5 | no | latest as-of event |
| `option_count` | integer 0..50 | no | as-of count |
| `latest_batch_id` | int64 | yes | null when never evaluated |
| `latest_manual_policy_action` | `BUY \| NEGOTIATE \| TEST \| SKIP \| NEEDS_INFO` | yes | null when never evaluated |
| `latest_owner_action` | owner-action enum from §5.6 | yes | null when no owner decision |
| `decision_deadline` | UTC timestamp | yes | copied from choice-set revision |
| `created_at` | UTC timestamp | no | immutable card sort timestamp |

#### Comparison data, owner decision, booking, items, and missing fields

| Key | Type | Nullable | Conditions |
|---|---|---:|---|
| `evaluation_batch_id` | int64 | no | always |
| `choice_set_id` | int64 | no | always |
| `choice_set_revision_id` | int64 | no | always |
| `formula_version_id` | int64 | no | always |
| `risk_policy_id` | int64 | no | always |
| `policy_activation_id` | int64 | no | always |
| `decision_cutoff_at` | UTC timestamp | no | sealed cutoff |
| `snapshot_sha256` | SHA-256 string | no | always |
| `snapshot_hash_contract` | string, exactly `pg-jsonb-text-v1` | no | always |
| `evidence_mode` | string, exactly `manual_scenarios` | no | M1 |
| `stale` | boolean | no | binding result as of `snapshot_at`; current active-owner approval validity still fails closed |
| `owner_decision` | owner-decision object | yes | null when none exists |
| `snapshot_at` | UTC timestamp | no | pagination snapshot |
| `items` | array of comparison-item objects | no | 0..`limit` |
| `next_cursor` | cursor string | yes | §3 |

An owner-decision object has exactly:

| Key | Type | Nullable | Conditions |
|---|---|---:|---|
| `owner_decision_id` | int64 | no | always |
| `owner_action` | owner-action enum from §5.6 | no | always |
| `reason` | text, 1..1000 | no | always |
| `created_at` | UTC timestamp | no | always |
| `booking` | booking object | yes | non-null only for compatible `accept_buy`/`accept_test` |

A booking object has exactly `booking_id` (int64, non-null), `booking_mode`
(`full | pilot`, non-null), and `created_at` (UTC timestamp, non-null).

Every comparison item has exactly:

| Key | Type | Nullable | Conditions |
|---|---|---:|---|
| `offer_evaluation_id` | int64 | no | always |
| `option_id` | int64 | no | always |
| `option_key` | key string | no | always |
| `offer_revision_id` | int64 | no | always |
| `scenario_set_id` | int64 | yes | null iff `manual_policy_action=NEEDS_INFO` and `missing_fields` contains `missing_scenario`; non-null otherwise |
| `quoted_base_amount` | canonical decimal string | yes | copied from offer |
| `nonrecoverable_vat_amount` | canonical decimal string | yes | copied from offer |
| `agency_fee` | canonical decimal string | yes | copied from offer |
| `production_cost` | canonical decimal string | yes | copied from offer |
| `other_cost` | canonical decimal string | yes | copied from offer |
| `all_in_cost` | canonical decimal string | yes | null when inputs are incomplete |
| `downside_contribution` | canonical decimal string | yes | null when inputs are incomplete |
| `base_contribution` | canonical decimal string | yes | null when inputs are incomplete |
| `upside_contribution` | canonical decimal string | yes | null when inputs are incomplete |
| `downside_profit` | canonical decimal string | yes | null when inputs are incomplete |
| `base_profit` | canonical decimal string | yes | null when inputs are incomplete |
| `upside_profit` | canonical decimal string | yes | null when inputs are incomplete |
| `downside_loss` | canonical decimal string | yes | null when inputs are incomplete |
| `required_contribution_to_break_even` | canonical decimal string | yes | null when inputs are incomplete |
| `break_even_incremental_settled_sales` | canonical decimal string | yes | formula-dependent |
| `break_even_incremental_settled_units` | canonical decimal string | yes | formula-dependent |
| `scenario_based_quote_ceiling` | canonical decimal string | yes | policy-dependent |
| `manual_policy_action` | `BUY \| NEGOTIATE \| TEST \| SKIP \| NEEDS_INFO` | no | calculated posture, never owner action |
| `reason_codes` | sorted deduplicated array of §2.2 reason-code strings | no | may be empty |
| `missing_fields` | sorted deduplicated array of missing-field objects | no | may be empty |
| `probability_of_profit` | null | yes | MUST be null in M1 |
| `quantile_low` | null | yes | MUST be null in M1 |
| `quantile_high` | null | yes | MUST be null in M1 |
| `created_at` | UTC timestamp | no | immutable item sort timestamp |

Every missing-field object has exactly `code` (missing-field enum from §2.2,
non-null), `path` (JSON Pointer, non-null), and `scope_id` (int64 or null).

#### Evidence data and section/kind item rules

Evidence data has exactly `evaluation_batch_id` (int64, non-null), `section`
(the request section enum, non-null), `snapshot_at` (UTC timestamp, non-null),
`items` (array of evidence items, non-null), and `next_cursor` (cursor or null).
Allowed kind membership is closed:

| `section` | Allowed `kind` values |
|---|---|
| `input_bindings` | `vendor_revision`, `choice_set_revision`, `offer_revision`, `target`, `deliverable` |
| `constraints` | `constraint` |
| `scenarios` | `formula_rule`, `risk_policy`, `scenario_baseline`, `scenario_value` |
| `ledger` | `booking_spend`, `trust_evidence` |

Every evidence item has exactly:

| Key | Type | Nullable | Conditions |
|---|---|---:|---|
| `id` | int64 | no | immutable evidence-item identity |
| `kind` | evidence-kind enum above | no | must belong to requested section |
| `revision_id` | int64 | yes | non-null exactly for the three `*_revision` kinds |
| `scope_id` | int64 | yes | non-null except for an unscoped `trust_evidence` row |
| `code` | string | yes | null for revision/target/deliverable; otherwise the persisted constraint, formula, scenario, spend, or evidence code |
| `value_text` | string | yes | null when the persisted item has no scalar display value |
| `source_ref` | text, 1..500 | yes | owner-visible source reference |
| `confirmed_by_member` | boolean | no | no member UUID is exposed |
| `confirmed_at` | UTC timestamp | yes | non-null iff `confirmed_by_member=true` |
| `content_sha256` | SHA-256 string | yes | non-null exactly for `booking_spend` and `trust_evidence` |
| `chain_hash` | SHA-256 string | yes | non-null exactly for `booking_spend` and `trust_evidence` |
| `created_at` | UTC timestamp | no | immutable sort timestamp |

#### Revision-history data and entity-specific items

History data has exactly `entity_type` (history entity enum, non-null),
`entity_id` (int64, non-null), `snapshot_at` (UTC timestamp, non-null), `items`
(array of history items, non-null), and `next_cursor` (cursor or null).

Every history item has exactly:

| Key | Type | Nullable | Conditions |
|---|---|---:|---|
| `id` | int64 | no | revision/event identity |
| `revision_no` | integer >=1 | yes | non-null for `vendor`, `choice_set`, `offer`, and `scenario`; null for append-only event entities |
| `supersedes_id` | int64 | yes | only revisioned entities; null for a root revision |
| `reason` | text, 1..1000 | no | persisted revision/event reason |
| `state` | entity-specific enum below | no | always |
| `source_ref` | text, 1..500 | yes | owner-visible source reference |
| `snapshot_sha256` | SHA-256 string | yes | non-null exactly for `evaluation` |
| `created_at` | UTC timestamp | no | immutable sort timestamp |
| `created_by_member` | boolean | no | actor UUID is not returned |

| `entity_type` | Allowed `state` values |
|---|---|
| `vendor` | `active`, `inactive` |
| `choice_set` | lifecycle enum from §4.5 |
| `offer` | `draft`, `confirmed`, `withdrawn`, `expired` |
| `scenario` | `confirmed` |
| `evaluation` | `sealed`, `stale` |
| `owner_decision` | owner-action enum from §5.6 |
| `booking` | `booked` |

## 5. Command DTOs

Every body below is a closed object: every listed key is required, a key marked
nullable carries JSON null when absent, and no unlisted key is accepted. Arrays
retain client order only long enough to validate client references; stored and
returned arrays use the deterministic orders stated here.

### 5.1 Vendor commands

`create_ppl_vendor.body` has exactly:

| Key | Type |
|---|---|
| `vendor_key` | key string |
| `name_ko` | text 1..120 |
| `vendor_type` | `broadcaster | producer | agency | other` |
| `contact_note` | text 1..500 or null |
| `source_ref` | text 1..500 or null |
| `confirmation_reason` | text 1..500 |

`revise_ppl_vendor.body` has those six keys plus required `vendor_id` and
`vendor_revision_id` (`int64`), `active` (boolean), and `revision_reason` (text
1..500). Revision bodies are full replacement values, not patches.

Both success `data` objects have exactly:

```json
{"vendor_id":201,"vendor_revision_id":202,"revision_no":1,"vendor_key":"vendor_demo","active":true}
```

Create always returns revision 1 and active true. Return keys are ordered as
shown by JSONB canonicalization, not by this prose.

### 5.2 Choice-set commands

A target object has exactly:

| Key | Type |
|---|---|
| `client_ref` | key string unique inside this command |
| `slot_id` | int64 or null |
| `window_label` | text 1..120 or null |
| `weight` | decimal string greater than 0 and at most 1, maximum 8 fractional digits, or null |
| `primary_target` | boolean |
| `commission_model_assumption` | `정률 | 반특 | 완특 | 직매입 | 반반특 | 정액` or null |
| `source_ref` | text 1..500 or null |
| `confirmation_reason` | text 1..500 |

Exactly one of `slot_id` and `window_label` is non-null. A slot target's
commission assumption is null because the slot is authoritative. A window
target may carry an owner-confirmed assumption or null (which blocks evaluation).
There are 1..20 targets. Weights are either all null or all non-null; non-null
weights sum to decimal `1` exactly at scale 8. At most one target is primary.

`create_ppl_choice_set.body` has exactly:

| Key | Type |
|---|---|
| `choice_set_key` | key string |
| `vendor_id` | int64 |
| `product_id` | int64 |
| `title` | text 1..120 |
| `objective` | `direct_sales | brand_awareness | hybrid` |
| `target_window_start` | UTC timestamp |
| `target_window_end` | UTC timestamp later than start |
| `decision_deadline` | UTC timestamp or null |
| `choice_set_budget_amount` | nonnegative zero-fraction decimal string or null |
| `downside_limit_amount` | nonnegative zero-fraction decimal string or null |
| `experimental_allowed` | boolean |
| `target_audience_description` | text 1..1000 or null |
| `source_ref` | text 1..500 or null |
| `confirmation_reason` | text 1..500 |
| `targets` | target array |

`revise_ppl_choice_set.body` has the same fourteen business keys and adds
`choice_set_id`, `choice_set_revision_id` (`int64`), `reopen` (boolean), and
`revision_reason` (text 1..500). It omits `choice_set_key`, `vendor_id`, and
`product_id` because stable identity bindings cannot change. A terminal set can
resume only with `reopen=true`; a booked set cannot reopen in v1.

Success `data` is exactly:

```json
{"choice_set_id":101,"choice_set_revision_id":102,"revision_no":1,"lifecycle_status":"opened","target_ids":[{"client_ref":"target_demo","target_id":103}]}
```

`target_ids` is sorted by `client_ref ASC`. A revision returns status `revised`
or `reopened` according to the explicit command.

### 5.3 Offer revision command

`record_ppl_offer_revision.body` has exactly these header keys:

| Key | Type |
|---|---|
| `mode` | `create | revise` |
| `choice_set_id` | int64 |
| `option_id` | int64 or null |
| `offer_revision_id` | int64 or null |
| `option_key` | key string |
| `quote_expiry` | date or null |
| `source_quoted_amount` | nonnegative zero-fraction decimal or null |
| `quoted_base_amount` | nonnegative zero-fraction decimal or null |
| `quote_vat_basis` | `included | excluded | not_applicable | unknown` |
| `quoted_vat_amount` | nonnegative zero-fraction decimal or null |
| `nonrecoverable_vat_amount` | nonnegative zero-fraction decimal or null |
| `agency_fee` | nonnegative zero-fraction decimal or null |
| `production_cost` | nonnegative zero-fraction decimal or null |
| `other_cost` | nonnegative zero-fraction decimal or null |
| `currency` | exactly `KRW` |
| `state` | `draft | confirmed | withdrawn | expired` |
| `source_document_sha256` | SHA-256 or null |
| `source_ref` | text 1..500 or null |
| `revision_reason` | text 1..500 |
| `deliverables` | 1..20 deliverable objects |
| `constraint_facts` | 1..200 constraint objects |

In create mode, IDs are null and the option key must be unused within the
choice set. In revise mode, both IDs are non-null and the option key must match
the immutable option identity. Every revision is a complete replacement of
deliverables and constraint facts.

VAT validation is structural and does not infer a tax rate:

- `included`: source, base, VAT, and nonrecoverable VAT are non-null;
  `source_quoted_amount = quoted_base_amount + quoted_vat_amount`.
- `excluded`: all four are non-null and
  `source_quoted_amount = quoted_base_amount`.
- `not_applicable`: all four are non-null, source equals base, and both VAT
  amounts are zero.
- `unknown`: partial values are recordable but not evaluable.
- In every mode where both exist, nonrecoverable VAT is at most quoted VAT.

A program resolution object has exactly `mode`, `program_id`, `raw_title`, and
`reason`. Canonical mode requires an int64 program ID and null raw/reason.
`keep_raw` mode requires null program ID plus nonempty raw title and reason and
emits `PPL_WARNING_KEEP_RAW_PROGRAM`.

A deliverable object has exactly:

| Key | Type |
|---|---|
| `client_ref` | key string unique inside the command |
| `channel_id` | int64 |
| `program` | program resolution object |
| `proposed_air_start` | UTC timestamp |
| `proposed_air_end` | UTC timestamp later than start |
| `placement_mode` | `studio | prerecorded | live_remote | package | other` |
| `integration_level` | `mention | close_up | demonstration | storyline | other` |
| `duration_seconds` | integer 1..86400 or null |
| `exposure_count` | integer 1..1000 or null |
| `product_used_by_cast` | boolean or null |
| `brand_name_spoken` | boolean or null |
| `close_up_guaranteed` | boolean or null |
| `category_exclusivity` | text 1..500 or null |
| `replay_included` | boolean or null |
| `ott_included` | boolean or null |
| `online_clip_included` | boolean or null |
| `clip_usage_rights` | text 1..500 or null |
| `make_good_terms` | text 1..500 or null |
| `cancellation_terms` | text 1..500 or null |
| `guarantee_text` | text 1..500 or null |
| `notes` | text 1..500 or null |

A constraint object has exactly `constraint_code`, `value`, `scope_type`,
`target_id`, `deliverable_client_ref`, `source_ref`, and
`confirmation_reason`. `value` is `pass | fail | unknown`; `scope_type` is
`offer | target | deliverable`. Offer scope requires both references null;
target scope requires only an int64 target ID from the current choice-set
revision; deliverable scope requires only a client reference from this command.
The tuple `(constraint_code, scope_type, resolved_scope_id)` is unique.

Success data is exactly:

```json
{"choice_set_id":101,"option_id":601,"offer_revision_id":602,"revision_no":1,"state":"confirmed","deliverable_ids":[{"client_ref":"deliverable_demo","deliverable_id":603}],"constraint_fact_ids":[604]}
```

Deliverable mappings sort by client reference; constraint IDs sort ascending.
No calculated action is returned.

### 5.4 Manual scenario command

This command remains unusable until Gate B has an approved active formula. Its
body nevertheless has a fixed transport shape. A baseline has exactly
`client_ref`, `target_id`, `formula_rule_id`, `counterfactual_method`,
`metric_code`, `unit_code`, `source_ref`, and `assumption_rationale`.
`target_id` and `formula_rule_id` are both int64 or both null; both are null only
for direct-campaign mode. Method is `owner_manual_without_ppl | matched_internal |
pre_post_window | other_owner_approved`; M1 accepts only the exact method enabled
by the active owner-approved formula contract.

A scenario value has exactly `baseline_client_ref`, `scenario`, and `value`.
`scenario` is `downside | base | upside`; value is a canonical decimal whose
scale is at most the requirement's scale. Each baseline has exactly all three,
and the server validates downside <= base <= upside after approved parsing but
before any calculation.

`record_ppl_manual_scenarios.body` has exactly:

| Key | Type |
|---|---|
| `choice_set_revision_id` | int64 |
| `offer_revision_id` | int64 |
| `formula_version_id` | int64 |
| `scenario_mode` | `target_lines | direct_campaign_contribution` |
| `uncertainty_rationale` | text 1..1000 |
| `baselines` | 1..20 baseline objects |
| `values` | 3..60 scenario-value objects |
| `confirmation_reason` | text 1..500 |

Success data is exactly:

```json
{"scenario_set_id":603,"choice_set_revision_id":102,"offer_revision_id":602,"formula_version_id":501,"scenario_mode":"target_lines","baseline_ids":[{"client_ref":"baseline_demo","baseline_id":604}],"scenario_value_ids":[605,606,607]}
```

Mappings sort by client reference; value IDs sort by scenario order
`downside,base,upside`, then baseline client reference.

### 5.5 Formula and risk operations commands

These commands are excluded from the ordinary app allowlist. They are called by
the owner-gated operations script only. Their DTOs define where an owner ruling
is inserted; the contract does not choose the values.

A formula rule has exactly:

| Key | Type |
|---|---|
| `rule_key` | key string |
| `commission_model` | one current commission-model string or null |
| `formula_kind` | `linear_rate | per_settled_unit | direct_campaign_contribution` |
| `metric_code` | owner-approved key string |
| `unit_code` | owner-approved key string |
| `rate` | canonical decimal or null |
| `contribution_per_unit` | canonical decimal or null |
| `scale` | integer 0..12 |
| `rounding_mode` | `half_up | half_even | truncate` |
| `rounding_point` | `per_line | final_only` |
| `final_money_scale` | exactly integer 0 |
| `threshold_basis` | `pre_round | post_round` |
| `break_even_unit_rounding` | `ceil | half_up | half_even | truncate | not_applicable` |

Exactly one numeric parameter is non-null for `linear_rate` or
`per_settled_unit`; both are null for direct contribution. Which commission
model maps to which rule, whether null terms map at all, and every numeric/
rounding choice require Gate B.

`create_ppl_formula_version.body` has exactly `version_label` (key string),
`formula_doc_sha256` (SHA-256), `target_metric_code` (key string),
`scenario_input_net_of_returns` (boolean), `package_allocation_mode` (key
string), `timing_basis` (key string), `scenario_mode`
(`target_lines | direct_campaign_contribution`), `counterfactual_method`
(`owner_manual_without_ppl | matched_internal | pre_post_window |
other_owner_approved`), `scenario_input_scale` (integer `0..12`), `rules`
(1..20 formula rules), and `owner_ruling_ref` (text 1..500). The target,
scenario, allocation, timing, and input-scale values are owner-ruling data, not
migration constants or server defaults.

Success data is exactly:

```json
{"formula_version_id":501,"version_label":"formula_owner_version","scenario_mode":"target_lines","counterfactual_method":"owner_manual_without_ppl","scenario_input_scale":6,"rule_set_sha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","formula_rule_ids":[502]}
```

Rules are stored sorted by `rule_key ASC`. The legacy wire name
`rule_set_sha256` is retained, but its normative meaning is the approval digest
of the complete validated 11-field `create_ppl_formula_version.body`. After the
closed body has been validated, `canonical_formula_body` is formed by replacing
only its `rules` array with the same complete rule objects sorted by
`rule_key ASC`; no top-level field or rule field is excluded or otherwise
transformed. It therefore contains exactly `version_label`,
`formula_doc_sha256`, `target_metric_code`, `scenario_input_net_of_returns`,
`package_allocation_mode`, `timing_basis`, `scenario_mode`,
`counterfactual_method`, `scenario_input_scale`, the sorted `rules`, and
`owner_ruling_ref`. The digest bytes are
`canonical_formula_body::jsonb::text` encoded as UTF-8, and
`rule_set_sha256` is their SHA-256 under `pg-jsonb-text-v1`. Approval therefore
binds every immutable, owner-supplied Gate-B create-body field.

`approve_ppl_formula_version.body` has exactly `formula_version_id`,
`rule_set_sha256`, and `approval_reason`. Success data has exactly
`formula_version_id`, `formula_approval_id`, `rule_set_sha256`, and
`distinct_active_owner_approval_count` (integer 1..2).

`create_ppl_risk_policy.body` has exactly:

| Key | Type |
|---|---|
| `version_label` | key string |
| `choice_set_budget_amount` | nonnegative rounded-money string or null |
| `monthly_budget_amount` | nonnegative rounded-money string or null |
| `downside_limit_amount` | nonnegative rounded-money string or null |
| `experimental_budget_amount` | nonnegative rounded-money string or null |
| `risk_reserve_amount` | nonnegative rounded-money string or null |
| `manual_buy_allowed` | boolean |
| `pilot_booking_allowed` | boolean |
| `business_timezone` | IANA timezone string 1..64 |
| `monthly_budget_basis` | exactly `booked_at_calendar_month` |
| `action_truth_table` | array of owner-approved rule objects, 1..50 |
| `owner_ruling_ref` | text 1..500 |

An action-rule object has exactly `precedence` (integer 1..50), `condition_code`
(key string), `comparison` (`lt | lte | eq | gte | gt | is_true | is_false |
is_null | is_not_null`), `threshold_source` (key string or null), and `action`
(`BUY | NEGOTIATE | TEST | SKIP | NEEDS_INFO`). Precedence is unique and
contiguous. Gate C supplies the complete ordered table; no migration inserts a
guessed table.

Success data is exactly:

```json
{"risk_policy_id":511,"version_label":"risk_owner_version","policy_sha256":"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"}
```

The policy digest is SHA-256 of UTF-8 `risk_policy_json::jsonb::text`, with
action rules sorted by precedence, under `pg-jsonb-text-v1`.

`approve_ppl_risk_policy.body` has exactly `risk_policy_id`, `policy_sha256`,
and `approval_reason`. Success data has exactly `risk_policy_id`,
`risk_policy_approval_id`, `policy_sha256`, and
`distinct_active_owner_approval_count`.

`activate_ppl_policy_pair.body` has exactly `formula_version_id`,
`risk_policy_id`, `formula_rule_set_sha256`, `risk_policy_sha256`, and
`activation_reason`. It requires two distinct active-owner approvals over each
exact digest. Success data has exactly `policy_activation_id`,
`supersedes_activation_id` (int64 or null), `formula_version_id`,
`risk_policy_id`, and `activated_at` (server UTC timestamp).

`record_ppl_initial_format_ruling.body` has exactly `format_status`
(`manual_only | manual_csv_xlsx`), `ruling_sha256` (SHA-256 of the shared
owner-ruling artifact), and `ruling_ref` (text 1..500). Each active owner may
record one immutable approval. The effective capability changes only when two
distinct currently active owners recorded the same status, digest, and trimmed
ruling reference; until then it remains `owner_ruling_required`. Success data has exactly
`initial_format_ruling_id`, `format_status`, `ruling_sha256`, and
`distinct_active_owner_approval_count` (integer 1..2).

### 5.6 Evaluation and owner-decision commands

`seal_ppl_offer_evaluation.body` has exactly `choice_set_id` and
`choice_set_revision_id` (`int64`). There is no client cutoff, formula/policy
selector, scenario selector, action, or output field. The server serializes
with every participating immutable writer, then generates a monotonic observed
wall-clock cutoff that is strictly later than every participating timestamp
serialized before it. It selects the active pair and as-of facts at that cutoff
and evaluates every current option, maximum 50. The server fails closed if the
observed wall clock cannot advance beyond the persisted watermark; it never
accepts a client cutoff or invents a logical future timestamp.

Success data has exactly the same batch/header plus `items` shape as §4.6,
except it omits paging keys `snapshot_at` and `next_cursor` because the command
returns all at-most-50 evaluations. It additionally includes
`evaluation_batch_id`. The returned JSON is generated from persisted rows after
the evidence append, never from transient calculation variables.

`record_ppl_owner_decision.body` has exactly:

| Key | Type |
|---|---|
| `evaluation_batch_id` | int64 |
| `offer_evaluation_id` | int64 |
| `offer_revision_id` | int64 |
| `owner_action` | `accept_buy | accept_test | negotiate | decline | request_info | override` |
| `reason` | text 1..1000 |

The server rechecks every current binding and locked budget. A compatible
`accept_buy` may produce full booking; `accept_test` may produce pilot booking;
all other actions produce no booking. A more permissive override records an
override with no booking. Success data is exactly:

```json
{"owner_decision_id":901,"evaluation_batch_id":701,"offer_evaluation_id":702,"offer_revision_id":602,"owner_action":"request_info","booking":null,"lifecycle_status":"awaiting_info"}
```

When present, booking is exactly
`{"booking_id":902,"booking_mode":"full|pilot","created_at":"<UTC timestamp>"}`.
The calculated action never appears as an owner action and never purchases by
itself.

### 5.7 Import approval command

`approve_ppl_offer_import.body` has exactly:

| Key | Type |
|---|---|
| `import_contract_version` | exactly `ppl-offer-import-v1` |
| `source_sha256` | SHA-256 of exact source bytes |
| `normalized_review_sha256` | SHA-256 of exact UTF-8-with-BOM approved review bytes |
| `normalized_payload_sha256` | SHA-256 of UTF-8 canonical normalized JSON document defined by Task 4 |
| `safe_basename` | basename only, text 1..120, no slash or backslash |
| `accepted_option_count` | integer 1..50 |
| `accepted_deliverable_count` | integer 1..1000 |
| `warning_count` | integer 0..10000 |
| `rejected_count` | exactly integer 0 |
| `approval_reason` | text 1..500 |

No approver identity is accepted. Success data is exactly:

```json
{"import_approval_id":1001,"import_contract_version":"ppl-offer-import-v1","source_sha256":"cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc","normalized_review_sha256":"dddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddd","normalized_payload_sha256":"eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee"}
```

The later trusted loader verifies all three hashes and the approver's current
active-owner status in the same transaction; approval does not itself load or
evaluate an offer.

### 5.8 Normative command-success data schemas

Every successful command uses the §1.6 envelope. Its `data` object contains
exactly the operation-specific keys below; all keys are present. These tables
are normative where §§5.1–5.7 also show a JSON example.

`create_ppl_vendor` and `revise_ppl_vendor`:

| Key | Type | Nullable | Conditions |
|---|---|---:|---|
| `vendor_id` | int64 | no | stable identity |
| `vendor_revision_id` | int64 | no | inserted revision |
| `revision_no` | integer >=1 | no | create returns `1` |
| `vendor_key` | key string | no | immutable |
| `active` | boolean | no | create returns `true` |

`create_ppl_choice_set` and `revise_ppl_choice_set`:

| Key | Type | Nullable | Conditions |
|---|---|---:|---|
| `choice_set_id` | int64 | no | stable identity |
| `choice_set_revision_id` | int64 | no | inserted revision |
| `revision_no` | integer >=1 | no | create returns `1` |
| `lifecycle_status` | `opened \| revised \| reopened` | no | selected by command mode/reopen rule |
| `target_ids` | array of target-ID mappings | no | 1..20, sorted by `client_ref` |

A target-ID mapping has exactly `client_ref` (key string, non-null) and
`target_id` (int64, non-null).

`record_ppl_offer_revision`:

| Key | Type | Nullable | Conditions |
|---|---|---:|---|
| `choice_set_id` | int64 | no | always |
| `option_id` | int64 | no | created or existing identity |
| `offer_revision_id` | int64 | no | inserted revision |
| `revision_no` | integer >=1 | no | create returns `1` |
| `state` | `draft \| confirmed \| withdrawn \| expired` | no | echoes validated body |
| `deliverable_ids` | array of deliverable-ID mappings | no | 1..20, sorted by `client_ref` |
| `constraint_fact_ids` | array of int64 | no | 1..200, sorted ascending |

A deliverable-ID mapping has exactly `client_ref` (key string, non-null) and
`deliverable_id` (int64, non-null).

`record_ppl_manual_scenarios`:

| Key | Type | Nullable | Conditions |
|---|---|---:|---|
| `scenario_set_id` | int64 | no | inserted set |
| `choice_set_revision_id` | int64 | no | bound revision |
| `offer_revision_id` | int64 | no | bound offer head |
| `formula_version_id` | int64 | no | bound active formula |
| `scenario_mode` | `target_lines \| direct_campaign_contribution` | no | validated body |
| `baseline_ids` | array of baseline-ID mappings | no | 1..20, sorted by `client_ref` |
| `scenario_value_ids` | array of int64 | no | 3..60, scenario order then baseline client ref |

A baseline-ID mapping has exactly `client_ref` (key string, non-null) and
`baseline_id` (int64, non-null).

`create_ppl_formula_version`:

| Key | Type | Nullable | Conditions |
|---|---|---:|---|
| `formula_version_id` | int64 | no | inserted immutable version |
| `version_label` | key string | no | validated body |
| `scenario_mode` | `target_lines \| direct_campaign_contribution` | no | stored owner-supplied Gate-B value |
| `counterfactual_method` | `owner_manual_without_ppl \| matched_internal \| pre_post_window \| other_owner_approved` | no | stored owner-supplied Gate-B value |
| `scenario_input_scale` | integer 0..12 | no | stored owner-supplied Gate-B value |
| `rule_set_sha256` | SHA-256 string | no | §5.5 complete canonical formula-body approval digest |
| `formula_rule_ids` | array of int64 | no | 1..20, rule-key order |

`approve_ppl_formula_version` has exactly `formula_version_id` (int64),
`formula_approval_id` (int64), `rule_set_sha256` (SHA-256), and
`distinct_active_owner_approval_count` (integer 1..2); none is nullable.

`create_ppl_risk_policy` has exactly `risk_policy_id` (int64), `version_label`
(key string), and `policy_sha256` (SHA-256); none is nullable.

`approve_ppl_risk_policy` has exactly `risk_policy_id` (int64),
`risk_policy_approval_id` (int64), `policy_sha256` (SHA-256), and
`distinct_active_owner_approval_count` (integer 1..2); none is nullable.

`activate_ppl_policy_pair`:

| Key | Type | Nullable | Conditions |
|---|---|---:|---|
| `policy_activation_id` | int64 | no | inserted event |
| `supersedes_activation_id` | int64 | yes | null on first activation |
| `formula_version_id` | int64 | no | approved bound version |
| `risk_policy_id` | int64 | no | approved bound policy |
| `activated_at` | UTC timestamp | no | server time |

`record_ppl_initial_format_ruling` has exactly
`initial_format_ruling_id` (int64), `format_status`
(`manual_only | manual_csv_xlsx`), `ruling_sha256` (SHA-256), and
`distinct_active_owner_approval_count` (integer 1..2); none is nullable.

`seal_ppl_offer_evaluation` returns the exact comparison batch/header and item
schemas in §4.9, omitting only `snapshot_at` and `next_cursor`; `items` contains
all current options (0..50) and `owner_decision` is null at seal time. No key is
otherwise added, removed, or retyped.

`record_ppl_owner_decision`:

| Key | Type | Nullable | Conditions |
|---|---|---:|---|
| `owner_decision_id` | int64 | no | inserted decision |
| `evaluation_batch_id` | int64 | no | bound batch |
| `offer_evaluation_id` | int64 | no | selected evaluation |
| `offer_revision_id` | int64 | no | current bound revision |
| `owner_action` | owner-action enum from §5.6 | no | validated body |
| `booking` | booking object from §4.9 | yes | only a compatible accepted action may create it |
| `lifecycle_status` | lifecycle enum from §4.5 | no | resulting event state |

`approve_ppl_offer_import`:

| Key | Type | Nullable | Conditions |
|---|---|---:|---|
| `import_approval_id` | int64 | no | inserted approval |
| `import_contract_version` | string, exactly `ppl-offer-import-v1` | no | always |
| `source_sha256` | SHA-256 string | no | exact source bytes |
| `normalized_review_sha256` | SHA-256 string | no | exact approved review bytes |
| `normalized_payload_sha256` | SHA-256 string | no | canonical normalized payload |

## 6. Golden wire examples

These examples are exact fixtures shared by DB, Python, and Swift tests. Files
may extract them verbatim from fenced blocks identified by the headings.

### 6.1 Normal command request and response

```json
{"schema_version":1,"request_id":"11111111-1111-4111-8111-111111111111","expected_head_id":null,"body":{"vendor_key":"vendor_demo","name_ko":"합성 공급자","vendor_type":"other","contact_note":null,"source_ref":"synthetic://vendor","confirmation_reason":"합성 테스트 최초 기록"}}
```

```json
{"schema_version":1,"request_id":"11111111-1111-4111-8111-111111111111","replayed":false,"data":{"vendor_id":201,"vendor_revision_id":202,"revision_no":1,"vendor_key":"vendor_demo","active":true},"warnings":[]}
```

### 6.2 Replay response

```json
{"schema_version":1,"request_id":"11111111-1111-4111-8111-111111111111","replayed":true,"data":{"vendor_id":201,"vendor_revision_id":202,"revision_no":1,"vendor_key":"vendor_demo","active":true},"warnings":[]}
```

### 6.3 Empty/null read

```json
{"schema_version":1,"data":{"snapshot_at":"2026-01-02T03:05:00Z","items":[],"next_cursor":null},"warnings":[]}
```

### 6.4 Stale head

```json
{"code":"P0001","details":"{\"code\":\"PPL_STALE_HEAD\",\"detail\":{\"actual_head_id\":203,\"expected_head_id\":202},\"message_ko\":\"최신 개정본이 바뀌었습니다. 다시 확인해 주세요.\",\"path\":\"/expected_head_id\"}","hint":"ppl-offer-api-v1","message":"PPL_STALE_HEAD"}
```

### 6.5 Policy inactive

```json
{"code":"P0001","details":"{\"code\":\"PPL_POLICY_INACTIVE\",\"detail\":null,\"message_ko\":\"소유자 확정 정책이 아직 활성화되지 않았습니다.\",\"path\":null}","hint":"ppl-offer-api-v1","message":"PPL_POLICY_INACTIVE"}
```

### 6.6 Unknown field

```json
{"code":"P0001","details":"{\"code\":\"PPL_UNKNOWN_FIELD\",\"detail\":null,\"message_ko\":\"허용되지 않은 필드입니다.\",\"path\":\"/body/extra\"}","hint":"ppl-offer-api-v1","message":"PPL_UNKNOWN_FIELD"}
```

### 6.7 Payload limit

```json
{"code":"P0001","details":"{\"code\":\"PPL_PAYLOAD_LIMIT\",\"detail\":{\"actual\":51,\"limit\":50},\"message_ko\":\"허용된 항목 수를 초과했습니다.\",\"path\":\"/body/option_key\"}","hint":"ppl-offer-api-v1","message":"PPL_PAYLOAD_LIMIT"}
```

### 6.8 Confirmed-absent recovery

```json
{"schema_version":1,"data":{"state":"confirmed_absent","response":null},"warnings":[]}
```

### 6.9 Missing-scenario comparison

```json
{"schema_version":1,"data":{"evaluation_batch_id":701,"choice_set_id":101,"choice_set_revision_id":102,"formula_version_id":501,"risk_policy_id":511,"policy_activation_id":521,"decision_cutoff_at":"2026-01-02T03:04:05Z","snapshot_sha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","snapshot_hash_contract":"pg-jsonb-text-v1","evidence_mode":"manual_scenarios","stale":false,"owner_decision":null,"snapshot_at":"2026-01-02T03:05:00Z","items":[{"offer_evaluation_id":701,"option_id":601,"option_key":"option_demo","offer_revision_id":602,"scenario_set_id":null,"quoted_base_amount":"1000","nonrecoverable_vat_amount":"0","agency_fee":"0","production_cost":"0","other_cost":"0","all_in_cost":"1000","downside_contribution":null,"base_contribution":null,"upside_contribution":null,"downside_profit":null,"base_profit":null,"upside_profit":null,"downside_loss":null,"required_contribution_to_break_even":null,"break_even_incremental_settled_sales":null,"break_even_incremental_settled_units":null,"scenario_based_quote_ceiling":null,"manual_policy_action":"NEEDS_INFO","reason_codes":["missing_critical_term"],"missing_fields":[{"code":"missing_scenario","path":"/scenarios","scope_id":602}],"probability_of_profit":null,"quantile_low":null,"quantile_high":null,"created_at":"2026-01-02T03:04:05Z"}],"next_cursor":null},"warnings":[]}
```

## 7. Swift transport requirements

Swift defines a lossless `PplInt64ID` that decodes only a JSON integer representable
by signed 64-bit `Int64`, and a `CanonicalDecimalString` that validates §1.3 and
converts directly to Foundation `Decimal` only for parsing/formatting. It never
passes through `Double`. Decision money uses exact primary `#,##0원` formatting;
existing compact KRW text may appear only as secondary presentation.

DTO decoding uses closed keyed containers: unknown response keys, unknown enum/
reason/warning/missing/error codes, a missing binding/hash/version, a non-null
manual probability value, or malformed canonical decimal fails the record
closed as `검증 실패` and renders no business amount. `NEEDS_INFO` is a valid
sealed abstention, not a network error.

The pending-command journal persists the exact UTF-8 request-envelope bytes,
operation string, request UUID, journal schema version 1, and local SHA-256 of
those bytes with complete-file protection. It contains no credential or response.
On timeout/cancellation/app restart, Swift first calls
`get_ppl_command_result`. `applied` consumes the stored response;
`confirmed_absent` resubmits the exact bytes with the same UUID; an ambiguous
recovery transport result remains `결과 확인 중`. The app never generates a new
UUID for a retry and never computes action, break-even, budget, contribution,
scenario profit, ceiling, or formula values.

## 8. Revision policy

This contract is immutable once implementation starts. A compatible prose
clarification that changes no key, type, enum, ordering, hash, privilege, or
behavior appends a dated note here and retains schema version 1. Any wire,
canonicalization, cursor, error, decimal, operation, or DTO change creates a new
contract identifier and schema version; old receipts and sealed batches retain
their original contract/hash labels.

**2026-07-17 pre-release erratum.** Sections 5.5 and 6 correct the formula
approval digest from a scenario/rules subset to the complete canonical 11-field
formula create body while retaining the legacy `rule_set_sha256` and
`formula_rule_set_sha256` wire names. Retaining contract identifier
`ppl-offer-api-v1` and schema version 1 is permitted only because the affected
Task 3 implementation is local and uncommitted: no formula endpoint has been
deployed, and no formula receipt, formula approval, policy activation, or sealed
evaluation batch exists under the former canonicalization. This bounded
pre-release exception ends with this correction; the immutability rule above
resumes immediately afterward.
