# Owner Settings API v1

**Contract ID:** `owner-settings-api-v1`

This additive contract is the only client boundary for the private one-user
owner center. It does not widen `ppl-offer-api-v1` or
`selling-package-api-v1`. It saves private owner inputs, reviews a complete
immutable draft, and atomically creates one synthetic/local formula, risk,
format, and activation version. It never books, buys, imports, deploys, or
activates a managed project.

The words MUST, MUST NOT, REQUIRED, SHALL, SHALL NOT, SHOULD, SHOULD NOT, and
MAY are normative. Unknown request keys, response keys, schema versions,
operations, enum values, and error codes are rejected. JSON examples contain
synthetic values only.

## 1. Literal inventory and transport

Every function is in schema `biz`. The read inventory is exactly:

```text
get_owner_settings_status
get_owner_settings_draft
list_owner_policy_versions
get_owner_settings_command_result
```

The command inventory is exactly:

```text
save_owner_settings_field
review_owner_settings_draft
activate_owner_settings_draft
restore_owner_settings_version
```

`biz.get_owner_settings_status()` is the only zero-argument function. The other
reads have exactly one `jsonb` argument named `p_request`; commands have exactly
one `jsonb` argument named `p_command`. Anonymous callers have no EXECUTE grant.
The status read may return a value-free redacted shape for a nonmember or
revoked actor. Every other public function performs its active-owner check as
its first executable statement. A viewer cannot read private settings.

Reads return exactly `schema_version`, `data`, and `warnings`. Commands use the
existing exact envelope and success envelope:

```json
{"schema_version":1,"request_id":"11111111-1111-4111-8111-111111111111","expected_head_id":null,"body":{}}
```

```json
{"schema_version":1,"request_id":"11111111-1111-4111-8111-111111111111","replayed":false,"data":{},"warnings":[]}
```

`warnings` is always the empty array in v1. Commands use
`app.ppl_begin_command` and `app.ppl_finish_command`. Their receipt identity is
`(auth.uid(), operation, request_id)`, payload hash contract is
`pg-jsonb-text-v1`, and replay changes only top-level `replayed` to `true`.
The receipt stores metadata-only result envelopes; no command body or private
field value is recoverable through the owner-settings API.

IDs are positive JSON integers. UUIDs are canonical lowercase RFC 4122 strings.
Timestamps are UTC `YYYY-MM-DDTHH:MM:SS[.fraction]Z`. SHA-256 values are exactly
64 lowercase hexadecimal characters. A reason is trimmed UTF-8 text of 1..500
Unicode scalar values with no NUL. No client-supplied value is logged.

## 2. Private fields and canonical validation

The `fields` array has exactly ten items, exactly once each, in this order:

```text
linear_rate_regular
linear_rate_half_special
linear_rate_full_special
linear_rate_direct_purchase
linear_rate_half_split
choice_set_budget_krw
monthly_budget_krw
downside_limit_krw
experimental_budget_krw
risk_reserve_krw
```

Each item has exactly:

```json
{"code":"monthly_budget_krw","state":"unknown","value":null,"required_for_activation":true}
```

`state` is `unanswered | unknown | value`. `required_for_activation` is always
`true`. `unanswered` and `unknown` require `value=null`; `value` requires one
canonical string value. No default may be invented, inferred, prefetched, or
copied from business data.

The five `linear_rate_*` values use
`^(0|[1-9][0-9]{0,17})(\.[0-9]{1,6})?$`, must be greater than zero, and must
fit `numeric(30,12)`. They allow at most 18 integer digits and six fractional
digits. Therefore leading plus signs, leading zeroes, exponent notation,
negative values, negative zero, trailing decimal points, more than 18 integer
digits, and more than six fractional digits are invalid. The five
`*_krw` values use `^(0|[1-9][0-9]{0,17})$`; they are nonnegative whole-KRW
strings with at most 18 digits. JSON numbers are never accepted for values.

The server validates all ten items and their exact keys, orders them by this
contract before storage and hashing, and rejects missing, duplicate, reordered,
or extra codes and every invalid state/value pair. The draft digest is
`sha256(UTF8(canonical_fields::jsonb::text))` after contract ordering.

## 3. Status and private draft reads

### 3.1 `get_owner_settings_status()`

`data` has exactly:

```text
contract_id, member_state, can_read, can_mutate,
active_formula_version_id, active_risk_policy_id,
active_policy_activation_id, active_format_status,
draft_revision_id, draft_revision, draft_state, review_digest,
activation_ready, fields
```

`contract_id` is `owner-settings-api-v1`. `member_state` is
`owner | viewer | nonmember | revoked`. `can_read` is true only for a current
active owner. `can_mutate` is true only when that actor is the sole current
active owner. Active IDs are positive integers or null. `active_format_status`
is `owner_ruling_required | manual_only | manual_csv_xlsx`.

`draft_revision_id` is null when no saved draft exists. `draft_revision` is
zero in that case and otherwise a positive integer. `draft_state` is
`incomplete | complete | reviewed`. `review_digest` is a SHA-256 or null.
`activation_ready` is true only when the actor can mutate, the current draft is
reviewed, all ten fields have `state=value`, and the current review digest
equals the immutable draft digest.

For a new owner, `fields` contains the exact ten ordered items, all
`state=unanswered` and `value=null`; activation is not ready. For a viewer,
nonmember, or revoked actor, `fields=[]`, all active/draft IDs and digests are
null, `draft_revision=0`, `draft_state=incomplete`, and both capabilities and
`activation_ready` are false. No second-owner count or matching status exists.

### 3.2 `get_owner_settings_draft(p_request)`

Request keys are exactly `schema_version` and `draft_revision_id`.
`draft_revision_id` is null for the current head or names one immutable
revision. `data` has exactly:

```text
draft_revision_id, supersedes_draft_revision_id, base_activation_id,
draft_revision, draft_state, fields_sha256, fields, created_at,
review_id, review_digest, reviewed_at
```

The no-saved-draft response uses null IDs/timestamps/digests, revision zero,
`draft_state=incomplete`, and the ten unanswered items. A named row that does
not exist returns `PPL_NOT_FOUND`. Only an authenticated active owner can call
this surface.

## 4. Value-free policy history and cursor

`list_owner_policy_versions(p_request)` accepts exactly `schema_version`,
`limit`, and `after`. `limit` is an integer 1..50 and `after` is null or a
cursor. `data` has exactly `snapshot_at`, `items`, and `next_cursor`. Each item
has exactly:

```text
policy_activation_id, formula_version_id, risk_policy_id,
activated_by, activated_at, approval_quorum, format_status,
changed_field_codes
```

`changed_field_codes` is an ordered subset of the ten contract codes. The
first compatible version reports all ten. History never returns old values,
new values, draft fields, command bodies, or receipt payload hashes.

Rows are ordered by `activated_at DESC, policy_activation_id DESC`. Every
cursor body has exactly `actor`, `filter_sha256`, `last_created_at`, `last_id`,
`snapshot_at`, `surface`, and `v`; `actor` must equal the current `auth.uid()`,
`surface=list_owner_policy_versions`, `filters={}`, and `v=1`. Framing,
canonical JSON, base64url-no-padding, SHA-256, snapshot, timestamp, and tuple
checks follow the `ppl1` cursor rules. A cursor is actor-, surface-, filter-,
snapshot-, timestamp-, and ID-bound.

## 5. Commands

Every mutation requires exactly one current active owner, locks the
owner-settings draft chain, and revalidates the membership row. A deployment
with zero or multiple current active owners cannot mutate. All failures roll
back domain rows and the receipt.

### 5.1 `save_owner_settings_field`

`body` has exactly `field_code`, `state`, and `value`. `field_code` is one of
the ten codes. `state` is `unknown | value`; the client cannot save
`unanswered`. Validation follows §2. `expected_head_id` is null only when no
saved draft exists and otherwise equals the current draft revision ID.

The server copies the complete current ten-item array, replaces exactly one
item, validates and hashes the whole ordered array, and appends one immutable
revision. It never updates the prior row. `data` has exactly:

```text
draft_revision_id, supersedes_draft_revision_id, draft_revision,
fields_sha256, draft_state
```

No private value appears in the result or receipt.

### 5.2 `review_owner_settings_draft`

`body` has exactly `draft_revision_id`, `fields_sha256`, and `review_reason`.
`expected_head_id` equals both the named draft and the current draft head. Any
`unanswered` or `unknown` item returns `PPL_MISSING_INFO` with fixed Korean
copy and creates no review row. A digest mismatch returns
`PPL_DIGEST_MISMATCH`. A success appends one immutable review bound to the
exact draft digest. `data` has exactly:

```text
review_id, draft_revision_id, review_digest, reviewed_at
```

### 5.3 `activate_owner_settings_draft`

`body` has exactly `draft_revision_id`, `review_id`, `review_digest`, and
`activation_reason`. `expected_head_id` is null for the first activation and
otherwise equals the current raw activation-event head. The server locks and
revalidates the current draft, exact review and digest, active-policy head, and
exactly one current active owner. A stale draft, review, digest, or active head
returns `PPL_STALE_HEAD` or `PPL_DIGEST_MISMATCH` and changes nothing.

In one transaction the server derives and inserts:

- formula metadata:
  `target_metric_code=incremental_campaign_contribution_krw`,
  `scenario_input_net_of_returns=true`,
  `package_allocation_mode=campaign_level_action_no_target_break_even`,
  `timing_basis=target_slot_with_booked_at_budget_commitment`,
  `scenario_mode=target_lines`,
  `counterfactual_method=owner_manual_without_ppl`, and
  `scenario_input_scale=6`;
- five formula rules mapping the five rate fields in contract order to
  `정률`, `반특`, `완특`, `직매입`, and `반반특`; every rule has
  `formula_kind=linear_rate`, `metric_code=incremental_settled_sales`,
  `unit_code=krw`, `scale=6`, `rounding_mode=half_up`,
  `rounding_point=final_only`, `final_money_scale=0`,
  `threshold_basis=post_round`, and
  `break_even_unit_rounding=not_applicable`;
- risk metadata with the five KRW values, `manual_buy_allowed=true`,
  `pilot_booking_allowed=true`, `business_timezone=Asia/Seoul`, and
  `monthly_budget_basis=booked_at_calendar_month`;
- the exact ordered six-row truth table:

```text
1 needs_info_required  is_true null NEEDS_INFO
2 hard_skip_required   is_true null SKIP
3 buy_eligible         is_true null BUY
4 test_eligible        is_true null TEST
5 negotiate_eligible   is_true null NEGOTIATE
6 always               is_true null SKIP
```

- one digest-bound formula approval, one digest-bound risk approval, one
  `manual_only` format ruling, and one activation event, all by the authenticated
  actor with `approval_quorum=single_owner_v1`.

The existing formula/risk validators and digest producers validate the derived
bodies before insertion. A successful response `data` has exactly:

```text
formula_version_id, risk_policy_id, formula_approval_id,
risk_policy_approval_id, initial_format_ruling_id,
policy_activation_id, supersedes_activation_id,
approval_quorum, format_status, activated_at
```

Success changes no booking, deployment, import, or managed runtime.

### 5.4 `restore_owner_settings_version`

`body` has exactly `policy_activation_id` and `restore_reason`.
`expected_head_id` is null only when no draft exists and otherwise equals the
current draft head. The selected immutable formula/risk pair must contain the
five supported linear-rate mappings and five non-null private risk amounts.
The server copies those values into one new complete draft revision with
`base_activation_id` set to the selected activation. It does not create a
review, approval, ruling, activation, or active-head change. `data` has exactly:

```text
draft_revision_id, supersedes_draft_revision_id, base_activation_id,
draft_revision, fields_sha256, draft_state
```

## 6. Command recovery

`get_owner_settings_command_result(p_request)` accepts exactly
`schema_version`, `operation`, and `request_id`. `operation` must be one of the
four command strings in §1. The function takes the same
actor/operation/request advisory lock as the command and reads only that
actor's receipt. `data` is exactly `state` and `response`.

For an applied command, `state=applied` and `response` is the stored metadata
envelope with only `replayed=true`. For no matching receipt,
`state=confirmed_absent` and `response=null`. An actor swap, operation swap, or
request-ID reuse cannot recover another command. Raw PPL formula, risk, format,
activation, selling-package, booking, import, or decision operations are not
accepted or invoked by this facade.

## 7. Persistence and authorization

`decision.owner_settings_draft_revisions` and
`decision.owner_settings_reviews` are immutable append-only relations. Both
have RLS enabled, no client policy or direct table grant, no authenticated or
anonymous sequence privilege, and update/delete/truncate blockers. Private
values persist only in the canonical draft `fields` and in the materialized
formula/risk rows after activation. They do not persist in receipts, history
DTOs, errors, warnings, cursors, logs, URLs, or committed fixtures.

Only the eight literal RPCs are granted to `authenticated`; all private
validators, digest helpers, cursor helpers, lock helpers, policy projections,
and materializers are revoked from `public`, `anon`, and `authenticated`.

## 8. Expected errors and Korean mapping

Expected failures use the existing `PPL_*` code vocabulary, SQLSTATE `42501`
for authorization and `P0001` otherwise, and hint `owner-settings-api-v1`.
Details contain exactly `code`, `detail`, `message_ko`, and `path`; they never
echo a value, field array, command body, SQL text, relation name, or constraint.

| Code | Fixed Korean meaning |
|---|---|
| `PPL_NOT_MEMBER` | `활성 사용자만 이용할 수 있습니다.` |
| `PPL_NOT_OWNER` | `현재 소유자만 이용할 수 있습니다.` |
| `PPL_SCHEMA_UNSUPPORTED` | `지원하지 않는 설정 스키마 버전입니다.` |
| `PPL_UNKNOWN_FIELD` | `허용되지 않은 설정 필드입니다.` |
| `PPL_INVALID_TYPE` | `설정 값 형식이 올바르지 않습니다.` |
| `PPL_INVALID_ENUM` | `설정 선택값이 올바르지 않습니다.` |
| `PPL_DUPLICATE_KEY` | `설정 필드가 중복되었습니다.` |
| `PPL_MISSING_INFO` | `설정 필요: 모든 필수 값을 입력해야 합니다.` |
| `PPL_DIGEST_MISMATCH` | `검토한 설정과 현재 설정이 일치하지 않습니다.` |
| `PPL_STALE_HEAD` | `설정이 변경되었습니다. 다시 읽어 주세요.` |
| `PPL_IDEMPOTENCY_CONFLICT` | `같은 요청 ID가 다른 설정 명령에 사용되었습니다.` |
| `PPL_INVALID_CURSOR` | `설정 이력 커서가 올바르지 않습니다.` |
| `PPL_NOT_FOUND` | `요청한 설정 기록을 찾을 수 없습니다.` |
| `PPL_POLICY_INACTIVE` | `현재 정책을 복원할 수 없습니다.` |
| `PPL_INTERNAL` | `설정을 처리할 수 없습니다.` |

Malformed or unknown failures are redacted to `PPL_INTERNAL`. Every validation,
authorization, stale-binding, owner-count, digest, and insertion failure is
atomic: no partial draft, review, formula, rule, approval, risk, ruling,
activation, or receipt row survives.
