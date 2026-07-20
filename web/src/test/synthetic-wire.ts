export const UUID = "11111111-1111-4111-8111-111111111111";
export const UTC = "2026-01-02T03:04:05Z";
export const SHA = "a".repeat(64);

export const warning = { code: "PPL_WARNING_STALE_DISPLAY_ONLY", field: null, message_ko: "합성 경고" };

export function readEnvelope<T>(data: T) {
  return { schema_version: 1, data, warnings: [] };
}

export function commandEnvelope<T>(data: T, replayed = false) {
  return { schema_version: 1, request_id: UUID, replayed, data, warnings: [] };
}

export const pplCapabilities = readEnvelope({
  contract_version: "ppl-offer-api-v1",
  feature_status: "policy_inactive",
  member_state: "owner",
  can_read: true,
  can_mutate: false,
  can_approve_policy: false,
  active_formula_version_id: null,
  active_risk_policy_id: null,
  active_policy_activation_id: null,
  initial_format_status: "owner_ruling_required",
});

export const pplComparison = readEnvelope({
  evaluation_batch_id: 1,
  choice_set_id: 2,
  choice_set_revision_id: 3,
  formula_version_id: 4,
  risk_policy_id: 5,
  policy_activation_id: 6,
  decision_cutoff_at: UTC,
  snapshot_sha256: SHA,
  snapshot_hash_contract: "pg-jsonb-text-v1",
  evidence_mode: "manual_scenarios",
  stale: false,
  owner_decision: null,
  snapshot_at: UTC,
  items: [{
    offer_evaluation_id: 7,
    option_id: 8,
    option_key: "option_demo",
    offer_revision_id: 9,
    scenario_set_id: null,
    quoted_base_amount: "1000",
    nonrecoverable_vat_amount: "0",
    agency_fee: "0",
    production_cost: "0",
    other_cost: "0",
    all_in_cost: "1000",
    downside_contribution: null,
    base_contribution: null,
    upside_contribution: null,
    downside_profit: null,
    base_profit: null,
    upside_profit: null,
    downside_loss: null,
    required_contribution_to_break_even: null,
    break_even_incremental_settled_sales: null,
    break_even_incremental_settled_units: null,
    scenario_based_quote_ceiling: null,
    manual_policy_action: "NEEDS_INFO",
    reason_codes: ["missing_critical_term"],
    missing_fields: [{ code: "missing_scenario", path: "/scenarios", scope_id: 9 }],
    probability_of_profit: null,
    quantile_low: null,
    quantile_high: null,
    created_at: UTC,
  }],
  next_cursor: null,
});

export const pplCommandBodies = {
  create_ppl_vendor: { vendor_key: "vendor_demo", name_ko: "합성 공급자", vendor_type: "agency", contact_note: null, source_ref: null, confirmation_reason: "합성 확인" },
  revise_ppl_vendor: { vendor_key: "vendor_demo", name_ko: "합성 공급자", vendor_type: "agency", contact_note: null, source_ref: null, confirmation_reason: "합성 확인", vendor_id: 1, vendor_revision_id: 2, active: true, revision_reason: "합성 수정" },
  create_ppl_choice_set: { choice_set_key: "choice_demo", vendor_id: 1, product_id: 2, title: "합성 비교", objective: "direct_sales", target_window_start: UTC, target_window_end: "2026-01-02T04:04:05Z", decision_deadline: null, choice_set_budget_amount: "1000", downside_limit_amount: "100", experimental_allowed: false, target_audience_description: null, source_ref: null, confirmation_reason: "합성 확인", targets: [{ client_ref: "target_demo", slot_id: 3, window_label: null, weight: null, primary_target: true, commission_model_assumption: null, source_ref: null, confirmation_reason: "합성 확인" }] },
  revise_ppl_choice_set: { title: "합성 비교", objective: "direct_sales", target_window_start: UTC, target_window_end: "2026-01-02T04:04:05Z", decision_deadline: null, choice_set_budget_amount: "1000", downside_limit_amount: "100", experimental_allowed: false, target_audience_description: null, source_ref: null, confirmation_reason: "합성 확인", targets: [{ client_ref: "target_demo", slot_id: 3, window_label: null, weight: null, primary_target: true, commission_model_assumption: null, source_ref: null, confirmation_reason: "합성 확인" }], choice_set_id: 1, choice_set_revision_id: 2, reopen: false, revision_reason: "합성 수정" },
  record_ppl_offer_revision: { mode: "create", choice_set_id: 1, option_id: null, offer_revision_id: null, option_key: "option_demo", quote_expiry: null, source_quoted_amount: "1000", quoted_base_amount: "1000", quote_vat_basis: "not_applicable", quoted_vat_amount: "0", nonrecoverable_vat_amount: "0", agency_fee: "0", production_cost: "0", other_cost: "0", currency: "KRW", state: "confirmed", source_document_sha256: null, source_ref: null, revision_reason: "합성 기록", deliverables: [{ client_ref: "deliverable_demo", channel_id: 1, program: { mode: "canonical", program_id: 2, raw_title: null, reason: null }, proposed_air_start: UTC, proposed_air_end: "2026-01-02T03:05:05Z", placement_mode: "studio", integration_level: "mention", duration_seconds: null, exposure_count: null, product_used_by_cast: null, brand_name_spoken: null, close_up_guaranteed: null, category_exclusivity: null, replay_included: null, ott_included: null, online_clip_included: null, clip_usage_rights: null, make_good_terms: null, cancellation_terms: null, guarantee_text: null, notes: null }], constraint_facts: [{ constraint_code: "inventory_available", value: "pass", scope_type: "offer", target_id: null, deliverable_client_ref: null, source_ref: null, confirmation_reason: "합성 확인" }] },
  record_ppl_manual_scenarios: { choice_set_revision_id: 2, offer_revision_id: 3, formula_version_id: 4, scenario_mode: "target_lines", uncertainty_rationale: "합성 가정", baselines: [{ client_ref: "baseline_demo", target_id: 5, formula_rule_id: 6, counterfactual_method: "owner_manual_without_ppl", metric_code: "settled_sales", unit_code: "krw", source_ref: null, assumption_rationale: "합성 근거" }], values: [{ baseline_client_ref: "baseline_demo", scenario: "downside", value: "10" }, { baseline_client_ref: "baseline_demo", scenario: "base", value: "20" }, { baseline_client_ref: "baseline_demo", scenario: "upside", value: "30" }], confirmation_reason: "합성 확인" },
  seal_ppl_offer_evaluation: { choice_set_id: 1, choice_set_revision_id: 2 },
  record_ppl_owner_decision: { evaluation_batch_id: 1, offer_evaluation_id: 2, offer_revision_id: 3, owner_action: "request_info", reason: "합성 사유" },
} as const;

export const pplCommandData = {
  create_ppl_vendor: { vendor_id: 1, vendor_revision_id: 2, revision_no: 1, vendor_key: "vendor_demo", active: true },
  revise_ppl_vendor: { vendor_id: 1, vendor_revision_id: 2, revision_no: 2, vendor_key: "vendor_demo", active: true },
  create_ppl_choice_set: { choice_set_id: 1, choice_set_revision_id: 2, revision_no: 1, lifecycle_status: "opened", target_ids: [{ client_ref: "target_demo", target_id: 3 }] },
  revise_ppl_choice_set: { choice_set_id: 1, choice_set_revision_id: 2, revision_no: 2, lifecycle_status: "revised", target_ids: [{ client_ref: "target_demo", target_id: 3 }] },
  record_ppl_offer_revision: { choice_set_id: 1, option_id: 2, offer_revision_id: 3, revision_no: 1, state: "confirmed", deliverable_ids: [{ client_ref: "deliverable_demo", deliverable_id: 4 }], constraint_fact_ids: [5] },
  record_ppl_manual_scenarios: { scenario_set_id: 1, choice_set_revision_id: 2, offer_revision_id: 3, formula_version_id: 4, scenario_mode: "target_lines", baseline_ids: [{ client_ref: "baseline_demo", baseline_id: 5 }], scenario_value_ids: [6, 7, 8] },
  seal_ppl_offer_evaluation: {
    evaluation_batch_id: pplComparison.data.evaluation_batch_id,
    choice_set_id: pplComparison.data.choice_set_id,
    choice_set_revision_id: pplComparison.data.choice_set_revision_id,
    formula_version_id: pplComparison.data.formula_version_id,
    risk_policy_id: pplComparison.data.risk_policy_id,
    policy_activation_id: pplComparison.data.policy_activation_id,
    decision_cutoff_at: pplComparison.data.decision_cutoff_at,
    snapshot_sha256: pplComparison.data.snapshot_sha256,
    snapshot_hash_contract: pplComparison.data.snapshot_hash_contract,
    evidence_mode: pplComparison.data.evidence_mode,
    stale: pplComparison.data.stale,
    owner_decision: null,
    items: pplComparison.data.items,
  },
  record_ppl_owner_decision: { owner_decision_id: 1, evaluation_batch_id: 2, offer_evaluation_id: 3, offer_revision_id: 4, owner_action: "request_info", booking: null, lifecycle_status: "awaiting_info" },
} as const;

export const packageCommandBodies = {
  create_selling_case: { case_key: "case_demo", product_id: 1, title: "합성 판매", sale_price: "10000", unit_or_set_cost: "3000", available_units: 10, promotion_description: null, other_constraints: null, decision_deadline: null, source_ref: null, confirmation_reason: "합성 확인" },
  revise_selling_case: { selling_case_id: 1, selling_case_revision_id: 2, title: "합성 판매", sale_price: "10000", unit_or_set_cost: "3000", available_units: 10, promotion_description: null, other_constraints: null, decision_deadline: null, source_ref: null, confirmation_reason: "합성 확인", revision_reason: "합성 수정" },
  record_hs_offer_revision: { mode: "create", selling_case_id: 1, hs_offer_id: null, hs_offer_revision_id: null, offer_key: "hs_demo", channel_id: 2, proposed_start: UTC, proposed_end: "2026-01-02T04:04:05Z", quote_expiry: null, commission_model: "정률", commission_rate: "0.1", fixed_fee: null, per_settled_unit_fee: null, settlement_days: 30, returns_terms: null, cancellation_terms: null, make_good_terms: null, inventory_terms: null, exclusivity_terms: null, other_terms: null, state: "confirmed", source_document_sha256: null, source_ref: null, confirmation_reason: "합성 확인", revision_reason: "합성 기록" },
  record_selling_package_candidate_links: { selling_case_revision_id: 2, prior_link_set_id: null, links: [{ client_ref: "link_demo", hs_offer_revision_id: 3, ppl_choice_set_revision_id: 4, ppl_offer_revision_id: 5, ppl_deliverable_ids: [6], source_ref: null }], confirmation_reason: "합성 확인" },
  record_selling_package_manual_scenarios: { selling_case_revision_id: 2, prior_scenario_set_id: null, formula_version_id: 3, scenario_mode: "owner_manual_package", baselines: [{ client_ref: "base_demo", hs_offer_revision_id: 4, ppl_offer_revision_id: null, ppl_mode: "no_ppl", formula_rule_id: 5, metric_code: "contribution", unit_code: "krw", source_ref: null, assumption_rationale: "합성 근거" }], values: [{ baseline_client_ref: "base_demo", scenario: "downside", value: "10" }, { baseline_client_ref: "base_demo", scenario: "base", value: "20" }, { baseline_client_ref: "base_demo", scenario: "upside", value: "30" }], confirmation_reason: "합성 확인" },
  seal_selling_package_evaluation: { selling_case_id: 1, selling_case_revision_id: 2 },
  record_selling_package_owner_decision: { selling_case_id: 1, selling_case_revision_id: 2, evaluation_batch_id: 3, package_evaluation_id: null, owner_action: "request_info", reason: "합성 사유" },
} as const;

export const packageCommandData = {
  create_selling_case: { selling_case_id: 1, selling_case_revision_id: 2 },
  revise_selling_case: { selling_case_id: 1, selling_case_revision_id: 2 },
  record_hs_offer_revision: { hs_offer_id: 1, hs_offer_revision_id: 2 },
  record_selling_package_candidate_links: { link_set_id: 1, link_count: 1, generated_no_ppl_count: 1 },
  record_selling_package_manual_scenarios: { scenario_set_id: 1, candidate_count: 1, value_count: 3 },
  seal_selling_package_evaluation: { evaluation_batch_id: 1, winner_package_evaluation_id: null, candidate_count: 1 },
  record_selling_package_owner_decision: { owner_decision_id: 1, evaluation_batch_id: 2, package_evaluation_id: null },
} as const;

type DeepMutable<T> = T extends readonly (infer Item)[] ? DeepMutable<Item>[] : T extends object ? { -readonly [Key in keyof T]: DeepMutable<T[Key]> } : unknown;

export function pplCommand<Operation extends keyof typeof pplCommandBodies>(operation: Operation): { schema_version: number; request_id: string; expected_head_id: number | null; body: DeepMutable<(typeof pplCommandBodies)[Operation]> } {
  const expected = operation === "revise_ppl_vendor" ? 2 : operation === "revise_ppl_choice_set" ? 2 : operation === "record_ppl_manual_scenarios" ? 3 : operation === "seal_ppl_offer_evaluation" ? 2 : operation === "record_ppl_owner_decision" ? 1 : null;
  return { schema_version: 1, request_id: UUID, expected_head_id: expected, body: structuredClone(pplCommandBodies[operation]) as DeepMutable<(typeof pplCommandBodies)[Operation]> };
}

export function packageCommand<Operation extends keyof typeof packageCommandBodies>(operation: Operation): { schema_version: number; request_id: string; expected_head_id: number | null; body: DeepMutable<(typeof packageCommandBodies)[Operation]> } {
  const body = packageCommandBodies[operation];
  const expected = operation === "revise_selling_case" ? 2 : operation === "seal_selling_package_evaluation" ? 2 : operation === "record_selling_package_owner_decision" ? 3 : null;
  return { schema_version: 1, request_id: UUID, expected_head_id: expected, body: structuredClone(body) as DeepMutable<(typeof packageCommandBodies)[Operation]> };
}

export const syntheticOwnerSettingFieldCodes = [
  "linear_rate_regular",
  "linear_rate_half_special",
  "linear_rate_full_special",
  "linear_rate_direct_purchase",
  "linear_rate_half_split",
  "choice_set_budget_krw",
  "monthly_budget_krw",
  "downside_limit_krw",
  "experimental_budget_krw",
  "risk_reserve_krw",
] as const;

export function ownerSettingsFields(state: "unanswered" | "unknown" | "value" = "value") {
  return syntheticOwnerSettingFieldCodes.map((code, index) => ({
    code,
    state,
    value: state === "value" ? index < 5 ? "0.1" : "1000" : null,
    required_for_activation: true,
  }));
}

export const ownerSettingsStatus = readEnvelope({
  contract_id: "owner-settings-api-v1",
  member_state: "owner",
  can_read: true,
  can_mutate: true,
  active_formula_version_id: null,
  active_risk_policy_id: null,
  active_policy_activation_id: null,
  active_format_status: "owner_ruling_required",
  draft_revision_id: 7,
  draft_revision: 1,
  draft_state: "reviewed",
  review_digest: SHA,
  activation_ready: true,
  fields: ownerSettingsFields(),
});

export const ownerSettingsDraft = readEnvelope({
  draft_revision_id: 7,
  supersedes_draft_revision_id: null,
  base_activation_id: null,
  draft_revision: 1,
  draft_state: "reviewed",
  fields_sha256: SHA,
  fields: ownerSettingsFields(),
  created_at: UTC,
  review_id: 8,
  review_digest: SHA,
  reviewed_at: UTC,
});

export const ownerPolicyVersions = readEnvelope({
  snapshot_at: UTC,
  items: [{
    policy_activation_id: 1,
    formula_version_id: 2,
    risk_policy_id: 3,
    activated_by: UUID,
    activated_at: UTC,
    approval_quorum: "single_owner_v1",
    format_status: "manual_only",
    changed_field_codes: [...syntheticOwnerSettingFieldCodes],
  }],
  next_cursor: null,
});

export const ownerSettingsCommandBodies = {
  save_owner_settings_field: { field_code: "linear_rate_regular", state: "value", value: "0.1" },
  review_owner_settings_draft: { draft_revision_id: 7, fields_sha256: SHA, review_reason: "합성 검토" },
  activate_owner_settings_draft: { draft_revision_id: 7, review_id: 8, review_digest: SHA, activation_reason: "합성 활성화" },
  restore_owner_settings_version: { policy_activation_id: 1, restore_reason: "합성 복원" },
} as const;

export const ownerSettingsCommandData = {
  save_owner_settings_field: { draft_revision_id: 8, supersedes_draft_revision_id: 7, draft_revision: 2, fields_sha256: SHA, draft_state: "complete" },
  review_owner_settings_draft: { review_id: 8, draft_revision_id: 7, review_digest: SHA, reviewed_at: UTC },
  activate_owner_settings_draft: { formula_version_id: 1, risk_policy_id: 2, formula_approval_id: 3, risk_policy_approval_id: 4, initial_format_ruling_id: 5, policy_activation_id: 6, supersedes_activation_id: null, approval_quorum: "single_owner_v1", format_status: "manual_only", activated_at: UTC },
  restore_owner_settings_version: { draft_revision_id: 8, supersedes_draft_revision_id: 7, base_activation_id: 1, draft_revision: 2, fields_sha256: SHA, draft_state: "complete" },
} as const;

export function ownerSettingsCommand<Operation extends keyof typeof ownerSettingsCommandBodies>(operation: Operation): { schema_version: number; request_id: string; expected_head_id: number | null; body: DeepMutable<(typeof ownerSettingsCommandBodies)[Operation]> } {
  const expected = operation === "activate_owner_settings_draft" ? null : 7;
  return { schema_version: 1, request_id: UUID, expected_head_id: expected, body: structuredClone(ownerSettingsCommandBodies[operation]) as DeepMutable<(typeof ownerSettingsCommandBodies)[Operation]> };
}
