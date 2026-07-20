# PPL Offer Task 4 — Signed CSV/XLSX Import Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> `superpowers:subagent-driven-development`, `superpowers:test-driven-development`,
> and `superpowers:verification-before-completion`. Steps use checkbox (`- [ ]`)
> syntax for tracking.

**Contract:** `ppl-offer-api-v1`, SHA-256
`1c0f4f58632e14243f373c36abb3a78b08807cdd9dccd54eeb3cc8a16d5503a6`.

**Status:** **AWAITING THE SINGLE GATE-D OUTCOME.** Exactly one of these terminal
routes is lawful; no worker may choose between them:

Before either route is terminal, **both distinct active owners** must separately
invoke `record_ppl_initial_format_ruling` with `expected_head_id=null` and the
same exact body `{format_status, ruling_sha256, ruling_ref}`. `ruling_sha256` is
the SHA-256 of their shared ruling artifact and `ruling_ref` is the same trimmed
artifact reference in both commands. A one-owner receipt, mismatched status,
digest, or reference, or a capability response still reporting
`owner_ruling_required` authorizes neither skip nor dispatch. The only wire
statuses are `manual_only` and `manual_csv_xlsx`; `manual_plus_files` below is
only this plan's human-readable branch name for `manual_csv_xlsx`. After the
second receipt, re-read `get_ppl_decision_capabilities`; the stored receipts alone are
not a substitute for the effective capability check.

- `manual_only` (wire `format_status=manual_only`): after both matching receipts
  make capability `initial_format_status=manual_only`, mark Task 4
  **`SKIPPED-NOT-APPLICABLE`** (not failed), create
  none of the files/migration in this plan, make no Task-4 commit, and route
  Task 6 through its `manual_only` acceptance branch with all file-import checks
  explicitly skipped as not applicable.
- `manual_plus_files` (wire `format_status=manual_csv_xlsx`): only after both
  matching receipts make capability
  `initial_format_status=manual_csv_xlsx`, keep this plan **DISPATCH
  BLOCKED** until Task 1–3 are committed/independently GO and Gate B has frozen
  the scenario fields consumed below. Only that outcome authorizes Steps 1–6.

The candidate contract below is the exact Gate-D item; documenting it is not an
approval. Any third value is invalid and returns the packet to the owners.

**Goal:** Parse a bounded authorized offer file without DB/network access,
produce a hash-bound owner review, persist auth-stamped approval, and load all
accepted revisions/evidence in one transaction without Python business math.

**Architecture:** `parse.py` is pure; `review.py` creates/reads a closed review
artifact; approval uses one owner RPC; `load.py` connects only after all bytes,
schema, decisions, aliases, and hashes validate. It invokes the same ungranted
domain helpers as client commands and commits domain plus evidence atomically.
Inside `load_approved`'s transaction, the first database statement is the
private `app.ppl_reference_snapshot_lock()` call. Only after that global barrier
may the loader take the source-hash advisory lock, verify and lock approval and
member rows, lock reference/policy rows, or invoke a domain writer.

## Migration scheduling and files

Planned migration:
`supabase/migrations/20260717000700_ppl_offer_import_evidence.sql`. If the live
tail occupies/reaches it, allocate the first unused later timestamp and update
all references before work.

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

## Exact candidate file contract for Gate D

The import contract identifier is `ppl-offer-import-v1`. Maximum exact source
size is 25 MiB and maximum populated data rows is 1,000. CSV is UTF-8 with an
optional leading BOM, one header row, LF or CRLF, RFC-4180 quoting, and no NUL.
XLSX is an ordinary `.xlsx` ZIP with exactly one visible worksheet named
`offers`; macros, external links, formulas, hidden/very-hidden sheets, hidden
populated rows/columns, merged cells intersecting the used range, drawings, and
additional populated sheets are rejected. The parser never evaluates formulas.

The header is exact, case-sensitive, unique, and in this order:

```text
choice_set_disposition,choice_set_key,expected_choice_head_id,
offer_disposition,expected_offer_head_id,option_key,
vendor_key,vendor_name_ko,product_name_ko,title,objective,decision_deadline,
target_window_start,target_window_end,choice_set_budget_amount,
downside_limit_amount,experimental_allowed,target_audience_description,
choice_source_ref,choice_confirmation_reason,targets_json,source_quoted_amount,
quoted_base_amount,quote_vat_basis,quoted_vat_amount,
nonrecoverable_vat_amount,agency_fee,production_cost,other_cost,currency,
offer_expiry,option_source_ref,offer_revision_reason,channel_code,
deliverable_client_ref,program_title_raw,program_resolution,
program_resolution_reason,proposed_air_start,proposed_air_end,placement_mode,
integration_level,duration_seconds,exposure_count,product_used_by_cast,
brand_name_spoken,close_up_guaranteed,replay_included,ott_included,
online_clip_included,clip_usage_rights,make_good_terms,cancellation_terms,
guarantee_text,category_exclusivity,notes,constraint_facts_json,
scenario_json,source_ref
```

The physical line breaks above are documentation wrapping; the actual header is
one row with 59 columns. Verified via
`$ awk '/^choice_set_disposition,/{on=1} on{printf "%s",$0} /^scenario_json,source_ref$/{exit}' docs/superpowers/plans/2026-07-17-ppl-offer-task4-import.md | awk -F, '{print NF}'` → `59`.
The fixture asserts the parsed header list equals `contracts.HEADERS`, so count
drift fails without relying on prose.

Each row is one deliverable. Empty CSV field/XLSX blank cell is JSON null.
Whitespace-only, literal `NULL`, guessed zero, and Excel error values are
invalid. Money is unsigned integer text `0|[1-9][0-9]*`; IDs are positive int64
text; booleans are exactly `TRUE|FALSE`; dates are `YYYY-MM-DD`; timestamps are
RFC3339 UTC `Z`; enums are the API values. All text is trimmed only for the
blank check; any leading/trailing whitespace in a nonblank value is rejected.

`targets_json` is compact UTF-8 JSON containing the API §5.2 target array minus
`source_ref` only if the repeated row-level `source_ref` applies; otherwise each
target includes it. `constraint_facts_json` is the API §5.3 constraint array.
`scenario_json` is one object with exact keys `scenario_mode`,
`uncertainty_rationale`, `baselines`, `values`, and `confirmation_reason`.
Each baseline has exact keys `client_ref`, `target_client_ref`,
`formula_rule_key`, `counterfactual_method`, `metric_code`, `unit_code`,
`source_ref`, and `assumption_rationale`; target/rule natural keys resolve
against the hash-bound reference manifest and become integer IDs only inside
the transaction. Each value has exact keys `baseline_client_ref`, `scenario`,
and `value`, with exactly downside/base/upside per baseline. The object contains
owner-entered scenario inputs but no formula output, action, profit, ceiling,
budget, probability, or rounding result.
All JSON cells reject duplicate object keys, unknown keys, noncanonical decimal
strings, and arrays beyond contract caps.

Rows with the same `choice_set_key+option_key` repeat every option-level field
byte-equivalently; only deliverable fields and `source_ref` may differ. Each
deliverable natural review key is `(choice_set_key,option_key,source_ref)` and
must be unique. `choice_set_disposition` is:

- `CREATE`: expected head is blank and key must not exist;
- `EXISTING`: expected head is required/current; no choice revision is written;
- `REVISE`: expected head is required/current and a complete new choice
  revision/target set is written.

`offer_disposition` is `CREATE` (expected offer head is blank and `option_key`
must be unused) or `REVISE` (expected offer head is a required positive int64
and must be the current head for that option). The loader never infers create
versus revise from database absence.

Unknown vendor/product/channel always blocks. Unknown program blocks unless
`program_resolution=KEEP_RAW`, raw title is retained, and a nonempty owner
reason is present in the signed review. Ordinary offer import never creates or
revises a vendor.

## Normalized and review contracts

The pure parser returns immutable dataclasses `ParsedOfferFile`,
`NormalizedChoiceSet`, `NormalizedOption`, `NormalizedDeliverable`,
`NormalizedTarget`, `NormalizedConstraint`, and `Anomaly`. Decimal/money remain
strings; dates/times become ISO strings; Python performs no action, break-even,
budget, contribution, profit, ceiling, VAT inference, or rounding.

Canonical normalized JSON is UTF-8 of:

```python
json.dumps(document, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
```

with terminal newline absent and hash-contract label
`python-json-sorted-v1`. Source hash is exact source bytes. Review CSV is exact
UTF-8 with BOM (`utf-8-sig`), CRLF, `csv.QUOTE_MINIMAL`; its SHA is exact review
bytes. These contracts are distinct from `pg-jsonb-text-v1`.

Review headers are exact:

```text
row_kind,choice_set_key,option_key,deliverable_source_ref,field_path,
normalized_value,warning_codes,decision,corrected_value,decision_reason
```

There is one `row_kind=RECORD` line per normalized scalar/list hash binding and
one `row_kind=ANOMALY` line per anomaly, ordered by choice key, option key,
source ref, field path. Decisions are exactly `ACCEPT|REJECT|CORRECT`.
`CORRECT` requires canonical corrected value and reason; `REJECT` requires
reason; `ACCEPT` requires blank correction and reason. Any blank/unknown
decision blocks approval/load. Corrections regenerate normalized payload and
review; editing a source/review changes its hash and requires new approval.

### Literal `contracts.py` body

- [ ] Create `import/ppl_offers/contracts.py` exactly as follows. Tuples are
  immutable, amounts remain strings, and source identity stays outside the
  normalized semantic document so equivalent CSV/XLSX bytes normalize equally:

```python
from __future__ import annotations

import dataclasses
import hashlib
import json
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

IMPORT_CONTRACT = "ppl-offer-import-v1"
HASH_CONTRACT = "python-json-sorted-v1"
MAX_SOURCE_BYTES = 25 * 1024 * 1024
MAX_REFERENCE_MANIFEST_BYTES = 5 * 1024 * 1024
MAX_REFERENCE_ROWS = 10_000
MAX_REVIEW_BYTES = 25 * 1024 * 1024
MAX_ROWS = 1000
MAX_OPTIONS = 50
MAX_DELIVERABLES = 1000

HEADERS = (
    "choice_set_disposition", "choice_set_key", "expected_choice_head_id",
    "offer_disposition", "expected_offer_head_id", "option_key",
    "vendor_key", "vendor_name_ko", "product_name_ko", "title", "objective",
    "decision_deadline", "target_window_start", "target_window_end",
    "choice_set_budget_amount", "downside_limit_amount", "experimental_allowed",
    "target_audience_description", "choice_source_ref",
    "choice_confirmation_reason", "targets_json", "source_quoted_amount",
    "quoted_base_amount",
    "quote_vat_basis", "quoted_vat_amount", "nonrecoverable_vat_amount",
    "agency_fee", "production_cost", "other_cost", "currency",
    "offer_expiry", "option_source_ref", "offer_revision_reason",
    "channel_code", "deliverable_client_ref", "program_title_raw",
    "program_resolution", "program_resolution_reason", "proposed_air_start",
    "proposed_air_end", "placement_mode", "integration_level",
    "duration_seconds", "exposure_count", "product_used_by_cast",
    "brand_name_spoken", "close_up_guaranteed", "replay_included",
    "ott_included", "online_clip_included", "clip_usage_rights",
    "make_good_terms", "cancellation_terms", "guarantee_text",
    "category_exclusivity", "notes", "constraint_facts_json",
    "scenario_json", "source_ref",
)
REVIEW_HEADERS = (
    "row_kind", "choice_set_key", "option_key", "deliverable_source_ref",
    "field_path", "normalized_value", "warning_codes", "decision",
    "corrected_value", "decision_reason",
)


class OfferImportError(ValueError):
    def __init__(self, code: str, source_refs: tuple[str, ...] = (),
                 field_path: str | None = None):
        super().__init__(code)
        self.code = code
        self.source_refs = source_refs
        self.field_path = field_path


@dataclasses.dataclass(frozen=True)
class Anomaly:
    code: str
    choice_set_key: str
    option_key: str
    source_ref: str
    field_path: str
    message_ko: str


@dataclasses.dataclass(frozen=True)
class ReferenceManifest:
    snapshot_at: str
    payload_sha256: str
    vendors: tuple[dict[str, Any], ...]
    products: tuple[dict[str, Any], ...]
    channels: tuple[dict[str, Any], ...]
    programs: tuple[dict[str, Any], ...]
    eligible_slots: tuple[dict[str, Any], ...]
    formula_version_id: int
    scenario_mode: str
    counterfactual_method: str
    scenario_input_scale: int
    formula_rules: tuple[dict[str, Any], ...]


@dataclasses.dataclass(frozen=True)
class NormalizedTarget:
    client_ref: str
    slot_id: int | None
    window_label: str | None
    weight: str | None
    primary_target: bool
    commission_model_assumption: str | None
    source_ref: str | None
    confirmation_reason: str


@dataclasses.dataclass(frozen=True)
class NormalizedConstraint:
    constraint_code: str
    value: str
    scope_type: str
    target_client_ref: str | None
    deliverable_client_ref: str | None
    source_ref: str | None
    confirmation_reason: str


@dataclasses.dataclass(frozen=True)
class NormalizedDeliverable:
    client_ref: str
    source_ref: str
    channel_id: int
    channel_code: str
    program_id: int | None
    program_title_raw: str | None
    program_resolution: str
    program_resolution_reason: str | None
    proposed_air_start: str
    proposed_air_end: str
    placement_mode: str
    integration_level: str
    duration_seconds: int | None
    exposure_count: int | None
    product_used_by_cast: bool | None
    brand_name_spoken: bool | None
    close_up_guaranteed: bool | None
    replay_included: bool | None
    ott_included: bool | None
    online_clip_included: bool | None
    clip_usage_rights: str | None
    make_good_terms: str | None
    cancellation_terms: str | None
    guarantee_text: str | None
    category_exclusivity: str | None
    notes: str | None


@dataclasses.dataclass(frozen=True)
class NormalizedScenarioBaseline:
    client_ref: str
    target_client_ref: str | None
    formula_rule_key: str | None
    counterfactual_method: str
    metric_code: str
    unit_code: str
    source_ref: str
    assumption_rationale: str


@dataclasses.dataclass(frozen=True)
class NormalizedScenarioValue:
    baseline_client_ref: str
    scenario: str
    value: str


@dataclasses.dataclass(frozen=True)
class NormalizedScenario:
    scenario_mode: str
    uncertainty_rationale: str
    baselines: tuple[NormalizedScenarioBaseline, ...]
    values: tuple[NormalizedScenarioValue, ...]
    confirmation_reason: str


@dataclasses.dataclass(frozen=True)
class NormalizedOption:
    offer_disposition: str
    expected_offer_head_id: int | None
    option_key: str
    source_quoted_amount: str | None
    quoted_base_amount: str | None
    quote_vat_basis: str
    quoted_vat_amount: str | None
    nonrecoverable_vat_amount: str | None
    agency_fee: str | None
    production_cost: str | None
    other_cost: str | None
    currency: str
    offer_expiry: str | None
    option_source_ref: str | None
    offer_revision_reason: str
    deliverables: tuple[NormalizedDeliverable, ...]
    constraints: tuple[NormalizedConstraint, ...]
    scenario: NormalizedScenario


@dataclasses.dataclass(frozen=True)
class NormalizedChoiceSet:
    choice_set_disposition: str
    choice_set_key: str
    expected_choice_head_id: int | None
    vendor_id: int
    vendor_revision_id: int
    vendor_key: str
    vendor_name_ko: str
    product_id: int
    product_name_ko: str
    title: str
    objective: str
    decision_deadline: str | None
    target_window_start: str
    target_window_end: str
    choice_set_budget_amount: str | None
    downside_limit_amount: str | None
    experimental_allowed: bool
    target_audience_description: str | None
    choice_source_ref: str | None
    choice_confirmation_reason: str
    targets: tuple[NormalizedTarget, ...]
    options: tuple[NormalizedOption, ...]


@dataclasses.dataclass(frozen=True)
class NormalizedSourceRow:
    row_number: int
    choice_set_key: str
    option_key: str
    source_ref: str
    cells: tuple[tuple[str, Any], ...]


@dataclasses.dataclass(frozen=True)
class ParsedOfferFile:
    source_path: Path
    safe_basename: str
    source_sha256: str
    reference_manifest_sha256: str
    source_bytes: bytes = dataclasses.field(repr=False, compare=False)
    rows: tuple[NormalizedSourceRow, ...]
    choice_sets: tuple[NormalizedChoiceSet, ...]
    anomalies: tuple[Anomaly, ...]

    @property
    def normalized_payload_sha256(self) -> str:
        return hashlib.sha256(canonical_bytes(self)).hexdigest()


@dataclasses.dataclass(frozen=True)
class ReviewRow:
    row_kind: str
    choice_set_key: str
    option_key: str
    deliverable_source_ref: str
    field_path: str
    normalized_value: str
    warning_codes: str
    decision: str
    corrected_value: str
    decision_reason: str


@dataclasses.dataclass(frozen=True)
class ApprovalBundle:
    parsed: ParsedOfferFile
    review_path: Path
    review_bytes: bytes
    normalized_review_sha256: str
    normalized_payload_sha256: str
    review_rows: tuple[ReviewRow, ...]
    accepted_option_count: int
    accepted_deliverable_count: int
    warning_count: int
    rejected_count: int


def normalized_document(parsed: ParsedOfferFile) -> dict[str, Any]:
    return {
        "import_contract_version": IMPORT_CONTRACT,
        "normalized_hash_contract": HASH_CONTRACT,
        "reference_manifest_sha256": parsed.reference_manifest_sha256,
        "choice_sets": [dataclasses.asdict(v) for v in parsed.choice_sets],
    }


def canonical_bytes(parsed: ParsedOfferFile) -> bytes:
    return json.dumps(
        normalized_document(parsed), ensure_ascii=False, sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
```

### Literal `parse.py` body

- [ ] Create `import/ppl_offers/parse.py` exactly as follows. It has no psycopg,
  HTTP, provider, formula, action, or budget import. All source and ZIP checks
  run before normalization, and one bad row aborts the whole document:

```python
from __future__ import annotations

import csv
import datetime as dt
import hashlib
import io
import json
import re
import zipfile
from collections import defaultdict
from decimal import Decimal
from pathlib import Path
from typing import Any

import openpyxl

from ppl_offers.contracts import (
    HEADERS, MAX_DELIVERABLES, MAX_OPTIONS, MAX_REFERENCE_MANIFEST_BYTES,
    MAX_REFERENCE_ROWS, MAX_ROWS, MAX_SOURCE_BYTES,
    Anomaly, NormalizedChoiceSet, NormalizedConstraint, NormalizedDeliverable,
    NormalizedOption, NormalizedScenario, NormalizedScenarioBaseline,
    NormalizedScenarioValue, NormalizedSourceRow, NormalizedTarget,
    OfferImportError, ParsedOfferFile, ReferenceManifest,
)

KEY_RE = re.compile(r"^[a-z][a-z0-9_-]{0,63}$")
MONEY_RE = re.compile(r"^(0|[1-9][0-9]*)$")
DECIMAL_RE = re.compile(r"^-?(0|[1-9][0-9]*)(?:\.[0-9]+)?$")
ID_RE = re.compile(r"^[1-9][0-9]*$")
DATE_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
STAMP_RE = re.compile(
    r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
    r"(?:\.[0-9]{1,6})?Z$")

JSON_FIELDS = {"targets_json", "constraint_facts_json", "scenario_json"}
ID_FIELDS = {"expected_choice_head_id", "expected_offer_head_id"}
MONEY_FIELDS = {
    "choice_set_budget_amount", "downside_limit_amount",
    "source_quoted_amount", "quoted_base_amount", "quoted_vat_amount",
    "nonrecoverable_vat_amount", "agency_fee", "production_cost", "other_cost",
}
INTEGER_FIELDS = {"duration_seconds", "exposure_count"}
BOOLEAN_FIELDS = {
    "experimental_allowed", "product_used_by_cast", "brand_name_spoken",
    "close_up_guaranteed", "replay_included", "ott_included",
    "online_clip_included",
}
DATE_FIELDS = {"offer_expiry"}
STAMP_FIELDS = {
    "decision_deadline", "target_window_start", "target_window_end",
    "proposed_air_start", "proposed_air_end",
}
NULLABLE = {
    "expected_choice_head_id", "expected_offer_head_id", "decision_deadline",
    "choice_set_budget_amount", "downside_limit_amount",
    "target_audience_description", "choice_source_ref",
    "source_quoted_amount", "quoted_base_amount", "quoted_vat_amount",
    "nonrecoverable_vat_amount", "agency_fee", "production_cost", "other_cost",
    "offer_expiry", "option_source_ref", "program_resolution_reason",
    "duration_seconds", "exposure_count", "product_used_by_cast",
    "brand_name_spoken", "close_up_guaranteed", "replay_included",
    "ott_included", "online_clip_included", "clip_usage_rights",
    "make_good_terms", "cancellation_terms", "guarantee_text",
    "category_exclusivity", "notes",
}
ENUMS = {
    "choice_set_disposition": {"CREATE", "EXISTING", "REVISE"},
    "offer_disposition": {"CREATE", "REVISE"},
    "objective": {"direct_sales", "brand_awareness", "hybrid"},
    "quote_vat_basis": {"included", "excluded", "not_applicable", "unknown"},
    "currency": {"KRW"},
    "program_resolution": {"CANONICAL", "KEEP_RAW"},
    "placement_mode": {"studio", "prerecorded", "live_remote", "package", "other"},
    "integration_level": {"mention", "close_up", "demonstration", "storyline", "other"},
}
DELIVERABLE_FIELDS = {
    "channel_code", "deliverable_client_ref", "program_title_raw", "program_resolution",
    "program_resolution_reason", "proposed_air_start", "proposed_air_end",
    "placement_mode", "integration_level", "duration_seconds", "exposure_count",
    "product_used_by_cast", "brand_name_spoken", "close_up_guaranteed",
    "replay_included", "ott_included", "online_clip_included",
    "clip_usage_rights", "make_good_terms", "cancellation_terms",
    "guarantee_text", "category_exclusivity", "notes", "source_ref",
}
TEXT_LIMITS = {
    "choice_set_key": 64, "option_key": 64, "vendor_key": 64,
    "vendor_name_ko": 120, "product_name_ko": 120, "title": 120,
    "target_audience_description": 1000, "choice_source_ref": 500,
    "choice_confirmation_reason": 500, "option_source_ref": 500,
    "offer_revision_reason": 500, "channel_code": 64,
    "deliverable_client_ref": 64, "program_title_raw": 120,
    "program_resolution_reason": 500, "clip_usage_rights": 500,
    "make_good_terms": 500, "cancellation_terms": 500,
    "guarantee_text": 500, "category_exclusivity": 500, "notes": 500,
    "source_ref": 500,
}


def _error(code: str, row: dict[str, Any] | None = None,
           field: str | None = None) -> None:
    refs = () if row is None or not row.get("source_ref") else (row["source_ref"],)
    raise OfferImportError(code, refs, None if field is None else f"/columns/{field}")


def _pairs_no_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in pairs:
        if key in out:
            raise OfferImportError("PPL_IMPORT_DUPLICATE_JSON_KEY", (), f"/{key}")
        out[key] = value
    return out


def _strict_json(text: str) -> Any:
    try:
        return json.loads(text, object_pairs_hook=_pairs_no_duplicates,
                          parse_constant=lambda value: (_ for _ in ()).throw(
                              ValueError(value)))
    except (ValueError, RecursionError) as exc:
        raise OfferImportError("PPL_IMPORT_JSON") from exc


def _read_bounded(path: Path, maximum: int, io_code: str) -> bytes:
    try:
        with Path(path).open("rb") as handle:
            raw = handle.read(maximum + 1)
    except (OSError, ValueError):
        raise OfferImportError(io_code) from None
    if len(raw) > maximum:
        raise OfferImportError("PPL_PAYLOAD_LIMIT")
    return raw


def read_reference_manifest(path: Path) -> ReferenceManifest:
    raw = _read_bounded(
        Path(path), MAX_REFERENCE_MANIFEST_BYTES, "PPL_IMPORT_REFERENCE_IO")
    if not raw:
        raise OfferImportError("PPL_IMPORT_REFERENCE_MANIFEST")
    try:
        obj = _strict_json(raw.decode("utf-8"))
    except (UnicodeDecodeError, OfferImportError):
        raise OfferImportError("PPL_IMPORT_REFERENCE_MANIFEST") from None
    expected = {
        "snapshot_at", "vendors", "products", "channels", "programs",
        "eligible_slots",
        "formula_version_id", "scenario_mode", "counterfactual_method",
        "scenario_input_scale", "formula_rules",
    }
    if not isinstance(obj, dict) or set(obj) != expected:
        raise OfferImportError("PPL_IMPORT_REFERENCE_MANIFEST")
    stamp = obj["snapshot_at"]
    if not isinstance(stamp, str) or not STAMP_RE.fullmatch(stamp):
        raise OfferImportError("PPL_IMPORT_REFERENCE_MANIFEST")
    try:
        dt.datetime.fromisoformat(stamp[:-1] + "+00:00")
    except ValueError:
        raise OfferImportError("PPL_IMPORT_REFERENCE_MANIFEST") from None

    def positive(value: Any) -> bool:
        return (isinstance(value, int) and not isinstance(value, bool)
                and 0 < value <= 9223372036854775807)

    def text(value: Any, maximum: int, pattern: re.Pattern | None = None) -> bool:
        return (isinstance(value, str) and bool(value) and value == value.strip()
                and "\x00" not in value and len(value) <= maximum
                and (pattern is None or pattern.fullmatch(value) is not None))

    def closed_rows(name: str, keys: set[str]) -> list[dict[str, Any]]:
        rows = obj[name]
        if not isinstance(rows, list):
            raise OfferImportError("PPL_IMPORT_REFERENCE_MANIFEST")
        if len(rows) > MAX_REFERENCE_ROWS:
            raise OfferImportError("PPL_PAYLOAD_LIMIT")
        if any(
                not isinstance(row, dict) or set(row) != keys for row in rows):
            raise OfferImportError("PPL_IMPORT_REFERENCE_MANIFEST")
        return rows

    def unique(rows: list[dict[str, Any]], keys: tuple[str, ...]) -> bool:
        values = [tuple(row[key] for key in keys) for row in rows]
        return len(values) == len(set(values))

    vendors = closed_rows("vendors", {"id","revision_id","vendor_key","name_ko","active"})
    products = closed_rows("products", {"id","name_ko"})
    channels = closed_rows("channels", {"id","code","name_ko"})
    programs = closed_rows("programs", {"id","channel_id","name_ko"})
    eligible_slots = closed_rows(
        "eligible_slots", {"id","channel_id","product_id","commission_model"})
    rules = closed_rows("formula_rules", {"id","rule_key","commission_model",
                                           "formula_kind","metric_code","unit_code","scale"})

    if any(not positive(row["id"]) or not positive(row["revision_id"]) or
           not text(row["vendor_key"], 64, KEY_RE) or
           not text(row["name_ko"], 120) or not isinstance(row["active"], bool)
           for row in vendors):
        raise OfferImportError("PPL_IMPORT_REFERENCE_MANIFEST")
    if any(not positive(row["id"]) or not text(row["name_ko"], 120)
           for row in products):
        raise OfferImportError("PPL_IMPORT_REFERENCE_MANIFEST")
    if any(not positive(row["id"]) or not text(row["code"], 64) or
           not text(row["name_ko"], 120) for row in channels):
        raise OfferImportError("PPL_IMPORT_REFERENCE_MANIFEST")
    if any(not positive(row["id"]) or not positive(row["channel_id"]) or
           not text(row["name_ko"], 120) for row in programs):
        raise OfferImportError("PPL_IMPORT_REFERENCE_MANIFEST")
    if any(not positive(row["id"]) or not positive(row["channel_id"]) or
           not positive(row["product_id"]) for row in eligible_slots):
        raise OfferImportError("PPL_IMPORT_REFERENCE_MANIFEST")
    if any(not positive(row["id"]) or not text(row["rule_key"], 64, KEY_RE) or
           not text(row["formula_kind"], 64) or
           not text(row["metric_code"], 64) or not text(row["unit_code"], 64) or
           not isinstance(row["scale"], int) or isinstance(row["scale"], bool)
           for row in rules):
        raise OfferImportError("PPL_IMPORT_REFERENCE_MANIFEST")

    uniqueness = (
        (vendors, ("id",)), (vendors, ("revision_id",)),
        (vendors, ("vendor_key",)), (products, ("id",)),
        (products, ("name_ko",)), (channels, ("id",)),
        (channels, ("code",)), (programs, ("id",)),
        (programs, ("channel_id", "name_ko")), (eligible_slots, ("id",)),
        (rules, ("id",)), (rules, ("rule_key",)),
    )
    if any(not unique(rows, keys) for rows, keys in uniqueness):
        raise OfferImportError("PPL_IMPORT_REFERENCE_MANIFEST")

    channel_ids = {row["id"] for row in channels}
    product_ids = {row["id"] for row in products}
    if any(row["channel_id"] not in channel_ids for row in programs):
        raise OfferImportError("PPL_IMPORT_REFERENCE_MANIFEST")
    allowed_models = {"정률","반특","완특","직매입","반반특","정액"}
    if any(row["channel_id"] not in channel_ids or
           row["product_id"] not in product_ids or
           not isinstance(row["commission_model"], str) or
           row["commission_model"] not in allowed_models
           for row in eligible_slots):
        raise OfferImportError("PPL_IMPORT_REFERENCE_MANIFEST")
    if not positive(obj["formula_version_id"]) or not 1 <= len(rules) <= 20:
        raise OfferImportError("PPL_IMPORT_REFERENCE_MANIFEST")
    if not isinstance(obj["scenario_mode"], str) or \
            obj["scenario_mode"] not in {"target_lines","direct_campaign_contribution"} or \
            not isinstance(obj["counterfactual_method"], str) or \
            obj["counterfactual_method"] not in {"owner_manual_without_ppl","matched_internal","pre_post_window","other_owner_approved"} or \
            not isinstance(obj["scenario_input_scale"], int) or isinstance(obj["scenario_input_scale"], bool) or \
            not 0 <= obj["scenario_input_scale"] <= 12:
        raise OfferImportError("PPL_IMPORT_REFERENCE_MANIFEST")
    if any((row["commission_model"] is not None and
            not isinstance(row["commission_model"], str)) or
           row["formula_kind"] not in {"linear_rate","per_settled_unit","direct_campaign_contribution"} or
           (row["formula_kind"] == "direct_campaign_contribution") !=
               (row["commission_model"] is None) or
           (row["commission_model"] is not None and
            row["commission_model"] not in allowed_models) or
           not 0 <= row["scale"] <= 12 for row in rules):
        raise OfferImportError("PPL_IMPORT_REFERENCE_MANIFEST")
    return ReferenceManifest(
        snapshot_at=obj["snapshot_at"],
        payload_sha256=hashlib.sha256(raw).hexdigest(),
        vendors=tuple(vendors), products=tuple(products),
        channels=tuple(channels), programs=tuple(programs),
        eligible_slots=tuple(eligible_slots),
        formula_version_id=obj["formula_version_id"],
        scenario_mode=obj["scenario_mode"],
        counterfactual_method=obj["counterfactual_method"],
        scenario_input_scale=obj["scenario_input_scale"],
        formula_rules=tuple(rules),
    )


def _decode_cell(field: str, text: str) -> Any:
    if text == "":
        return None
    if text != text.strip() or text.strip() == "" or text == "NULL" or "\x00" in text:
        raise OfferImportError("PPL_IMPORT_TEXT", (), f"/columns/{field}")
    if field in JSON_FIELDS:
        return _strict_json(text)
    if field in ID_FIELDS:
        if not ID_RE.fullmatch(text) or int(text) > 9223372036854775807:
            raise OfferImportError("PPL_IMPORT_ID", (), f"/columns/{field}")
        return int(text)
    if field in MONEY_FIELDS:
        if not MONEY_RE.fullmatch(text) or len(text) > 18:
            raise OfferImportError("PPL_IMPORT_DECIMAL", (), f"/columns/{field}")
        return text
    if field in INTEGER_FIELDS:
        if not MONEY_RE.fullmatch(text):
            raise OfferImportError("PPL_IMPORT_INTEGER", (), f"/columns/{field}")
        value = int(text)
        upper = 86400 if field == "duration_seconds" else 1000
        if value < 1 or value > upper:
            raise OfferImportError("PPL_IMPORT_INTEGER", (), f"/columns/{field}")
        return value
    if field in BOOLEAN_FIELDS:
        if text not in {"TRUE", "FALSE"}:
            raise OfferImportError("PPL_IMPORT_BOOLEAN", (), f"/columns/{field}")
        return text == "TRUE"
    if field in DATE_FIELDS:
        if not DATE_RE.fullmatch(text):
            raise OfferImportError("PPL_IMPORT_DATE", (), f"/columns/{field}")
        try:
            dt.date.fromisoformat(text)
        except ValueError as exc:
            raise OfferImportError("PPL_IMPORT_DATE", (), f"/columns/{field}") from exc
        return text
    if field in STAMP_FIELDS:
        if not STAMP_RE.fullmatch(text):
            raise OfferImportError("PPL_IMPORT_TIMESTAMP", (), f"/columns/{field}")
        try:
            dt.datetime.fromisoformat(text[:-1] + "+00:00")
        except ValueError as exc:
            raise OfferImportError("PPL_IMPORT_TIMESTAMP", (), f"/columns/{field}") from exc
        return text
    if field in ENUMS and text not in ENUMS[field]:
        raise OfferImportError("PPL_IMPORT_ENUM", (), f"/columns/{field}")
    if field in TEXT_LIMITS and len(text) > TEXT_LIMITS[field]:
        raise OfferImportError("PPL_IMPORT_TEXT", (), f"/columns/{field}")
    return text


def _validate_header(header: list[str]) -> None:
    if len(header) != len(set(header)):
        raise OfferImportError("PPL_IMPORT_DUPLICATE_HEADER")
    if tuple(header) != HEADERS:
        raise OfferImportError("PPL_IMPORT_UNKNOWN_HEADER")


def _read_csv(raw: bytes) -> list[list[str]]:
    if b"\x00" in raw:
        raise OfferImportError("PPL_IMPORT_NUL")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise OfferImportError("PPL_IMPORT_ENCODING") from exc
    if re.search(r"\r(?!\n)", text):
        raise OfferImportError("PPL_IMPORT_LINE_ENDING")
    try:
        rows = list(csv.reader(io.StringIO(text, newline=""), strict=True))
    except csv.Error as exc:
        raise OfferImportError("PPL_IMPORT_CSV") from exc
    if not rows:
        raise OfferImportError("PPL_IMPORT_HEADER")
    _validate_header(rows[0])
    return rows[1:]


def _read_xlsx_checked(raw: bytes) -> list[list[str]]:
    if not zipfile.is_zipfile(io.BytesIO(raw)):
        raise OfferImportError("PPL_IMPORT_XLSX_ZIP")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        infos = archive.infolist()
        if len(infos) > 10_000 or any(
               i.flag_bits & 1 or "\\" in i.filename or
               i.filename.startswith("/") or
               re.match(r"^[A-Za-z]:", i.filename) is not None or
               ".." in Path(i.filename).parts
               for i in infos):
            raise OfferImportError("PPL_IMPORT_XLSX_ZIP")
        if sum(i.file_size for i in infos) > 100 * 1024 * 1024:
            raise OfferImportError("PPL_IMPORT_XLSX_ZIP")
        forbidden = (
            "xl/vbaProject.bin", "xl/externalLinks/", "xl/drawings/",
            "xl/embeddings/", "xl/activeX/",
        )
        if any(i.filename == forbidden[0] or i.filename.startswith(forbidden[1:])
               for i in infos):
            raise OfferImportError("PPL_IMPORT_XLSX_UNSAFE")
        for info in infos:
            if info.filename.endswith(".rels"):
                xml = archive.read(info)
                if b'TargetMode="External"' in xml or b"TargetMode='External'" in xml:
                    raise OfferImportError("PPL_IMPORT_EXTERNAL_LINK")
        content_types = archive.read("[Content_Types].xml")
        if b"macroEnabled" in content_types:
            raise OfferImportError("PPL_IMPORT_MACRO")
    workbook = openpyxl.load_workbook(io.BytesIO(raw), read_only=False, data_only=False,
                                      keep_links=False)
    try:
        if workbook.sheetnames != ["offers"]:
            raise OfferImportError("PPL_IMPORT_SHEET")
        sheet = workbook["offers"]
        if sheet.sheet_state != "visible":
            raise OfferImportError("PPL_IMPORT_HIDDEN_DATA")
        populated = [cell for cell in sheet._cells.values() if cell.value is not None]
        if any(c.data_type == "f" for c in populated):
            raise OfferImportError("PPL_IMPORT_FORMULA")
        if any(c.data_type == "e" for c in populated):
            raise OfferImportError("PPL_IMPORT_CELL_ERROR")
        if any(c.row in sheet.row_dimensions and sheet.row_dimensions[c.row].hidden
               for c in populated):
            raise OfferImportError("PPL_IMPORT_HIDDEN_DATA")
        if any(c.column_letter in sheet.column_dimensions and
               sheet.column_dimensions[c.column_letter].hidden for c in populated):
            raise OfferImportError("PPL_IMPORT_HIDDEN_DATA")
        max_row = max((c.row for c in populated), default=0)
        max_col = max((c.column for c in populated), default=0)
        if max_row > MAX_ROWS + 1:
            raise OfferImportError("PPL_PAYLOAD_LIMIT")
        if max_col > len(HEADERS):
            raise OfferImportError("PPL_IMPORT_UNKNOWN_HEADER")
        if any(cell_range.min_row <= max_row and cell_range.min_col <= max_col
               for cell_range in sheet.merged_cells.ranges):
            raise OfferImportError("PPL_IMPORT_MERGED_CELL")
        rows: list[list[str]] = []
        for values in sheet.iter_rows(min_row=1, max_row=max_row,
                                      max_col=len(HEADERS), values_only=True):
            if any(v is not None and not isinstance(v, str) for v in values):
                raise OfferImportError("PPL_IMPORT_XLSX_CELL_TYPE")
            rows.append(["" if v is None else v for v in values])
        if not rows:
            raise OfferImportError("PPL_IMPORT_HEADER")
        _validate_header(rows[0])
        return rows[1:]
    finally:
        workbook.close()


def _read_xlsx(path: Path, raw: bytes) -> list[list[str]]:
    del path  # Error surfaces never include a caller-controlled filesystem path.
    try:
        return _read_xlsx_checked(raw)
    except OfferImportError:
        raise
    except Exception:
        raise OfferImportError("PPL_IMPORT_XLSX_INVALID") from None


def _exact_keys(value: Any, allowed: set[str], path: str) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != allowed:
        raise OfferImportError("PPL_IMPORT_JSON_KEYS", (), path)
    return value


def _bounded_list(
        value: Any, path: str, minimum: int, maximum: int) -> list[Any]:
    if not isinstance(value, list):
        raise OfferImportError("PPL_IMPORT_JSON_TYPE", (), path)
    if not minimum <= len(value) <= maximum:
        raise OfferImportError("PPL_PAYLOAD_LIMIT", (), path)
    return value


def _text(value: Any, path: str, maximum: int = 500,
          nullable: bool = False) -> str | None:
    if value is None and nullable:
        return None
    if not isinstance(value, str) or value != value.strip() or not value or len(value) > maximum:
        raise OfferImportError("PPL_IMPORT_TEXT", (), path)
    return value


def _decimal(value: Any, path: str, scale: int = 12) -> str:
    if not isinstance(value, str) or not DECIMAL_RE.fullmatch(value) or value == "-0":
        raise OfferImportError("PPL_IMPORT_DECIMAL", (), path)
    if "." in value and len(value.split(".", 1)[1]) > scale:
        raise OfferImportError("PPL_IMPORT_DECIMAL", (), path)
    digits = value.removeprefix("-").replace(".", "")
    integer = value.removeprefix("-").split(".", 1)[0]
    if len(digits) > 30 or len(integer) > 18:
        raise OfferImportError("PPL_IMPORT_DECIMAL", (), path)
    return value


def _target(value: Any) -> NormalizedTarget:
    value = _exact_keys(value, {
        "client_ref", "slot_id", "window_label", "weight", "primary_target",
        "commission_model_assumption", "source_ref", "confirmation_reason",
    }, "/targets")
    client_ref = _text(value["client_ref"], "/targets/client_ref", 64)
    if not KEY_RE.fullmatch(client_ref):
        raise OfferImportError("PPL_IMPORT_KEY", (), "/targets/client_ref")
    slot_id = value["slot_id"]
    if slot_id is not None and (not isinstance(slot_id, int) or isinstance(slot_id, bool)
                                or slot_id < 1 or slot_id > 9223372036854775807):
        raise OfferImportError("PPL_IMPORT_ID", (), "/targets/slot_id")
    window = _text(value["window_label"], "/targets/window_label", 120, True)
    if (slot_id is None) == (window is None):
        raise OfferImportError("PPL_IMPORT_TARGET", (), "/targets")
    weight = None if value["weight"] is None else _decimal(value["weight"], "/targets/weight", 8)
    if not isinstance(value["primary_target"], bool):
        raise OfferImportError("PPL_IMPORT_BOOLEAN", (), "/targets/primary_target")
    model = _text(value["commission_model_assumption"],
                  "/targets/commission_model_assumption", 10, True)
    if model not in {None, "정률", "반특", "완특", "직매입", "반반특", "정액"}:
        raise OfferImportError("PPL_IMPORT_ENUM", (), "/targets/commission_model_assumption")
    if slot_id is not None and model is not None:
        raise OfferImportError("PPL_IMPORT_TARGET", (), "/targets/commission_model_assumption")
    return NormalizedTarget(
        client_ref, slot_id, window, weight, value["primary_target"], model,
        _text(value["source_ref"], "/targets/source_ref", 500, True),
        _text(value["confirmation_reason"], "/targets/confirmation_reason", 500),
    )


def _constraint(value: Any, target_refs: set[str], deliverable_refs: set[str]) -> NormalizedConstraint:
    value = _exact_keys(value, {
        "constraint_code", "value", "scope_type", "target_client_ref",
        "deliverable_client_ref", "source_ref", "confirmation_reason",
    }, "/constraint_facts")
    code = _text(value["constraint_code"], "/constraint_facts/constraint_code", 64)
    allowed_codes = {
        "inventory_available", "timing_operationally_usable", "regulatory_approved",
        "target_audience_fit", "price_promotion_compatible", "competing_promotion_clear",
        "category_exclusivity_clear", "required_deliverables_complete",
        "make_good_refund_adequate", "outcome_measurable",
    }
    fact_value = value["value"]
    if code not in allowed_codes or not isinstance(fact_value, str) or \
            fact_value not in {"pass", "fail", "unknown"}:
        raise OfferImportError("PPL_IMPORT_ENUM", (), "/constraint_facts")
    scope = value["scope_type"]
    if not isinstance(scope, str):
        raise OfferImportError("PPL_IMPORT_ENUM", (), "/constraint_facts/scope_type")
    target = _text(value["target_client_ref"], "/constraint_facts/target_client_ref", 64, True)
    deliverable = _text(value["deliverable_client_ref"],
                        "/constraint_facts/deliverable_client_ref", 64, True)
    valid = ((scope == "offer" and target is None and deliverable is None) or
             (scope == "target" and target in target_refs and deliverable is None) or
             (scope == "deliverable" and target is None and deliverable in deliverable_refs))
    if not valid:
        raise OfferImportError("PPL_IMPORT_CONSTRAINT_SCOPE", (), "/constraint_facts")
    return NormalizedConstraint(
        code, fact_value, scope, target, deliverable,
        _text(value["source_ref"], "/constraint_facts/source_ref", 500, True),
        _text(value["confirmation_reason"],
              "/constraint_facts/confirmation_reason", 500),
    )


def _scenario(
        value: Any, targets: tuple[NormalizedTarget, ...],
        manifest: ReferenceManifest) -> NormalizedScenario:
    value = _exact_keys(value, {
        "scenario_mode", "uncertainty_rationale", "baselines", "values",
        "confirmation_reason",
    }, "/scenario")
    mode = value["scenario_mode"]
    if not isinstance(mode, str) or \
            mode not in {"target_lines", "direct_campaign_contribution"} or \
            mode != manifest.scenario_mode:
        raise OfferImportError("PPL_IMPORT_ENUM", (), "/scenario/scenario_mode")
    baseline_rows = _bounded_list(value["baselines"], "/scenario/baselines", 1, 20)
    scenario_rows = _bounded_list(value["values"], "/scenario/values", 3, 60)
    rules = {r["rule_key"]: r for r in manifest.formula_rules}
    slots = {row["id"]: row for row in manifest.eligible_slots}
    target_models: dict[str, str] = {}
    if mode == "target_lines":
        for target_row in targets:
            model = (slots.get(target_row.slot_id, {}).get("commission_model")
                     if target_row.slot_id is not None
                     else target_row.commission_model_assumption)
            if model is None:
                raise OfferImportError("PPL_IMPORT_SCENARIO", (), "/scenario/baselines")
            target_models[target_row.client_ref] = model
    required_pairs = {
        (target_ref, rule_key)
        for target_ref, model in target_models.items()
        for rule_key, rule_row in rules.items()
        if rule_row["commission_model"] == model
    }
    if mode == "target_lines" and (
            not required_pairs or
            {target_ref for target_ref, _ in required_pairs} != set(target_models)):
        raise OfferImportError("PPL_IMPORT_SCENARIO", (), "/scenario/baselines")
    baselines: list[NormalizedScenarioBaseline] = []
    seen: set[str] = set()
    seen_pairs: set[tuple[str, str]] = set()
    for raw in baseline_rows:
        raw = _exact_keys(raw, {
            "client_ref", "target_client_ref", "formula_rule_key",
            "counterfactual_method", "metric_code", "unit_code", "source_ref",
            "assumption_rationale",
        }, "/scenario/baselines")
        ref = _text(raw["client_ref"], "/scenario/baselines/client_ref", 64)
        target = _text(raw["target_client_ref"],
                       "/scenario/baselines/target_client_ref", 64, True)
        rule = _text(raw["formula_rule_key"],
                     "/scenario/baselines/formula_rule_key", 64, True)
        if ref in seen or ((target is None) != (rule is None)):
            raise OfferImportError("PPL_IMPORT_SCENARIO", (), "/scenario/baselines")
        if mode == "target_lines" and (target is None or rule is None):
            raise OfferImportError("PPL_IMPORT_SCENARIO", (), "/scenario/baselines")
        if target is not None and (target not in target_models or rule not in rules):
            raise OfferImportError("PPL_IMPORT_SCENARIO", (), "/scenario/baselines")
        if target is not None and (
                (target, rule) not in required_pairs or (target, rule) in seen_pairs):
            raise OfferImportError("PPL_IMPORT_SCENARIO", (), "/scenario/baselines")
        if mode == "direct_campaign_contribution" and (target is not None or rule is not None):
            raise OfferImportError("PPL_IMPORT_SCENARIO", (), "/scenario/baselines")
        seen.add(ref)
        if target is not None:
            seen_pairs.add((target, rule))
        method = _text(raw["counterfactual_method"],
                       "/scenario/baselines/counterfactual_method", 64)
        if method != manifest.counterfactual_method:
            raise OfferImportError(
                "PPL_IMPORT_SCENARIO", (),
                "/scenario/baselines/counterfactual_method")
        metric = _text(raw["metric_code"], "/scenario/baselines/metric_code", 64)
        unit = _text(raw["unit_code"], "/scenario/baselines/unit_code", 64)
        if rule is not None and (rules[rule]["metric_code"],rules[rule]["unit_code"]) != (metric,unit):
            raise OfferImportError("PPL_IMPORT_SCENARIO", (), "/scenario/baselines")
        if rule is None and len([item for item in rules.values()
                                 if item["formula_kind"] == "direct_campaign_contribution"
                                 and (item["metric_code"],item["unit_code"]) == (metric,unit)]) != 1:
            raise OfferImportError("PPL_IMPORT_SCENARIO", (), "/scenario/baselines")
        baselines.append(NormalizedScenarioBaseline(
            ref, target, rule,
            method,
            metric, unit,
            _text(raw["source_ref"], "/scenario/baselines/source_ref", 500),
            _text(raw["assumption_rationale"],
                  "/scenario/baselines/assumption_rationale", 500),
        ))
    if not 1 <= len(baselines) <= 20 or \
            (mode == "target_lines" and seen_pairs != required_pairs) or \
            (mode == "direct_campaign_contribution" and len(baselines) != 1):
        raise OfferImportError("PPL_IMPORT_SCENARIO", (), "/scenario/baselines")
    values: list[NormalizedScenarioValue] = []
    matrix: dict[str, dict[str, str]] = defaultdict(dict)
    for raw in scenario_rows:
        raw = _exact_keys(raw, {"baseline_client_ref", "scenario", "value"},
                          "/scenario/values")
        ref = _text(raw["baseline_client_ref"],
                    "/scenario/values/baseline_client_ref", 64)
        scenario = _text(raw["scenario"], "/scenario/values/scenario", 16)
        if ref not in seen or scenario not in {"downside", "base", "upside"} or scenario in matrix[ref]:
            raise OfferImportError("PPL_IMPORT_SCENARIO", (), "/scenario/values")
        parsed = _decimal(raw["value"], "/scenario/values/value",
                          manifest.scenario_input_scale)
        matrix[ref][scenario] = parsed
        values.append(NormalizedScenarioValue(ref, scenario, parsed))
    for ref in sorted(seen):
        if set(matrix[ref]) != {"downside", "base", "upside"}:
            raise OfferImportError("PPL_IMPORT_SCENARIO", (), "/scenario/values")
        if not (Decimal(matrix[ref]["downside"]) <= Decimal(matrix[ref]["base"])
                <= Decimal(matrix[ref]["upside"])):
            raise OfferImportError("PPL_IMPORT_SCENARIO", (), "/scenario/values")
    order = {"downside": 0, "base": 1, "upside": 2}
    return NormalizedScenario(
        mode, _text(value["uncertainty_rationale"],
                    "/scenario/uncertainty_rationale", 1000),
        tuple(sorted(baselines, key=lambda x: x.client_ref)),
        tuple(sorted(values, key=lambda x: (x.baseline_client_ref, order[x.scenario]))),
        _text(value["confirmation_reason"], "/scenario/confirmation_reason", 500),
    )


def _normalize(raw_rows: list[list[str]], path: Path, raw: bytes,
               manifest: ReferenceManifest) -> ParsedOfferFile:
    if not 1 <= len(raw_rows) <= MAX_ROWS:
        raise OfferImportError("PPL_PAYLOAD_LIMIT")
    rows: list[dict[str, Any]] = []
    for number, values in enumerate(raw_rows, 2):
        if len(values) != len(HEADERS):
            raise OfferImportError("PPL_IMPORT_COLUMN_COUNT", (f"row:{number}",))
        row = {field: _decode_cell(field, value) for field, value in zip(HEADERS, values)}
        for field in HEADERS:
            if row[field] is None and field not in NULLABLE:
                _error("PPL_IMPORT_REQUIRED", row, field)
        row["_row_number"] = number
        rows.append(row)

    vendors = {v["vendor_key"]: v for v in manifest.vendors}
    products = {v["name_ko"]: v for v in manifest.products}
    channels = {v["code"]: v for v in manifest.channels}
    programs = {(v["channel_id"], v["name_ko"]): v for v in manifest.programs}
    eligible_slots = {v["id"]: v for v in manifest.eligible_slots}
    grouped: dict[str, dict[str, list[dict[str, Any]]]] = defaultdict(lambda: defaultdict(list))
    natural_keys: set[tuple[str, str, str]] = set()
    for row in rows:
        key = (row["choice_set_key"], row["option_key"], row["source_ref"])
        if key in natural_keys:
            _error("PPL_IMPORT_DUPLICATE_DELIVERABLE", row, "source_ref")
        natural_keys.add(key)
        grouped[row["choice_set_key"]][row["option_key"]].append(row)

    anomalies: list[Anomaly] = []
    choices: list[NormalizedChoiceSet] = []
    for choice_key, option_groups in sorted(grouped.items()):
        all_rows = [r for group in option_groups.values() for r in group]
        first = all_rows[0]
        if not KEY_RE.fullmatch(choice_key):
            _error("PPL_IMPORT_KEY", first, "choice_set_key")
        repeated_choice = {
            "choice_set_disposition", "expected_choice_head_id", "vendor_key",
            "vendor_name_ko", "product_name_ko", "title", "objective",
            "decision_deadline", "target_window_start", "target_window_end",
            "choice_set_budget_amount", "downside_limit_amount", "experimental_allowed",
            "target_audience_description", "choice_source_ref",
            "choice_confirmation_reason", "targets_json",
        }
        if any(any(r[f] != first[f] for f in repeated_choice) for r in all_rows[1:]):
            _error("PPL_IMPORT_REPEAT_CONFLICT", first)
        disposition = first["choice_set_disposition"]
        head = first["expected_choice_head_id"]
        if (disposition == "CREATE" and head is not None) or (
                disposition in {"EXISTING", "REVISE"} and head is None):
            _error("PPL_IMPORT_HEAD", first, "expected_choice_head_id")
        vendor = vendors.get(first["vendor_key"])
        product = products.get(first["product_name_ko"])
        if not vendor or not vendor.get("active") or vendor.get("name_ko") != first["vendor_name_ko"]:
            _error("PPL_IMPORT_UNKNOWN_VENDOR", first, "vendor_key")
        if not product:
            _error("PPL_IMPORT_UNKNOWN_PRODUCT", first, "product_name_ko")
        window_start = dt.datetime.fromisoformat(
            first["target_window_start"][:-1] + "+00:00")
        window_end = dt.datetime.fromisoformat(
            first["target_window_end"][:-1] + "+00:00")
        deadline = (None if first["decision_deadline"] is None else
                    dt.datetime.fromisoformat(
                        first["decision_deadline"][:-1] + "+00:00"))
        if window_end <= window_start or (
                deadline is not None and deadline > window_end):
            _error("PPL_IMPORT_TIMESTAMP", first, "target_window_end")
        target_rows = _bounded_list(first["targets_json"], "/targets", 1, 20)
        targets = tuple(sorted((_target(v) for v in target_rows),
                               key=lambda x: x.client_ref))
        if not 1 <= len(targets) <= 20 or len({t.client_ref for t in targets}) != len(targets):
            _error("PPL_IMPORT_TARGET", first, "targets_json")
        weights = [t.weight for t in targets]
        if any(v is None for v in weights) != all(v is None for v in weights):
            _error("PPL_IMPORT_TARGET", first, "targets_json")
        if not all(v is None for v in weights):
            decimals = [Decimal(v) for v in weights if v is not None]
            if any(value <= 0 or value > 1 for value in decimals) or sum(decimals) != 1:
                _error("PPL_IMPORT_TARGET", first, "targets_json")
        if sum(target.primary_target for target in targets) > 1:
            _error("PPL_IMPORT_TARGET", first, "targets_json")
        for target in targets:
            if target.slot_id is not None:
                slot = eligible_slots.get(target.slot_id)
                if slot is None or slot["product_id"] != product["id"]:
                    _error("PPL_IMPORT_UNKNOWN_TARGET", first, "targets_json")
            elif manifest.scenario_mode == "target_lines" and \
                    target.commission_model_assumption is None:
                _error("PPL_IMPORT_TARGET", first, "targets_json")
        target_refs = {t.client_ref for t in targets}

        options: list[NormalizedOption] = []
        for option_key, option_rows in sorted(option_groups.items()):
            base = option_rows[0]
            if not KEY_RE.fullmatch(option_key):
                _error("PPL_IMPORT_KEY", base, "option_key")
            repeated_option = set(HEADERS) - DELIVERABLE_FIELDS
            if any(any(r[f] != base[f] for f in repeated_option) for r in option_rows[1:]):
                _error("PPL_IMPORT_REPEAT_CONFLICT", base)
            offer_disposition = base["offer_disposition"]
            offer_head = base["expected_offer_head_id"]
            if (offer_disposition == "CREATE" and offer_head is not None) or (
                    offer_disposition == "REVISE" and offer_head is None):
                _error("PPL_IMPORT_HEAD", base, "expected_offer_head_id")
            deliverables: list[NormalizedDeliverable] = []
            deliverable_refs = {r["deliverable_client_ref"] for r in option_rows}
            if len(deliverable_refs) != len(option_rows):
                _error("PPL_IMPORT_DUPLICATE_DELIVERABLE", base,
                       "deliverable_client_ref")
            for row in option_rows:
                channel = channels.get(row["channel_code"])
                if not channel:
                    _error("PPL_IMPORT_UNKNOWN_CHANNEL", row, "channel_code")
                program_id = None
                reason = row["program_resolution_reason"]
                if row["program_resolution"] == "CANONICAL":
                    program = programs.get((channel["id"], row["program_title_raw"]))
                    if not program or reason is not None:
                        _error("PPL_IMPORT_UNKNOWN_PROGRAM", row, "program_title_raw")
                    program_id = program["id"]
                else:
                    if not reason:
                        _error("PPL_IMPORT_KEEP_RAW_REASON", row,
                               "program_resolution_reason")
                    anomalies.append(Anomaly(
                        "PPL_WARNING_KEEP_RAW_PROGRAM", choice_key, option_key,
                        row["source_ref"], "/program", "프로그램 원문을 유지합니다.",
                    ))
                client_ref = row["deliverable_client_ref"]
                if not KEY_RE.fullmatch(client_ref):
                    _error("PPL_IMPORT_KEY", row, "deliverable_client_ref")
                air_start = dt.datetime.fromisoformat(
                    row["proposed_air_start"][:-1] + "+00:00")
                air_end = dt.datetime.fromisoformat(
                    row["proposed_air_end"][:-1] + "+00:00")
                if air_end <= air_start:
                    _error("PPL_IMPORT_TIMESTAMP", row, "proposed_air_end")
                deliverables.append(NormalizedDeliverable(
                    client_ref, row["source_ref"], channel["id"], channel["code"], program_id,
                    row["program_title_raw"], row["program_resolution"].lower(), reason,
                    row["proposed_air_start"], row["proposed_air_end"],
                    row["placement_mode"], row["integration_level"],
                    row["duration_seconds"], row["exposure_count"],
                    row["product_used_by_cast"], row["brand_name_spoken"],
                    row["close_up_guaranteed"], row["replay_included"],
                    row["ott_included"], row["online_clip_included"],
                    row["clip_usage_rights"], row["make_good_terms"],
                    row["cancellation_terms"], row["guarantee_text"],
                    row["category_exclusivity"], row["notes"],
                ))
            constraint_rows = _bounded_list(
                base["constraint_facts_json"], "/constraint_facts", 1, 200)
            constraints = tuple(sorted((
                _constraint(v, target_refs, deliverable_refs)
                for v in constraint_rows
            ), key=lambda x: (x.constraint_code, x.scope_type,
                              x.target_client_ref or x.deliverable_client_ref or "")))
            if not 1 <= len(constraints) <= 200:
                _error("PPL_PAYLOAD_LIMIT", base, "constraint_facts_json")
            source = base["source_quoted_amount"]
            quoted = base["quoted_base_amount"]
            vat = base["quoted_vat_amount"]
            nonrecoverable = base["nonrecoverable_vat_amount"]
            basis = base["quote_vat_basis"]
            if basis != "unknown":
                if None in {source, quoted, vat, nonrecoverable}:
                    _error("PPL_IMPORT_VAT", base, "quote_vat_basis")
                if basis == "included" and int(source) != int(quoted) + int(vat):
                    _error("PPL_IMPORT_VAT", base, "source_quoted_amount")
                if basis in {"excluded", "not_applicable"} and source != quoted:
                    _error("PPL_IMPORT_VAT", base, "source_quoted_amount")
                if basis == "not_applicable" and (vat != "0" or nonrecoverable != "0"):
                    _error("PPL_IMPORT_VAT", base, "quoted_vat_amount")
            if vat is not None and nonrecoverable is not None and int(nonrecoverable) > int(vat):
                _error("PPL_IMPORT_VAT", base, "nonrecoverable_vat_amount")
            options.append(NormalizedOption(
                offer_disposition, offer_head, option_key, source, quoted, basis,
                vat, nonrecoverable, base["agency_fee"], base["production_cost"],
                base["other_cost"], base["currency"], base["offer_expiry"],
                base["option_source_ref"], base["offer_revision_reason"],
                tuple(sorted(deliverables, key=lambda x: x.client_ref)), constraints,
                _scenario(base["scenario_json"], targets, manifest),
            ))
        if len(options) > MAX_OPTIONS:
            _error("PPL_PAYLOAD_LIMIT", first, "option_key")
        choices.append(NormalizedChoiceSet(
            disposition, choice_key, head, vendor["id"], vendor["revision_id"],
            vendor["vendor_key"], vendor["name_ko"], product["id"],
            product["name_ko"], first["title"], first["objective"],
            first["decision_deadline"], first["target_window_start"],
            first["target_window_end"], first["choice_set_budget_amount"],
            first["downside_limit_amount"], first["experimental_allowed"],
            first["target_audience_description"], first["choice_source_ref"],
            first["choice_confirmation_reason"], targets, tuple(options),
        ))
    if sum(len(choice.options) for choice in choices) > MAX_OPTIONS:
        raise OfferImportError("PPL_PAYLOAD_LIMIT")
    if sum(len(o.deliverables) for c in choices for o in c.options) > MAX_DELIVERABLES:
        raise OfferImportError("PPL_PAYLOAD_LIMIT")
    normalized_rows = tuple(NormalizedSourceRow(
        r["_row_number"], r["choice_set_key"], r["option_key"], r["source_ref"],
        tuple((h, r[h]) for h in HEADERS),
    ) for r in rows)
    return ParsedOfferFile(
        path, path.name, hashlib.sha256(raw).hexdigest(), manifest.payload_sha256,
        raw,
        normalized_rows, tuple(choices),
        tuple(sorted(anomalies, key=lambda x: (
            x.choice_set_key, x.option_key, x.source_ref, x.field_path, x.code))),
    )


def parse_path(path: Path, manifest: ReferenceManifest) -> ParsedOfferFile:
    path = Path(path)
    raw = _read_bounded(path, MAX_SOURCE_BYTES, "PPL_IMPORT_SOURCE_IO")
    if not raw:
        raise OfferImportError("PPL_PAYLOAD_LIMIT")
    if path.name != Path(path.name).name or len(path.name) > 120:
        raise OfferImportError("PPL_IMPORT_BASENAME")
    if path.suffix.lower() == ".csv":
        rows = _read_csv(raw)
    elif path.suffix.lower() == ".xlsx":
        rows = _read_xlsx(path, raw)
    else:
        raise OfferImportError("PPL_IMPORT_FORMAT")
    return _normalize(rows, path, raw, manifest)
```

### Literal `review.py` body

- [ ] Create `import/ppl_offers/review.py` exactly as follows. A RECORD path is
  always `/columns/<exact-header>` for the natural row key; therefore every
  correction has one deterministic target and no nested-value guesswork:

```python
from __future__ import annotations

import codecs
import csv
import dataclasses
import hashlib
import io
import json
from pathlib import Path
from typing import Any

from ppl_offers.contracts import (
    HEADERS, MAX_REVIEW_BYTES, MAX_ROWS, REVIEW_HEADERS, ApprovalBundle,
    OfferImportError, ParsedOfferFile, ReferenceManifest, ReviewRow,
)
from ppl_offers.parse import (
    BOOLEAN_FIELDS, ID_FIELDS, INTEGER_FIELDS, JSON_FIELDS, NULLABLE,
    _decode_cell, _normalize, _strict_json, parse_path,
)


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"))


def expected_review_rows(parsed: ParsedOfferFile) -> tuple[ReviewRow, ...]:
    rows: list[ReviewRow] = []
    for source_row in parsed.rows:
        for field, value in source_row.cells:
            rows.append(ReviewRow(
                "RECORD", source_row.choice_set_key, source_row.option_key,
                source_row.source_ref, f"/columns/{field}", _json(value), "",
                "", "", "",
            ))
    for anomaly in parsed.anomalies:
        rows.append(ReviewRow(
            "ANOMALY", anomaly.choice_set_key, anomaly.option_key,
            anomaly.source_ref, anomaly.field_path, "null", anomaly.code,
            "", "", "",
        ))
    return tuple(sorted(rows, key=lambda r: (
        r.choice_set_key, r.option_key, r.deliverable_source_ref,
        r.field_path, r.row_kind, r.warning_codes,
    )))


def review_bytes(rows: tuple[ReviewRow, ...]) -> bytes:
    out = io.StringIO(newline="")
    writer = csv.writer(out, dialect="excel", quoting=csv.QUOTE_MINIMAL,
                        lineterminator="\r\n")
    writer.writerow(REVIEW_HEADERS)
    for row in rows:
        writer.writerow(dataclasses.astuple(row))
    return codecs.BOM_UTF8 + out.getvalue().encode("utf-8")


def write_review(parsed: ParsedOfferFile, path: Path) -> bytes:
    data = review_bytes(expected_review_rows(parsed))
    try:
        with Path(path).open("xb") as handle:
            handle.write(data)
    except FileExistsError:
        raise OfferImportError("PPL_IMPORT_REVIEW_EXISTS") from None
    except (OSError, ValueError):
        raise OfferImportError("PPL_IMPORT_REVIEW_IO") from None
    return data


def _read_review(path: Path) -> tuple[bytes, tuple[ReviewRow, ...]]:
    try:
        with Path(path).open("rb") as handle:
            raw = handle.read(MAX_REVIEW_BYTES + 1)
    except (OSError, ValueError):
        raise OfferImportError("PPL_IMPORT_REVIEW_IO") from None
    if len(raw) > MAX_REVIEW_BYTES:
        raise OfferImportError("PPL_PAYLOAD_LIMIT")
    if not raw.startswith(codecs.BOM_UTF8):
        raise OfferImportError("PPL_IMPORT_REVIEW_ENCODING")
    try:
        records = list(csv.reader(io.StringIO(
            raw[len(codecs.BOM_UTF8):].decode("utf-8"), newline=""), strict=True))
    except (UnicodeDecodeError, csv.Error) as exc:
        raise OfferImportError("PPL_IMPORT_REVIEW_CSV") from exc
    if not records or tuple(records[0]) != REVIEW_HEADERS:
        raise OfferImportError("PPL_IMPORT_REVIEW_HEADER")
    if len(records) - 1 > MAX_ROWS * (len(HEADERS) + 20):
        raise OfferImportError("PPL_PAYLOAD_LIMIT")
    if any(len(record) != len(REVIEW_HEADERS) for record in records[1:]):
        raise OfferImportError("PPL_IMPORT_REVIEW_COLUMN_COUNT")
    rows = tuple(ReviewRow(*record) for record in records[1:])
    if review_bytes(rows) != raw:
        raise OfferImportError("PPL_IMPORT_REVIEW_NONCANONICAL")
    return raw, rows


def _key(row: ReviewRow) -> tuple[str, str, str, str, str]:
    return (row.row_kind, row.choice_set_key, row.option_key,
            row.deliverable_source_ref, row.field_path)


def _cell_text(field: str, value: Any) -> str:
    if value is None:
        return ""
    if field in {"targets_json", "constraint_facts_json", "scenario_json"}:
        return _json(value)
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    return str(value)


def _decode_correction(field: str, value: Any, path: str) -> Any:
    if value is None:
        if field not in NULLABLE:
            raise OfferImportError("PPL_IMPORT_REVIEW_CORRECTION", (), path)
    elif field in JSON_FIELDS:
        expected = list if field in {"targets_json", "constraint_facts_json"} else dict
        if not isinstance(value, expected):
            raise OfferImportError("PPL_IMPORT_REVIEW_CORRECTION", (), path)
    elif field in BOOLEAN_FIELDS:
        if not isinstance(value, bool):
            raise OfferImportError("PPL_IMPORT_REVIEW_CORRECTION", (), path)
    elif field in ID_FIELDS or field in INTEGER_FIELDS:
        if not isinstance(value, int) or isinstance(value, bool):
            raise OfferImportError("PPL_IMPORT_REVIEW_CORRECTION", (), path)
    elif not isinstance(value, str):
        raise OfferImportError("PPL_IMPORT_REVIEW_CORRECTION", (), path)
    try:
        return _decode_cell(field, _cell_text(field, value))
    except OfferImportError:
        raise OfferImportError("PPL_IMPORT_REVIEW_CORRECTION", (), path) from None


def consume_review(source_path: Path, review_path: Path,
                   manifest: ReferenceManifest) -> ApprovalBundle:
    parsed = parse_path(source_path, manifest)
    raw_review, signed = _read_review(review_path)
    expected = {_key(row): row for row in expected_review_rows(parsed)}
    actual = {_key(row): row for row in signed}
    if len(actual) != len(signed) or set(actual) != set(expected):
        raise OfferImportError("PPL_IMPORT_REVIEW_ROWS")

    source_rows = {
        (row.choice_set_key, row.option_key, row.source_ref): dict(row.cells)
        for row in parsed.rows
    }
    row_numbers = {
        (row.choice_set_key, row.option_key, row.source_ref): row.row_number
        for row in parsed.rows
    }
    rejected = 0
    for key in sorted(actual):
        row = actual[key]
        baseline = expected[key]
        if row.normalized_value != baseline.normalized_value or (
                row.warning_codes != baseline.warning_codes):
            raise OfferImportError("PPL_IMPORT_REVIEW_CHANGED", (), row.field_path)
        if row.decision not in {"ACCEPT", "REJECT", "CORRECT"}:
            raise OfferImportError("PPL_IMPORT_REVIEW_UNSIGNED", (), row.field_path)
        if row.decision_reason and (
                row.decision_reason != row.decision_reason.strip() or
                len(row.decision_reason) > 500):
            raise OfferImportError("PPL_IMPORT_REVIEW_DECISION", (), row.field_path)
        if len(row.corrected_value.encode("utf-8")) > 1024 * 1024:
            raise OfferImportError("PPL_PAYLOAD_LIMIT", (), row.field_path)
        if row.decision == "ACCEPT":
            if row.corrected_value or row.decision_reason:
                raise OfferImportError("PPL_IMPORT_REVIEW_DECISION", (), row.field_path)
        elif row.decision == "REJECT":
            if row.corrected_value or not row.decision_reason.strip():
                raise OfferImportError("PPL_IMPORT_REVIEW_DECISION", (), row.field_path)
            rejected += 1
        else:
            if row.row_kind != "RECORD" or not row.corrected_value or not row.decision_reason.strip():
                raise OfferImportError("PPL_IMPORT_REVIEW_DECISION", (), row.field_path)
            try:
                corrected = _strict_json(row.corrected_value)
            except OfferImportError:
                raise OfferImportError(
                    "PPL_IMPORT_REVIEW_CORRECTION", (), row.field_path) from None
            if _json(corrected) != row.corrected_value:
                raise OfferImportError("PPL_IMPORT_REVIEW_CORRECTION", (), row.field_path)
            field = row.field_path.removeprefix("/columns/")
            if field not in HEADERS:
                raise OfferImportError("PPL_IMPORT_REVIEW_CORRECTION", (), row.field_path)
            canonical = _decode_correction(field, corrected, row.field_path)
            source_rows[(row.choice_set_key, row.option_key,
                         row.deliverable_source_ref)][field] = canonical
    if rejected:
        raise OfferImportError("PPL_IMPORT_REJECTED")

    corrected_text_rows: list[list[str]] = []
    for natural_key, cells in sorted(source_rows.items(), key=lambda item: row_numbers[item[0]]):
        corrected_text_rows.append([_cell_text(field, cells[field]) for field in HEADERS])
    corrected = _normalize(
        corrected_text_rows, Path(source_path), parsed.source_bytes, manifest)
    corrected_anomalies = {
        (row.choice_set_key, row.option_key, row.source_ref,
         row.field_path, row.warning_codes)
        for row in expected_review_rows(corrected) if row.row_kind == "ANOMALY"
    }
    signed_anomalies = {
        (row.choice_set_key, row.option_key, row.deliverable_source_ref,
         row.field_path, row.warning_codes)
        for row in signed if row.row_kind == "ANOMALY"
    }
    if corrected_anomalies != signed_anomalies:
        raise OfferImportError("PPL_IMPORT_REVIEW_CHANGED")
    option_count = sum(len(choice.options) for choice in corrected.choice_sets)
    deliverable_count = sum(
        len(option.deliverables)
        for choice in corrected.choice_sets for option in choice.options
    )
    return ApprovalBundle(
        corrected, Path(review_path), raw_review, hashlib.sha256(raw_review).hexdigest(),
        corrected.normalized_payload_sha256, signed, option_count,
        deliverable_count, len(corrected.anomalies), 0,
    )
```

## Step 1: Write complete red parser/review tests

- [ ] Create `import/tests/make_ppl_offer_fixture.py` with this complete
  synthetic-only body:

```python
from __future__ import annotations

import csv
import json
from pathlib import Path

import openpyxl

from ppl_offers.contracts import HEADERS, ReferenceManifest


def manifest() -> ReferenceManifest:
    return ReferenceManifest(
        snapshot_at="2026-01-01T00:00:00Z", payload_sha256="a" * 64,
        vendors=({"id": 11, "revision_id": 12, "vendor_key": "vendor_demo",
                  "name_ko": "합성 공급자", "active": True},),
        products=({"id": 21, "name_ko": "합성 상품"},),
        channels=({"id": 31, "code": "SYN", "name_ko": "합성 채널"},),
        programs=({"id": 41, "channel_id": 31, "name_ko": "합성 프로그램"},),
        eligible_slots=(),
        formula_version_id=51,
        scenario_mode="target_lines",
        counterfactual_method="owner_manual_without_ppl",
        scenario_input_scale=6,
        formula_rules=({"id": 52, "rule_key": "synthetic_rule",
                        "commission_model": "정률", "formula_kind": "linear_rate",
                        "scale": 6, "metric_code": "synthetic_metric",
                        "unit_code": "krw"},),
    )


def _compact(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"))


def make_rows(package_size: int = 1, keep_raw: bool = False):
    targets = [{
        "client_ref": "target_demo", "slot_id": None,
        "window_label": "합성 기간", "weight": "1", "primary_target": True,
        "commission_model_assumption": "정률",
        "source_ref": "synthetic://target",
        "confirmation_reason": "합성 대상 확인",
    }]
    constraints = [{
        "constraint_code": "inventory_available", "value": "pass",
        "scope_type": "offer", "target_client_ref": None,
        "deliverable_client_ref": None, "source_ref": "synthetic://constraint",
        "confirmation_reason": "합성 제약 확인",
    }]
    scenario = {
        "scenario_mode": "target_lines", "uncertainty_rationale": "합성 불확실성",
        "baselines": [{
            "client_ref": "baseline_demo", "target_client_ref": "target_demo",
            "formula_rule_key": "synthetic_rule",
            "counterfactual_method": "owner_manual_without_ppl",
            "metric_code": "synthetic_metric", "unit_code": "krw",
            "source_ref": "synthetic://baseline",
            "assumption_rationale": "합성 기준선",
        }],
        "values": [
            {"baseline_client_ref": "baseline_demo", "scenario": "downside", "value": "900"},
            {"baseline_client_ref": "baseline_demo", "scenario": "base", "value": "1200"},
            {"baseline_client_ref": "baseline_demo", "scenario": "upside", "value": "1500"},
        ],
        "confirmation_reason": "합성 시나리오 확인",
    }
    rows = []
    for index in range(package_size):
        row = {field: "" for field in HEADERS}
        row.update({
            "choice_set_disposition": "CREATE", "choice_set_key": "choice_demo",
            "offer_disposition": "CREATE", "option_key": "option_demo",
            "vendor_key": "vendor_demo", "vendor_name_ko": "합성 공급자",
            "product_name_ko": "합성 상품", "title": "합성 선택 묶음",
            "objective": "direct_sales", "decision_deadline": "2026-12-01T00:00:00Z",
            "target_window_start": "2026-12-02T00:00:00Z",
            "target_window_end": "2026-12-31T00:00:00Z",
            "choice_set_budget_amount": "10000", "downside_limit_amount": "1000",
            "experimental_allowed": "TRUE", "target_audience_description": "합성 대상 설명",
            "choice_source_ref": "synthetic://choice",
            "choice_confirmation_reason": "합성 선택 확인", "targets_json": _compact(targets),
            "source_quoted_amount": "1100", "quoted_base_amount": "1000",
            "quote_vat_basis": "included", "quoted_vat_amount": "100",
            "nonrecoverable_vat_amount": "0", "agency_fee": "10",
            "production_cost": "20", "other_cost": "30", "currency": "KRW",
            "offer_expiry": "2026-11-30", "option_source_ref": "synthetic://option",
            "offer_revision_reason": "합성 제안 최초 기록", "channel_code": "SYN",
            "deliverable_client_ref": f"deliverable_{index + 1}",
            "program_title_raw": "미확인 합성 프로그램" if keep_raw else "합성 프로그램",
            "program_resolution": "KEEP_RAW" if keep_raw else "CANONICAL",
            "program_resolution_reason": "원문 보존 승인" if keep_raw else "",
            "proposed_air_start": f"2026-12-{index + 2:02d}T00:00:00Z",
            "proposed_air_end": f"2026-12-{index + 2:02d}T01:00:00Z",
            "placement_mode": "package" if package_size > 1 else "studio",
            "integration_level": "mention", "duration_seconds": "30",
            "exposure_count": "1", "product_used_by_cast": "FALSE",
            "brand_name_spoken": "TRUE", "close_up_guaranteed": "FALSE",
            "replay_included": "FALSE", "ott_included": "FALSE",
            "online_clip_included": "FALSE", "clip_usage_rights": "합성 권리",
            "make_good_terms": "합성 보상", "cancellation_terms": "합성 취소",
            "guarantee_text": "합성 보장", "category_exclusivity": "합성 독점",
            "notes": "합성 메모", "constraint_facts_json": _compact(constraints),
            "scenario_json": _compact(scenario), "source_ref": f"synthetic://row/{index + 1}",
        })
        rows.append(row)
    return rows


def write_csv(path: Path, rows, headers=HEADERS, encoding="utf-8-sig") -> Path:
    with Path(path).open("w", encoding=encoding, newline="") as handle:
        writer = csv.DictWriter(
            handle, fieldnames=list(headers), lineterminator="\r\n",
            extrasaction="ignore",
        )
        writer.writeheader()
        for row in rows:
            writer.writerow(row)
    return Path(path)


def write_xlsx(path: Path, rows, hidden=False, formula=False, merged=False) -> Path:
    workbook = openpyxl.Workbook()
    sheet = workbook.active
    sheet.title = "offers"
    sheet.append(list(HEADERS))
    for row in rows:
        sheet.append([row[field] for field in HEADERS])
    if hidden:
        sheet.row_dimensions[2].hidden = True
    if formula:
        sheet.cell(2, HEADERS.index("notes") + 1).value = "=1+1"
    if merged:
        sheet.merge_cells(start_row=2, start_column=1, end_row=2, end_column=2)
    workbook.save(path)
    workbook.close()
    return Path(path)


def build_mutated_fixture(tmp_path: Path, mutation: str) -> Path:
    rows = make_rows(package_size=2 if mutation == "conflicting_repeat" else 1)
    if mutation == "unknown_header":
        headers = list(HEADERS); headers[-1] = "unknown"
        return write_csv(tmp_path / "offers.csv", rows, headers=headers)
    if mutation == "duplicate_header":
        headers = list(HEADERS); headers[-1] = headers[-2]
        return write_csv(tmp_path / "offers.csv", rows, headers=headers)
    if mutation == "negative_money":
        rows[0]["quoted_base_amount"] = "-1"
    elif mutation == "bad_date":
        rows[0]["offer_expiry"] = "2026-02-30"
    elif mutation == "conflicting_repeat":
        rows[1]["quoted_base_amount"] = "999"
    elif mutation in {"formula", "hidden_data", "merged"}:
        return write_xlsx(
            tmp_path / "offers.xlsx", rows, hidden=mutation == "hidden_data",
            formula=mutation == "formula", merged=mutation == "merged",
        )
    return write_csv(tmp_path / "offers.csv", rows)
```

- [ ] Create `import/tests/test_ppl_offer_parse.py` with this complete body:

```python
import dataclasses
import json
import pathlib
import sys
import zipfile

import openpyxl
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from ppl_offers import parse as parse_module
from ppl_offers.contracts import (
    HEADERS, MAX_REFERENCE_MANIFEST_BYTES, OfferImportError, canonical_bytes,
)
from ppl_offers.parse import parse_path, read_reference_manifest
from make_ppl_offer_fixture import (
    build_mutated_fixture, make_rows, manifest, write_csv, write_xlsx,
)


def test_header_contract_is_exact():
    assert len(HEADERS) == 59
    assert len(set(HEADERS)) == 59


def test_csv_and_xlsx_normalize_to_identical_bytes(tmp_path):
    rows = make_rows()
    csv_doc = parse_path(write_csv(tmp_path / "offers.csv", rows), manifest())
    xlsx_doc = parse_path(write_xlsx(tmp_path / "offers.xlsx", rows), manifest())
    assert canonical_bytes(csv_doc) == canonical_bytes(xlsx_doc)
    assert csv_doc.source_sha256 != xlsx_doc.source_sha256
    assert csv_doc.normalized_payload_sha256 == xlsx_doc.normalized_payload_sha256


@pytest.mark.parametrize("mutation,code", [
    ("unknown_header", "PPL_IMPORT_UNKNOWN_HEADER"),
    ("duplicate_header", "PPL_IMPORT_DUPLICATE_HEADER"),
    ("formula", "PPL_IMPORT_FORMULA"),
    ("hidden_data", "PPL_IMPORT_HIDDEN_DATA"),
    ("merged", "PPL_IMPORT_MERGED_CELL"),
    ("negative_money", "PPL_IMPORT_DECIMAL"),
    ("bad_date", "PPL_IMPORT_DATE"),
    ("conflicting_repeat", "PPL_IMPORT_REPEAT_CONFLICT"),
])
def test_malformed_sources_fail_loud(tmp_path, mutation, code):
    with pytest.raises(OfferImportError) as exc:
        parse_path(build_mutated_fixture(tmp_path, mutation), manifest())
    assert exc.value.code == code


def test_package_groups_deliverables_without_policy_math(tmp_path):
    doc = parse_path(write_csv(tmp_path / "offers.csv", make_rows(2)), manifest())
    option = doc.choice_sets[0].options[0]
    assert len(option.deliverables) == 2
    assert not hasattr(option, "manual_policy_action")
    assert not hasattr(option, "all_in_cost")


def test_global_option_cap_accepts_50_and_rejects_51_across_choice_sets(tmp_path):
    def aggregate_rows(count):
        rows = []
        for index in range(count):
            row = make_rows()[0]
            row.update({
                "choice_set_key": f"choice_{index:02d}",
                "option_key": f"option_{index:02d}",
                "source_ref": f"synthetic://aggregate/{index:02d}",
            })
            rows.append(row)
        return rows

    accepted = parse_path(
        write_csv(tmp_path / "fifty.csv", aggregate_rows(50)), manifest())
    assert sum(len(choice.options) for choice in accepted.choice_sets) == 50

    with pytest.raises(OfferImportError) as error:
        parse_path(
            write_csv(tmp_path / "fifty-one.csv", aggregate_rows(51)),
            manifest(),
        )
    assert error.value.code == "PPL_PAYLOAD_LIMIT"


def test_keep_raw_is_anomaly_and_canonical_is_not(tmp_path):
    raw = parse_path(write_csv(tmp_path / "raw.csv", make_rows(keep_raw=True)), manifest())
    canonical = parse_path(write_csv(tmp_path / "canonical.csv", make_rows()), manifest())
    assert [a.code for a in raw.anomalies] == ["PPL_WARNING_KEEP_RAW_PROGRAM"]
    assert canonical.anomalies == ()


def test_manifest_accepts_null_commission_only_for_direct_campaign(tmp_path):
    payload = dataclasses.asdict(manifest())
    payload.pop("payload_sha256")
    payload["scenario_mode"] = "direct_campaign_contribution"
    payload["formula_rules"] = [{
        "id": 52, "rule_key": "synthetic_direct", "commission_model": None,
        "formula_kind": "direct_campaign_contribution",
        "metric_code": "synthetic_metric", "unit_code": "krw", "scale": 6,
    }]
    path = tmp_path / "direct-manifest.json"
    path.write_text(json.dumps(
        payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")),
        encoding="utf-8")
    parsed = read_reference_manifest(path)
    assert parsed.formula_rules[0]["commission_model"] is None


def test_target_line_scenarios_cover_every_target_rule_pair(tmp_path):
    rows = make_rows()
    targets = json.loads(rows[0]["targets_json"])
    targets[0]["weight"] = "0.5"
    targets.append({
        **targets[0], "client_ref": "target_second",
        "slot_id": None, "window_label": "합성 두 번째 기간",
        "commission_model_assumption": "정률", "weight": "0.5",
        "primary_target": False,
    })
    rows[0]["targets_json"] = json.dumps(
        targets, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    source = write_csv(tmp_path / "missing-target-baseline.csv", rows)
    with pytest.raises(OfferImportError) as error:
        parse_path(source, manifest())
    assert error.value.code == "PPL_IMPORT_SCENARIO"


def _manifest_payload():
    payload = dataclasses.asdict(manifest())
    payload.pop("payload_sha256")
    return json.loads(json.dumps(payload, ensure_ascii=False))


def _write_manifest(path, payload):
    path.write_text(json.dumps(
        payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")),
        encoding="utf-8")
    return path


def test_manifest_io_encoding_size_and_calendar_timestamp_fail_safely(tmp_path):
    missing = tmp_path / "private-parent" / "references.json"
    with pytest.raises(OfferImportError) as error:
        read_reference_manifest(missing)
    assert error.value.code == "PPL_IMPORT_REFERENCE_IO"
    assert str(tmp_path) not in str(error.value)

    invalid_utf8 = tmp_path / "invalid-utf8.json"
    invalid_utf8.write_bytes(b"\xff")
    with pytest.raises(OfferImportError) as error:
        read_reference_manifest(invalid_utf8)
    assert error.value.code == "PPL_IMPORT_REFERENCE_MANIFEST"

    oversized = tmp_path / "oversized.json"
    oversized.write_bytes(b"x" * (MAX_REFERENCE_MANIFEST_BYTES + 1))
    with pytest.raises(OfferImportError) as error:
        read_reference_manifest(oversized)
    assert error.value.code == "PPL_PAYLOAD_LIMIT"

    payload = _manifest_payload()
    payload["snapshot_at"] = "2026-02-30T00:00:00Z"
    with pytest.raises(OfferImportError) as error:
        read_reference_manifest(_write_manifest(tmp_path / "bad-stamp.json", payload))
    assert error.value.code == "PPL_IMPORT_REFERENCE_MANIFEST"


@pytest.mark.parametrize("mutation", [
    "not_a_list", "extra_key", "wrong_scalar_type", "out_of_range_id",
    "collection_limit",
])
def test_manifest_lists_rows_keys_and_scalar_types_are_closed(
        monkeypatch, tmp_path, mutation):
    payload = _manifest_payload()
    if mutation == "not_a_list":
        payload["vendors"] = {"not": "a list"}
    elif mutation == "extra_key":
        payload["vendors"][0]["unexpected"] = True
    elif mutation == "wrong_scalar_type":
        payload["vendors"][0]["vendor_key"] = 7
    elif mutation == "out_of_range_id":
        payload["vendors"][0]["id"] = 9223372036854775808
    else:
        monkeypatch.setattr(parse_module, "MAX_REFERENCE_ROWS", 0)
    with pytest.raises(OfferImportError) as error:
        read_reference_manifest(_write_manifest(tmp_path / f"{mutation}.json", payload))
    assert error.value.code == (
        "PPL_PAYLOAD_LIMIT" if mutation == "collection_limit"
        else "PPL_IMPORT_REFERENCE_MANIFEST")


def test_manifest_rejects_duplicate_program_id_across_channels(tmp_path):
    payload = _manifest_payload()
    payload["channels"].append({"id": 32, "code": "SYN2", "name_ko": "합성 채널 2"})
    payload["programs"].append({"id": 41, "channel_id": 32, "name_ko": "합성 프로그램"})
    with pytest.raises(OfferImportError) as error:
        read_reference_manifest(
            _write_manifest(tmp_path / "duplicate-program-id.json", payload))
    assert error.value.code == "PPL_IMPORT_REFERENCE_MANIFEST"


@pytest.mark.parametrize("field,value", [
    ("targets_json", {}),
    ("constraint_facts_json", {}),
    ("scenario_json", {"scenario_mode": "target_lines", "uncertainty_rationale": "합성",
                       "baselines": {}, "values": [], "confirmation_reason": "합성"}),
])
def test_nested_collection_types_fail_with_stable_error(tmp_path, field, value):
    rows = make_rows()
    rows[0][field] = json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    with pytest.raises(OfferImportError) as error:
        parse_path(write_csv(tmp_path / f"bad-{field}.csv", rows), manifest())
    assert error.value.code == "PPL_IMPORT_JSON_TYPE"


def test_xlsx_container_failures_are_redacted_and_unused_range_merge_is_allowed(tmp_path):
    malformed = tmp_path / "malformed.xlsx"
    with zipfile.ZipFile(malformed, "w") as archive:
        archive.writestr("private-name.txt", "private-content")
    with pytest.raises(OfferImportError) as error:
        parse_path(malformed, manifest())
    assert error.value.code == "PPL_IMPORT_XLSX_INVALID"
    assert "private" not in str(error.value)

    outside = write_xlsx(tmp_path / "outside-merge.xlsx", make_rows())
    workbook = openpyxl.load_workbook(outside)
    workbook["offers"].merge_cells("A500:B500")
    workbook.save(outside)
    workbook.close()
    assert parse_path(outside, manifest()).choice_sets[0].choice_set_key == "choice_demo"
```

- [ ] Create `import/tests/test_ppl_offer_review.py` with this complete body:

```python
import csv
import dataclasses
import io
import json
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from ppl_offers.contracts import OfferImportError
from ppl_offers.parse import parse_path
from ppl_offers.review import consume_review, expected_review_rows, review_bytes, write_review
from make_ppl_offer_fixture import make_rows, manifest, write_csv


def _sign(path, decision="ACCEPT"):
    raw = path.read_bytes()
    rows = list(csv.reader(io.StringIO(raw[3:].decode("utf-8"), newline="")))
    for row in rows[1:]:
        row[7] = decision
        row[8] = ""
        row[9] = "" if decision == "ACCEPT" else "합성 검토 사유"
    out = io.StringIO(newline="")
    writer = csv.writer(out, lineterminator="\r\n")
    writer.writerows(rows)
    path.write_bytes(b"\xef\xbb\xbf" + out.getvalue().encode("utf-8"))


def test_review_bytes_are_exact_and_all_records_map(tmp_path):
    source = write_csv(tmp_path / "offers.csv", make_rows())
    parsed = parse_path(source, manifest())
    review = tmp_path / "review.csv"
    assert write_review(parsed, review) == review_bytes(expected_review_rows(parsed))
    _sign(review)
    bundle = consume_review(source, review, manifest())
    assert bundle.rejected_count == 0
    assert bundle.accepted_option_count == 1
    assert bundle.accepted_deliverable_count == 1


def test_review_proposal_never_overwrites_existing_bytes(tmp_path):
    source = write_csv(tmp_path / "offers.csv", make_rows())
    parsed = parse_path(source, manifest())
    review = tmp_path / "review.csv"
    before = write_review(parsed, review)
    with pytest.raises(OfferImportError) as error:
        write_review(parsed, review)
    assert error.value.code == "PPL_IMPORT_REVIEW_EXISTS"
    assert review.read_bytes() == before


@pytest.mark.parametrize("decision", ["", "MAYBE"])
def test_unsigned_or_unknown_decision_blocks(tmp_path, decision):
    source = write_csv(tmp_path / "offers.csv", make_rows())
    review = tmp_path / "review.csv"; write_review(parse_path(source, manifest()), review)
    if decision:
        _sign(review, decision)
    with pytest.raises(OfferImportError) as exc:
        consume_review(source, review, manifest())
    assert exc.value.code in {"PPL_IMPORT_REVIEW_UNSIGNED", "PPL_IMPORT_REVIEW_NONCANONICAL"}


def test_reject_blocks_and_correction_revalidates(tmp_path):
    source = write_csv(tmp_path / "offers.csv", make_rows())
    parsed = parse_path(source, manifest())
    rejected = tmp_path / "rejected.csv"; write_review(parsed, rejected); _sign(rejected, "REJECT")
    with pytest.raises(OfferImportError) as exc:
        consume_review(source, rejected, manifest())
    assert exc.value.code == "PPL_IMPORT_REJECTED"

    rows = [dataclasses.replace(row, decision="ACCEPT")
            for row in expected_review_rows(parsed)]
    index = next(i for i, row in enumerate(rows) if row.field_path == "/columns/notes")
    rows[index] = rows[index].__class__(
        rows[index].row_kind, rows[index].choice_set_key, rows[index].option_key,
        rows[index].deliverable_source_ref, rows[index].field_path,
        rows[index].normalized_value, rows[index].warning_codes, "CORRECT",
        '"합성 수정 메모"', "합성 수정 사유",
    )
    corrected = tmp_path / "corrected.csv"; corrected.write_bytes(review_bytes(tuple(rows)))
    bundle = consume_review(source, corrected, manifest())
    assert bundle.parsed.choice_sets[0].options[0].deliverables[0].notes == "합성 수정 메모"


@pytest.mark.parametrize("reason", [" 앞 공백", "x" * 501])
def test_decision_reason_is_trimmed_and_bounded(tmp_path, reason):
    source = write_csv(tmp_path / "offers.csv", make_rows())
    parsed = parse_path(source, manifest())
    rows = list(expected_review_rows(parsed))
    row = rows[0]
    rows[0] = row.__class__(
        row.row_kind, row.choice_set_key, row.option_key,
        row.deliverable_source_ref, row.field_path, row.normalized_value,
        row.warning_codes, "REJECT", "", reason,
    )
    review = tmp_path / "bounded-review.csv"
    review.write_bytes(review_bytes(tuple(rows)))
    with pytest.raises(OfferImportError) as error:
        consume_review(source, review, manifest())
    assert error.value.code == "PPL_IMPORT_REVIEW_DECISION"


@pytest.mark.parametrize("field,corrected_value", [
    ("quoted_base_amount", "1000"),
    ("experimental_allowed", '"TRUE"'),
    ("targets_json", "{}"),
    ("title", "null"),
    ("notes", "NaN"),
])
def test_corrections_preserve_exact_json_type_and_reject_nonfinite_constants(
        tmp_path, field, corrected_value):
    source = write_csv(tmp_path / "offers.csv", make_rows())
    parsed = parse_path(source, manifest())
    rows = [dataclasses.replace(row, decision="ACCEPT")
            for row in expected_review_rows(parsed)]
    index = next(i for i, row in enumerate(rows)
                 if row.field_path == f"/columns/{field}")
    rows[index] = rows[index].__class__(
        rows[index].row_kind, rows[index].choice_set_key, rows[index].option_key,
        rows[index].deliverable_source_ref, rows[index].field_path,
        rows[index].normalized_value, rows[index].warning_codes, "CORRECT",
        corrected_value, "합성 정확 타입 확인",
    )
    review = tmp_path / f"invalid-type-{field}.csv"
    review.write_bytes(review_bytes(tuple(rows)))
    with pytest.raises(OfferImportError) as error:
        consume_review(source, review, manifest())
    assert error.value.code == "PPL_IMPORT_REVIEW_CORRECTION"


def test_missing_review_returns_redacted_io_code(tmp_path):
    source = write_csv(tmp_path / "offers.csv", make_rows())
    missing = tmp_path / "private-parent" / "review.csv"
    with pytest.raises(OfferImportError) as error:
        consume_review(source, missing, manifest())
    assert error.value.code == "PPL_IMPORT_REVIEW_IO"
    assert str(tmp_path) not in str(error.value)
```
- [ ] Run red:

```bash
/Users/hyungkoookkim/evidence-ledger/.venv/bin/python -m pytest \
  import/tests/test_ppl_offer_parse.py import/tests/test_ppl_offer_review.py -q
```

Expected before creating `import/ppl_offers/` (the two paths and final timing may
vary; the exception class/message and count may not):

```text
ERROR collecting import/tests/test_ppl_offer_parse.py
ModuleNotFoundError: No module named 'ppl_offers'
ERROR collecting import/tests/test_ppl_offer_review.py
ModuleNotFoundError: No module named 'ppl_offers'
Interrupted: 2 errors during collection
```

If collection reports a fixture syntax/import error other than the absent
production package, fix the test first and rerun this red gate.

## Step 2: Implement pure parser and signed review

- [ ] Materialize the three literal modules above byte-for-byte. Then create
  `import/ppl_offers/cli.py` with this complete body. `snapshot-references`
  opens immediately to capture a transactional DB snapshot. `propose` is pure;
  `load` delegates to `execute_load`, whose body validates source, manifest,
  review, decisions, and hashes before connecting:

```python
from __future__ import annotations

import argparse
import dataclasses
import hashlib
import json
from pathlib import Path

import psycopg

from ppl_offers.contracts import OfferImportError
from ppl_offers.load import execute_load
from ppl_offers.parse import parse_path, read_reference_manifest
from ppl_offers.review import write_review


def _compact(value) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":")).encode("utf-8")


def _reference_snapshot(conn) -> dict:
    with conn.transaction():
        conn.execute("set transaction isolation level repeatable read, read only")
        snapshot_at = conn.execute(
            "select to_char(transaction_timestamp() at time zone 'UTC',"
            "'YYYY-MM-DD\"T\"HH24:MI:SS.US\"Z\"')"
        ).fetchone()[0]
        activation = conn.execute(
            """select a.formula_version_id,f.scenario_mode,
                      f.counterfactual_method,f.scenario_input_scale
                 from decision._active_ppl_policy() a
                 join decision.formula_versions f on f.id=a.formula_version_id
                order by a.activated_at desc,a.id desc limit 1"""
        ).fetchone()
        if activation is None:
            raise SystemExit("PPL_POLICY_INACTIVE")
        (formula_version_id, scenario_mode, counterfactual_method,
         scenario_input_scale) = activation
        vendors = [dict(zip(
            ("id","revision_id","vendor_key","name_ko","active"), row))
            for row in conn.execute(
                """select v.id,h.id,v.vendor_key,h.name_ko,h.active
                     from biz.vendors v join biz.vendor_heads h on h.vendor_id=v.id
                    order by v.vendor_key,v.id,h.id"""
            ).fetchall()]
        products = [dict(zip(("id","name_ko"), row)) for row in conn.execute(
            "select id,name_ko from biz.products order by name_ko,id"
        ).fetchall()]
        channels = [dict(zip(("id","code","name_ko"), row)) for row in conn.execute(
            "select id,code,name_ko from biz.channels order by code,id"
        ).fetchall()]
        programs = [dict(zip(("id","channel_id","name_ko"), row))
            for row in conn.execute(
                """select s.id,matched_channel.id,s.name_ko
                     from biz.tv_shows s
                     join lateral (
                       select c.id from biz.channels c
                        where c.name_ko=s.broadcaster_ko
                           or c.code=s.broadcaster_ko
                        order by c.id limit 1
                     ) matched_channel on true
                    order by matched_channel.id,s.name_ko,s.id"""
            ).fetchall()]
        eligible_slots = [dict(zip(
            ("id","channel_id","product_id","commission_model"), row))
            for row in conn.execute(
                """select id,channel_id,product_id,commission_model
                     from biz.broadcast_slots
                    where commission_model is not null
                    order by broadcast_date,start_time nulls last,id"""
            ).fetchall()]
        formula_rules = [dict(zip(
            ("id","rule_key","commission_model","formula_kind","metric_code","unit_code","scale"), row))
            for row in conn.execute(
                """select id,rule_key,commission_model,formula_kind,metric_code,unit_code,scale
                     from decision.formula_commission_rules
                    where formula_version_id=%s order by rule_key,id""",
                (formula_version_id,),
            ).fetchall()]
        return {
            "snapshot_at": snapshot_at, "vendors": vendors,
            "products": products, "channels": channels, "programs": programs,
            "eligible_slots": eligible_slots,
            "formula_version_id": formula_version_id,
            "scenario_mode": scenario_mode,
            "counterfactual_method": counterfactual_method,
            "scenario_input_scale": scenario_input_scale,
            "formula_rules": formula_rules,
        }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="ppl-offer-import")
    sub = parser.add_subparsers(dest="command", required=True)
    snapshot = sub.add_parser("snapshot-references")
    snapshot.add_argument("--dsn", required=True)
    snapshot.add_argument("--output", type=Path, required=True)
    propose = sub.add_parser("propose")
    propose.add_argument("source", type=Path)
    propose.add_argument("--manifest", type=Path, required=True)
    propose.add_argument("--review", type=Path, required=True)
    load = sub.add_parser("load")
    load.add_argument("source", type=Path)
    load.add_argument("--manifest", type=Path, required=True)
    load.add_argument("--review", type=Path, required=True)
    load.add_argument("--approval-id", type=int, required=True)
    load.add_argument("--dsn", required=True)
    args = parser.parse_args(argv)

    if args.command == "snapshot-references":
        with psycopg.connect(args.dsn) as conn:
            payload = _compact(_reference_snapshot(conn))
        try:
            with args.output.open("xb") as handle:
                handle.write(payload)
        except FileExistsError:
            parser.error("--output must not already exist")
        except (OSError, ValueError):
            raise OfferImportError("PPL_IMPORT_OUTPUT_IO") from None
        print(json.dumps({"reference_manifest_sha256":
                          hashlib.sha256(payload).hexdigest()}, sort_keys=True))
        return 0
    if args.command == "propose":
        manifest = read_reference_manifest(args.manifest)
        parsed = parse_path(args.source, manifest)
        review = write_review(parsed, args.review)
        print(json.dumps({
            "source_sha256": parsed.source_sha256,
            "normalized_payload_sha256": parsed.normalized_payload_sha256,
            "normalized_review_sha256": hashlib.sha256(review).hexdigest(),
            "reference_manifest_sha256": manifest.payload_sha256,
        }, sort_keys=True))
        return 0
    report = execute_load(
        args.source, args.review, args.manifest, args.approval_id, args.dsn)
    print(json.dumps(dataclasses.asdict(report), sort_keys=True))
    return 0


def entrypoint(argv: list[str] | None = None) -> int:
    try:
        return main(argv)
    except OfferImportError as error:
        raise SystemExit(error.code) from None
    except psycopg.Error:
        raise SystemExit("PPL_IMPORT_DATABASE") from None
    except (OSError, ValueError):
        raise SystemExit("PPL_IMPORT_IO") from None


if __name__ == "__main__":
    raise SystemExit(entrypoint())
```

- [ ] Create `import/tests/test_ppl_offer_cli.py` with this complete body. It
  proves propose and malformed load are pre-connection paths and pins snapshot
  bytes plus no-overwrite behavior:

```python
import json
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from ppl_offers import cli
from ppl_offers import load as load_module
from ppl_offers.contracts import OfferImportError
from make_ppl_offer_fixture import (
    build_mutated_fixture, make_rows, manifest, write_csv,
)


def _no_connect(*args, **kwargs):
    raise AssertionError("database connection attempted")


def test_propose_never_connects(monkeypatch, tmp_path):
    source = write_csv(tmp_path / "offers.csv", make_rows())
    review = tmp_path / "review.csv"
    monkeypatch.setattr(cli, "read_reference_manifest", lambda path: manifest())
    monkeypatch.setattr(cli.psycopg, "connect", _no_connect)
    assert cli.main(["propose", str(source), "--manifest", str(tmp_path / "references.json"),
                     "--review", str(review)]) == 0
    assert review.is_file()


def test_malformed_load_finishes_before_connect(monkeypatch, tmp_path):
    source = build_mutated_fixture(tmp_path, "unknown_header")
    monkeypatch.setattr(load_module, "read_reference_manifest", lambda path: manifest())
    monkeypatch.setattr(load_module.psycopg, "connect", _no_connect)
    with pytest.raises(OfferImportError) as error:
        cli.main(["load", str(source), "--manifest", str(tmp_path / "references.json"),
                  "--review", str(tmp_path / "review.csv"), "--approval-id", "1",
                  "--dsn", "unused"])
    assert error.value.code == "PPL_IMPORT_UNKNOWN_HEADER"


class _ConnectionContext:
    def __enter__(self): return object()
    def __exit__(self, exc_type, exc, traceback): return False


def test_snapshot_is_sorted_compact_and_never_overwrites(monkeypatch, tmp_path, capsys):
    payload = {"z": [2, 1], "a": {"label": "합성 참조"}}
    monkeypatch.setattr(cli, "_reference_snapshot", lambda conn: payload)
    monkeypatch.setattr(cli.psycopg, "connect", lambda dsn: _ConnectionContext())
    output = tmp_path / "references.json"
    assert cli.main(["snapshot-references", "--dsn", "unused", "--output", str(output)]) == 0
    assert output.read_bytes() == (json.dumps(
        payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    )).encode("utf-8")
    before = output.read_bytes()
    with pytest.raises(SystemExit):
        cli.main(["snapshot-references", "--dsn", "unused", "--output", str(output)])
    assert output.read_bytes() == before
    assert "reference_manifest_sha256" in capsys.readouterr().out


def test_snapshot_write_is_exclusive_even_if_precheck_would_race(
        monkeypatch, tmp_path):
    monkeypatch.setattr(cli, "_reference_snapshot", lambda conn: {"safe": True})
    monkeypatch.setattr(cli.psycopg, "connect", lambda dsn: _ConnectionContext())
    output = tmp_path / "references.json"
    output.write_bytes(b"sentinel")
    monkeypatch.setattr(pathlib.Path, "exists", lambda path: False)
    with pytest.raises(SystemExit):
        cli.main(["snapshot-references", "--dsn", "unused",
                  "--output", str(output)])
    assert output.read_bytes() == b"sentinel"


def test_cli_redacts_database_source_and_output_io_errors(monkeypatch, tmp_path):
    def fail_connect(*args, **kwargs):
        raise cli.psycopg.OperationalError("postgres://private-user:private-pass@host/db")
    monkeypatch.setattr(cli.psycopg, "connect", fail_connect)
    with pytest.raises(SystemExit) as error:
        cli.entrypoint(["snapshot-references", "--dsn", "private-dsn",
                        "--output", str(tmp_path / "references.json")])
    assert str(error.value) == "PPL_IMPORT_DATABASE"
    assert "private" not in str(error.value)

    monkeypatch.setattr(cli.psycopg, "connect", lambda dsn: _ConnectionContext())
    monkeypatch.setattr(cli, "_reference_snapshot", lambda conn: {"safe": True})
    with pytest.raises(SystemExit) as error:
        cli.entrypoint(["snapshot-references", "--dsn", "unused",
                        "--output", str(tmp_path / "missing" / "references.json")])
    assert str(error.value) == "PPL_IMPORT_OUTPUT_IO"
    assert str(tmp_path) not in str(error.value)

    monkeypatch.setattr(cli, "read_reference_manifest", lambda path: manifest())
    with pytest.raises(SystemExit) as error:
        cli.entrypoint(["propose", str(tmp_path / "private" / "offers.csv"),
                        "--manifest", str(tmp_path / "references.json"),
                        "--review", str(tmp_path / "review.csv")])
    assert str(error.value) == "PPL_IMPORT_SOURCE_IO"
    assert str(tmp_path) not in str(error.value)
```

## Step 3: Persist auth-stamped approval

Migration 007 creates literal table:

```sql
create table trust.ppl_offer_import_approvals (
  id bigint generated always as identity primary key,
  import_contract_version text not null check(import_contract_version='ppl-offer-import-v1'),
  source_sha256 text not null check(source_sha256~'^[0-9a-f]{64}$'),
  normalized_review_sha256 text not null check(normalized_review_sha256~'^[0-9a-f]{64}$'),
  normalized_payload_sha256 text not null check(normalized_payload_sha256~'^[0-9a-f]{64}$'),
  normalized_hash_contract text not null check(normalized_hash_contract='python-json-sorted-v1'),
  safe_basename text not null check(
    safe_basename=btrim(safe_basename) and char_length(safe_basename) between 1 and 120 and
    safe_basename!~'[/\\]'),
  accepted_option_count integer not null check(accepted_option_count between 1 and 50),
  accepted_deliverable_count integer not null check(accepted_deliverable_count between 1 and 1000),
  warning_count integer not null check(warning_count between 0 and 10000),
  rejected_count integer not null check(rejected_count=0),
  approval_reason text not null check(
    approval_reason=btrim(approval_reason) and
    char_length(approval_reason) between 1 and 500),
  approved_by uuid not null,
  approved_at timestamptz not null default transaction_timestamp(),
  unique(source_sha256,normalized_review_sha256,normalized_payload_sha256,approved_by)
);
```

The approval table is private. Append this literal SQL; there is no optional
history policy and no client table grant:

```sql
alter table trust.ppl_offer_import_approvals enable row level security;
revoke all on table trust.ppl_offer_import_approvals
  from public, anon, authenticated;
revoke all on sequence trust.ppl_offer_import_approvals_id_seq
  from public, anon, authenticated;

create trigger ppl_offer_import_approvals_immutable
before update or delete on trust.ppl_offer_import_approvals
for each row execute function biz.ppl_block_mutation();
create trigger ppl_offer_import_approvals_no_truncate
before truncate on trust.ppl_offer_import_approvals
for each statement execute function biz.ppl_block_mutation();

do $$ begin
  if pg_get_constraintdef((select oid from pg_constraint
      where conrelid='trust.evidence'::regclass and conname='evidence_kind_check'))
     not like '%ppl_offer_evaluation%' then
    raise exception 'Task-3 trust.evidence kind binding is absent';
  end if;
end $$;
alter table trust.evidence drop constraint evidence_kind_check;
alter table trust.evidence add constraint evidence_kind_check check (kind in (
  'import_root','merge_checklist','import_report','reconciliation_report',
  'ppl_offer_evaluation','ppl_offer_import_root','ppl_offer_import_review',
  'ppl_offer_import_report'
));

create function biz.approve_ppl_offer_import(p_command jsonb) returns jsonb
language plpgsql security definer
set search_path=biz,app,trust,pg_catalog,pg_temp as $$
declare
  c app.ppl_command_context;
  b jsonb;
  approval_id bigint;
  result jsonb;
begin
  perform app.require_active_owner();
  c:=app.ppl_begin_command(p_command,'approve_ppl_offer_import');
  if c.replay_response is not null then return c.replay_response; end if;
  if c.expected_head_id is not null then
    perform app.raise_ppl_error(
      'PPL_STALE_HEAD','가져오기 승인에는 최신 ID가 없어야 합니다.',
      '/expected_head_id');
  end if;
  b:=p_command->'body';
  perform app.ppl_assert_keys(b,array[
    'import_contract_version','source_sha256','normalized_review_sha256',
    'normalized_payload_sha256','safe_basename','accepted_option_count',
    'accepted_deliverable_count','warning_count','rejected_count',
    'approval_reason'
  ],'/body');
  if app.ppl_required_text(
       b,'import_contract_version','/body',null,19)<>'ppl-offer-import-v1' then
    perform app.raise_ppl_error(
      'PPL_INVALID_ENUM','가져오기 계약 버전이 올바르지 않습니다.',
      '/body/import_contract_version');
  end if;
  perform app.ppl_required_text(
    b,'source_sha256','/body','^[0-9a-f]{64}$',64);
  perform app.ppl_required_text(
    b,'normalized_review_sha256','/body','^[0-9a-f]{64}$',64);
  perform app.ppl_required_text(
    b,'normalized_payload_sha256','/body','^[0-9a-f]{64}$',64);
  perform app.ppl_required_text(
    b,'safe_basename','/body','^[^/\\]{1,120}$',120);
  perform app.ppl_integer(
    b,'accepted_option_count','/body',false,1,50);
  perform app.ppl_integer(
    b,'accepted_deliverable_count','/body',false,1,1000);
  perform app.ppl_integer(b,'warning_count','/body',false,0,10000);
  if app.ppl_integer(b,'rejected_count','/body',false,0,0)<>0 then
    perform app.raise_ppl_error(
      'PPL_IMPORT_NOT_APPROVED','거절 항목이 있는 검토는 승인할 수 없습니다.',
      '/body/rejected_count');
  end if;
  perform app.ppl_required_text(b,'approval_reason','/body',null,500);

  insert into trust.ppl_offer_import_approvals(
    import_contract_version,source_sha256,normalized_review_sha256,
    normalized_payload_sha256,normalized_hash_contract,safe_basename,
    accepted_option_count,accepted_deliverable_count,warning_count,
    rejected_count,approval_reason,approved_by)
  values(
    b->>'import_contract_version',b->>'source_sha256',
    b->>'normalized_review_sha256',b->>'normalized_payload_sha256',
    'python-json-sorted-v1',b->>'safe_basename',
    (b->>'accepted_option_count')::integer,
    (b->>'accepted_deliverable_count')::integer,
    (b->>'warning_count')::integer,0,b->>'approval_reason',c.actor)
  returning id into approval_id;

  result:=jsonb_build_object(
    'import_approval_id',approval_id,
    'import_contract_version','ppl-offer-import-v1',
    'source_sha256',b->>'source_sha256',
    'normalized_review_sha256',b->>'normalized_review_sha256',
    'normalized_payload_sha256',b->>'normalized_payload_sha256');
  return app.ppl_finish_command(c,result,'[]'::jsonb);
exception
  when unique_violation then
    perform app.raise_ppl_error(
      'PPL_IDEMPOTENCY_CONFLICT',
      '같은 소유자의 동일한 가져오기 승인이 이미 존재합니다.',
      '/body/source_sha256');
  when sqlstate 'P0001' then raise;
  when sqlstate '42501' then raise;
  when others then
    perform app.raise_ppl_error(
      'PPL_INTERNAL','내부 오류가 발생했습니다.',null);
end $$;

revoke all on function biz.approve_ppl_offer_import(jsonb)
  from public, anon, authenticated;
grant execute on function biz.approve_ppl_offer_import(jsonb) to authenticated;
```

`perform app.require_active_owner()` is the first executable statement. The
function reads no caller-supplied actor and stamps `approved_by=c.actor`; the
private table has RLS enabled with **zero policies**. Its outer boundary
preserves only the contract `P0001` payloads, authorization `42501`, and the
documented duplicate-approval mapping; every other SQL failure becomes the
closed `PPL_INTERNAL` envelope. Symmetric-surface audit: this migration creates
no other public function, and the Python loader invokes only already-ungranted
Task-2/3 helpers, so `approve_ppl_offer_import(jsonb)` is the only new Task-4
`SECURITY DEFINER` client boundary requiring this handler.

- [ ] Create `scripts/approve_ppl_offer_import.py` with this complete body. The
  bearer token is process-local, is not accepted as a CLI argument, and is never
  placed in the JSON command or output:

```python
from __future__ import annotations

import argparse
import getpass
import json
import os
import re
import sys
import urllib.error
import urllib.request
import uuid
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "import"))

from ppl_offers.contracts import OfferImportError  # noqa: E402
from ppl_offers.parse import read_reference_manifest  # noqa: E402
from ppl_offers.review import consume_review  # noqa: E402


def _post(url: str, token: str, api_key: str, command: dict) -> dict:
    request = urllib.request.Request(
        url.rstrip("/") + "/rest/v1/rpc/approve_ppl_offer_import",
        data=json.dumps({"p_command": command}, ensure_ascii=False, sort_keys=True,
                        separators=(",", ":")).encode("utf-8"),
        headers={"Authorization": f"Bearer {token}", "apikey": api_key,
                 "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            result = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise SystemExit(f"approval RPC failed: HTTP {exc.code}") from None
    except (urllib.error.URLError,TimeoutError,UnicodeError,json.JSONDecodeError):
        raise SystemExit("approval RPC transport failed") from None
    if not isinstance(result, dict) or set(result) != {
            "schema_version","request_id","replayed","data","warnings"}:
        raise SystemExit("approval RPC returned an invalid envelope")
    if result["schema_version"] != 1 or result["request_id"] != command["request_id"] or \
            not isinstance(result["replayed"],bool) or result["warnings"] != []:
        raise SystemExit("approval RPC returned an invalid envelope")
    data = result["data"]
    expected = {"import_approval_id","import_contract_version","source_sha256",
                "normalized_review_sha256","normalized_payload_sha256"}
    if not isinstance(data, dict) or set(data) != expected:
        raise SystemExit("approval RPC returned invalid data")
    if not isinstance(data["import_approval_id"],int) or isinstance(data["import_approval_id"],bool) or data["import_approval_id"] <= 0 or \
            data["import_contract_version"] != "ppl-offer-import-v1" or \
            any(not isinstance(data[key],str) or re.fullmatch(r"[0-9a-f]{64}",data[key]) is None
                for key in ("source_sha256","normalized_review_sha256","normalized_payload_sha256")):
        raise SystemExit("approval RPC returned invalid data")
    return data


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--review", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--supabase-url", required=True)
    parser.add_argument("--approval-reason", required=True)
    args = parser.parse_args(argv)
    approval_reason = args.approval_reason.strip()
    if approval_reason != args.approval_reason or not 1 <= len(approval_reason) <= 500:
        parser.error("--approval-reason must be trimmed and contain 1..500 characters")
    manifest = read_reference_manifest(args.manifest)
    bundle = consume_review(args.source, args.review, manifest)
    token = os.environ.get("PPL_OWNER_ACCESS_TOKEN") or getpass.getpass(
        "Owner access token: ")
    if not token:
        raise SystemExit("owner access token is required")
    api_key = os.environ.get("PPL_SUPABASE_ANON_KEY") or getpass.getpass(
        "Supabase publishable key: ")
    if not api_key:
        raise SystemExit("Supabase publishable key is required")
    command = {
        "schema_version": 1,
        "request_id": str(uuid.uuid4()),
        "expected_head_id": None,
        "body": {
            "import_contract_version": "ppl-offer-import-v1",
            "source_sha256": bundle.parsed.source_sha256,
            "normalized_review_sha256": bundle.normalized_review_sha256,
            "normalized_payload_sha256": bundle.normalized_payload_sha256,
            "safe_basename": bundle.parsed.safe_basename,
            "accepted_option_count": bundle.accepted_option_count,
            "accepted_deliverable_count": bundle.accepted_deliverable_count,
            "warning_count": bundle.warning_count,
            "rejected_count": bundle.rejected_count,
            "approval_reason": approval_reason,
        },
    }
    data = _post(args.supabase_url, token, api_key, command)
    expected_hashes = (
        bundle.parsed.source_sha256, bundle.normalized_review_sha256,
        bundle.normalized_payload_sha256,
    )
    if tuple(data[k] for k in (
            "source_sha256","normalized_review_sha256",
            "normalized_payload_sha256")) != expected_hashes:
        raise SystemExit("approval RPC digest mismatch")
    print(json.dumps(data, ensure_ascii=False, sort_keys=True,
                     separators=(",", ":")))
    return 0


def entrypoint(argv: list[str] | None = None) -> int:
    try:
        return main(argv)
    except OfferImportError as error:
        raise SystemExit(error.code) from None
    except (OSError, ValueError):
        raise SystemExit("approval local input failed") from None


if __name__ == "__main__":
    raise SystemExit(entrypoint())
```

- [ ] Create `tests/unit/test_approve_ppl_offer_import.py` with this complete
  synthetic client test. The fake transport records secrets only in memory;
  assertions never print request headers:

```python
import importlib.util
import json
import pathlib
import types
import urllib.error

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/approve_ppl_offer_import.py"


def _load():
    spec = importlib.util.spec_from_file_location("approve_ppl_offer_import", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def signed_bundle():
    parsed = types.SimpleNamespace(source_sha256="a" * 64, safe_basename="synthetic.csv")
    return types.SimpleNamespace(
        parsed=parsed, normalized_review_sha256="b" * 64,
        normalized_payload_sha256="c" * 64, accepted_option_count=1,
        accepted_deliverable_count=1, warning_count=0, rejected_count=0,
    )


class _Response:
    def __init__(self, value): self.value = value
    def __enter__(self): return self
    def __exit__(self, exc_type, exc, traceback): return False
    def read(self): return json.dumps(self.value, ensure_ascii=False).encode("utf-8")


def _envelope(bundle, extra=False, changed=False):
    data = {
        "import_approval_id": 91,
        "import_contract_version": "ppl-offer-import-v1",
        "source_sha256": ("d" if changed else "a") * 64,
        "normalized_review_sha256": "b" * 64,
        "normalized_payload_sha256": "c" * 64,
    }
    if extra: data["extra"] = True
    return {"schema_version": 1, "request_id": "10000000-0000-4000-8000-000000000001",
            "replayed": False, "data": data, "warnings": []}


def _argv(tmp_path):
    return ["--source", str(tmp_path / "source.csv"),
            "--review", str(tmp_path / "review.csv"),
            "--manifest", str(tmp_path / "manifest.json"),
            "--supabase-url", "https://synthetic.invalid",
            "--approval-reason", "합성 승인"]


def test_hidden_token_exact_path_closed_command_and_clean_output(
        monkeypatch, tmp_path, capsys, signed_bundle):
    module = _load(); captured = {}
    monkeypatch.delenv("PPL_OWNER_ACCESS_TOKEN", raising=False)
    monkeypatch.setenv("PPL_SUPABASE_ANON_KEY", "publishable-key")
    monkeypatch.setattr(module.getpass, "getpass", lambda prompt: "secret-token")
    monkeypatch.setattr(module, "read_reference_manifest", lambda path: object())
    monkeypatch.setattr(module, "consume_review", lambda source, review, manifest: signed_bundle)
    def open_request(request, timeout):
        captured["request"] = request; captured["timeout"] = timeout
        value = _envelope(signed_bundle)
        value["request_id"] = json.loads(request.data)["p_command"]["request_id"]
        return _Response(value)
    monkeypatch.setattr(module.urllib.request, "urlopen", open_request)
    assert module.main(_argv(tmp_path)) == 0
    request = captured["request"]
    assert request.full_url == "https://synthetic.invalid/rest/v1/rpc/approve_ppl_offer_import"
    wire = json.loads(request.data)
    assert set(wire) == {"p_command"}
    command = wire["p_command"]
    assert set(command) == {"schema_version", "request_id", "expected_head_id", "body"}
    assert set(command["body"]) == {
        "import_contract_version", "source_sha256", "normalized_review_sha256",
        "normalized_payload_sha256", "safe_basename", "accepted_option_count",
        "accepted_deliverable_count", "warning_count", "rejected_count",
        "approval_reason",
    }
    encoded = json.dumps(wire, ensure_ascii=False, sort_keys=True)
    assert "secret-token" not in encoded and "publishable-key" not in encoded and "actor" not in encoded.lower()
    assert request.headers["Authorization"] == "Bearer secret-token"
    assert request.headers["Apikey"] == "publishable-key"
    output = capsys.readouterr()
    printed = json.loads(output.out)
    assert set(printed) == {"import_approval_id", "import_contract_version",
                            "source_sha256", "normalized_review_sha256",
                            "normalized_payload_sha256"}
    assert output.err == ""
    for secret in ["secret-token", "publishable-key", *map(str, [tmp_path / "source.csv",
                    tmp_path / "review.csv", tmp_path / "manifest.json"])]:
        assert secret not in output.out + output.err


def test_http_failure_exposes_only_status(monkeypatch):
    module = _load()
    def fail(*args, **kwargs):
        raise urllib.error.HTTPError("https://synthetic.invalid", 403, "secret", {}, None)
    monkeypatch.setattr(module.urllib.request, "urlopen", fail)
    with pytest.raises(SystemExit) as error:
        module._post("https://synthetic.invalid", "secret-token", "publishable-key", {"request_id":"10000000-0000-4000-8000-000000000001"})
    assert str(error.value) == "approval RPC failed: HTTP 403"


@pytest.mark.parametrize("extra,changed,expected", [
    (True, False, "approval RPC returned invalid data"),
    (False, True, "approval RPC digest mismatch"),
])
def test_extra_keys_and_changed_hashes_fail_closed(
        monkeypatch, tmp_path, signed_bundle, extra, changed, expected):
    module = _load()
    monkeypatch.setenv("PPL_OWNER_ACCESS_TOKEN", "secret-token")
    monkeypatch.setenv("PPL_SUPABASE_ANON_KEY", "publishable-key")
    monkeypatch.setattr(module, "read_reference_manifest", lambda path: object())
    monkeypatch.setattr(module, "consume_review", lambda source, review, manifest: signed_bundle)
    def open_request(request, timeout):
        value = _envelope(signed_bundle, extra=extra, changed=changed)
        value["request_id"] = json.loads(request.data)["p_command"]["request_id"]
        return _Response(value)
    monkeypatch.setattr(module.urllib.request, "urlopen", open_request)
    with pytest.raises(SystemExit) as error:
        module.main(_argv(tmp_path))
    assert str(error.value) == expected


@pytest.mark.parametrize("reason", [" 앞 공백", "뒤 공백 ", "   ", "x" * 501])
def test_approval_reason_must_already_be_trimmed_and_bounded(
        monkeypatch, tmp_path, reason):
    module = _load()
    monkeypatch.setattr(
        module, "read_reference_manifest",
        lambda path: (_ for _ in ()).throw(AssertionError("input read attempted")))
    argv = _argv(tmp_path)
    argv[-1] = reason
    with pytest.raises(SystemExit) as error:
        module.main(argv)
    assert error.value.code == 2


def test_approval_cli_redacts_local_input_path(tmp_path):
    module = _load()
    with pytest.raises(SystemExit) as error:
        module.entrypoint(_argv(tmp_path))
    assert str(error.value) == "PPL_IMPORT_REFERENCE_IO"
    assert str(tmp_path) not in str(error.value)
```

## Step 4: Write red atomic-loader tests

- [ ] Create `import/tests/test_ppl_offer_import.py` with this complete fresh-DB
  fixture and atomicity suite. The fixture creates only synthetic references,
  signs every review row, persists an authenticated approval, and exposes the
  source, review, manifest, approval ID, and normalized bundle explicitly:

```python
from __future__ import annotations

import ast
import dataclasses
import concurrent.futures
import inspect
import json
import pathlib
import sys
import threading
import textwrap
import time
import uuid

import psycopg
import pytest

pytest_plugins = ["db.tests.conftest"]

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import ppl_offers.load as loader
from ppl_offers.cli import _compact, _reference_snapshot
from ppl_offers.contracts import (
    ApprovalBundle, OfferImportError, ReferenceManifest, canonical_bytes,
)
from ppl_offers.load import execute_load, load_approved
from ppl_offers.parse import parse_path, read_reference_manifest
from ppl_offers.review import consume_review, expected_review_rows, review_bytes
from make_ppl_offer_fixture import build_mutated_fixture, make_rows, write_csv

DB_TESTS_DIR = pathlib.Path(__file__).resolve().parents[2] / "db" / "tests"
if str(DB_TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(DB_TESTS_DIR))
from test_ppl_offer_evaluation import GATE_B_CASES, _seed_state

OWNER1 = "11111111-1111-4111-8111-111111111111"
OWNER2 = "22222222-2222-4222-8222-222222222222"


def _command(body: dict, head: int | None = None) -> dict:
    return {"schema_version": 1, "request_id": str(uuid.uuid4()),
            "expected_head_id": head, "body": body}


def _auth(conn, owner: str) -> None:
    conn.execute("set role authenticated")
    conn.execute("select set_config('request.jwt.claim.sub',%s,false)", (owner,))
    conn.execute("select set_config('request.jwt.claims',%s,false)",
                 (json.dumps({"sub": owner, "email": "owner@synthetic.test"}),))


def _reset(conn) -> None:
    conn.execute("reset role")
    conn.execute("select set_config('request.jwt.claim.sub','',false)")
    conn.execute("select set_config('request.jwt.claims','',false)")


def _rpc(conn, name: str, command: dict) -> dict:
    return conn.execute(f"select biz.{name}(%s::jsonb)",
                        (json.dumps(command, separators=(",", ":")),)).fetchone()[0]


def _data(envelope: dict, keys: set[str]) -> dict:
    assert set(envelope) == {"schema_version", "request_id", "replayed", "data", "warnings"}
    assert envelope["schema_version"] == 1 and envelope["warnings"] == []
    assert set(envelope["data"]) == keys
    return envelope["data"]


def _seed_reference_state(conn) -> None:
    for owner in (OWNER1, OWNER2):
        conn.execute(
            "insert into app.members(user_id,role,active,created_by) values(%s,'owner',true,%s)",
            (owner, OWNER1),
        )
    product_id = conn.execute(
        "insert into biz.products(name_ko) values('합성 상품') returning id"
    ).fetchone()[0]
    channel_id = conn.execute(
        "insert into biz.channels(code,name_ko) values('SYN','합성 채널') returning id"
    ).fetchone()[0]
    show_id = conn.execute(
        "insert into biz.tv_shows(name_ko,broadcaster_ko) values('합성 프로그램','SYN') returning id"
    ).fetchone()[0]
    conn.execute(
        "insert into biz.broadcast_slots(broadcast_date,start_time,channel_id,product_id,commission_model,source,source_ref,entered_by) values('2026-12-02','09:00',%s,%s,'정률','form','synthetic://slot/import','합성 소유자')",
        (channel_id, product_id),
    )
    _auth(conn, OWNER1)
    _data(_rpc(conn, "create_ppl_vendor", _command({
        "vendor_key": "vendor_demo", "name_ko": "합성 공급자",
        "vendor_type": "other", "contact_note": None,
        "source_ref": "synthetic://vendor/import",
        "confirmation_reason": "합성 가져오기 공급자",
    })), {"vendor_id", "vendor_revision_id", "revision_no", "vendor_key", "active"})
    formula = _data(_rpc(conn, "create_ppl_formula_version", _command({
        "version_label": "formula_synthetic_import", "formula_doc_sha256": "a" * 64,
        "target_metric_code": "synthetic_metric", "scenario_input_net_of_returns": True,
        "package_allocation_mode": "owner_synthetic_mode",
        "timing_basis": "owner_synthetic_timing", "scenario_mode": "target_lines",
        "counterfactual_method": "owner_manual_without_ppl", "scenario_input_scale": 6,
        "rules": [{"rule_key": "synthetic_rule", "commission_model": "정률",
                   "formula_kind": "linear_rate", "metric_code": "synthetic_metric",
                   "unit_code": "krw", "rate": "0.1", "contribution_per_unit": None,
                   "scale": 6, "rounding_mode": "half_up", "rounding_point": "final_only",
                   "final_money_scale": 0, "threshold_basis": "post_round",
                   "break_even_unit_rounding": "not_applicable"}],
        "owner_ruling_ref": "synthetic://task3-gate-fixture",
    })), {"formula_version_id", "version_label", "rule_set_sha256", "formula_rule_ids",
           "scenario_mode", "counterfactual_method", "scenario_input_scale"})
    risk = _data(_rpc(conn, "create_ppl_risk_policy", _command({
        "version_label": "risk_synthetic_import", "choice_set_budget_amount": "10000",
        "monthly_budget_amount": "10000", "downside_limit_amount": "1000",
        "experimental_budget_amount": "1000", "risk_reserve_amount": "0",
        "manual_buy_allowed": False, "pilot_booking_allowed": True,
        "business_timezone": "Asia/Seoul", "monthly_budget_basis": "booked_at_calendar_month",
        "action_truth_table": [{"precedence": 1, "condition_code": "calculation_available",
                                "comparison": "is_true", "threshold_source": None,
                                "action": "TEST"}],
        "owner_ruling_ref": "synthetic://task3-gate-fixture",
    })), {"risk_policy_id", "version_label", "policy_sha256"})
    for owner in (OWNER1, OWNER2):
        _reset(conn); _auth(conn, owner)
        _data(_rpc(conn, "approve_ppl_formula_version", _command({
            "formula_version_id": formula["formula_version_id"],
            "rule_set_sha256": formula["rule_set_sha256"], "approval_reason": "합성 승인",
        }, formula["formula_version_id"])),
              {"formula_version_id", "formula_approval_id", "rule_set_sha256",
               "distinct_active_owner_approval_count"})
        _data(_rpc(conn, "approve_ppl_risk_policy", _command({
            "risk_policy_id": risk["risk_policy_id"], "policy_sha256": risk["policy_sha256"],
            "approval_reason": "합성 승인",
        }, risk["risk_policy_id"])),
              {"risk_policy_id", "risk_policy_approval_id", "policy_sha256",
               "distinct_active_owner_approval_count"})
    _reset(conn); _auth(conn, OWNER1)
    _data(_rpc(conn, "activate_ppl_policy_pair", _command({
        "formula_version_id": formula["formula_version_id"],
        "risk_policy_id": risk["risk_policy_id"],
        "formula_rule_set_sha256": formula["rule_set_sha256"],
        "risk_policy_sha256": risk["policy_sha256"],
        "activation_reason": "합성 활성화",
    })), {"policy_activation_id", "supersedes_activation_id", "formula_version_id",
           "risk_policy_id", "activated_at"})
    _reset(conn)


def _signed_bundle(source: pathlib.Path, review: pathlib.Path,
                   manifest: ReferenceManifest, corrected: bool = False) -> ApprovalBundle:
    parsed = parse_path(source, manifest)
    rows = []
    changed = False
    for row in expected_review_rows(parsed):
        if corrected and not changed and row.field_path == "/columns/notes":
            rows.append(dataclasses.replace(
                row, decision="CORRECT", corrected_value=json.dumps("합성 변경", ensure_ascii=False),
                decision_reason="합성 수정 승인",
            ))
            changed = True
        else:
            rows.append(dataclasses.replace(row, decision="ACCEPT"))
    assert not corrected or changed
    review.write_bytes(review_bytes(tuple(rows)))
    return consume_review(source, review, manifest)


def _approve(conn, bundle: ApprovalBundle) -> int:
    _reset(conn); _auth(conn, OWNER1)
    data = _data(_rpc(conn, "approve_ppl_offer_import", _command({
        "import_contract_version": "ppl-offer-import-v1",
        "source_sha256": bundle.parsed.source_sha256,
        "normalized_review_sha256": bundle.normalized_review_sha256,
        "normalized_payload_sha256": bundle.normalized_payload_sha256,
        "safe_basename": bundle.parsed.safe_basename,
        "accepted_option_count": bundle.accepted_option_count,
        "accepted_deliverable_count": bundle.accepted_deliverable_count,
        "warning_count": bundle.warning_count, "rejected_count": 0,
        "approval_reason": "합성 가져오기 승인",
    })), {"import_approval_id", "import_contract_version", "source_sha256",
           "normalized_review_sha256", "normalized_payload_sha256"})
    _reset(conn)
    return data["import_approval_id"]


@dataclasses.dataclass(frozen=True)
class ApprovedFixture:
    source: pathlib.Path
    review: pathlib.Path
    manifest_path: pathlib.Path
    manifest: ReferenceManifest
    bundle: ApprovalBundle
    approval_id: int
    root: pathlib.Path

    def with_changed_payload_same_source(self) -> ApprovalBundle:
        return _signed_bundle(self.source, self.root / "changed-review.csv",
                              self.manifest, corrected=True)


@pytest.fixture
def fresh_conn(db):
    return db


@pytest.fixture
def approved_fixture(fresh_conn, tmp_path) -> ApprovedFixture:
    _seed_reference_state(fresh_conn)
    manifest_path = tmp_path / "references.json"
    manifest_path.write_bytes(_compact(_reference_snapshot(fresh_conn)))
    manifest = read_reference_manifest(manifest_path)
    source = write_csv(tmp_path / "offers.csv", make_rows())
    review = tmp_path / "review.csv"
    bundle = _signed_bundle(source, review, manifest)
    approval_id = _approve(fresh_conn, bundle)
    return ApprovedFixture(source, review, manifest_path, manifest, bundle,
                           approval_id, tmp_path)


def test_reference_snapshot_maps_only_broadcaster_matched_programs(
        fresh_conn, approved_fixture):
    channel_id = fresh_conn.execute(
        "select id from biz.channels where code='SYN'"
    ).fetchone()[0]
    show_id = fresh_conn.execute(
        "select id from biz.tv_shows where name_ko='합성 프로그램'"
    ).fetchone()[0]
    later_matching_channel = fresh_conn.execute(
        "insert into biz.channels(code,name_ko) "
        "values('합성 송출 대체','SYN') returning id"
    ).fetchone()[0]
    assert channel_id < later_matching_channel
    unmatched_id = fresh_conn.execute(
        "insert into biz.tv_shows(name_ko,broadcaster_ko) "
        "values('합성 미매칭 프로그램','UNKNOWN') returning id"
    ).fetchone()[0]
    programs = _reference_snapshot(fresh_conn)["programs"]
    assert {"id": show_id, "channel_id": channel_id,
            "name_ko": "합성 프로그램"} in programs
    assert unmatched_id not in {program["id"] for program in programs}
    assert all(program["channel_id"] is not None for program in programs)
    assert len(programs) == len({program["id"] for program in programs})
    report = load_approved(
        fresh_conn, approved_fixture.bundle, approved_fixture.approval_id,
        approved_fixture.manifest,
    )
    assert len(report.offer_revision_ids) == 1


def test_loader_program_reference_uses_the_same_lowest_channel_tie_break():
    source = inspect.getsource(loader._verify_references)
    program_at = source.index("if deliverable.program_id is not None:")
    program_source = source[program_at:source.index(
        'raise OfferImportError("PPL_IMPORT_REFERENCE_CHANGED")', program_at,
    )]
    assert "join lateral" in program_source
    assert "order by c.id limit 1" in program_source
    assert "chosen_channel.id=%s" in program_source


def _wait_for_advisory_wait(conn, pid: int) -> bool:
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        waiting = conn.execute(
            "select wait_event_type='Lock' and wait_event='advisory' "
            "from pg_stat_activity where pid=%s", (pid,),
        ).fetchone()
        if waiting and waiting[0]:
            return True
        time.sleep(0.01)
    return False


_GLOBAL_REFERENCE_LOCK_SQL = "select app.ppl_reference_snapshot_lock()"
_LOADER_HELPER_EFFECTS = {
    "_read_bounded": "filesystem_read",
    "_identity": "pure",
    "_verify_approval": "database_read",
    "_verify_references": "database_read",
    "_apply_choice": "database_write",
    "_apply_offer": "database_write",
    "_apply_scenario": "database_write",
    "_evidence": "database_write",
}


def _is_conn_method(call: ast.Call, method: str) -> bool:
    return (
        isinstance(call.func, ast.Attribute)
        and call.func.attr == method
        and isinstance(call.func.value, ast.Name)
        and call.func.value.id == "conn"
    )


def _contains_conn_name(nodes) -> bool:
    return any(
        isinstance(descendant, ast.Name) and descendant.id == "conn"
        for node in nodes
        for descendant in ast.walk(node)
    )


def _classify_direct_sql(call: ast.Call) -> str:
    if len(call.args) < 1 or not isinstance(call.args[0], ast.Constant) or \
            not isinstance(call.args[0].value, str):
        raise AssertionError("direct loader SQL must use a reviewed literal")
    normalized = " ".join(call.args[0].value.lower().split())
    if normalized == _GLOBAL_REFERENCE_LOCK_SQL:
        return "global_reference_lock"
    if normalized.startswith("select pg_advisory_xact_lock(hashtextextended("):
        return "source_advisory_lock"
    if normalized.startswith("select payload->>'import_identity'") and \
            " from trust.evidence " in f" {normalized} ":
        return "database_read"
    raise AssertionError(f"unclassified direct loader SQL: {normalized[:80]}")


def _audit_load_approved_source(source: str) -> dict[str, object]:
    tree = ast.parse(textwrap.dedent(source))
    functions = [
        node for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and node.name == "load_approved"
    ]
    if len(functions) != 1:
        raise AssertionError("load_approved definition is not unique")
    function = functions[0]
    if len(function.body) != 1 or not isinstance(function.body[0], ast.With):
        raise AssertionError("load_approved must open exactly one transaction boundary")
    transaction = function.body[0]
    if len(transaction.items) != 1 or transaction.items[0].optional_vars is not None:
        raise AssertionError("load_approved transaction context is not closed")
    context = transaction.items[0].context_expr
    if not isinstance(context, ast.Call) or not _is_conn_method(context, "transaction") \
            or context.args or context.keywords:
        raise AssertionError("load_approved must use exact conn.transaction()")
    if not transaction.body:
        raise AssertionError("load_approved transaction is empty")
    first = transaction.body[0]
    if not isinstance(first, ast.Expr) or not isinstance(first.value, ast.Call) or \
            not _is_conn_method(first.value, "execute") or first.value.keywords or \
            len(first.value.args) != 1 or \
            not isinstance(first.value.args[0], ast.Constant) or \
            first.value.args[0].value != _GLOBAL_REFERENCE_LOCK_SQL:
        raise AssertionError(
            "exact global reference lock must be the first transaction statement"
        )

    for node in ast.walk(transaction):
        if isinstance(node, (ast.Assign, ast.AnnAssign, ast.NamedExpr)):
            value = node.value
            if isinstance(value, ast.Name) and value.id == "conn":
                raise AssertionError("connection aliases are not reviewable")
        if isinstance(node, ast.Lambda) and any(
                isinstance(name, ast.Name) and name.id == "conn"
                for name in ast.walk(node)):
            raise AssertionError("connection-closing lambdas are not reviewable")

    calls = sorted(
        (node for statement in transaction.body for node in ast.walk(statement)
         if isinstance(node, ast.Call)),
        key=lambda node: (node.lineno, node.col_offset),
    )
    direct_effects = []
    delegated_effects = {}
    for call in calls:
        if _is_conn_method(call, "execute"):
            direct_effects.append(_classify_direct_sql(call))
            continue
        if isinstance(call.func, ast.Attribute) and \
                isinstance(call.func.value, ast.Name) and \
                call.func.value.id == "conn":
            raise AssertionError(f"unclassified connection method: {call.func.attr}")
        if isinstance(call.func, ast.Name):
            name = call.func.id
            if name.startswith("_"):
                if name not in _LOADER_HELPER_EFFECTS:
                    raise AssertionError(f"unclassified private helper: {name}")
                delegated_effects[name] = _LOADER_HELPER_EFFECTS[name]
            elif _contains_conn_name([
                    *call.args, *(keyword.value for keyword in call.keywords)]):
                raise AssertionError(f"unclassified delegated connection call: {name}")
    return {"direct": direct_effects, "delegated": delegated_effects}


def test_loader_global_reference_lock_and_delegated_writers_are_ast_closed():
    audit = _audit_load_approved_source(inspect.getsource(loader.load_approved))
    assert audit == {
        "direct": [
            "global_reference_lock", "source_advisory_lock", "database_read",
        ],
        "delegated": _LOADER_HELPER_EFFECTS,
    }


def test_loader_ast_audit_rejects_any_call_before_global_lock():
    source = """
def load_approved(conn, bundle, approval_id, manifest):
    with conn.transaction():
        _apply_choice(conn, None, None)
        conn.execute("select app.ppl_reference_snapshot_lock()")
"""
    with pytest.raises(AssertionError, match="first transaction statement"):
        _audit_load_approved_source(source)


def test_loader_ast_audit_rejects_unclassified_future_writer_helper():
    source = inspect.getsource(loader.load_approved)
    mutated = source.replace("_apply_offer(", "_future_writer(", 1)
    assert mutated != source
    with pytest.raises(AssertionError, match="unclassified private helper"):
        _audit_load_approved_source(mutated)


def test_validation_finishes_before_db_connect(monkeypatch, approved_fixture):
    source = build_mutated_fixture(approved_fixture.root, "unknown_header")
    monkeypatch.setattr(psycopg, "connect", lambda *a, **k: (_ for _ in ()).throw(
        AssertionError("connected")))
    with pytest.raises(OfferImportError):
        execute_load(source, approved_fixture.review, approved_fixture.manifest_path,
                     approved_fixture.approval_id, "unused")


def test_mid_transaction_failure_rolls_back_domain_and_evidence(
        monkeypatch, fresh_conn, approved_fixture):
    def fail_after_offer(*args, **kwargs):
        raise OfferImportError("PPL_IMPORT_TEST_ABORT")
    monkeypatch.setattr(loader, "_apply_scenario", fail_after_offer)
    with pytest.raises(OfferImportError):
        load_approved(fresh_conn, approved_fixture.bundle,
                      approved_fixture.approval_id, approved_fixture.manifest)
    for relation in (
        "biz.ppl_choice_sets", "biz.ppl_offer_options", "biz.ppl_offer_revisions",
        "decision.manual_scenario_sets", "trust.evidence",
    ):
        assert fresh_conn.execute(f"select count(*) from {relation}").fetchone()[0] == 0


def test_replay_and_conflicting_retry_are_serialized(fresh_conn, approved_fixture):
    first = load_approved(fresh_conn, approved_fixture.bundle,
                          approved_fixture.approval_id, approved_fixture.manifest)
    with pytest.raises(OfferImportError) as replay:
        load_approved(fresh_conn, approved_fixture.bundle,
                      approved_fixture.approval_id, approved_fixture.manifest)
    assert replay.value.code == "PPL_IMPORT_ALREADY_APPLIED"
    changed = approved_fixture.with_changed_payload_same_source()
    changed_approval_id = _approve(fresh_conn, changed)
    with pytest.raises(OfferImportError) as conflict:
        load_approved(fresh_conn, changed, changed_approval_id,
                      approved_fixture.manifest)
    assert conflict.value.code == "PPL_IMPORT_HASH_MISMATCH"
    assert fresh_conn.execute(
        "select count(*) from biz.ppl_offer_revisions"
    ).fetchone()[0] == len(first.offer_revision_ids)


def test_import_never_writes_accounting_or_calculation_rows(fresh_conn, approved_fixture):
    load_approved(fresh_conn, approved_fixture.bundle,
                  approved_fixture.approval_id, approved_fixture.manifest)
    assert fresh_conn.execute("select count(*) from biz.ppl_placements").fetchone()[0] == 0
    assert fresh_conn.execute("select count(*) from biz.ppl_allocations").fetchone()[0] == 0
    assert fresh_conn.execute(
        "select count(*) from decision.evaluation_batches"
    ).fetchone()[0] == 0


@pytest.mark.parametrize("member_patch", [
    {"role": "viewer"},
    {"active": False},
])
def test_approval_must_still_belong_to_an_active_owner(
        fresh_conn, approved_fixture, member_patch):
    assignments = ",".join(f"{column}=%s" for column in member_patch)
    fresh_conn.execute(
        f"update app.members set {assignments} where user_id=%s",
        (*member_patch.values(), OWNER1),
    )
    with pytest.raises(OfferImportError) as error:
        load_approved(fresh_conn, approved_fixture.bundle,
                      approved_fixture.approval_id, approved_fixture.manifest)
    assert error.value.code == "PPL_IMPORT_NOT_APPROVED"


def test_approval_and_active_member_rows_are_locked_for_load(
        fresh_conn, approved_fixture):
    dsn = ("postgresql://postgres:postgres@127.0.0.1:54322/"
           f"{fresh_conn.info.dbname}")
    with fresh_conn.transaction():
        actor, _ = loader._verify_approval(
            fresh_conn, approved_fixture.approval_id, approved_fixture.bundle)
        assert str(actor) == OWNER1
        with psycopg.connect(dsn, autocommit=True) as competing:
            competing.execute("set lock_timeout='100ms'")
            with pytest.raises(psycopg.errors.LockNotAvailable):
                competing.execute(
                    "select id from trust.ppl_offer_import_approvals "
                    "where id=%s for update nowait",
                    (approved_fixture.approval_id,),
                )
            with pytest.raises(psycopg.errors.LockNotAvailable):
                competing.execute(
                    "update app.members set active=false where user_id=%s", (OWNER1,))


def test_private_approval_row_also_requires_trimmed_reason(
        fresh_conn, approved_fixture):
    with pytest.raises(psycopg.errors.CheckViolation):
        with fresh_conn.transaction():
            fresh_conn.execute(
                """insert into trust.ppl_offer_import_approvals(
                     import_contract_version,source_sha256,normalized_review_sha256,
                     normalized_payload_sha256,normalized_hash_contract,safe_basename,
                     accepted_option_count,accepted_deliverable_count,warning_count,
                     rejected_count,approval_reason,approved_by)
                   select import_contract_version,repeat('f',64),normalized_review_sha256,
                          normalized_payload_sha256,normalized_hash_contract,safe_basename,
                          accepted_option_count,accepted_deliverable_count,warning_count,
                          rejected_count,' 앞 공백',approved_by
                     from trust.ppl_offer_import_approvals where id=%s""",
                (approved_fixture.approval_id,),
            )


def test_duplicate_approval_preserves_documented_conflict_mapping(
        fresh_conn, approved_fixture):
    with pytest.raises(psycopg.errors.RaiseException) as exc:
        _approve(fresh_conn, approved_fixture.bundle)
    assert exc.value.diag.message_primary == "PPL_IDEMPOTENCY_CONFLICT"
    details = json.loads(exc.value.diag.message_detail)
    assert details["code"] == "PPL_IDEMPOTENCY_CONFLICT"
    assert details["path"] == "/body/source_sha256"
    assert exc.value.diag.message_hint == "ppl-offer-api-v1"


def test_approval_rpc_redacts_unmapped_internal_failure(
        fresh_conn, approved_fixture):
    fresh_conn.execute(
        """create function pg_temp.ppl_import_injected_internal_failure()
           returns trigger language plpgsql as $$
           begin
             raise exception using errcode='XX000',
               message='postgres://private-user:secret@host/private_constraint';
           end $$"""
    )
    fresh_conn.execute(
        """create trigger ppl_import_injected_internal_failure
           before insert on trust.ppl_offer_import_approvals for each row
           execute function pg_temp.ppl_import_injected_internal_failure()"""
    )
    bundle = approved_fixture.bundle
    _reset(fresh_conn); _auth(fresh_conn, OWNER1)
    with pytest.raises(psycopg.errors.RaiseException) as exc:
        _rpc(fresh_conn, "approve_ppl_offer_import", _command({
            "import_contract_version": "ppl-offer-import-v1",
            "source_sha256": "e" * 64,
            "normalized_review_sha256": bundle.normalized_review_sha256,
            "normalized_payload_sha256": bundle.normalized_payload_sha256,
            "safe_basename": bundle.parsed.safe_basename,
            "accepted_option_count": bundle.accepted_option_count,
            "accepted_deliverable_count": bundle.accepted_deliverable_count,
            "warning_count": bundle.warning_count, "rejected_count": 0,
            "approval_reason": "합성 내부 오류 검증",
        }))
    assert exc.value.diag.message_primary == "PPL_INTERNAL"
    assert json.loads(exc.value.diag.message_detail) == {
        "code": "PPL_INTERNAL", "detail": None,
        "message_ko": "내부 오류가 발생했습니다.", "path": None,
    }
    assert exc.value.diag.message_hint == "ppl-offer-api-v1"
    rendered = " ".join(filter(None, [
        exc.value.diag.message_primary, exc.value.diag.message_detail,
        exc.value.diag.message_hint,
    ]))
    assert "private" not in rendered and "secret" not in rendered


def test_execute_load_redacts_database_exception(
        monkeypatch, approved_fixture):
    monkeypatch.setattr(
        loader, "read_reference_manifest",
        lambda path: approved_fixture.manifest)
    monkeypatch.setattr(
        loader, "consume_review",
        lambda source, review, manifest: approved_fixture.bundle)
    monkeypatch.setattr(
        loader.psycopg, "connect",
        lambda *args, **kwargs: (_ for _ in ()).throw(
            psycopg.OperationalError("postgres://private-user:secret@host/db")))
    with pytest.raises(OfferImportError) as error:
        execute_load(
            approved_fixture.source, approved_fixture.review,
            approved_fixture.manifest_path, approved_fixture.approval_id,
            "private-dsn")
    assert error.value.code == "PPL_IMPORT_DATABASE"
    assert "private" not in str(error.value)


@pytest.mark.parametrize("changed_part", ["source", "review", "payload"])
def test_source_review_and_payload_are_rechecked_inside_transaction(
        fresh_conn, approved_fixture, changed_part):
    bundle = approved_fixture.bundle
    if changed_part == "source":
        approved_fixture.source.write_bytes(bundle.parsed.source_bytes + b"\n")
    elif changed_part == "review":
        approved_fixture.review.write_bytes(bundle.review_bytes + b"\n")
    else:
        bundle = dataclasses.replace(bundle, normalized_payload_sha256="0" * 64)
    with pytest.raises(OfferImportError) as error:
        load_approved(fresh_conn, bundle, approved_fixture.approval_id,
                      approved_fixture.manifest)
    assert error.value.code == "PPL_IMPORT_HASH_MISMATCH"
    assert fresh_conn.execute(
        "select count(*) from trust.evidence where kind like 'ppl_offer_import_%'"
    ).fetchone()[0] == 0


@pytest.mark.parametrize("choice_disposition,choice_head,offer_disposition,offer_head", [
    ("CREATE", "1", "CREATE", ""),
    ("EXISTING", "", "CREATE", ""),
    ("REVISE", "", "CREATE", ""),
    ("CREATE", "", "CREATE", "1"),
    ("CREATE", "", "REVISE", ""),
])
def test_create_existing_and_revise_require_exact_head_shape(
        approved_fixture, choice_disposition, choice_head,
        offer_disposition, offer_head):
    rows = make_rows()
    rows[0].update({
        "choice_set_disposition": choice_disposition,
        "expected_choice_head_id": choice_head,
        "offer_disposition": offer_disposition,
        "expected_offer_head_id": offer_head,
    })
    source = write_csv(
        approved_fixture.root / f"head-{choice_disposition}-{offer_disposition}.csv",
        rows,
    )
    with pytest.raises(OfferImportError) as error:
        parse_path(source, approved_fixture.manifest)
    assert error.value.code == "PPL_IMPORT_HEAD"


def test_stale_existing_and_revise_heads_write_nothing(fresh_conn, approved_fixture):
    first = load_approved(fresh_conn, approved_fixture.bundle,
                          approved_fixture.approval_id, approved_fixture.manifest)
    rows = make_rows()
    rows[0].update({
        "choice_set_disposition": "EXISTING",
        "expected_choice_head_id": str(first.choice_set_revision_ids[0] + 1),
        "offer_disposition": "REVISE",
        "expected_offer_head_id": str(first.offer_revision_ids[0] + 1),
        "offer_revision_reason": "합성 잘못된 최신 ID",
    })
    source = write_csv(approved_fixture.root / "stale-heads.csv", rows)
    review = approved_fixture.root / "stale-heads-review.csv"
    bundle = _signed_bundle(source, review, approved_fixture.manifest)
    approval_id = _approve(fresh_conn, bundle)
    with pytest.raises(OfferImportError) as error:
        load_approved(fresh_conn, bundle, approval_id, approved_fixture.manifest)
    assert error.value.code == "PPL_STALE_HEAD"
    assert fresh_conn.execute(
        "select count(*) from biz.ppl_offer_revisions"
    ).fetchone()[0] == len(first.offer_revision_ids)


def test_two_connections_serialize_same_source(fresh_conn, approved_fixture):
    dsn = ("postgresql://postgres:postgres@127.0.0.1:54322/"
           f"{fresh_conn.info.dbname}")
    barrier = threading.Barrier(2)

    def attempt():
        with psycopg.connect(dsn, autocommit=True) as connection:
            barrier.wait()
            try:
                report = load_approved(
                    connection, approved_fixture.bundle,
                    approved_fixture.approval_id, approved_fixture.manifest,
                )
                return ("applied", report.import_identity)
            except OfferImportError as error:
                return ("rejected", error.code)

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
        outcomes = sorted(executor.map(lambda _: attempt(), range(2)))
    assert outcomes == [
        ("applied", loader._identity(approved_fixture.bundle)),
        ("rejected", "PPL_IMPORT_ALREADY_APPLIED"),
    ]


def test_import_seal_and_public_writer_complete_in_global_first_order(
        fresh_conn, approved_fixture):
    assert GATE_B_CASES
    manifest = approved_fixture.manifest
    activation_id, risk_policy_id = fresh_conn.execute(
        "select id,risk_policy_id from decision._active_ppl_policy()"
    ).fetchone()
    seeded = _seed_state(
        fresh_conn, owner_ids=(OWNER1, OWNER2), case=GATE_B_CASES[0],
        suffix="task4_import_seal_writer",
        policy=(
            {
                "formula_version_id": manifest.formula_version_id,
                "formula_rule_ids": [row["id"] for row in manifest.formula_rules],
                "scenario_mode": manifest.scenario_mode,
                "counterfactual_method": manifest.counterfactual_method,
                "scenario_input_scale": manifest.scenario_input_scale,
            },
            {"risk_policy_id": risk_policy_id},
            {"policy_activation_id": activation_id},
        ),
    )
    _reset(fresh_conn)
    dsn = ("postgresql://postgres:postgres@127.0.0.1:54322/"
           f"{fresh_conn.info.dbname}")
    blocker = psycopg.connect(dsn, autocommit=False)
    blocker.execute("select app.ppl_reference_snapshot_lock()")
    operations = ("import", "seal", "public_writer")
    ready = [threading.Event() for _ in operations]
    pids = [None for _ in operations]

    def run(index: int, operation: str):
        try:
            with psycopg.connect(dsn, autocommit=True) as connection:
                connection.execute("set lock_timeout='10s'")
                connection.execute("set statement_timeout='15s'")
                pids[index] = connection.execute(
                    "select pg_backend_pid()"
                ).fetchone()[0]
                ready[index].set()
                if operation == "import":
                    result = load_approved(
                        connection, approved_fixture.bundle,
                        approved_fixture.approval_id, manifest,
                    )
                else:
                    _auth(connection, OWNER1)
                    if operation == "seal":
                        result = _rpc(
                            connection, "seal_ppl_offer_evaluation",
                            seeded.seal_command,
                        )
                    else:
                        result = _rpc(connection, "create_ppl_vendor", _command({
                            "vendor_key": "vendor_task4_concurrent",
                            "name_ko": "합성 동시 공급자",
                            "vendor_type": "other", "contact_note": None,
                            "source_ref": "synthetic://vendor/task4-concurrent",
                            "confirmation_reason": "합성 동시 작성 확인",
                        }))
                return ("ok", operation, result)
        except psycopg.Error as error:
            return ("error", operation, error.sqlstate,
                    error.diag.message_primary)
        except OfferImportError as error:
            return ("error", operation, None, error.code)

    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
            futures = [
                executor.submit(run, index, operation)
                for index, operation in enumerate(operations)
            ]
            try:
                assert all(event.wait(5) for event in ready)
                assert all(_wait_for_advisory_wait(fresh_conn, pid) for pid in pids)
            finally:
                blocker.commit()
            outcomes = [future.result(timeout=17) for future in futures]
    finally:
        blocker.rollback()
        blocker.close()
    assert not any(
        outcome[0] == "error" and outcome[2] in {"40P01", "55P03", "57014"}
        for outcome in outcomes
    ), outcomes
    assert all(outcome[0] == "ok" for outcome in outcomes), outcomes
    assert {outcome[1] for outcome in outcomes} == set(operations)


@pytest.mark.parametrize("field,value,code", [
    ("vendor_key", "vendor_unknown", "PPL_IMPORT_UNKNOWN_VENDOR"),
    ("product_name_ko", "미등록 합성 상품", "PPL_IMPORT_UNKNOWN_PRODUCT"),
    ("channel_code", "UNKNOWN", "PPL_IMPORT_UNKNOWN_CHANNEL"),
    ("program_title_raw", "미등록 합성 프로그램", "PPL_IMPORT_UNKNOWN_PROGRAM"),
])
def test_unknown_reference_fails_closed(
        approved_fixture, field, value, code):
    rows = make_rows()
    rows[0][field] = value
    source = write_csv(approved_fixture.root / f"unknown-{field}.csv", rows)
    with pytest.raises(OfferImportError) as error:
        parse_path(source, approved_fixture.manifest)
    assert error.value.code == code


def test_signed_keep_raw_review_loads_normalized_mode_and_preserves_warning(
        fresh_conn, approved_fixture):
    source = write_csv(approved_fixture.root / "keep-raw.csv", make_rows(keep_raw=True))
    review = approved_fixture.root / "keep-raw-review.csv"
    bundle = _signed_bundle(source, review, approved_fixture.manifest)
    assert bundle.warning_count == 1
    assert [(row.field_path, row.warning_codes)
            for row in bundle.review_rows if row.row_kind == "ANOMALY"] == [
        ("/program", "PPL_WARNING_KEEP_RAW_PROGRAM"),
    ]
    approval_id = _approve(fresh_conn, bundle)
    report = load_approved(fresh_conn, bundle, approval_id, approved_fixture.manifest)
    stored = fresh_conn.execute(
        """select program_resolution,program_id,program_title_raw,
                  program_resolution_reason
             from biz.ppl_offer_deliverables
            where offer_revision_id=%s""",
        (report.offer_revision_ids[0],),
    ).fetchone()
    assert stored == (
        "keep_raw", None, "미확인 합성 프로그램", "원문 보존 승인",
    )
    payload = fresh_conn.execute(
        "select payload from trust.evidence where id=%s",
        (report.evidence_ids[2],),
    ).fetchone()[0]
    assert payload["domain_warnings"] == [{
        "code": "PPL_WARNING_KEEP_RAW_PROGRAM",
        "field": "/body/deliverables/0/program",
        "message_ko": "프로그램 원문을 유지했습니다.",
    }]


def test_loader_rejects_keep_raw_when_signed_anomaly_set_is_missing(
        fresh_conn, approved_fixture):
    source = write_csv(
        approved_fixture.root / "keep-raw-mismatch.csv", make_rows(keep_raw=True))
    review = approved_fixture.root / "keep-raw-mismatch-review.csv"
    bundle = _signed_bundle(source, review, approved_fixture.manifest)
    approval_id = _approve(fresh_conn, bundle)
    without_signed_anomaly = dataclasses.replace(
        bundle,
        review_rows=tuple(
            row for row in bundle.review_rows if row.row_kind != "ANOMALY"),
    )
    with pytest.raises(OfferImportError) as error:
        load_approved(
            fresh_conn, without_signed_anomaly, approval_id,
            approved_fixture.manifest,
        )
    assert error.value.code == "PPL_IMPORT_WARNING_MISMATCH"
    assert fresh_conn.execute(
        "select count(*) from biz.ppl_offer_revisions"
    ).fetchone()[0] == 0


def test_report_evidence_binds_every_exact_revision_id(fresh_conn, approved_fixture):
    report = load_approved(fresh_conn, approved_fixture.bundle,
                           approved_fixture.approval_id, approved_fixture.manifest)
    payload = fresh_conn.execute(
        "select payload from trust.evidence where id=%s",
        (report.evidence_ids[2],),
    ).fetchone()[0]
    assert [row["choice_set_id"] for row in payload["inserted"]] == list(
        report.choice_set_ids)
    assert [row["choice_set_revision_id"] for row in payload["inserted"]] == list(
        report.choice_set_revision_ids)
    assert [row["option_id"] for row in payload["inserted"]] == list(report.option_ids)
    assert [row["offer_revision_id"] for row in payload["inserted"]] == list(
        report.offer_revision_ids)
    assert [row["scenario_set_id"] for row in payload["inserted"]] == list(
        report.scenario_set_ids)


def test_evidence_contains_safe_basename_and_no_absolute_path(
        fresh_conn, approved_fixture):
    report = load_approved(fresh_conn, approved_fixture.bundle,
                           approved_fixture.approval_id, approved_fixture.manifest)
    payloads = fresh_conn.execute(
        "select payload from trust.evidence where id=any(%s) order by id",
        (list(report.evidence_ids),),
    ).fetchall()
    encoded = json.dumps(payloads, ensure_ascii=False, sort_keys=True)
    assert approved_fixture.bundle.parsed.safe_basename == "offers.csv"
    assert encoded.count('"safe_basename": "offers.csv"') == 3
    assert str(approved_fixture.root) not in encoded
    assert str(approved_fixture.source.resolve()) not in encoded
    assert '"approved_by"' not in encoded
    assert OWNER1 not in encoded and OWNER2 not in encoded
```

## Step 5: Implement one-transaction loader

- [ ] Create `import/ppl_offers/load.py` with this literal body. The three
  evidence inserts are last and ordered root → signed review → report; any
  exception leaves all three and every domain/scenario row rolled back. The
  exact global-lock `conn.execute` is the first transaction-body statement and
  no other call may precede it; keep the fail-closed AST audit's direct-SQL and
  delegated-helper effect classifications current. Preserve global → source
  advisory → approval/member → reference/policy →
  domain/evidence order for every future loader write:

```python
from __future__ import annotations

import dataclasses
import hashlib
import json
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import psycopg

from ppl_offers.contracts import (
    HASH_CONTRACT, IMPORT_CONTRACT, MAX_REVIEW_BYTES, MAX_SOURCE_BYTES,
    ApprovalBundle, NormalizedChoiceSet, NormalizedOption, OfferImportError,
    ReferenceManifest, canonical_bytes,
)
from ppl_offers.parse import _read_bounded, read_reference_manifest
from ppl_offers.review import consume_review


@dataclasses.dataclass(frozen=True)
class LoadReport:
    import_identity: str
    choice_set_ids: tuple[int, ...]
    choice_set_revision_ids: tuple[int, ...]
    option_ids: tuple[int, ...]
    offer_revision_ids: tuple[int, ...]
    scenario_set_ids: tuple[int, ...]
    evidence_ids: tuple[int, int, int]


def _identity(bundle: ApprovalBundle) -> str:
    material = "\0".join((
        IMPORT_CONTRACT, bundle.parsed.source_sha256,
        bundle.normalized_review_sha256,bundle.normalized_payload_sha256,
        bundle.parsed.reference_manifest_sha256,
    )).encode("utf-8")
    return hashlib.sha256(material).hexdigest()


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"))


def _verify_approval(conn, approval_id: int, bundle: ApprovalBundle):
    row = conn.execute(
        """select a.id,a.import_contract_version,a.source_sha256,
                  a.normalized_review_sha256,a.normalized_payload_sha256,
                  a.normalized_hash_contract,a.safe_basename,
                  a.accepted_option_count,a.accepted_deliverable_count,
                  a.warning_count,a.rejected_count,a.approved_by,a.approved_at
             from trust.ppl_offer_import_approvals a
            where a.id=%s for share of a""",
        (approval_id,),
    ).fetchone()
    if row is None:
        raise OfferImportError("PPL_IMPORT_NOT_APPROVED")
    member = conn.execute(
        "select role,active from app.members where user_id=%s for share",
        (row[11],),
    ).fetchone()
    if member != ("owner", True):
        raise OfferImportError("PPL_IMPORT_NOT_APPROVED")
    expected = (
        IMPORT_CONTRACT, bundle.parsed.source_sha256,
        bundle.normalized_review_sha256, bundle.normalized_payload_sha256,
        HASH_CONTRACT, bundle.parsed.safe_basename,
        bundle.accepted_option_count, bundle.accepted_deliverable_count,
        bundle.warning_count, 0,
    )
    if tuple(row[1:11]) != expected:
        raise OfferImportError("PPL_IMPORT_HASH_MISMATCH")
    return row[11], row[12]


def _verify_references(conn, bundle: ApprovalBundle,
                       manifest: ReferenceManifest) -> None:
    if bundle.parsed.reference_manifest_sha256 != manifest.payload_sha256:
        raise OfferImportError("PPL_IMPORT_REFERENCE_CHANGED")
    manifest_slots = {row["id"]: row for row in manifest.eligible_slots}
    for choice in bundle.parsed.choice_sets:
        vendor = conn.execute(
            "select id,vendor_key from biz.vendors where id=%s for share",
            (choice.vendor_id,),
        ).fetchone()
        revision = conn.execute(
            """select id,vendor_id,name_ko,active
                 from biz.vendor_revisions where id=%s and vendor_id=%s
                  for share""",
            (choice.vendor_revision_id, choice.vendor_id),
        ).fetchone()
        head = conn.execute(
            "select id from biz.vendor_heads where vendor_id=%s",
            (choice.vendor_id,),
        ).fetchone()
        if vendor != (choice.vendor_id, choice.vendor_key) or revision != (
                choice.vendor_revision_id, choice.vendor_id,
                choice.vendor_name_ko, True) or head != (choice.vendor_revision_id,):
            raise OfferImportError("PPL_IMPORT_REFERENCE_CHANGED")
        product = conn.execute(
            "select id,name_ko from biz.products where id=%s for share",
            (choice.product_id,),
        ).fetchone()
        if product != (choice.product_id, choice.product_name_ko):
            raise OfferImportError("PPL_IMPORT_REFERENCE_CHANGED")
        for target in choice.targets:
            if target.slot_id is None:
                continue
            slot = conn.execute(
                """select id,channel_id,product_id,commission_model
                     from biz.broadcast_slots where id=%s for share""",
                (target.slot_id,),
            ).fetchone()
            expected_slot = manifest_slots.get(target.slot_id)
            if expected_slot is None or slot != (
                    expected_slot["id"], expected_slot["channel_id"],
                    expected_slot["product_id"], expected_slot["commission_model"]
            ) or slot[2] != choice.product_id:
                raise OfferImportError("PPL_IMPORT_REFERENCE_CHANGED")
        for option in choice.options:
            for deliverable in option.deliverables:
                channel = conn.execute(
                    "select id,code from biz.channels where id=%s for share",
                    (deliverable.channel_id,),
                ).fetchone()
                if channel != (deliverable.channel_id, deliverable.channel_code):
                    raise OfferImportError("PPL_IMPORT_REFERENCE_CHANGED")
                if deliverable.program_id is not None:
                    program = conn.execute(
                        """select s.id,s.name_ko
                             from biz.tv_shows s
                             join lateral (
                               select c.id from biz.channels c
                                where c.name_ko=s.broadcaster_ko
                                   or c.code=s.broadcaster_ko
                                order by c.id limit 1
                             ) chosen_channel on chosen_channel.id=%s
                            where s.id=%s
                            for share of s""",
                        (deliverable.channel_id,deliverable.program_id),
                    ).fetchone()
                    if program != (deliverable.program_id,
                                   deliverable.program_title_raw):
                        raise OfferImportError("PPL_IMPORT_REFERENCE_CHANGED")
    conn.execute("select pg_advisory_xact_lock(hashtextextended('decision.policy_pair_activation',0))")
    activation = conn.execute(
        """select a.formula_version_id,f.scenario_mode,
                  f.counterfactual_method,f.scenario_input_scale
             from decision._active_ppl_policy() a
             join decision.formula_versions f on f.id=a.formula_version_id
            order by a.activated_at desc,a.id desc limit 1"""
    ).fetchone()
    if activation != (
            manifest.formula_version_id, manifest.scenario_mode,
            manifest.counterfactual_method, manifest.scenario_input_scale):
        raise OfferImportError("PPL_IMPORT_REFERENCE_CHANGED")
    rule_map = {r["rule_key"]: (
                    r["id"], r["commission_model"], r["formula_kind"],
                    r["metric_code"], r["unit_code"], r["scale"])
                for r in manifest.formula_rules}
    stored = conn.execute(
        """select rule_key,id,commission_model,formula_kind,metric_code,unit_code,scale
             from decision.formula_commission_rules
            where formula_version_id=%s order by rule_key""",
        (manifest.formula_version_id,),
    ).fetchall()
    if {key: (identifier, model, kind, metric, unit, scale)
        for key, identifier, model, kind, metric, unit, scale in stored} != rule_map:
        raise OfferImportError("PPL_IMPORT_REFERENCE_CHANGED")


def _target_body(target) -> dict[str, Any]:
    return dataclasses.asdict(target)


def _domain_value(call):
    try:
        row = call().fetchone()
    except psycopg.Error:
        raise OfferImportError("PPL_IMPORT_DOMAIN_REJECTED") from None
    return None if row is None else row[0]


def _choice_body(choice: NormalizedChoiceSet, choice_set_id: int | None,
                 choice_revision_id: int | None) -> dict[str, Any]:
    body = {
        "title": choice.title, "objective": choice.objective,
        "target_window_start": choice.target_window_start,
        "target_window_end": choice.target_window_end,
        "decision_deadline": choice.decision_deadline,
        "choice_set_budget_amount": choice.choice_set_budget_amount,
        "downside_limit_amount": choice.downside_limit_amount,
        "experimental_allowed": choice.experimental_allowed,
        "target_audience_description": choice.target_audience_description,
        "source_ref": choice.choice_source_ref,
        "confirmation_reason": choice.choice_confirmation_reason,
        "targets": [_target_body(target) for target in choice.targets],
    }
    if choice.choice_set_disposition == "CREATE":
        body.update({
            "choice_set_key": choice.choice_set_key,
            "vendor_id": choice.vendor_id, "product_id": choice.product_id,
        })
    else:
        body.update({
            "choice_set_id": choice_set_id,
            "choice_set_revision_id": choice_revision_id,
            "reopen": False, "revision_reason": choice.choice_confirmation_reason,
        })
    return body


def _apply_choice(conn, choice: NormalizedChoiceSet, actor: str):
    if choice.choice_set_disposition == "CREATE":
        body = _choice_body(choice, None, None)
        _domain_value(lambda: conn.execute(
            "select app.validate_ppl_choice_body(%s::jsonb,false)",
            (_json(body),)))
        return _domain_value(lambda: conn.execute(
            "select biz._record_ppl_choice_set_revision(%s::jsonb,null,%s,true)",
            (_json(body), actor)))
    current = conn.execute(
        """select s.id,h.id,s.vendor_id,s.product_id
             from biz.ppl_choice_sets s
             join biz.ppl_choice_set_heads h on h.choice_set_id=s.id
            where s.choice_set_key=%s for update of s""",
        (choice.choice_set_key,),
    ).fetchone()
    if current is None or current[1] != choice.expected_choice_head_id or (
            current[2], current[3]) != (choice.vendor_id, choice.product_id):
        raise OfferImportError("PPL_STALE_HEAD")
    if choice.choice_set_disposition == "EXISTING":
        stored_choice = conn.execute(
            """select title,objective,target_window_start,target_window_end,
                      decision_deadline,choice_set_budget_amount,
                      downside_limit_amount,experimental_allowed,
                      target_audience_description,source_ref,confirmation_reason
                 from biz.ppl_choice_set_revisions where id=%s for share""",
            (current[1],),
        ).fetchone()
        def instant(value: str | None):
            return None if value is None else datetime.fromisoformat(
                value.replace("Z", "+00:00"))
        def amount(value: str | None):
            return None if value is None else Decimal(value)
        expected_choice = (
            choice.title,choice.objective,instant(choice.target_window_start),
            instant(choice.target_window_end),instant(choice.decision_deadline),
            amount(choice.choice_set_budget_amount),amount(choice.downside_limit_amount),
            choice.experimental_allowed,choice.target_audience_description,
            choice.choice_source_ref,choice.choice_confirmation_reason,
        )
        if stored_choice != expected_choice:
            raise OfferImportError("PPL_IMPORT_REFERENCE_CHANGED")
        stored_targets = conn.execute(
            """select client_ref,id,slot_id,window_label,weight,
                      primary_target,commission_model_assumption,source_ref,
                      confirmation_reason
                 from biz.ppl_choice_set_targets
                where choice_set_revision_id=%s order by client_ref""", (current[1],),
        ).fetchall()
        expected_targets = [
            (t.client_ref,t.slot_id,t.window_label,
             None if t.weight is None else Decimal(t.weight),t.primary_target,
             t.commission_model_assumption,t.source_ref,t.confirmation_reason)
            for t in sorted(choice.targets,key=lambda value:value.client_ref)
        ]
        if [(r[0],*r[2:]) for r in stored_targets] != expected_targets:
            raise OfferImportError("PPL_IMPORT_REFERENCE_CHANGED")
        return {
            "choice_set_id": current[0], "choice_set_revision_id": current[1],
            "target_ids": [{"client_ref": key, "target_id": value}
                           for key, value, *_ in stored_targets],
        }
    body = _choice_body(choice, current[0], current[1])
    _domain_value(lambda: conn.execute(
        "select app.validate_ppl_choice_body(%s::jsonb,true)",
        (_json(body),)))
    return _domain_value(lambda: conn.execute(
        "select biz._record_ppl_choice_set_revision(%s::jsonb,%s,%s,false)",
        (_json(body), current[1], actor)))


def _offer_body(option: NormalizedOption, choice_set_id: int,
                option_id: int | None, offer_revision_id: int | None,
                target_ids: dict[str, int], source_sha256: str) -> dict[str, Any]:
    deliverable_ids = {d.client_ref for d in option.deliverables}
    constraints = []
    for fact in option.constraints:
        constraints.append({
            "constraint_code": fact.constraint_code, "value": fact.value,
            "scope_type": fact.scope_type,
            "target_id": None if fact.target_client_ref is None
                         else target_ids[fact.target_client_ref],
            "deliverable_client_ref": fact.deliverable_client_ref,
            "source_ref": fact.source_ref,
            "confirmation_reason": fact.confirmation_reason,
        })
    return {
        "mode": option.offer_disposition.lower(), "choice_set_id": choice_set_id,
        "option_id": option_id, "offer_revision_id": offer_revision_id,
        "option_key": option.option_key, "quote_expiry": option.offer_expiry,
        "source_quoted_amount": option.source_quoted_amount,
        "quoted_base_amount": option.quoted_base_amount,
        "quote_vat_basis": option.quote_vat_basis,
        "quoted_vat_amount": option.quoted_vat_amount,
        "nonrecoverable_vat_amount": option.nonrecoverable_vat_amount,
        "agency_fee": option.agency_fee, "production_cost": option.production_cost,
        "other_cost": option.other_cost, "currency": option.currency,
        "state": "confirmed", "source_document_sha256": source_sha256,
        "source_ref": option.option_source_ref,
        "revision_reason": option.offer_revision_reason,
        "deliverables": [{
            "client_ref": d.client_ref, "channel_id": d.channel_id,
            "program": {
                "mode": d.program_resolution.lower(), "program_id": d.program_id,
                "raw_title": d.program_title_raw if d.program_id is None else None,
                "reason": d.program_resolution_reason,
            },
            "proposed_air_start": d.proposed_air_start,
            "proposed_air_end": d.proposed_air_end,
            "placement_mode": d.placement_mode,
            "integration_level": d.integration_level,
            "duration_seconds": d.duration_seconds, "exposure_count": d.exposure_count,
            "product_used_by_cast": d.product_used_by_cast,
            "brand_name_spoken": d.brand_name_spoken,
            "close_up_guaranteed": d.close_up_guaranteed,
            "category_exclusivity": d.category_exclusivity,
            "replay_included": d.replay_included, "ott_included": d.ott_included,
            "online_clip_included": d.online_clip_included,
            "clip_usage_rights": d.clip_usage_rights,
            "make_good_terms": d.make_good_terms,
            "cancellation_terms": d.cancellation_terms,
            "guarantee_text": d.guarantee_text, "notes": d.notes,
        } for d in option.deliverables],
        "constraint_facts": constraints,
    }


def _apply_offer(conn, option: NormalizedOption, choice_set_id: int,
                 target_ids: dict[str, int], actor: str, source_sha256: str):
    option_id = offer_head = None
    if option.offer_disposition == "REVISE":
        current = conn.execute(
            """select o.id,h.id from biz.ppl_offer_options o
                 join biz.ppl_offer_heads h on h.option_id=o.id
                where o.choice_set_id=%s and o.option_key=%s for update of o""",
            (choice_set_id, option.option_key),
        ).fetchone()
        if current is None or current[1] != option.expected_offer_head_id:
            raise OfferImportError("PPL_STALE_HEAD")
        option_id, offer_head = current
    body = _offer_body(option, choice_set_id, option_id, offer_head,
                       target_ids, source_sha256)
    _domain_value(lambda: conn.execute(
        "select app.validate_ppl_offer_body(%s::jsonb)",
        (_json(body),)))
    return _domain_value(lambda: conn.execute(
        "select biz._record_ppl_offer_revision(%s::jsonb,%s,%s)",
        (_json(body), offer_head, actor)))


def _apply_scenario(conn, option: NormalizedOption, choice_revision_id: int,
                    offer_revision_id: int, target_ids: dict[str, int],
                    manifest: ReferenceManifest, actor: str):
    rule_ids = {rule["rule_key"]: rule["id"] for rule in manifest.formula_rules}
    body = {
        "choice_set_revision_id": choice_revision_id,
        "offer_revision_id": offer_revision_id,
        "formula_version_id": manifest.formula_version_id,
        "scenario_mode": option.scenario.scenario_mode,
        "uncertainty_rationale": option.scenario.uncertainty_rationale,
        "baselines": [{
            "client_ref": baseline.client_ref,
            "target_id": None if baseline.target_client_ref is None
                         else target_ids[baseline.target_client_ref],
            "formula_rule_id": None if baseline.formula_rule_key is None
                               else rule_ids[baseline.formula_rule_key],
            "counterfactual_method": baseline.counterfactual_method,
            "metric_code": baseline.metric_code, "unit_code": baseline.unit_code,
            "source_ref": baseline.source_ref,
            "assumption_rationale": baseline.assumption_rationale,
        } for baseline in option.scenario.baselines],
        "values": [dataclasses.asdict(value) for value in option.scenario.values],
        "confirmation_reason": option.scenario.confirmation_reason,
    }
    return _domain_value(lambda: conn.execute(
        "select decision._record_ppl_manual_scenarios(%s::jsonb,%s,%s)",
        (_json(body), offer_revision_id, actor)))


def _evidence(conn, kind: str, payload: dict[str, Any]) -> int:
    return conn.execute(
        "insert into trust.evidence(kind,payload,content_sha256) "
        "values(%s,%s::jsonb,'') returning id",
        (kind, _json(payload)),
    ).fetchone()[0]


def load_approved(conn, bundle: ApprovalBundle, approval_id: int,
                  manifest: ReferenceManifest) -> LoadReport:
    with conn.transaction():
        conn.execute("select app.ppl_reference_snapshot_lock()")
        current_source = _read_bounded(
            bundle.parsed.source_path, MAX_SOURCE_BYTES, "PPL_IMPORT_SOURCE_IO")
        if current_source != bundle.parsed.source_bytes or \
                hashlib.sha256(current_source).hexdigest() != bundle.parsed.source_sha256:
            raise OfferImportError("PPL_IMPORT_HASH_MISMATCH")
        current_review = _read_bounded(
            bundle.review_path, MAX_REVIEW_BYTES, "PPL_IMPORT_REVIEW_IO")
        if current_review != bundle.review_bytes or \
                hashlib.sha256(bundle.review_bytes).hexdigest() != bundle.normalized_review_sha256:
            raise OfferImportError("PPL_IMPORT_HASH_MISMATCH")
        if hashlib.sha256(canonical_bytes(bundle.parsed)).hexdigest() != bundle.normalized_payload_sha256:
            raise OfferImportError("PPL_IMPORT_HASH_MISMATCH")
        identity = _identity(bundle)
        conn.execute(
            "select pg_advisory_xact_lock(hashtextextended(%s,0))",
            ("ppl-offer-import:" + bundle.parsed.source_sha256,),
        )
        actor, approved_at = _verify_approval(conn, approval_id, bundle)
        existing = conn.execute(
            """select payload->>'import_identity',payload->>'normalized_review_sha256',
                      payload->>'normalized_payload_sha256',
                      payload->>'reference_manifest_sha256'
                 from trust.evidence
                where kind='ppl_offer_import_root'
                  and payload->>'source_sha256'=%s order by id desc limit 1""",
            (bundle.parsed.source_sha256,),
        ).fetchone()
        if existing is not None:
            code = ("PPL_IMPORT_ALREADY_APPLIED" if existing == (
                identity,bundle.normalized_review_sha256,
                bundle.normalized_payload_sha256,
                bundle.parsed.reference_manifest_sha256) else
                "PPL_IMPORT_HASH_MISMATCH")
            raise OfferImportError(code)
        _verify_references(conn, bundle, manifest)

        choice_ids: list[int] = []
        choice_revision_ids: list[int] = []
        option_ids: list[int] = []
        offer_revision_ids: list[int] = []
        scenario_ids: list[int] = []
        details: list[dict[str, Any]] = []
        signed_warning_keys = sorted(
            (row.choice_set_key,row.option_key,row.deliverable_source_ref,
             row.field_path,row.warning_codes)
            for row in bundle.review_rows if row.row_kind == "ANOMALY")
        expected_warning_keys: list[tuple[str,str,str,str,str]] = []
        signed_warning_items: list[dict[str, Any]] = []
        for choice in bundle.parsed.choice_sets:
            for option in choice.options:
                for index, deliverable in enumerate(option.deliverables):
                    if deliverable.program_resolution.lower() != "keep_raw":
                        continue
                    expected_warning_keys.append((
                        choice.choice_set_key,option.option_key,
                        deliverable.source_ref,"/program",
                        "PPL_WARNING_KEEP_RAW_PROGRAM",
                    ))
                    signed_warning_items.append({
                        "code":"PPL_WARNING_KEEP_RAW_PROGRAM",
                        "field":f"/body/deliverables/{index}/program",
                        "message_ko":"프로그램 원문을 유지했습니다.",
                    })
        if signed_warning_keys != sorted(expected_warning_keys):
            raise OfferImportError("PPL_IMPORT_WARNING_MISMATCH")
        returned_warnings: list[dict[str, Any]] = []
        for choice in bundle.parsed.choice_sets:
            choice_result = _apply_choice(conn, choice, actor)
            choice_id = choice_result["choice_set_id"]
            choice_revision_id = choice_result["choice_set_revision_id"]
            target_ids = {row["client_ref"]: row["target_id"]
                          for row in choice_result["target_ids"]}
            choice_ids.append(choice_id); choice_revision_ids.append(choice_revision_id)
            for option in choice.options:
                offer_result = _apply_offer(
                    conn, option, choice_id, target_ids, actor,
                    bundle.parsed.source_sha256,
                )
                data = offer_result["data"]
                warnings = offer_result["warnings"]
                if not isinstance(warnings,list) or any(
                        not isinstance(item,dict) or set(item) != {"code","field","message_ko"}
                        for item in warnings):
                    raise OfferImportError("PPL_IMPORT_WARNING_MISMATCH")
                returned_warnings.extend(warnings)
                scenario = _apply_scenario(
                    conn, option, choice_revision_id, data["offer_revision_id"],
                    target_ids, manifest, actor,
                )
                option_ids.append(data["option_id"])
                offer_revision_ids.append(data["offer_revision_id"])
                scenario_ids.append(scenario["scenario_set_id"])
                details.append({
                    "choice_set_id": choice_id,
                    "choice_set_revision_id": choice_revision_id,
                    "target_ids": choice_result["target_ids"],
                    "option_id": data["option_id"],
                    "offer_revision_id": data["offer_revision_id"],
                    "deliverable_ids": data["deliverable_ids"],
                    "constraint_fact_ids": data["constraint_fact_ids"],
                    "scenario_set_id": scenario["scenario_set_id"],
                    "baseline_ids": scenario["baseline_ids"],
                    "scenario_value_ids": scenario["scenario_value_ids"],
                })

        returned_warnings.sort(key=lambda item: (
            item["code"],item["field"] or "",item["message_ko"]))
        signed_warning_items.sort(key=lambda item: (
            item["code"],item["field"] or "",item["message_ko"]))
        if returned_warnings != signed_warning_items:
            raise OfferImportError("PPL_IMPORT_WARNING_MISMATCH")

        common = {
            "import_identity": identity, "import_contract_version": IMPORT_CONTRACT,
            "source_sha256": bundle.parsed.source_sha256,
            "normalized_review_sha256": bundle.normalized_review_sha256,
            "normalized_payload_sha256": bundle.normalized_payload_sha256,
            "normalized_hash_contract": HASH_CONTRACT,
            "reference_manifest_sha256": manifest.payload_sha256,
            "safe_basename": bundle.parsed.safe_basename,
            "approval_id": approval_id,
            "approved_at": approved_at.isoformat(),
            "domain_warnings": returned_warnings,
        }
        root_id = _evidence(conn, "ppl_offer_import_root", {
            **common, "accepted_option_count": bundle.accepted_option_count,
            "accepted_deliverable_count": bundle.accepted_deliverable_count,
            "warning_count": bundle.warning_count, "rejected_count": 0,
        })
        review_id = _evidence(conn, "ppl_offer_import_review", {
            **common, "review_rows": [dataclasses.asdict(row)
                                       for row in bundle.review_rows],
        })
        report_id = _evidence(conn, "ppl_offer_import_report", {
            **common, "inserted": details,
            "evaluation_status": "not_sealed",
            "next_operation": "seal_ppl_offer_evaluation",
        })
        return LoadReport(
            identity, tuple(choice_ids), tuple(choice_revision_ids),
            tuple(option_ids), tuple(offer_revision_ids), tuple(scenario_ids),
            (root_id, review_id, report_id),
        )


def execute_load(source_path: Path, review_path: Path, manifest_path: Path,
                 approval_id: int, dsn: str) -> LoadReport:
    manifest = read_reference_manifest(manifest_path)
    bundle = consume_review(source_path, review_path, manifest)
    try:
        with psycopg.connect(dsn, autocommit=True) as conn:
            return load_approved(conn, bundle, approval_id, manifest)
    except OfferImportError:
        raise
    except psycopg.Error:
        raise OfferImportError("PPL_IMPORT_DATABASE") from None
```

The loader calls the Task-2 revision helpers and Task-3 scenario helper only.
It deliberately does **not** seal an evaluation; the later owner action invokes
the Postgres sealing RPC after reviewing the imported facts. Python never
calculates or duplicates formula/action/budget behavior. File-contract enums
remain `CANONICAL|KEEP_RAW` in the signed normalized artifact; only the domain
command body normalizes them to `canonical|keep_raw`. Warning parity is checked
against the normalized `keep_raw` mode and the exact signed anomaly-key set
before any domain write is accepted. The structural source-order test and the
three-lane import/seal/public-writer test are required future-writer audits:
adding any database read, row lock, advisory lock, or writer before the global
barrier fails review even if the happy-path import remains green.

## Step 6: Verify and commit once

This step exists only after both owner receipts over the same status/digest/ref
make the capability report `initial_format_status=manual_csv_xlsx`
(`manual_plus_files`). If those receipts instead make the capability report
`initial_format_status=manual_only`, record `SKIPPED-NOT-APPLICABLE` in the
Task-0/Task-6 ledgers, run no Task-4 test or commit command, and stop. Any
one-owner, mismatched, or `owner_ruling_required` state remains blocked.

```bash
scripts/import_test.sh
scripts/db_test.sh
/Users/hyungkoookkim/evidence-ledger/.venv/bin/python -m pytest \
  tests/unit/test_approve_ppl_offer_import.py -q
/Users/hyungkoookkim/evidence-ledger/.venv/bin/python -m pytest \
  import/tests/test_ppl_offer_import.py -q -k \
  'loader_global_reference_lock or import_seal_and_public_writer'
/Users/hyungkoookkim/evidence-ledger/.venv/bin/python scripts/ci_smoke.py
env -u GIT_INDEX_FILE git status --short
env -u GIT_INDEX_FILE git diff --check
```

- [ ] Confirm generated source/review files are ignored and absent; scan tracked
  files for workbook names, absolute paths, credentials, real figures, and
  formulas. Obtain independent parser, transaction, actor, R-DATA, and evidence
  reviews.
- [ ] Document propose/approve/load/recovery in `OPERATIONS.md` without real
  paths/values.
- [ ] Stage exactly named paths and create one commit:

```bash
env -u GIT_INDEX_FILE git add import/ppl_offers \
  scripts/approve_ppl_offer_import.py tests/unit/test_approve_ppl_offer_import.py \
  import/tests/make_ppl_offer_fixture.py import/tests/test_ppl_offer_parse.py \
  import/tests/test_ppl_offer_review.py import/tests/test_ppl_offer_import.py \
  import/tests/test_ppl_offer_cli.py \
  supabase/migrations/20260717000700_ppl_offer_import_evidence.sql OPERATIONS.md
env -u GIT_INDEX_FILE git commit -m "feat(import): add signed PPL offer file lane"
```

Stop after commit; do not load real data, push/merge, or start Task 5.
