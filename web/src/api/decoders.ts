import { EXPECTED_ERROR_MESSAGES, PplExpectedError, WireContractError, type PplErrorCode } from "./errors";
import { arrayOf, bool, exactObject, failWire, isRecord, jsonPointer, literal, nullable, oneOf, sortedUnique, stringValue, type Decoder } from "./strict";
import { boundedInteger, canonicalDate, canonicalDecimal, canonicalUuid, keyString, krwMoney, nonnegativeDecimal, nonnegativeInteger, positiveId, sha256, text, utcTimestamp } from "../domain/primitives";
import { PPL_COMMAND_OPERATIONS, SELLING_WORKFLOW_PPL_OPERATIONS, type PplCommandOperation, type PplReadRpcName, type PplWarning } from "../domain/ppl-wire";
import { SELLING_PACKAGE_COMMAND_OPERATIONS, type SellingPackageCommandOperation, type SellingPackageReadRpcName } from "../domain/selling-package-wire";

const warningCodes = ["PPL_WARNING_KEEP_RAW_PROGRAM", "PPL_WARNING_MISSING_OPTIONAL_TERM", "PPL_WARNING_POLICY_INACTIVE", "PPL_WARNING_STALE_DISPLAY_ONLY", "PPL_WARNING_UNSUPPORTED_OBJECTIVE"] as const;
const packageWarningCodes = [...warningCodes, "SP_WARNING_MISSING_OPTIONAL_HS_TERM", "SP_WARNING_HISTORICAL_SHADOW_ONLY"] as const;
const reasonCodes = ["policy_inactive", "unsupported_objective", "offer_expired", "offer_withdrawn", "hard_constraint_failed", "hard_constraint_unknown", "missing_critical_term", "invalid_vat", "invalid_scenario", "mixed_denominators", "denominator_unavailable", "choice_budget_exceeded", "monthly_budget_exceeded", "experimental_budget_unavailable", "experimental_budget_exceeded", "downside_cap_exceeded", "quote_above_ceiling", "manual_buy_disabled", "no_quote_curable_path", "calculation_available"] as const;
const packageReasonCodes = [...reasonCodes, "hs_offer_draft", "hs_commission_unmapped", "hs_ppl_timing_incompatible", "no_ppl_baseline", "historical_shadow_only"] as const;
const missingCodes = ["missing_active_formula", "missing_active_risk_policy", "missing_offer_amount", "missing_vat_basis", "missing_non_quote_cost", "missing_target", "missing_deliverable", "missing_constraint", "missing_formula_rule", "missing_scenario", "missing_baseline", "missing_metric_unit", "missing_owner_confirmation", "missing_denominator", "missing_budget_ruling", "missing_action_ruling"] as const;
const packageMissingCodes = [...missingCodes, "missing_sale_price", "missing_unit_or_set_cost", "missing_available_units", "missing_hs_commission_mapping", "missing_hs_fee", "missing_hs_settlement_terms", "missing_hs_returns_terms", "missing_hs_cancellation_terms", "missing_hs_make_good_terms", "missing_hs_inventory_terms", "missing_hs_source", "missing_ppl_timing", "missing_package_scenario"] as const;
const commissionModels = ["정률", "반특", "완특", "직매입", "반반특", "정액"] as const;
const actions = ["BUY", "NEGOTIATE", "TEST", "SKIP", "NEEDS_INFO"] as const;
const ownerActions = ["accept_buy", "accept_test", "negotiate", "decline", "request_info", "override"] as const;
const lifecycle = ["opened", "revised", "evaluating", "negotiating", "awaiting_info", "declined", "booked", "expired", "cancelled", "reopened"] as const;
const offerStates = ["draft", "confirmed", "withdrawn", "expired"] as const;
const cursor: Decoder<string> = (value) => text(value, 8192);
const nullableId = nullable(positiveId);
const nullableText500 = nullable((value) => text(value, 500));
const nullableText1000 = nullable((value) => text(value, 1000));
const nullableUtc = nullable(utcTimestamp);
const nullableDecimal = nullable(canonicalDecimal);
const nullableNonnegativeDecimal = nullable(nonnegativeDecimal);
const nullableSha = nullable(sha256);
const nullableCursor = nullable(cursor);

function hasUniqueKeys<T>(items: T[], key: (item: T) => string): boolean {
  const values = items.map(key);
  return new Set(values).size === values.length;
}

function hasSortedUniqueClientRefs<T extends { client_ref: string }>(items: T[]): boolean {
  return items.every((item, index) => {
    const previous = items[index - 1];
    return index === 0 || (previous !== undefined && previous.client_ref < item.client_ref);
  });
}

function bindPageLimit<T extends { data: { items: unknown[] } }>(decoded: T, requestContext?: { limit: number }): T {
  if (requestContext && decoded.data.items.length > requestContext.limit) failWire();
  return decoded;
}

function equalNullableDecimals(left: string | null, right: string | null): boolean {
  return left === null || right === null ? left === right : compareCanonicalDecimals(left, right) === 0;
}

function scaledUnitWeight(value: string): bigint {
  if (/^1(?:\.0+)?$/.test(value)) return 100_000_000n;
  const fraction = value.startsWith("0.") ? value.slice(2) : "";
  return BigInt(fraction.padEnd(8, "0"));
}

function compareCanonicalDecimals(left: string, right: string): number {
  const leftNegative = left.startsWith("-");
  const rightNegative = right.startsWith("-");
  if (leftNegative !== rightNegative) return leftNegative ? -1 : 1;
  const [leftInteger = "0", leftFraction = ""] = (leftNegative ? left.slice(1) : left).split(".");
  const [rightInteger = "0", rightFraction = ""] = (rightNegative ? right.slice(1) : right).split(".");
  const sign = leftNegative ? -1 : 1;
  if (leftInteger.length !== rightInteger.length) return leftInteger.length < rightInteger.length ? -sign : sign;
  if (leftInteger !== rightInteger) return leftInteger < rightInteger ? -sign : sign;
  const width = Math.max(leftFraction.length, rightFraction.length);
  const leftPadded = leftFraction.padEnd(width, "0");
  const rightPadded = rightFraction.padEnd(width, "0");
  if (leftPadded === rightPadded) return 0;
  return leftPadded < rightPadded ? -sign : sign;
}

const warning = (codes: readonly string[]) => exactObject({
  code: oneOf(codes),
  field: nullable(jsonPointer),
  message_ko: (value: unknown) => text(value, 500),
});

function sortedWarnings(codes: readonly string[]): Decoder<PplWarning[]> {
  const decode = arrayOf(warning(codes), 0, 50);
  return (value) => {
    const items = decode(value);
    const sorted = [...items].sort((left, right) => left.code.localeCompare(right.code) || String(left.field ?? "").localeCompare(String(right.field ?? "")) || left.message_ko.localeCompare(right.message_ko));
    if (JSON.stringify(items) !== JSON.stringify(sorted)) failWire();
    return items as PplWarning[];
  };
}

function readEnvelope<T>(data: Decoder<T>, packageMode = false): Decoder<{ schema_version: 1; data: T; warnings: PplWarning[] }> {
  return exactObject({ schema_version: literal(1), data, warnings: sortedWarnings(packageMode ? packageWarningCodes : warningCodes) });
}

function commandEnvelope(data: Decoder<unknown>, replayed: Decoder<boolean> = bool, packageMode = false) {
  return exactObject({ schema_version: literal(1), request_id: canonicalUuid, replayed, data, warnings: sortedWarnings(packageMode ? packageWarningCodes : warningCodes) });
}

const pageBase = { snapshot_at: utcTimestamp, items: arrayOf((value: unknown) => value), next_cursor: nullableCursor };
const pagedRequestBase = { schema_version: literal(1), limit: (value: unknown) => boundedInteger(value, 1, 50), after: nullableCursor };

const missingField = (codes: readonly string[]) => exactObject({ code: oneOf(codes), path: jsonPointer, scope_id: nullableId });

function sortedMissing(codes: readonly string[]) {
  return (value: unknown) => {
    const items = arrayOf(missingField(codes), 0, 1000)(value);
    const keys = items.map((item) => `${item.code}\0${item.path}\0${item.scope_id ?? 0}`);
    if (keys.some((key, index) => index > 0 && (keys[index - 1] ?? "") >= key)) failWire();
    return items;
  };
}

const capabilitiesShape = exactObject({
  contract_version: literal("ppl-offer-api-v1"), feature_status: oneOf(["infrastructure_only", "policy_inactive", "active"] as const),
  member_state: oneOf(["owner", "viewer", "nonmember", "revoked"] as const), can_read: bool, can_mutate: bool, can_approve_policy: bool,
  active_formula_version_id: nullableId, active_risk_policy_id: nullableId, active_policy_activation_id: nullableId,
  initial_format_status: oneOf(["owner_ruling_required", "manual_only", "manual_csv_xlsx"] as const),
});
const capabilities = (value: unknown) => {
  const decoded = capabilitiesShape(value);
  if (["nonmember", "revoked"].includes(decoded.member_state)) {
    if (decoded.can_read || decoded.can_mutate || decoded.can_approve_policy || decoded.active_formula_version_id !== null || decoded.active_risk_policy_id !== null || decoded.active_policy_activation_id !== null) failWire();
  }
  if (decoded.member_state !== "owner" && (decoded.can_mutate || decoded.can_approve_policy)) failWire();
  if ((decoded.can_mutate || decoded.can_approve_policy) && decoded.feature_status === "infrastructure_only") failWire();
  if (decoded.active_policy_activation_id !== null && (decoded.active_formula_version_id === null || decoded.active_risk_policy_id === null)) failWire();
  return decoded;
};

const referenceItem = exactObject({ id: positiveId, revision_id: nullableId, key: nullable(stringValue), label_ko: (value: unknown) => text(value, 120), channel_id: nullableId, product_id: nullableId, slot_at: nullableUtc, commission_model: nullable(oneOf(commissionModels)) });
const referenceDataShape = exactObject({ kind: oneOf(["product", "eligible_slot", "vendor", "channel", "tv_show"] as const), snapshot_at: utcTimestamp, items: arrayOf(referenceItem, 0, 50), next_cursor: nullableCursor });
const referenceData = (value: unknown) => {
  const decoded = referenceDataShape(value);
  for (const item of decoded.items) {
    if (decoded.kind === "vendor") {
      if (item.revision_id === null || item.key === null || item.channel_id !== null || item.product_id !== null || item.slot_at !== null || item.commission_model !== null) failWire();
      keyString(item.key);
    } else if (decoded.kind === "eligible_slot") {
      if (item.revision_id !== null || item.key !== null || item.channel_id === null || item.product_id === null || item.slot_at === null || item.commission_model === null) failWire();
    } else if (decoded.kind === "channel") {
      if (item.revision_id !== null || item.key === null || item.channel_id !== null || item.product_id !== null || item.slot_at !== null || item.commission_model !== null) failWire();
    } else if (decoded.kind === "tv_show") {
      if (item.revision_id !== null || item.key !== null || item.product_id !== null || item.slot_at !== null || item.commission_model !== null) failWire();
    } else if (item.revision_id !== null || item.key !== null || item.channel_id !== null || item.product_id !== null || item.slot_at !== null || item.commission_model !== null) failWire();
  }
  return decoded;
};
const scenarioItemShape = exactObject({ target_id: nullableId, slot_id: nullableId, rule_id: positiveId, commission_model: nullable(oneOf(commissionModels)), formula_kind: oneOf(["linear_rate", "per_settled_unit", "direct_campaign_contribution"] as const), metric_code: keyString, unit_code: keyString, scale: (value: unknown) => boundedInteger(value, 0, 12), rounding_mode: oneOf(["half_up", "half_even", "truncate"] as const), rounding_point: oneOf(["per_line", "final_only"] as const), input_allowed: bool, blocked_reason_code: nullable(oneOf(reasonCodes)) });
const scenarioItem = (value: unknown) => {
  const decoded = scenarioItemShape(value);
  if (decoded.input_allowed !== (decoded.blocked_reason_code === null)) failWire();
  return decoded;
};
const scenarioRequirements = (value: unknown) => {
  const decoded = exactObject({ feature_status: oneOf(["infrastructure_only", "policy_inactive", "active"] as const), formula_version_id: nullableId, formula_label: nullable(keyString), scenario_mode: nullable(oneOf(["target_lines", "direct_campaign_contribution"] as const)), counterfactual_method: nullable(oneOf(["owner_manual_without_ppl", "matched_internal", "pre_post_window", "other_owner_approved"] as const)), scenario_input_scale: nullable((entry: unknown) => boundedInteger(entry, 0, 12)), snapshot_at: utcTimestamp, items: arrayOf(scenarioItem, 0, 50), next_cursor: nullableCursor })(value);
  const activeValues = [decoded.formula_version_id, decoded.formula_label, decoded.scenario_mode, decoded.counterfactual_method, decoded.scenario_input_scale];
  const allPresent = activeValues.every((entry) => entry !== null);
  const allNull = activeValues.every((entry) => entry === null);
  if (decoded.feature_status === "active" ? !allPresent : !allNull) failWire();
  if (decoded.feature_status !== "active" && decoded.items.length !== 0) failWire();
  return decoded;
};

const cardItem = exactObject({ choice_set_id: positiveId, choice_set_revision_id: positiveId, choice_set_key: keyString, title: (value: unknown) => text(value, 120), vendor_id: positiveId, vendor_revision_id: positiveId, vendor_name_ko: (value: unknown) => text(value, 120), product_id: positiveId, product_name_ko: (value: unknown) => text(value, 120), objective: oneOf(["direct_sales", "brand_awareness", "hybrid"] as const), lifecycle_status: oneOf(lifecycle), option_count: (value: unknown) => boundedInteger(value, 0, 50), latest_batch_id: nullableId, latest_manual_policy_action: nullable(oneOf(actions)), latest_owner_action: nullable(oneOf(ownerActions)), decision_deadline: nullableUtc, created_at: utcTimestamp });
const booking = exactObject({ booking_id: positiveId, booking_mode: oneOf(["full", "pilot"] as const), created_at: utcTimestamp });
const ownerDecisionShape = exactObject({ owner_decision_id: positiveId, owner_action: oneOf(ownerActions), reason: (value: unknown) => text(value, 1000), created_at: utcTimestamp, booking: nullable(booking) });
const ownerDecision = (value: unknown) => {
  const decoded = ownerDecisionShape(value);
  if (decoded.booking !== null && decoded.owner_action !== "accept_buy" && decoded.owner_action !== "accept_test") failWire();
  return decoded;
};
const comparisonItem = (value: unknown) => {
  const decoded = exactObject({ offer_evaluation_id: positiveId, option_id: positiveId, option_key: keyString, offer_revision_id: positiveId, scenario_set_id: nullableId, quoted_base_amount: nullableDecimal, nonrecoverable_vat_amount: nullableDecimal, agency_fee: nullableDecimal, production_cost: nullableDecimal, other_cost: nullableDecimal, all_in_cost: nullableDecimal, downside_contribution: nullableDecimal, base_contribution: nullableDecimal, upside_contribution: nullableDecimal, downside_profit: nullableDecimal, base_profit: nullableDecimal, upside_profit: nullableDecimal, downside_loss: nullableDecimal, required_contribution_to_break_even: nullableDecimal, break_even_incremental_settled_sales: nullableDecimal, break_even_incremental_settled_units: nullableDecimal, scenario_based_quote_ceiling: nullableDecimal, manual_policy_action: oneOf(actions), reason_codes: sortedUnique(oneOf(reasonCodes), 0, 100), missing_fields: sortedMissing(missingCodes), probability_of_profit: literal(null), quantile_low: literal(null), quantile_high: literal(null), created_at: utcTimestamp })(value);
  const missingScenario = decoded.missing_fields.some((item) => item.code === "missing_scenario");
  if ((decoded.scenario_set_id === null) !== (decoded.manual_policy_action === "NEEDS_INFO" && missingScenario)) failWire();
  return decoded;
};
const comparisonData = exactObject({ evaluation_batch_id: positiveId, choice_set_id: positiveId, choice_set_revision_id: positiveId, formula_version_id: positiveId, risk_policy_id: positiveId, policy_activation_id: positiveId, decision_cutoff_at: utcTimestamp, snapshot_sha256: sha256, snapshot_hash_contract: literal("pg-jsonb-text-v1"), evidence_mode: literal("manual_scenarios"), stale: bool, owner_decision: nullable(ownerDecision), snapshot_at: utcTimestamp, items: arrayOf(comparisonItem, 0, 50), next_cursor: nullableCursor });

const evidenceKinds = ["vendor_revision", "choice_set_revision", "offer_revision", "target", "deliverable", "constraint", "formula_rule", "risk_policy", "scenario_baseline", "scenario_value", "booking_spend", "trust_evidence"] as const;
const evidenceItem = exactObject({ id: positiveId, kind: oneOf(evidenceKinds), revision_id: nullableId, scope_id: nullableId, code: nullable(stringValue), value_text: nullable(stringValue), source_ref: nullableText500, confirmed_by_member: bool, confirmed_at: nullableUtc, content_sha256: nullableSha, chain_hash: nullableSha, created_at: utcTimestamp });
const evidenceDataShape = exactObject({ evaluation_batch_id: positiveId, section: oneOf(["input_bindings", "constraints", "scenarios", "ledger"] as const), snapshot_at: utcTimestamp, items: arrayOf(evidenceItem, 0, 50), next_cursor: nullableCursor });
const evidenceData = (value: unknown) => {
  const decoded = evidenceDataShape(value);
  const sectionKinds = {
    input_bindings: new Set<string>(["vendor_revision", "choice_set_revision", "offer_revision", "target", "deliverable"]),
    constraints: new Set<string>(["constraint"]),
    scenarios: new Set<string>(["formula_rule", "risk_policy", "scenario_baseline", "scenario_value"]),
    ledger: new Set<string>(["booking_spend", "trust_evidence"]),
  } as const;
  const revisionKinds = new Set(["vendor_revision", "choice_set_revision", "offer_revision"]);
  const codeNullKinds = new Set(["vendor_revision", "choice_set_revision", "offer_revision", "target", "deliverable"]);
  const digestKinds = new Set(["booking_spend", "trust_evidence"]);
  for (const item of decoded.items) {
    if (!sectionKinds[decoded.section].has(item.kind)) failWire();
    if (revisionKinds.has(item.kind) !== (item.revision_id !== null)) failWire();
    if (item.kind !== "trust_evidence" && item.scope_id === null) failWire();
    if (codeNullKinds.has(item.kind) !== (item.code === null)) failWire();
    if (item.confirmed_by_member !== (item.confirmed_at !== null)) failWire();
    const bothDigestsPresent = item.content_sha256 !== null && item.chain_hash !== null;
    const bothDigestsNull = item.content_sha256 === null && item.chain_hash === null;
    if (digestKinds.has(item.kind) ? !bothDigestsPresent : !bothDigestsNull) failWire();
  }
  return decoded;
};
const historyItem = exactObject({ id: positiveId, revision_no: nullable((value: unknown) => boundedInteger(value, 1, Number.MAX_SAFE_INTEGER)), supersedes_id: nullableId, reason: (value: unknown) => text(value, 1000), state: stringValue, source_ref: nullableText500, snapshot_sha256: nullableSha, created_at: utcTimestamp, created_by_member: bool });
const historyDataShape = exactObject({ entity_type: oneOf(["vendor", "choice_set", "offer", "scenario", "evaluation", "owner_decision", "booking"] as const), entity_id: positiveId, snapshot_at: utcTimestamp, items: arrayOf(historyItem, 0, 50), next_cursor: nullableCursor });
const historyData = (value: unknown) => {
  const decoded = historyDataShape(value);
  const states = {
    vendor: new Set<string>(["active", "inactive"]), choice_set: new Set<string>(lifecycle), offer: new Set<string>(offerStates), scenario: new Set<string>(["confirmed"]),
    evaluation: new Set<string>(["sealed", "stale"]), owner_decision: new Set<string>(ownerActions), booking: new Set<string>(["booked"]),
  } as const;
  const revisioned = new Set(["vendor", "choice_set", "offer", "scenario"]);
  for (const item of decoded.items) {
    if (!states[decoded.entity_type].has(item.state)) failWire();
    if (revisioned.has(decoded.entity_type) !== (item.revision_no !== null)) failWire();
    if (!revisioned.has(decoded.entity_type) && item.supersedes_id !== null) failWire();
    if ((decoded.entity_type === "evaluation") !== (item.snapshot_sha256 !== null)) failWire();
  }
  return decoded;
};

const referenceRequest = (value: unknown) => {
  const decoded = exactObject({ kind: oneOf(["product", "eligible_slot", "vendor", "channel", "tv_show"] as const), filters: exactObject({ query: nullable((entry: unknown) => text(entry, 100)), channel_id: nullableId }), ...pagedRequestBase })(value);
  if (decoded.filters.channel_id !== null && decoded.kind !== "eligible_slot" && decoded.kind !== "tv_show") failWire();
  return decoded;
};

const pplReadRequestDecoders: Partial<Record<PplReadRpcName, Decoder<unknown>>> = {
  get_ppl_command_result: exactObject({ schema_version: literal(1), operation: oneOf(PPL_COMMAND_OPERATIONS), request_id: canonicalUuid }),
  list_ppl_reference_data: referenceRequest,
  get_ppl_scenario_requirements: exactObject({ schema_version: literal(1), choice_set_revision_id: positiveId, offer_revision_id: positiveId, limit: pagedRequestBase.limit, after: nullableCursor }),
  list_ppl_choice_set_cards: exactObject({ schema_version: literal(1), statuses: nullable(sortedUnique(oneOf(lifecycle), 0, 10)), limit: pagedRequestBase.limit, after: nullableCursor }),
  get_ppl_offer_comparison: exactObject({ schema_version: literal(1), evaluation_batch_id: positiveId, limit: pagedRequestBase.limit, after: nullableCursor }),
  get_ppl_offer_evidence: exactObject({ schema_version: literal(1), evaluation_batch_id: positiveId, section: oneOf(["input_bindings", "constraints", "scenarios", "ledger"] as const), limit: pagedRequestBase.limit, after: nullableCursor }),
  get_ppl_revision_history: exactObject({ schema_version: literal(1), entity_type: oneOf(["vendor", "choice_set", "offer", "scenario", "evaluation", "owner_decision", "booking"] as const), entity_id: positiveId, limit: pagedRequestBase.limit, after: nullableCursor }),
};

export function decodeReadRequest(name: Exclude<PplReadRpcName, "get_ppl_decision_capabilities">, value: unknown): unknown {
  const decoder = pplReadRequestDecoders[name];
  if (!decoder) failWire();
  return decoder(value);
}

export function decodeSellingWorkflowPplCommandResultRequest(value: unknown) {
  return exactObject({ schema_version: literal(1), operation: oneOf(SELLING_WORKFLOW_PPL_OPERATIONS), request_id: canonicalUuid })(value);
}

const target = (value: unknown) => {
  const decoded = exactObject({ client_ref: keyString, slot_id: nullableId, window_label: nullable((entry: unknown) => text(entry, 120)), weight: nullableNonnegativeDecimal, primary_target: bool, commission_model_assumption: nullable(oneOf(commissionModels)), source_ref: nullableText500, confirmation_reason: (entry: unknown) => text(entry, 500) })(value);
  if ((decoded.slot_id === null) === (decoded.window_label === null)) failWire();
  if (decoded.slot_id !== null && decoded.commission_model_assumption !== null) failWire();
  if (decoded.weight !== null) {
    const one = /^1(?:\.0{1,8})?$/.test(decoded.weight);
    const fraction = decoded.weight.startsWith("0.") ? decoded.weight.slice(2) : null;
    if (!one && (fraction === null || fraction.length > 8 || !/[1-9]/.test(fraction))) failWire();
  }
  return decoded;
};

function validateChoiceSetAggregate<T extends { target_window_start: string; target_window_end: string; targets: Array<{ client_ref: string; weight: string | null; primary_target: boolean }> }>(decoded: T): T {
  if (Date.parse(decoded.target_window_end) <= Date.parse(decoded.target_window_start)) failWire();
  if (!hasUniqueKeys(decoded.targets, (entry) => entry.client_ref)) failWire();
  const presentWeights = decoded.targets.filter((entry) => entry.weight !== null);
  if (presentWeights.length !== 0 && presentWeights.length !== decoded.targets.length) failWire();
  if (presentWeights.length > 0 && presentWeights.reduce((sum, entry) => sum + scaledUnitWeight(entry.weight ?? "0"), 0n) !== 100_000_000n) failWire();
  if (decoded.targets.filter((entry) => entry.primary_target).length > 1) failWire();
  return decoded;
}

const choiceSetCreateShape = exactObject({ choice_set_key: keyString, vendor_id: positiveId, product_id: positiveId, title: (value: unknown) => text(value, 120), objective: oneOf(["direct_sales", "brand_awareness", "hybrid"] as const), target_window_start: utcTimestamp, target_window_end: utcTimestamp, decision_deadline: nullableUtc, choice_set_budget_amount: nullable(krwMoney), downside_limit_amount: nullable(krwMoney), experimental_allowed: bool, target_audience_description: nullableText1000, source_ref: nullableText500, confirmation_reason: (value: unknown) => text(value, 500), targets: arrayOf(target, 1, 20) });
const choiceSetCreateBody = (value: unknown) => validateChoiceSetAggregate(choiceSetCreateShape(value));
const choiceSetReviseShape = exactObject({ title: (value: unknown) => text(value, 120), objective: oneOf(["direct_sales", "brand_awareness", "hybrid"] as const), target_window_start: utcTimestamp, target_window_end: utcTimestamp, decision_deadline: nullableUtc, choice_set_budget_amount: nullable(krwMoney), downside_limit_amount: nullable(krwMoney), experimental_allowed: bool, target_audience_description: nullableText1000, source_ref: nullableText500, confirmation_reason: (value: unknown) => text(value, 500), targets: arrayOf(target, 1, 20), choice_set_id: positiveId, choice_set_revision_id: positiveId, reopen: bool, revision_reason: (value: unknown) => text(value, 500) });
const choiceSetReviseBody = (value: unknown) => validateChoiceSetAggregate(choiceSetReviseShape(value));

const program = (value: unknown) => {
  const decoded = exactObject({ mode: oneOf(["canonical", "keep_raw"] as const), program_id: nullableId, raw_title: nullable((entry: unknown) => text(entry, 120)), reason: nullableText500 })(value);
  if (decoded.mode === "canonical" ? decoded.program_id === null || decoded.raw_title !== null || decoded.reason !== null : decoded.program_id !== null || decoded.raw_title === null || decoded.reason === null) failWire();
  return decoded;
};
const deliverable = (value: unknown) => {
  const decoded = exactObject({ client_ref: keyString, channel_id: positiveId, program, proposed_air_start: utcTimestamp, proposed_air_end: utcTimestamp, placement_mode: oneOf(["studio", "prerecorded", "live_remote", "package", "other"] as const), integration_level: oneOf(["mention", "close_up", "demonstration", "storyline", "other"] as const), duration_seconds: nullable((entry: unknown) => boundedInteger(entry, 1, 86400)), exposure_count: nullable((entry: unknown) => boundedInteger(entry, 1, 1000)), product_used_by_cast: nullable(bool), brand_name_spoken: nullable(bool), close_up_guaranteed: nullable(bool), category_exclusivity: nullableText500, replay_included: nullable(bool), ott_included: nullable(bool), online_clip_included: nullable(bool), clip_usage_rights: nullableText500, make_good_terms: nullableText500, cancellation_terms: nullableText500, guarantee_text: nullableText500, notes: nullableText500 })(value);
  if (Date.parse(decoded.proposed_air_end) <= Date.parse(decoded.proposed_air_start)) failWire();
  return decoded;
};
const constraint = (value: unknown) => {
  const decoded = exactObject({ constraint_code: oneOf(["inventory_available", "timing_operationally_usable", "regulatory_approved", "target_audience_fit", "price_promotion_compatible", "competing_promotion_clear", "category_exclusivity_clear", "required_deliverables_complete", "make_good_refund_adequate", "outcome_measurable"] as const), value: oneOf(["pass", "fail", "unknown"] as const), scope_type: oneOf(["offer", "target", "deliverable"] as const), target_id: nullableId, deliverable_client_ref: nullable(keyString), source_ref: nullableText500, confirmation_reason: (entry: unknown) => text(entry, 500) })(value);
  const good = decoded.scope_type === "offer" ? decoded.target_id === null && decoded.deliverable_client_ref === null : decoded.scope_type === "target" ? decoded.target_id !== null && decoded.deliverable_client_ref === null : decoded.target_id === null && decoded.deliverable_client_ref !== null;
  if (!good) failWire();
  return decoded;
};
const offerBody = (value: unknown) => {
  const decoded = exactObject({ mode: oneOf(["create", "revise"] as const), choice_set_id: positiveId, option_id: nullableId, offer_revision_id: nullableId, option_key: keyString, quote_expiry: nullable(canonicalDate), source_quoted_amount: nullable(krwMoney), quoted_base_amount: nullable(krwMoney), quote_vat_basis: oneOf(["included", "excluded", "not_applicable", "unknown"] as const), quoted_vat_amount: nullable(krwMoney), nonrecoverable_vat_amount: nullable(krwMoney), agency_fee: nullable(krwMoney), production_cost: nullable(krwMoney), other_cost: nullable(krwMoney), currency: literal("KRW"), state: oneOf(offerStates), source_document_sha256: nullableSha, source_ref: nullableText500, revision_reason: (entry: unknown) => text(entry, 500), deliverables: arrayOf(deliverable, 1, 20), constraint_facts: arrayOf(constraint, 1, 200) })(value);
  const bothNull = decoded.option_id === null && decoded.offer_revision_id === null;
  const bothPresent = decoded.option_id !== null && decoded.offer_revision_id !== null;
  if (decoded.mode === "create" ? !bothNull : !bothPresent) failWire();
  const sourceAmount = decoded.source_quoted_amount;
  const baseAmount = decoded.quoted_base_amount;
  const quotedVatAmount = decoded.quoted_vat_amount;
  const nonrecoverableVatAmount = decoded.nonrecoverable_vat_amount;
  const completeVatTuple = sourceAmount !== null && baseAmount !== null && quotedVatAmount !== null && nonrecoverableVatAmount !== null;
  if (decoded.quote_vat_basis !== "unknown" && !completeVatTuple) failWire();
  if (sourceAmount !== null && baseAmount !== null && quotedVatAmount !== null && nonrecoverableVatAmount !== null) {
    const source = BigInt(sourceAmount);
    const base = BigInt(baseAmount);
    const quotedVat = BigInt(quotedVatAmount);
    const nonrecoverableVat = BigInt(nonrecoverableVatAmount);
    if (decoded.quote_vat_basis === "included" && source !== base + quotedVat) failWire();
    if (decoded.quote_vat_basis === "excluded" && source !== base) failWire();
    if (decoded.quote_vat_basis === "not_applicable" && (source !== base || quotedVat !== 0n || nonrecoverableVat !== 0n)) failWire();
    if (nonrecoverableVat > quotedVat) failWire();
  } else if (decoded.quoted_vat_amount !== null && decoded.nonrecoverable_vat_amount !== null && BigInt(decoded.nonrecoverable_vat_amount) > BigInt(decoded.quoted_vat_amount)) failWire();
  if (!hasUniqueKeys(decoded.deliverables, (entry) => entry.client_ref)) failWire();
  const deliverableRefs = new Set(decoded.deliverables.map((entry) => entry.client_ref));
  if (decoded.constraint_facts.some((entry) => entry.scope_type === "deliverable" && (entry.deliverable_client_ref === null || !deliverableRefs.has(entry.deliverable_client_ref)))) failWire();
  if (!hasUniqueKeys(decoded.constraint_facts, (entry) => {
    const scopeId = entry.scope_type === "offer" ? "offer" : entry.scope_type === "target" ? String(entry.target_id) : entry.deliverable_client_ref ?? failWire();
    return `${entry.constraint_code}\0${entry.scope_type}\0${scopeId}`;
  })) failWire();
  return decoded;
};
const baseline = (value: unknown) => {
  const decoded = exactObject({ client_ref: keyString, target_id: nullableId, formula_rule_id: nullableId, counterfactual_method: oneOf(["owner_manual_without_ppl", "matched_internal", "pre_post_window", "other_owner_approved"] as const), metric_code: keyString, unit_code: keyString, source_ref: nullableText500, assumption_rationale: (entry: unknown) => text(entry, 1000) })(value);
  if ((decoded.target_id === null) !== (decoded.formula_rule_id === null)) failWire();
  return decoded;
};
const scenarioValue = exactObject({ baseline_client_ref: keyString, scenario: oneOf(["downside", "base", "upside"] as const), value: canonicalDecimal });

function validateScenarioAggregate<T extends { baselines: Array<{ client_ref: string }>; values: Array<{ baseline_client_ref: string; scenario: string; value: string }> }>(decoded: T): T {
  if (!hasUniqueKeys(decoded.baselines, (entry) => entry.client_ref)) failWire();
  const baselineRefs = new Set(decoded.baselines.map((entry) => entry.client_ref));
  if (decoded.values.some((entry) => !baselineRefs.has(entry.baseline_client_ref))) failWire();
  for (const baselineEntry of decoded.baselines) {
    const values = decoded.values.filter((entry) => entry.baseline_client_ref === baselineEntry.client_ref);
    if (values.length !== 3 || !hasUniqueKeys(values, (entry) => entry.scenario)) failWire();
    const downside = values.find((entry) => entry.scenario === "downside");
    const base = values.find((entry) => entry.scenario === "base");
    const upside = values.find((entry) => entry.scenario === "upside");
    if (!downside || !base || !upside || compareCanonicalDecimals(downside.value, base.value) > 0 || compareCanonicalDecimals(base.value, upside.value) > 0) failWire();
  }
  return decoded;
}

const pplScenarioBody = (value: unknown) => {
  const decoded = exactObject({ choice_set_revision_id: positiveId, offer_revision_id: positiveId, formula_version_id: positiveId, scenario_mode: oneOf(["target_lines", "direct_campaign_contribution"] as const), uncertainty_rationale: (entry: unknown) => text(entry, 1000), baselines: arrayOf(baseline, 1, 20), values: arrayOf(scenarioValue, 3, 60), confirmation_reason: (entry: unknown) => text(entry, 500) })(value);
  const direct = decoded.scenario_mode === "direct_campaign_contribution";
  if (decoded.baselines.some((entry) => direct !== (entry.target_id === null && entry.formula_rule_id === null))) failWire();
  return validateScenarioAggregate(decoded);
};

const pplBodyDecoders: Record<PplCommandOperation, Decoder<unknown>> = {
  create_ppl_vendor: exactObject({ vendor_key: keyString, name_ko: (value: unknown) => text(value, 120), vendor_type: oneOf(["broadcaster", "producer", "agency", "other"] as const), contact_note: nullableText500, source_ref: nullableText500, confirmation_reason: (value: unknown) => text(value, 500) }),
  revise_ppl_vendor: exactObject({ vendor_key: keyString, name_ko: (value: unknown) => text(value, 120), vendor_type: oneOf(["broadcaster", "producer", "agency", "other"] as const), contact_note: nullableText500, source_ref: nullableText500, confirmation_reason: (value: unknown) => text(value, 500), vendor_id: positiveId, vendor_revision_id: positiveId, active: bool, revision_reason: (value: unknown) => text(value, 500) }),
  create_ppl_choice_set: choiceSetCreateBody,
  revise_ppl_choice_set: choiceSetReviseBody,
  record_ppl_offer_revision: offerBody,
  record_ppl_manual_scenarios: pplScenarioBody,
  seal_ppl_offer_evaluation: exactObject({ choice_set_id: positiveId, choice_set_revision_id: positiveId }),
  record_ppl_owner_decision: exactObject({ evaluation_batch_id: positiveId, offer_evaluation_id: positiveId, offer_revision_id: positiveId, owner_action: oneOf(ownerActions), reason: (value: unknown) => text(value, 1000) }),
};

function commandRequest(operation: PplCommandOperation, value: unknown) {
  const decoded = exactObject({ schema_version: literal(1), request_id: canonicalUuid, expected_head_id: nullableId, body: pplBodyDecoders[operation] })(value);
  const body = decoded.body;
  if (!isRecord(body)) failWire();
  const requiredHead = operation === "revise_ppl_vendor" ? body.vendor_revision_id : operation === "revise_ppl_choice_set" ? body.choice_set_revision_id : operation === "record_ppl_offer_revision" && body.mode === "revise" ? body.offer_revision_id : operation === "record_ppl_manual_scenarios" ? body.offer_revision_id : operation === "seal_ppl_offer_evaluation" ? body.choice_set_revision_id : operation === "record_ppl_owner_decision" ? body.evaluation_batch_id : null;
  if (decoded.expected_head_id !== requiredHead) failWire();
  return decoded;
}

const createVendorResult = exactObject({ vendor_id: positiveId, vendor_revision_id: positiveId, revision_no: literal(1), vendor_key: keyString, active: literal(true) });
const vendorResult = exactObject({ vendor_id: positiveId, vendor_revision_id: positiveId, revision_no: (value: unknown) => boundedInteger(value, 1, Number.MAX_SAFE_INTEGER), vendor_key: keyString, active: bool });
const targetId = exactObject({ client_ref: keyString, target_id: positiveId });
const choiceSetResultShape = exactObject({ choice_set_id: positiveId, choice_set_revision_id: positiveId, revision_no: (value: unknown) => boundedInteger(value, 1, Number.MAX_SAFE_INTEGER), lifecycle_status: oneOf(["opened", "revised", "reopened"] as const), target_ids: arrayOf(targetId, 1, 20) });
const choiceSetResult = (value: unknown) => {
  const decoded = choiceSetResultShape(value);
  if (!hasSortedUniqueClientRefs(decoded.target_ids)) failWire();
  return decoded;
};
const deliverableId = exactObject({ client_ref: keyString, deliverable_id: positiveId });
const offerResultShape = exactObject({ choice_set_id: positiveId, option_id: positiveId, offer_revision_id: positiveId, revision_no: (value: unknown) => boundedInteger(value, 1, Number.MAX_SAFE_INTEGER), state: oneOf(offerStates), deliverable_ids: arrayOf(deliverableId, 1, 20), constraint_fact_ids: sortedUnique(positiveId, 1, 200) });
const offerResult = (value: unknown) => {
  const decoded = offerResultShape(value);
  if (!hasSortedUniqueClientRefs(decoded.deliverable_ids)) failWire();
  return decoded;
};
const baselineId = exactObject({ client_ref: keyString, baseline_id: positiveId });
const scenarioResultShape = exactObject({ scenario_set_id: positiveId, choice_set_revision_id: positiveId, offer_revision_id: positiveId, formula_version_id: positiveId, scenario_mode: oneOf(["target_lines", "direct_campaign_contribution"] as const), baseline_ids: arrayOf(baselineId, 1, 20), scenario_value_ids: arrayOf(positiveId, 3, 60) });
const scenarioResult = (value: unknown) => {
  const decoded = scenarioResultShape(value);
  if (!hasSortedUniqueClientRefs(decoded.baseline_ids)) failWire();
  if (decoded.scenario_value_ids.length !== decoded.baseline_ids.length * 3 || !hasUniqueKeys(decoded.scenario_value_ids, String)) failWire();
  return decoded;
};
const ownerDecisionResultShape = exactObject({ owner_decision_id: positiveId, evaluation_batch_id: positiveId, offer_evaluation_id: positiveId, offer_revision_id: positiveId, owner_action: oneOf(ownerActions), booking: nullable(booking), lifecycle_status: oneOf(lifecycle) });
const ownerDecisionResult = (value: unknown) => {
  const decoded = ownerDecisionResultShape(value);
  if (decoded.booking !== null && decoded.owner_action !== "accept_buy" && decoded.owner_action !== "accept_test") failWire();
  return decoded;
};
const sealResult = exactObject({ evaluation_batch_id: positiveId, choice_set_id: positiveId, choice_set_revision_id: positiveId, formula_version_id: positiveId, risk_policy_id: positiveId, policy_activation_id: positiveId, decision_cutoff_at: utcTimestamp, snapshot_sha256: sha256, snapshot_hash_contract: literal("pg-jsonb-text-v1"), evidence_mode: literal("manual_scenarios"), stale: bool, owner_decision: nullable(ownerDecision), items: arrayOf(comparisonItem, 0, 50) });

const pplResultDecoders: Record<PplCommandOperation, Decoder<unknown>> = {
  create_ppl_vendor: createVendorResult, revise_ppl_vendor: vendorResult,
  create_ppl_choice_set: choiceSetResult, revise_ppl_choice_set: choiceSetResult,
  record_ppl_offer_revision: offerResult, record_ppl_manual_scenarios: scenarioResult,
  seal_ppl_offer_evaluation: sealResult, record_ppl_owner_decision: ownerDecisionResult,
};

export function decodeCommandRequest(operation: PplCommandOperation, value: unknown) {
  return commandRequest(operation, value);
}

export function decodeCommandResponse(operation: PplCommandOperation, value: unknown) {
  return commandEnvelope(pplResultDecoders[operation])(value);
}

type PplReadContext = { operation: PplCommandOperation; request_id: string } | {
  limit?: number;
  reference_kind?: string;
  evaluation_batch_id?: number;
  section?: string;
  entity_type?: string;
  entity_id?: number;
};

export function decodeReadResponse(name: PplReadRpcName, value: unknown, requestContext?: PplReadContext) {
  const pageContext = requestContext && "limit" in requestContext && typeof requestContext.limit === "number" ? { limit: requestContext.limit } : undefined;
  if (name === "get_ppl_decision_capabilities") return readEnvelope(capabilities)(value);
  if (name === "list_ppl_reference_data") {
    const decoded = readEnvelope(referenceData)(value);
    if (requestContext && "reference_kind" in requestContext && requestContext.reference_kind !== undefined && decoded.data.kind !== requestContext.reference_kind) failWire();
    return bindPageLimit(decoded, pageContext);
  }
  if (name === "get_ppl_scenario_requirements") return bindPageLimit(readEnvelope(scenarioRequirements)(value), pageContext);
  if (name === "list_ppl_choice_set_cards") return bindPageLimit(readEnvelope(exactObject({ ...pageBase, items: arrayOf(cardItem, 0, 50) }))(value), pageContext);
  if (name === "get_ppl_offer_comparison") {
    const decoded = readEnvelope(comparisonData)(value);
    if (requestContext && "evaluation_batch_id" in requestContext && requestContext.evaluation_batch_id !== undefined && decoded.data.evaluation_batch_id !== requestContext.evaluation_batch_id) failWire();
    return bindPageLimit(decoded, pageContext);
  }
  if (name === "get_ppl_offer_evidence") {
    const decoded = readEnvelope(evidenceData)(value);
    if (requestContext && "evaluation_batch_id" in requestContext && requestContext.evaluation_batch_id !== undefined && decoded.data.evaluation_batch_id !== requestContext.evaluation_batch_id) failWire();
    if (requestContext && "section" in requestContext && requestContext.section !== undefined && decoded.data.section !== requestContext.section) failWire();
    return bindPageLimit(decoded, pageContext);
  }
  if (name === "get_ppl_revision_history") {
    const decoded = readEnvelope(historyData)(value);
    if (requestContext && "entity_type" in requestContext && requestContext.entity_type !== undefined && decoded.data.entity_type !== requestContext.entity_type) failWire();
    if (requestContext && "entity_id" in requestContext && requestContext.entity_id !== undefined && decoded.data.entity_id !== requestContext.entity_id) failWire();
    return bindPageLimit(decoded, pageContext);
  }
  if (!requestContext || !("operation" in requestContext)) failWire();
  const recovery = (input: unknown) => {
    const decoded = exactObject({ state: oneOf(["applied", "confirmed_absent"] as const), response: nullable(commandEnvelope(pplResultDecoders[requestContext.operation], literal(true))) })(input);
    if ((decoded.state === "applied") !== (decoded.response !== null)) failWire();
    if (decoded.response !== null && decoded.response.request_id !== requestContext.request_id) failWire();
    return decoded;
  };
  return readEnvelope(recovery)(value);
}

const packageCapabilitiesShape = exactObject({ contract_id: literal("selling-package-api-v1"), feature_status: oneOf(["design_only", "policy_inactive", "active"] as const), member_state: oneOf(["owner", "viewer", "nonmember", "revoked"] as const), can_read: bool, can_mutate: bool, ppl_contract_id: literal("ppl-offer-api-v1"), active_formula_version_id: nullableId, active_risk_policy_id: nullableId, active_policy_activation_id: nullableId, owner_ruling_required: bool });
const packageCapabilities = (value: unknown) => {
  const decoded = packageCapabilitiesShape(value);
  if (["nonmember", "revoked"].includes(decoded.member_state) && (decoded.can_read || decoded.can_mutate || decoded.active_formula_version_id !== null || decoded.active_risk_policy_id !== null || decoded.active_policy_activation_id !== null)) failWire();
  if (decoded.member_state !== "owner" && decoded.can_mutate) failWire();
  if (decoded.can_mutate && decoded.feature_status === "design_only") failWire();
  if (decoded.active_policy_activation_id !== null && (decoded.active_formula_version_id === null || decoded.active_risk_policy_id === null)) failWire();
  return decoded;
};
const productItem = exactObject({ product_id: positiveId, name_ko: (value: unknown) => text(value, 120), created_at: utcTimestamp });
const sellingCaseItem = exactObject({ selling_case_id: positiveId, selling_case_revision_id: positiveId, case_key: keyString, product_id: positiveId, product_name_ko: (value: unknown) => text(value, 120), title: (value: unknown) => text(value, 120), sale_price: nonnegativeDecimal, unit_or_set_cost: nonnegativeDecimal, available_units: nullable((value: unknown) => boundedInteger(value, 1, Number.MAX_SAFE_INTEGER)), promotion_description: nullableText500, other_constraints: nullableText1000, decision_deadline: nullableUtc, source_ref: nullableText500, confirmation_reason: (value: unknown) => text(value, 500), revision_reason: (value: unknown) => text(value, 500), latest_link_set_id: nullableId, latest_scenario_set_id: nullableId, latest_evaluation_batch_id: nullableId, created_at: utcTimestamp });
const hsOfferItem = (value: unknown) => {
  const decoded = exactObject({ hs_offer_id: positiveId, hs_offer_revision_id: positiveId, selling_case_id: positiveId, offer_key: keyString, channel_id: positiveId, proposed_start: utcTimestamp, proposed_end: utcTimestamp, quote_expiry: nullable(canonicalDate), commission_model: oneOf(commissionModels), commission_rate: nullableNonnegativeDecimal, fixed_fee: nullableNonnegativeDecimal, per_settled_unit_fee: nullableNonnegativeDecimal, settlement_days: nullable((entry: unknown) => boundedInteger(entry, 0, 365)), returns_terms: nullableText500, cancellation_terms: nullableText500, make_good_terms: nullableText500, inventory_terms: nullableText500, exclusivity_terms: nullableText500, other_terms: nullableText1000, state: oneOf(offerStates), source_document_sha256: nullableSha, source_ref: nullableText500, confirmation_reason: (entry: unknown) => text(entry, 500), revision_reason: (entry: unknown) => text(entry, 500), created_at: utcTimestamp })(value);
  if (decoded.commission_rate !== null && Number(decoded.commission_rate) > 1) failWire();
  if (decoded.source_ref?.startsWith("commission-estimate:") && (!/^commission-estimate:v1:workbook_history_mean:(?:product_channel_model|product_model|channel_model|model):[1-9]\d*:(?:0(?:\.\d+)?|1(?:\.0+)?)$/.test(decoded.source_ref) || decoded.state !== "draft" || decoded.commission_model === "정액" || decoded.commission_rate === null)) failWire();
  if (Date.parse(decoded.proposed_end) <= Date.parse(decoded.proposed_start)) failWire();
  return decoded;
};
const packageRule = (value: unknown) => {
  const decoded = exactObject({ formula_rule_id: nullableId, metric_code: nullable(keyString), unit_code: nullable(keyString), input_allowed: bool, blocked_reason_code: nullable(oneOf(packageReasonCodes)) })(value);
  const active = decoded.formula_rule_id !== null && decoded.metric_code !== null && decoded.unit_code !== null && decoded.blocked_reason_code === null;
  const blocked = decoded.formula_rule_id === null && decoded.metric_code === null && decoded.unit_code === null && decoded.blocked_reason_code !== null;
  if (decoded.input_allowed ? !active : !blocked) failWire();
  return decoded;
};
const packageRequirementItem = (value: unknown) => {
  const decoded = exactObject({ candidate_ref: keyString, hs_offer_revision_id: positiveId, ppl_offer_revision_id: nullableId, ppl_mode: oneOf(["ppl", "no_ppl"] as const), rules: arrayOf(packageRule, 1, 100) })(value);
  if ((decoded.ppl_mode === "no_ppl") !== (decoded.ppl_offer_revision_id === null)) failWire();
  return decoded;
};
const packageRequirements = (value: unknown) => {
  const decoded = exactObject({ feature_status: oneOf(["design_only", "policy_inactive", "active"] as const), formula_version_id: nullableId, risk_policy_id: nullableId, policy_activation_id: nullableId, snapshot_at: utcTimestamp, items: arrayOf(packageRequirementItem, 0, 50), next_cursor: nullableCursor })(value);
  const idsPresent = decoded.formula_version_id !== null && decoded.risk_policy_id !== null && decoded.policy_activation_id !== null;
  const idsNull = decoded.formula_version_id === null && decoded.risk_policy_id === null && decoded.policy_activation_id === null;
  if (decoded.feature_status === "active" ? !idsPresent : !idsNull) failWire();
  return decoded;
};
const tieBreak = exactObject({ action_precedence: (value: unknown) => boundedInteger(value, 1, 5), base_profit: nullableDecimal, downside_profit: nullableDecimal, total_committed_cost: nullableDecimal, hs_start: utcTimestamp, hs_offer_revision_id: positiveId, ppl_offer_revision_id_or_zero: (value: unknown) => nonnegativeInteger(value) });
const packageWinner = (value: unknown) => {
  const decoded = exactObject({ package_evaluation_id: positiveId, rank: (entry: unknown) => boundedInteger(entry, 1, Number.MAX_SAFE_INTEGER), hs_offer_revision_id: positiveId, ppl_offer_revision_id: nullableId, ppl_mode: oneOf(["ppl", "no_ppl"] as const), manual_policy_action: oneOf(actions) })(value);
  if ((decoded.ppl_mode === "no_ppl") !== (decoded.ppl_offer_revision_id === null) || !["BUY", "NEGOTIATE", "TEST"].includes(decoded.manual_policy_action)) failWire();
  return decoded;
};
const packageEvaluationItem = (value: unknown) => {
  const decoded = exactObject({ package_evaluation_id: positiveId, rank: (entry: unknown) => boundedInteger(entry, 1, Number.MAX_SAFE_INTEGER), hs_offer_revision_id: positiveId, ppl_offer_revision_id: nullableId, ppl_mode: oneOf(["ppl", "no_ppl"] as const), hs_channel_id: positiveId, hs_start: utcTimestamp, hs_end: utcTimestamp, ppl_channel_id: nullableId, ppl_program_id: nullableId, ppl_start: nullableUtc, ppl_end: nullableUtc, ppl_timing_hours: nullableDecimal, hs_commission_amount: nullableDecimal, hs_fixed_fee: nullableDecimal, ppl_all_in_cost: nullableDecimal, total_committed_cost: nullableDecimal, downside_contribution: nullableDecimal, base_contribution: nullableDecimal, upside_contribution: nullableDecimal, downside_profit: nullableDecimal, base_profit: nullableDecimal, upside_profit: nullableDecimal, required_contribution_to_break_even: nullableDecimal, scenario_based_quote_ceiling: nullableDecimal, manual_policy_action: oneOf(actions), reason_codes: sortedUnique(oneOf(packageReasonCodes), 0, 100), missing_fields: sortedMissing(packageMissingCodes), evidence_grade: oneOf(["verified_source", "owner_confirmed", "descriptive_only", "incomplete"] as const), tie_break: tieBreak })(value);
  const noPpl = decoded.ppl_mode === "no_ppl";
  if (noPpl !== (decoded.ppl_offer_revision_id === null) || noPpl !== (decoded.ppl_channel_id === null) || noPpl !== (decoded.ppl_start === null) || noPpl !== (decoded.ppl_end === null) || noPpl !== (decoded.ppl_timing_hours === null)) failWire();
  if (noPpl && (decoded.ppl_program_id !== null || decoded.ppl_all_in_cost !== "0" || decoded.tie_break.ppl_offer_revision_id_or_zero !== 0)) failWire();
  if (!noPpl && decoded.tie_break.ppl_offer_revision_id_or_zero !== decoded.ppl_offer_revision_id) failWire();
  const precedence = { BUY: 1, NEGOTIATE: 2, TEST: 3, NEEDS_INFO: 4, SKIP: 5 } as const;
  if (decoded.tie_break.action_precedence !== precedence[decoded.manual_policy_action]) failWire();
  if (!equalNullableDecimals(decoded.tie_break.base_profit, decoded.base_profit) || !equalNullableDecimals(decoded.tie_break.downside_profit, decoded.downside_profit) || !equalNullableDecimals(decoded.tie_break.total_committed_cost, decoded.total_committed_cost) || decoded.tie_break.hs_start !== decoded.hs_start || decoded.tie_break.hs_offer_revision_id !== decoded.hs_offer_revision_id) failWire();
  if (["BUY", "NEGOTIATE", "TEST"].includes(decoded.manual_policy_action) && (decoded.base_profit === null || decoded.downside_profit === null || decoded.total_committed_cost === null)) failWire();
  return decoded;
};
const recommendationData = exactObject({ evaluation_batch_id: positiveId, selling_case_id: positiveId, selling_case_revision_id: positiveId, formula_version_id: positiveId, risk_policy_id: positiveId, policy_activation_id: positiveId, decision_cutoff_at: utcTimestamp, snapshot_at: utcTimestamp, snapshot_sha256: sha256, snapshot_hash_contract: literal("pg-jsonb-text-v1"), stale: bool, winner: nullable(packageWinner), items: arrayOf(packageEvaluationItem, 0, 50), next_cursor: nullableCursor });
const packageEvidenceItem = (value: unknown) => {
  const decoded = exactObject({ evidence_item_id: positiveId, fact_key: keyString, display_value: nullable(stringValue), entity_kind: oneOf(["selling_case", "hs_offer", "ppl_offer", "ppl_deliverable", "formula", "risk_policy", "scenario", "historical_row", "calculation", "ranking"] as const), entity_id: positiveId, revision_id: nullableId, source_ref: nullableText500, evidence_id: nullableId, disposition: oneOf(["included", "excluded"] as const), reason_code: nullable(oneOf(packageReasonCodes)), cutoff_at: utcTimestamp, evidence_grade: oneOf(["verified_source", "owner_confirmed", "descriptive_only", "incomplete"] as const) })(value);
  if (decoded.disposition === "excluded" && decoded.reason_code === null) failWire();
  return decoded;
};
const packageEvidenceData = exactObject({ evaluation_batch_id: positiveId, package_evaluation_id: nullableId, section: oneOf(["input_bindings", "hs_terms", "ppl_terms", "constraints", "scenarios", "historical_shadow", "calculation", "ranking"] as const), snapshot_at: utcTimestamp, items: arrayOf(packageEvidenceItem, 0, 50), next_cursor: nullableCursor });
const packageHistoryItem = exactObject({ history_item_id: positiveId, kind: oneOf(["selling_case", "hs_offer", "candidate_links", "scenario", "evaluation", "owner_decision"] as const), entity_id: positiveId, revision_id: nullableId, supersedes_revision_id: nullableId, state: nullable(keyString), reason: nullableText500, actor_id: canonicalUuid, recorded_at: utcTimestamp });
const packageHistoryData = exactObject({ selling_case_id: positiveId, kind: oneOf(["selling_case", "hs_offer", "candidate_links", "scenario", "evaluation", "owner_decision"] as const), snapshot_at: utcTimestamp, items: arrayOf(packageHistoryItem, 0, 50), next_cursor: nullableCursor });
const commissionEstimateData = (value: unknown) => {
  const decoded = exactObject({
    selling_case_revision_id: positiveId,
    product_id: positiveId,
    channel_id: positiveId,
    commission_model: oneOf(commissionModels),
    estimate_rate: nullableDecimal,
    sample_count: nonnegativeInteger,
    scope: oneOf(["product_channel_model", "product_model", "channel_model", "model", "no_sample", "fixed_fee"] as const),
    source_kind: literal("excel_import"),
    provenance_kind: literal("workbook_history_mean"),
    quote_status: literal("estimate_not_quote"),
  })(value);
  const hasEstimate = decoded.estimate_rate !== null;
  if (hasEstimate) {
    const rate = Number(decoded.estimate_rate);
    if (!Number.isFinite(rate) || rate < 0 || rate > 1 || decoded.sample_count < 1 || decoded.scope === "no_sample" || decoded.scope === "fixed_fee" || decoded.commission_model === "정액") failWire();
  } else if (decoded.sample_count !== 0 || !["no_sample", "fixed_fee"].includes(decoded.scope) || (decoded.scope === "fixed_fee") !== (decoded.commission_model === "정액")) failWire();
  return decoded;
};

const packageReadRequestDecoders: Partial<Record<SellingPackageReadRpcName, Decoder<unknown>>> = {
  get_selling_package_command_result: exactObject({ schema_version: literal(1), operation: oneOf(SELLING_PACKAGE_COMMAND_OPERATIONS), request_id: canonicalUuid }),
  list_selling_products: exactObject({ schema_version: literal(1), query: nullable((value: unknown) => text(value, 100)), limit: pagedRequestBase.limit, after: nullableCursor }),
  list_selling_case_cards: exactObject({ schema_version: literal(1), product_id: nullableId, query: nullable((value: unknown) => text(value, 100)), limit: pagedRequestBase.limit, after: nullableCursor }),
  list_hs_offer_cards: exactObject({ schema_version: literal(1), selling_case_revision_id: positiveId, state: nullable(oneOf(offerStates)), limit: pagedRequestBase.limit, after: nullableCursor }),
  get_selling_package_scenario_requirements: exactObject({ schema_version: literal(1), selling_case_revision_id: positiveId, limit: pagedRequestBase.limit, after: nullableCursor }),
  get_selling_package_recommendation: exactObject({ schema_version: literal(1), evaluation_batch_id: positiveId, limit: pagedRequestBase.limit, after: nullableCursor }),
  get_selling_package_evidence: exactObject({ schema_version: literal(1), evaluation_batch_id: positiveId, package_evaluation_id: nullableId, section: oneOf(["input_bindings", "hs_terms", "ppl_terms", "constraints", "scenarios", "historical_shadow", "calculation", "ranking"] as const), limit: pagedRequestBase.limit, after: nullableCursor }),
  get_selling_package_revision_history: exactObject({ schema_version: literal(1), selling_case_id: positiveId, kind: oneOf(["selling_case", "hs_offer", "candidate_links", "scenario", "evaluation", "owner_decision"] as const), limit: pagedRequestBase.limit, after: nullableCursor }),
};

export function decodeSellingPackageReadRequest(name: Exclude<SellingPackageReadRpcName, "get_selling_package_capabilities">, value: unknown) {
  const decoder = packageReadRequestDecoders[name];
  if (!decoder) failWire();
  return decoder(value);
}

const sellingCaseCreateBody = exactObject({ case_key: keyString, product_id: positiveId, title: (value: unknown) => text(value, 120), sale_price: nonnegativeDecimal, unit_or_set_cost: nonnegativeDecimal, available_units: nullable((value: unknown) => boundedInteger(value, 1, Number.MAX_SAFE_INTEGER)), promotion_description: nullableText500, other_constraints: nullableText1000, decision_deadline: nullableUtc, source_ref: nullableText500, confirmation_reason: (value: unknown) => text(value, 500) });
const sellingCaseReviseBody = exactObject({ selling_case_id: positiveId, selling_case_revision_id: positiveId, title: (value: unknown) => text(value, 120), sale_price: nonnegativeDecimal, unit_or_set_cost: nonnegativeDecimal, available_units: nullable((value: unknown) => boundedInteger(value, 1, Number.MAX_SAFE_INTEGER)), promotion_description: nullableText500, other_constraints: nullableText1000, decision_deadline: nullableUtc, source_ref: nullableText500, confirmation_reason: (value: unknown) => text(value, 500), revision_reason: (value: unknown) => text(value, 500) });
const hsOfferBody = (value: unknown) => {
  const decoded = exactObject({ mode: oneOf(["create", "revise"] as const), selling_case_id: positiveId, hs_offer_id: nullableId, hs_offer_revision_id: nullableId, offer_key: keyString, channel_id: positiveId, proposed_start: utcTimestamp, proposed_end: utcTimestamp, quote_expiry: nullable(canonicalDate), commission_model: oneOf(commissionModels), commission_rate: nullableNonnegativeDecimal, fixed_fee: nullableNonnegativeDecimal, per_settled_unit_fee: nullableNonnegativeDecimal, settlement_days: nullable((entry: unknown) => boundedInteger(entry, 0, 365)), returns_terms: nullableText500, cancellation_terms: nullableText500, make_good_terms: nullableText500, inventory_terms: nullableText500, exclusivity_terms: nullableText500, other_terms: nullableText1000, state: oneOf(offerStates), source_document_sha256: nullableSha, source_ref: nullableText500, confirmation_reason: (entry: unknown) => text(entry, 500), revision_reason: (entry: unknown) => text(entry, 500) })(value);
  if (Date.parse(decoded.proposed_end) <= Date.parse(decoded.proposed_start)) failWire();
  if (decoded.commission_rate !== null && Number(decoded.commission_rate) > 1) failWire();
  if (decoded.source_ref?.startsWith("commission-estimate:") && (!/^commission-estimate:v1:workbook_history_mean:(?:product_channel_model|product_model|channel_model|model):[1-9]\d*:(?:0(?:\.\d+)?|1(?:\.0+)?)$/.test(decoded.source_ref) || decoded.state !== "draft" || decoded.commission_model === "정액" || decoded.commission_rate === null)) failWire();
  const bothNull = decoded.hs_offer_id === null && decoded.hs_offer_revision_id === null;
  const bothPresent = decoded.hs_offer_id !== null && decoded.hs_offer_revision_id !== null;
  if (decoded.mode === "create" ? !bothNull : !bothPresent) failWire();
  return decoded;
};
const packageLink = exactObject({ client_ref: keyString, hs_offer_revision_id: positiveId, ppl_choice_set_revision_id: positiveId, ppl_offer_revision_id: positiveId, ppl_deliverable_ids: sortedUnique(positiveId, 1), source_ref: nullableText500 });
const packageBaseline = (value: unknown) => {
  const decoded = exactObject({ client_ref: keyString, hs_offer_revision_id: positiveId, ppl_offer_revision_id: nullableId, ppl_mode: oneOf(["ppl", "no_ppl"] as const), formula_rule_id: positiveId, metric_code: keyString, unit_code: keyString, source_ref: nullableText500, assumption_rationale: (entry: unknown) => text(entry, 1000) })(value);
  if ((decoded.ppl_mode === "no_ppl") !== (decoded.ppl_offer_revision_id === null)) failWire();
  return decoded;
};
const packageLinksBody = (value: unknown) => {
  const decoded = exactObject({ selling_case_revision_id: positiveId, prior_link_set_id: nullableId, links: arrayOf(packageLink, 0, 200), confirmation_reason: (entry: unknown) => text(entry, 500) })(value);
  if (!hasUniqueKeys(decoded.links, (entry) => entry.client_ref)) failWire();
  return decoded;
};
const packageScenarioBody = (value: unknown) => {
  const decoded = exactObject({ selling_case_revision_id: positiveId, prior_scenario_set_id: nullableId, formula_version_id: positiveId, scenario_mode: literal("owner_manual_package"), baselines: arrayOf(packageBaseline, 1, 400), values: arrayOf(scenarioValue, 3, 1200), confirmation_reason: (entry: unknown) => text(entry, 500) })(value);
  return validateScenarioAggregate(decoded);
};
const packageBodyDecoders: Record<SellingPackageCommandOperation, Decoder<unknown>> = {
  create_selling_case: sellingCaseCreateBody,
  revise_selling_case: sellingCaseReviseBody,
  record_hs_offer_revision: hsOfferBody,
  record_selling_package_candidate_links: packageLinksBody,
  record_selling_package_manual_scenarios: packageScenarioBody,
  seal_selling_package_evaluation: exactObject({ selling_case_id: positiveId, selling_case_revision_id: positiveId }),
  record_selling_package_owner_decision: (value: unknown) => {
    const decoded = exactObject({ selling_case_id: positiveId, selling_case_revision_id: positiveId, evaluation_batch_id: positiveId, package_evaluation_id: nullableId, owner_action: oneOf(["accept", "negotiate", "test", "skip", "request_info"] as const), reason: (entry: unknown) => text(entry, 500) })(value);
    const requiresEvaluation = ["accept", "negotiate", "test"].includes(decoded.owner_action);
    if (requiresEvaluation !== (decoded.package_evaluation_id !== null)) failWire();
    return decoded;
  },
};

export function decodeSellingPackageCommandRequest(operation: SellingPackageCommandOperation, value: unknown) {
  const decoded = exactObject({ schema_version: literal(1), request_id: canonicalUuid, expected_head_id: nullableId, body: packageBodyDecoders[operation] })(value);
  if (!isRecord(decoded.body)) failWire();
  const body = decoded.body;
  const requiredHead = operation === "revise_selling_case" ? body.selling_case_revision_id : operation === "record_hs_offer_revision" && body.mode === "revise" ? body.hs_offer_revision_id : operation === "record_selling_package_candidate_links" ? body.prior_link_set_id : operation === "record_selling_package_manual_scenarios" ? body.prior_scenario_set_id : operation === "seal_selling_package_evaluation" ? body.selling_case_revision_id : operation === "record_selling_package_owner_decision" ? body.evaluation_batch_id : null;
  if (decoded.expected_head_id !== requiredHead) failWire();
  return decoded;
}

const sellingCaseResult = exactObject({ selling_case_id: positiveId, selling_case_revision_id: positiveId });
const hsOfferResult = exactObject({ hs_offer_id: positiveId, hs_offer_revision_id: positiveId });
const linksResult = exactObject({ link_set_id: positiveId, link_count: nonnegativeInteger, generated_no_ppl_count: nonnegativeInteger });
const packageScenariosResult = exactObject({ scenario_set_id: positiveId, candidate_count: nonnegativeInteger, value_count: nonnegativeInteger });
const packageSealResult = exactObject({ evaluation_batch_id: positiveId, winner_package_evaluation_id: nullableId, candidate_count: nonnegativeInteger });
const packageOwnerResult = exactObject({ owner_decision_id: positiveId, evaluation_batch_id: positiveId, package_evaluation_id: nullableId });
const packageResultDecoders: Record<SellingPackageCommandOperation, Decoder<unknown>> = {
  create_selling_case: sellingCaseResult, revise_selling_case: sellingCaseResult,
  record_hs_offer_revision: hsOfferResult, record_selling_package_candidate_links: linksResult,
  record_selling_package_manual_scenarios: packageScenariosResult, seal_selling_package_evaluation: packageSealResult,
  record_selling_package_owner_decision: packageOwnerResult,
};

export function decodeSellingPackageCommandResponse(operation: SellingPackageCommandOperation, value: unknown) {
  return commandEnvelope(packageResultDecoders[operation], bool, true)(value);
}

type SellingPackageReadContext = { operation: SellingPackageCommandOperation; request_id: string } | {
  limit?: number;
  selling_case_revision_id?: number;
  state?: string | null;
  evaluation_batch_id?: number;
  package_evaluation_id?: number | null;
  section?: string;
  selling_case_id?: number;
  kind?: string;
};

export function decodeSellingPackageReadResponse(name: SellingPackageReadRpcName, value: unknown, requestContext?: SellingPackageReadContext) {
  const pageContext = requestContext && "limit" in requestContext && typeof requestContext.limit === "number" ? { limit: requestContext.limit } : undefined;
  if (name === "get_selling_package_capabilities") return readEnvelope(packageCapabilities, true)(value);
  if (name === "list_selling_products") return bindPageLimit(readEnvelope(exactObject({ snapshot_at: utcTimestamp, items: arrayOf(productItem, 0, 50), next_cursor: nullableCursor }), true)(value), pageContext);
  if (name === "list_selling_case_cards") return bindPageLimit(readEnvelope(exactObject({ snapshot_at: utcTimestamp, items: arrayOf(sellingCaseItem, 0, 50), next_cursor: nullableCursor }), true)(value), pageContext);
  if (name === "list_hs_offer_cards") {
    const decoded = readEnvelope(exactObject({ selling_case_id: positiveId, selling_case_revision_id: positiveId, snapshot_at: utcTimestamp, items: arrayOf(hsOfferItem, 0, 50), next_cursor: nullableCursor }), true)(value);
    if (requestContext && "selling_case_revision_id" in requestContext && requestContext.selling_case_revision_id !== undefined && decoded.data.selling_case_revision_id !== requestContext.selling_case_revision_id) failWire();
    if (decoded.data.items.some((item) => item.selling_case_id !== decoded.data.selling_case_id)) failWire();
    if (requestContext && "state" in requestContext && requestContext.state !== undefined && requestContext.state !== null && decoded.data.items.some((item) => item.state !== requestContext.state)) failWire();
    return bindPageLimit(decoded, pageContext);
  }
  if (name === "get_selling_package_scenario_requirements") return bindPageLimit(readEnvelope(packageRequirements, true)(value), pageContext);
  if (name === "get_selling_package_recommendation") {
    const decoded = readEnvelope(recommendationData, true)(value);
    if (requestContext && "evaluation_batch_id" in requestContext && requestContext.evaluation_batch_id !== undefined && decoded.data.evaluation_batch_id !== requestContext.evaluation_batch_id) failWire();
    return bindPageLimit(decoded, pageContext);
  }
  if (name === "get_selling_package_evidence") {
    const decoded = readEnvelope(packageEvidenceData, true)(value);
    if (requestContext && "evaluation_batch_id" in requestContext && requestContext.evaluation_batch_id !== undefined && decoded.data.evaluation_batch_id !== requestContext.evaluation_batch_id) failWire();
    if (requestContext && "package_evaluation_id" in requestContext && requestContext.package_evaluation_id !== undefined && decoded.data.package_evaluation_id !== requestContext.package_evaluation_id) failWire();
    if (requestContext && "section" in requestContext && requestContext.section !== undefined && decoded.data.section !== requestContext.section) failWire();
    return bindPageLimit(decoded, pageContext);
  }
  if (name === "get_selling_package_revision_history") {
    const decoded = readEnvelope(packageHistoryData, true)(value);
    if (requestContext && "selling_case_id" in requestContext && requestContext.selling_case_id !== undefined && decoded.data.selling_case_id !== requestContext.selling_case_id) failWire();
    if (requestContext && "kind" in requestContext && requestContext.kind !== undefined && decoded.data.kind !== requestContext.kind) failWire();
    return bindPageLimit(decoded, pageContext);
  }
  if (!requestContext || !("operation" in requestContext)) failWire();
  const recovery = (input: unknown) => {
    const decoded = exactObject({ state: oneOf(["applied", "confirmed_absent"] as const), response: nullable(commandEnvelope(packageResultDecoders[requestContext.operation], literal(true), true)) })(input);
    if ((decoded.state === "applied") !== (decoded.response !== null)) failWire();
    if (decoded.response !== null && decoded.response.request_id !== requestContext.request_id) failWire();
    return decoded;
  };
  return readEnvelope(recovery, true)(value);
}

const commissionEstimateRequest = exactObject({ schema_version: literal(1), selling_case_revision_id: positiveId, product_id: positiveId, channel_id: positiveId, commission_model: oneOf(commissionModels) });

export function decodeHsCommissionRateEstimateRequest(value: unknown) {
  return commissionEstimateRequest(value);
}

export function decodeHsCommissionRateEstimateResponse(value: unknown, request: ReturnType<typeof decodeHsCommissionRateEstimateRequest>) {
  const decoded = readEnvelope(commissionEstimateData, true)(value);
  if (decoded.data.selling_case_revision_id !== request.selling_case_revision_id || decoded.data.product_id !== request.product_id || decoded.data.channel_id !== request.channel_id || decoded.data.commission_model !== request.commission_model) failWire();
  return decoded;
}

function isExpectedCode(value: string): value is PplErrorCode {
  return Object.prototype.hasOwnProperty.call(EXPECTED_ERROR_MESSAGES, value);
}

export function decodePostgrestError(value: unknown, expectedHint: "ppl-offer-api-v1" | "selling-package-api-v1" = "ppl-offer-api-v1"): PplExpectedError {
  try {
    const outer = exactObject({ code: oneOf(["P0001", "42501"] as const), details: stringValue, hint: literal(expectedHint), message: stringValue })(value);
    if (!isExpectedCode(outer.message)) failWire();
    const parsed: unknown = JSON.parse(outer.details);
    const detail = exactObject({ code: stringValue, detail: nullable((entry: unknown) => isRecord(entry) ? entry : failWire()), message_ko: (entry: unknown) => text(entry, 500), path: nullable(jsonPointer) })(parsed);
    if (detail.code !== outer.message) failWire();
    return new PplExpectedError(outer.message, detail.path);
  } catch (error: unknown) {
    if (error instanceof PplExpectedError) return error;
    throw new WireContractError();
  }
}
