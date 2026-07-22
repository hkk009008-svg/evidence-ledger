import { describe, expect, it } from "vitest";

import {
  decodeCommandRequest,
  decodeCommandResponse,
  decodeReadRequest,
  decodeReadResponse,
  decodeSellingPackageCommandRequest,
  decodeSellingPackageCommandResponse,
  decodeSellingPackageReadResponse,
} from "./decoders";
import {
  UTC,
  UUID,
  commandEnvelope,
  packageCommand,
  packageCommandData,
  pplCommand,
  pplCommandData,
  pplCapabilities,
  pplComparison,
  readEnvelope,
} from "../test/synthetic-wire";

function first<T>(items: T[]): T {
  const item = items[0];
  if (item === undefined) throw new Error("synthetic fixture must be nonempty");
  return item;
}

describe("strict PPL decoders", () => {
  it("decodes a closed comparison and rejects unknown nested keys", () => {
    expect(decodeReadResponse("get_ppl_offer_comparison", pplComparison)).toEqual(pplComparison);
    const malformed = structuredClone(pplComparison);
    Object.assign(first(malformed.data.items), { extra: "must fail" });
    expect(() => decodeReadResponse("get_ppl_offer_comparison", malformed)).toThrow("응답 형식");
  });

  it("rejects channel filters for unrelated PPL reference kinds", () => {
    expect(() => decodeReadRequest("list_ppl_reference_data", { schema_version: 1, kind: "vendor", filters: { query: null, channel_id: 9 }, limit: 10, after: null })).toThrow();
  });

  it("enforces PPL reference response kind echo", () => {
    const vendor = readEnvelope({ kind: "vendor", snapshot_at: "2026-01-02T03:04:05Z", items: [{ id: 1, revision_id: 2, key: "vendor_demo", label_ko: "합성 공급자", channel_id: null, product_id: null, slot_at: null, commission_model: null }], next_cursor: null });
    expect(decodeReadResponse("list_ppl_reference_data", vendor, { reference_kind: "vendor" })).toEqual(vendor);
    expect(() => decodeReadResponse("list_ppl_reference_data", vendor, { reference_kind: "channel" })).toThrow();
  });

  it("enforces PPL reference kind-specific item shapes", () => {
    const vendor = readEnvelope({ kind: "vendor", snapshot_at: "2026-01-02T03:04:05Z", items: [{ id: 1, revision_id: 2, key: "vendor_demo", label_ko: "합성 공급자", channel_id: null, product_id: null, slot_at: null, commission_model: null }], next_cursor: null });
    const badVendor = structuredClone(vendor);
    (first(badVendor.data.items) as { revision_id: number | null }).revision_id = null;
    expect(() => decodeReadResponse("list_ppl_reference_data", badVendor, { reference_kind: "vendor" })).toThrow();

    const badSlot = readEnvelope({ kind: "eligible_slot", snapshot_at: "2026-01-02T03:04:05Z", items: [{ id: 1, revision_id: null, key: null, label_ko: "합성 슬롯", channel_id: 2, product_id: null, slot_at: "2026-01-02T03:04:05Z", commission_model: "정률" }], next_cursor: null });
    expect(() => decodeReadResponse("list_ppl_reference_data", badSlot, { reference_kind: "eligible_slot" })).toThrow();

    const slotWithoutStart = readEnvelope({ kind: "eligible_slot", snapshot_at: "2026-01-02T03:04:05Z", items: [{ id: 1, revision_id: null, key: null, label_ko: "합성 슬롯", channel_id: 2, product_id: 3, slot_at: null, commission_model: "정률" }], next_cursor: null });
    expect(() => decodeReadResponse("list_ppl_reference_data", slotWithoutStart, { reference_kind: "eligible_slot", limit: 10 })).toThrow();

    const badChannel = readEnvelope({ kind: "channel", snapshot_at: "2026-01-02T03:04:05Z", items: [{ id: 1, revision_id: null, key: "channel_demo", label_ko: "합성 채널", channel_id: 2, product_id: null, slot_at: null, commission_model: null }], next_cursor: null });
    expect(() => decodeReadResponse("list_ppl_reference_data", badChannel, { reference_kind: "channel" })).toThrow();
  });

  it("enforces capability denial state", () => {
    const denied = structuredClone(pplCapabilities);
    denied.data.member_state = "nonmember";
    expect(() => decodeReadResponse("get_ppl_decision_capabilities", denied)).toThrow();

    const revokedWithId = structuredClone(pplCapabilities);
    revokedWithId.data.member_state = "revoked";
    revokedWithId.data.can_read = false;
    revokedWithId.data.can_mutate = false;
    revokedWithId.data.can_approve_policy = false;
    (revokedWithId.data as { active_formula_version_id: number | null }).active_formula_version_id = 9;
    expect(() => decodeReadResponse("get_ppl_decision_capabilities", revokedWithId)).toThrow();

    const privilegedViewer = structuredClone(pplCapabilities);
    privilegedViewer.data.feature_status = "active";
    privilegedViewer.data.member_state = "viewer";
    privilegedViewer.data.can_mutate = true;
    privilegedViewer.data.can_approve_policy = true;
    expect(() => decodeReadResponse("get_ppl_decision_capabilities", privilegedViewer)).toThrow();

    const policyInactiveOwner = structuredClone(pplCapabilities);
    policyInactiveOwner.data.can_mutate = true;
    policyInactiveOwner.data.can_approve_policy = true;
    expect(decodeReadResponse("get_ppl_decision_capabilities", policyInactiveOwner)).toEqual(policyInactiveOwner);

    const privilegedInfrastructureOwner = structuredClone(policyInactiveOwner);
    privilegedInfrastructureOwner.data.feature_status = "infrastructure_only";
    expect(() => decodeReadResponse("get_ppl_decision_capabilities", privilegedInfrastructureOwner)).toThrow();
  });

  it("binds PPL paged responses to request identity and limit", () => {
    expect(() => decodeReadResponse("get_ppl_offer_comparison", pplComparison, { evaluation_batch_id: 99, limit: 10 })).toThrow();

    const evidence = readEnvelope({ evaluation_batch_id: 1, section: "input_bindings", snapshot_at: UTC, items: [], next_cursor: null });
    expect(() => decodeReadResponse("get_ppl_offer_evidence", evidence, { evaluation_batch_id: 2, section: "input_bindings", limit: 10 })).toThrow();

    const history = readEnvelope({ entity_type: "vendor", entity_id: 1, snapshot_at: UTC, items: [], next_cursor: null });
    expect(() => decodeReadResponse("get_ppl_revision_history", history, { entity_type: "offer", entity_id: 1, limit: 10 })).toThrow();
    expect(() => decodeReadResponse("get_ppl_revision_history", history, { entity_type: "vendor", entity_id: 2, limit: 10 })).toThrow();

    const vendors = readEnvelope({ kind: "vendor", snapshot_at: UTC, items: [
      { id: 1, revision_id: 2, key: "vendor_one", label_ko: "합성 공급자 1", channel_id: null, product_id: null, slot_at: null, commission_model: null },
      { id: 3, revision_id: 4, key: "vendor_two", label_ko: "합성 공급자 2", channel_id: null, product_id: null, slot_at: null, commission_model: null },
    ], next_cursor: null });
    expect(() => decodeReadResponse("list_ppl_reference_data", vendors, { reference_kind: "vendor", limit: 1 })).toThrow();
  });

  it("rejects bookings on incompatible owner decisions", () => {
    const declineBooking = structuredClone(pplComparison);
    (declineBooking.data as { owner_decision: unknown }).owner_decision = { owner_decision_id: 1, owner_action: "decline", reason: "합성 거절", created_at: "2026-01-02T03:04:05Z", booking: { booking_id: 2, booking_mode: "full", created_at: "2026-01-02T03:04:05Z" } };
    expect(() => decodeReadResponse("get_ppl_offer_comparison", declineBooking)).toThrow();
  });

  it("rejects booking data on incompatible owner-decision command results", () => {
    const commandDeclineBooking = commandEnvelope({ ...pplCommandData.record_ppl_owner_decision, owner_action: "decline", booking: { booking_id: 2, booking_mode: "full", created_at: "2026-01-02T03:04:05Z" } });
    expect(() => decodeCommandResponse("record_ppl_owner_decision", commandDeclineBooking)).toThrow();
  });

  it("rejects missing, mistyped, unsafe numeric, unsorted, and M1 probability values", () => {
    const missing = structuredClone(pplComparison);
    delete (first(missing.data.items) as Partial<typeof missing.data.items[number]>).option_id;
    expect(() => decodeReadResponse("get_ppl_offer_comparison", missing)).toThrow();

    const numericMoney = structuredClone(pplComparison);
    (first(numericMoney.data.items) as { quoted_base_amount: unknown }).quoted_base_amount = 1000;
    expect(() => decodeReadResponse("get_ppl_offer_comparison", numericMoney)).toThrow();

    const unsafeId = structuredClone(pplComparison);
    unsafeId.data.evaluation_batch_id = 9_007_199_254_740_992;
    expect(() => decodeReadResponse("get_ppl_offer_comparison", unsafeId)).toThrow();

    const unsorted = structuredClone(pplComparison);
    first(unsorted.data.items).reason_codes = ["unsupported_objective", "missing_critical_term"];
    expect(() => decodeReadResponse("get_ppl_offer_comparison", unsorted)).toThrow();

    const probability = structuredClone(pplComparison);
    (first(probability.data.items) as { probability_of_profit: unknown }).probability_of_profit = "0.5";
    expect(() => decodeReadResponse("get_ppl_offer_comparison", probability)).toThrow();
  });

  it("decodes ordinary command requests and operation-specific results", () => {
    for (const operation of Object.keys(pplCommandData) as Array<keyof typeof pplCommandData>) {
      expect(decodeCommandRequest(operation, pplCommand(operation))).toEqual(pplCommand(operation));
      expect(decodeCommandResponse(operation, commandEnvelope(pplCommandData[operation]))).toEqual(commandEnvelope(pplCommandData[operation]));
    }
  });

  it("rejects partial offer revision identifiers in both modes", () => {
    const create = structuredClone(pplCommand("record_ppl_offer_revision"));
    create.body.option_id = 1;
    expect(() => decodeCommandRequest("record_ppl_offer_revision", create)).toThrow();

    const revise = structuredClone(pplCommand("record_ppl_offer_revision"));
    revise.body.mode = "revise";
    revise.body.option_id = null;
    revise.body.offer_revision_id = 9;
    revise.expected_head_id = 9;
    expect(() => decodeCommandRequest("record_ppl_offer_revision", revise)).toThrow();
  });

  it("enforces offer VAT tuples exactly", () => {
    const includedMismatch = structuredClone(pplCommand("record_ppl_offer_revision"));
    includedMismatch.body.quote_vat_basis = "included";
    includedMismatch.body.source_quoted_amount = "1100";
    includedMismatch.body.quoted_vat_amount = "50";
    expect(() => decodeCommandRequest("record_ppl_offer_revision", includedMismatch)).toThrow();

    const excludedMissingVat = structuredClone(pplCommand("record_ppl_offer_revision"));
    excludedMissingVat.body.quote_vat_basis = "excluded";
    excludedMissingVat.body.quoted_vat_amount = null;
    expect(() => decodeCommandRequest("record_ppl_offer_revision", excludedMissingVat)).toThrow();

    const nonrecoverableExceedsQuoted = structuredClone(pplCommand("record_ppl_offer_revision"));
    nonrecoverableExceedsQuoted.body.quote_vat_basis = "unknown";
    nonrecoverableExceedsQuoted.body.quoted_vat_amount = "10";
    nonrecoverableExceedsQuoted.body.nonrecoverable_vat_amount = "11";
    expect(() => decodeCommandRequest("record_ppl_offer_revision", nonrecoverableExceedsQuoted)).toThrow();
  });

  it("enforces offer deliverable and constraint aggregate bindings", () => {
    const duplicateDeliverable = structuredClone(pplCommand("record_ppl_offer_revision"));
    duplicateDeliverable.body.deliverables.push(structuredClone(first(duplicateDeliverable.body.deliverables)));
    expect(() => decodeCommandRequest("record_ppl_offer_revision", duplicateDeliverable)).toThrow();

    const unknownDeliverable = structuredClone(pplCommand("record_ppl_offer_revision"));
    first(unknownDeliverable.body.constraint_facts).scope_type = "deliverable";
    first(unknownDeliverable.body.constraint_facts).deliverable_client_ref = "missing_deliverable";
    expect(() => decodeCommandRequest("record_ppl_offer_revision", unknownDeliverable)).toThrow();

    const duplicateConstraint = structuredClone(pplCommand("record_ppl_offer_revision"));
    duplicateConstraint.body.constraint_facts.push({ ...structuredClone(first(duplicateConstraint.body.constraint_facts)), value: "unknown" });
    expect(() => decodeCommandRequest("record_ppl_offer_revision", duplicateConstraint)).toThrow();
  });

  it("enforces PPL command success identity ordering and create posture", () => {
    const badCreate = commandEnvelope({ ...pplCommandData.create_ppl_vendor, revision_no: 2, active: false });
    expect(() => decodeCommandResponse("create_ppl_vendor", badCreate)).toThrow();

    const duplicateTargets = commandEnvelope({ ...pplCommandData.create_ppl_choice_set, target_ids: [pplCommandData.create_ppl_choice_set.target_ids[0], pplCommandData.create_ppl_choice_set.target_ids[0]] });
    expect(() => decodeCommandResponse("create_ppl_choice_set", duplicateTargets)).toThrow();

    const unsortedDeliverables = commandEnvelope({ ...pplCommandData.record_ppl_offer_revision, deliverable_ids: [{ client_ref: "deliverable_two", deliverable_id: 5 }, { client_ref: "deliverable_one", deliverable_id: 4 }] });
    expect(() => decodeCommandResponse("record_ppl_offer_revision", unsortedDeliverables)).toThrow();

    const duplicateBaselines = commandEnvelope({ ...pplCommandData.record_ppl_manual_scenarios, baseline_ids: [pplCommandData.record_ppl_manual_scenarios.baseline_ids[0], pplCommandData.record_ppl_manual_scenarios.baseline_ids[0]] });
    expect(() => decodeCommandResponse("record_ppl_manual_scenarios", duplicateBaselines)).toThrow();

    const opaqueOrderedScenarioValues = commandEnvelope({ ...pplCommandData.record_ppl_manual_scenarios, scenario_value_ids: [7, 6, 8] });
    expect(() => decodeCommandResponse("record_ppl_manual_scenarios", opaqueOrderedScenarioValues)).not.toThrow();

    const duplicateScenarioValues = commandEnvelope({ ...pplCommandData.record_ppl_manual_scenarios, scenario_value_ids: [7, 7, 8] });
    expect(() => decodeCommandResponse("record_ppl_manual_scenarios", duplicateScenarioValues)).toThrow();

    const wrongScenarioValueCount = commandEnvelope({ ...pplCommandData.record_ppl_manual_scenarios, scenario_value_ids: [7, 6, 8, 9] });
    expect(() => decodeCommandResponse("record_ppl_manual_scenarios", wrongScenarioValueCount)).toThrow();
  });

  it("enforces choice-set aggregate invariants", () => {
    const validWeights = structuredClone(pplCommand("create_ppl_choice_set"));
    first(validWeights.body.targets).weight = "0.5";
    validWeights.body.targets.push({ ...structuredClone(first(validWeights.body.targets)), client_ref: "target_two", weight: "0.5", primary_target: false });
    expect(() => decodeCommandRequest("create_ppl_choice_set", validWeights)).not.toThrow();

    const scalePreservingOne = structuredClone(pplCommand("create_ppl_choice_set"));
    first(scalePreservingOne.body.targets).weight = "1.0";
    expect(() => decodeCommandRequest("create_ppl_choice_set", scalePreservingOne)).not.toThrow();

    const duplicate = structuredClone(pplCommand("create_ppl_choice_set"));
    duplicate.body.targets.push(structuredClone(first(duplicate.body.targets)));
    expect(() => decodeCommandRequest("create_ppl_choice_set", duplicate)).toThrow();

    const mixedWeights = structuredClone(pplCommand("create_ppl_choice_set"));
    first(mixedWeights.body.targets).weight = "0.5";
    mixedWeights.body.targets.push({ ...structuredClone(first(mixedWeights.body.targets)), client_ref: "target_two", weight: null, primary_target: false });
    expect(() => decodeCommandRequest("create_ppl_choice_set", mixedWeights)).toThrow();

    const wrongSum = structuredClone(pplCommand("create_ppl_choice_set"));
    first(wrongSum.body.targets).weight = "0.4";
    wrongSum.body.targets.push({ ...structuredClone(first(wrongSum.body.targets)), client_ref: "target_two", weight: "0.5", primary_target: false });
    expect(() => decodeCommandRequest("create_ppl_choice_set", wrongSum)).toThrow();

    const multiplePrimary = structuredClone(pplCommand("create_ppl_choice_set"));
    multiplePrimary.body.targets.push({ ...structuredClone(first(multiplePrimary.body.targets)), client_ref: "target_two" });
    expect(() => decodeCommandRequest("create_ppl_choice_set", multiplePrimary)).toThrow();

    const reversedWindow = structuredClone(pplCommand("create_ppl_choice_set"));
    reversedWindow.body.target_window_end = reversedWindow.body.target_window_start;
    expect(() => decodeCommandRequest("create_ppl_choice_set", reversedWindow)).toThrow();
  });

  it("enforces complete PPL manual-scenario triples and bindings", () => {
    const mismatchedIds = structuredClone(pplCommand("record_ppl_manual_scenarios"));
    first(mismatchedIds.body.baselines).formula_rule_id = null;
    expect(() => decodeCommandRequest("record_ppl_manual_scenarios", mismatchedIds)).toThrow();

    const duplicateBaseline = structuredClone(pplCommand("record_ppl_manual_scenarios"));
    duplicateBaseline.body.baselines.push(structuredClone(first(duplicateBaseline.body.baselines)));
    expect(() => decodeCommandRequest("record_ppl_manual_scenarios", duplicateBaseline)).toThrow();

    const missingScenario = structuredClone(pplCommand("record_ppl_manual_scenarios"));
    missingScenario.body.values.pop();
    expect(() => decodeCommandRequest("record_ppl_manual_scenarios", missingScenario)).toThrow();

    const unknownBaseline = structuredClone(pplCommand("record_ppl_manual_scenarios"));
    first(unknownBaseline.body.values).baseline_client_ref = "unknown_base";
    expect(() => decodeCommandRequest("record_ppl_manual_scenarios", unknownBaseline)).toThrow();

    const descending = structuredClone(pplCommand("record_ppl_manual_scenarios"));
    first(descending.body.values).value = "30";
    expect(() => decodeCommandRequest("record_ppl_manual_scenarios", descending)).toThrow();
  });

  it("enforces inactive scenario, evidence-section, and history-state invariants", () => {
    const inactive = readEnvelope({ feature_status: "policy_inactive", formula_version_id: 1, formula_label: null, scenario_mode: null, counterfactual_method: null, scenario_input_scale: null, snapshot_at: "2026-01-02T03:04:05Z", items: [], next_cursor: null });
    expect(() => decodeReadResponse("get_ppl_scenario_requirements", inactive)).toThrow();

    const wrongSection = readEnvelope({ evaluation_batch_id: 1, section: "constraints", snapshot_at: "2026-01-02T03:04:05Z", items: [{ id: 2, kind: "offer_revision", revision_id: 3, scope_id: 4, code: null, value_text: null, source_ref: null, confirmed_by_member: true, confirmed_at: "2026-01-02T03:04:05Z", content_sha256: null, chain_hash: null, created_at: "2026-01-02T03:04:05Z" }], next_cursor: null });
    expect(() => decodeReadResponse("get_ppl_offer_evidence", wrongSection)).toThrow();

    const inconsistentEvidence = structuredClone(wrongSection);
    inconsistentEvidence.data.section = "input_bindings";
    (first(inconsistentEvidence.data.items) as { confirmed_at: string | null }).confirmed_at = null;
    expect(() => decodeReadResponse("get_ppl_offer_evidence", inconsistentEvidence)).toThrow();

    const partialDigest = readEnvelope({ evaluation_batch_id: 1, section: "input_bindings", snapshot_at: "2026-01-02T03:04:05Z", items: [{ id: 2, kind: "offer_revision", revision_id: 3, scope_id: 4, code: null, value_text: null, source_ref: null, confirmed_by_member: true, confirmed_at: "2026-01-02T03:04:05Z", content_sha256: "a".repeat(64), chain_hash: null, created_at: "2026-01-02T03:04:05Z" }], next_cursor: null });
    expect(() => decodeReadResponse("get_ppl_offer_evidence", partialDigest)).toThrow();

    const wrongEcho = readEnvelope({ evaluation_batch_id: 1, section: "constraints", snapshot_at: "2026-01-02T03:04:05Z", items: [{ id: 2, kind: "constraint", revision_id: null, scope_id: 4, code: "inventory_available", value_text: "pass", source_ref: null, confirmed_by_member: true, confirmed_at: "2026-01-02T03:04:05Z", content_sha256: null, chain_hash: null, created_at: "2026-01-02T03:04:05Z" }], next_cursor: null });
    expect(() => decodeReadResponse("get_ppl_offer_evidence", wrongEcho, { section: "input_bindings" })).toThrow();

    const wrongHistoryState = readEnvelope({ entity_type: "vendor", entity_id: 1, snapshot_at: "2026-01-02T03:04:05Z", items: [{ id: 2, revision_no: 1, supersedes_id: null, reason: "합성 기록", state: "booked", source_ref: null, snapshot_sha256: null, created_at: "2026-01-02T03:04:05Z", created_by_member: true }], next_cursor: null });
    expect(() => decodeReadResponse("get_ppl_revision_history", wrongHistoryState)).toThrow();
  });

  it("binds PPL scenario input permission to blocked reason posture", () => {
    const active = readEnvelope({ feature_status: "active", formula_version_id: 1, formula_label: "formula_demo", scenario_mode: "target_lines", counterfactual_method: "owner_manual_without_ppl", scenario_input_scale: 2, snapshot_at: UTC, items: [{ target_id: 2, slot_id: 3, rule_id: 4, commission_model: "정률", formula_kind: "linear_rate", metric_code: "settled_sales", unit_code: "krw", scale: 2, rounding_mode: "half_up", rounding_point: "final_only", input_allowed: true, blocked_reason_code: "policy_inactive" }], next_cursor: null });
    expect(() => decodeReadResponse("get_ppl_scenario_requirements", active)).toThrow();

    const blockedWithoutReason = structuredClone(active);
    first(blockedWithoutReason.data.items).input_allowed = false;
    (first(blockedWithoutReason.data.items) as { blocked_reason_code: string | null }).blocked_reason_code = null;
    expect(() => decodeReadResponse("get_ppl_scenario_requirements", blockedWithoutReason)).toThrow();
  });

  it("rejects revision metadata on append-only history entities", () => {
    const appendOnly = readEnvelope({ entity_type: "booking", entity_id: 1, snapshot_at: "2026-01-02T03:04:05Z", items: [{ id: 2, revision_no: null, supersedes_id: 3, reason: "합성 예약", state: "booked", source_ref: null, snapshot_sha256: null, created_at: "2026-01-02T03:04:05Z", created_by_member: true }], next_cursor: null });
    expect(() => decodeReadResponse("get_ppl_revision_history", appendOnly)).toThrow();
  });

  it("decodes recovery by the requested operation and rejects a mismatched result", () => {
    const applied = readEnvelope({ state: "applied", response: commandEnvelope(pplCommandData.create_ppl_vendor, true) });
    expect(decodeReadResponse("get_ppl_command_result", applied, { operation: "create_ppl_vendor", request_id: UUID })).toEqual(applied);
    expect(() => decodeReadResponse("get_ppl_command_result", applied, { operation: "create_ppl_choice_set", request_id: UUID })).toThrow();
  });
});

describe("strict selling-package decoders", () => {
  it("decodes every package command request and result", () => {
    for (const operation of Object.keys(packageCommandData) as Array<keyof typeof packageCommandData>) {
      expect(decodeSellingPackageCommandRequest(operation, packageCommand(operation))).toEqual(packageCommand(operation));
      expect(decodeSellingPackageCommandResponse(operation, commandEnvelope(packageCommandData[operation]))).toEqual(commandEnvelope(packageCommandData[operation]));
    }
  });

  it("enforces selling-package capability and inactive-policy posture", () => {
    const privilegedViewer = readEnvelope({ contract_id: "selling-package-api-v1", feature_status: "active", member_state: "viewer", can_read: true, can_mutate: true, ppl_contract_id: "ppl-offer-api-v1", active_formula_version_id: 1, active_risk_policy_id: 2, active_policy_activation_id: 3, owner_ruling_required: false });
    expect(() => decodeSellingPackageReadResponse("get_selling_package_capabilities", privilegedViewer)).toThrow();

    const policyInactiveOwner = readEnvelope({ contract_id: "selling-package-api-v1", feature_status: "policy_inactive", member_state: "owner", can_read: true, can_mutate: true, ppl_contract_id: "ppl-offer-api-v1", active_formula_version_id: null, active_risk_policy_id: null, active_policy_activation_id: null, owner_ruling_required: true });
    expect(decodeSellingPackageReadResponse("get_selling_package_capabilities", policyInactiveOwner)).toEqual(policyInactiveOwner);

    const privilegedDesignOnlyOwner = structuredClone(policyInactiveOwner);
    privilegedDesignOnlyOwner.data.feature_status = "design_only";
    expect(() => decodeSellingPackageReadResponse("get_selling_package_capabilities", privilegedDesignOnlyOwner)).toThrow();

    const exposedNonmember = readEnvelope({ contract_id: "selling-package-api-v1", feature_status: "policy_inactive", member_state: "nonmember", can_read: true, can_mutate: false, ppl_contract_id: "ppl-offer-api-v1", active_formula_version_id: 1, active_risk_policy_id: null, active_policy_activation_id: null, owner_ruling_required: true });
    expect(() => decodeSellingPackageReadResponse("get_selling_package_capabilities", exposedNonmember)).toThrow();

    const inactiveRequirements = readEnvelope({ feature_status: "policy_inactive", formula_version_id: 1, risk_policy_id: null, policy_activation_id: null, snapshot_at: UTC, items: [], next_cursor: null });
    expect(() => decodeSellingPackageReadResponse("get_selling_package_scenario_requirements", inactiveRequirements, { limit: 10 })).toThrow();
  });

  it("binds selling-package response identity, filters, and page limits", () => {
    const products = readEnvelope({ snapshot_at: UTC, items: [{ product_id: 1, name_ko: "합성 상품 1", created_at: UTC }, { product_id: 2, name_ko: "합성 상품 2", created_at: UTC }], next_cursor: null });
    expect(() => decodeSellingPackageReadResponse("list_selling_products", products, { limit: 1 })).toThrow();

    const recommendation = readEnvelope({ evaluation_batch_id: 1, selling_case_id: 2, selling_case_revision_id: 3, formula_version_id: 4, risk_policy_id: 5, policy_activation_id: 6, decision_cutoff_at: UTC, snapshot_at: UTC, snapshot_sha256: "a".repeat(64), snapshot_hash_contract: "pg-jsonb-text-v1", stale: false, winner: null, items: [], next_cursor: null });
    expect(() => decodeSellingPackageReadResponse("get_selling_package_recommendation", recommendation, { evaluation_batch_id: 2, limit: 10 })).toThrow();

    const evidence = readEnvelope({ evaluation_batch_id: 1, package_evaluation_id: 2, section: "input_bindings", snapshot_at: UTC, items: [], next_cursor: null });
    expect(() => decodeSellingPackageReadResponse("get_selling_package_evidence", evidence, { evaluation_batch_id: 1, package_evaluation_id: null, section: "input_bindings", limit: 10 })).toThrow();

    const history = readEnvelope({ selling_case_id: 1, kind: "selling_case", snapshot_at: UTC, items: [], next_cursor: null });
    expect(() => decodeSellingPackageReadResponse("get_selling_package_revision_history", history, { selling_case_id: 2, kind: "selling_case", limit: 10 })).toThrow();

    const body = packageCommand("record_hs_offer_revision").body;
    const { mode: _mode, hs_offer_id: _offerId, hs_offer_revision_id: _revisionId, ...cardFields } = body;
    const card = { hs_offer_id: 10, hs_offer_revision_id: 11, ...cardFields, created_at: UTC };
    const cards = readEnvelope({ selling_case_id: 1, selling_case_revision_id: 2, snapshot_at: UTC, items: [card], next_cursor: null });
    expect(() => decodeSellingPackageReadResponse("list_hs_offer_cards", cards, { selling_case_revision_id: 3, state: null, limit: 10 })).toThrow();
    expect(() => decodeSellingPackageReadResponse("list_hs_offer_cards", cards, { selling_case_revision_id: 2, state: "draft", limit: 10 })).toThrow();

    const wrongCaseCard = structuredClone(cards);
    first(wrongCaseCard.data.items).selling_case_id = 9;
    expect(() => decodeSellingPackageReadResponse("list_hs_offer_cards", wrongCaseCard, { selling_case_revision_id: 2, state: null, limit: 10 })).toThrow();
  });

  it("allows an included package evidence item to retain a nullable reason code", () => {
    const evidence = readEnvelope({ evaluation_batch_id: 1, package_evaluation_id: null, section: "input_bindings", snapshot_at: UTC, items: [{ evidence_item_id: 2, fact_key: "fact_demo", display_value: null, entity_kind: "selling_case", entity_id: 3, revision_id: null, source_ref: null, evidence_id: null, disposition: "included", reason_code: "calculation_available", cutoff_at: UTC, evidence_grade: "owner_confirmed" }], next_cursor: null });
    expect(() => decodeSellingPackageReadResponse("get_selling_package_evidence", evidence, { evaluation_batch_id: 1, package_evaluation_id: null, section: "input_bindings", limit: 10 })).not.toThrow();
  });

  it("enforces no-PPL recommendation invariants and exact nested keys", () => {
    const recommendation = readEnvelope({
      evaluation_batch_id: 1, selling_case_id: 2, selling_case_revision_id: 3,
      formula_version_id: 4, risk_policy_id: 5, policy_activation_id: 6,
      decision_cutoff_at: "2026-01-02T03:04:05Z", snapshot_at: "2026-01-02T03:04:05Z",
      snapshot_sha256: "a".repeat(64), snapshot_hash_contract: "pg-jsonb-text-v1",
      stale: false, winner: null, items: [{
        package_evaluation_id: 7, rank: 1, hs_offer_revision_id: 8,
        ppl_offer_revision_id: null, ppl_mode: "no_ppl", hs_channel_id: 9,
        hs_start: "2026-01-02T03:04:05Z", hs_end: "2026-01-02T04:04:05Z",
        ppl_channel_id: null, ppl_program_id: null, ppl_start: null, ppl_end: null,
        ppl_timing_hours: null, hs_commission_amount: "10", hs_fixed_fee: "0",
        ppl_all_in_cost: "0", total_committed_cost: "10", downside_contribution: "20",
        base_contribution: "30", upside_contribution: "40", downside_profit: "10",
        base_profit: "20", upside_profit: "30", required_contribution_to_break_even: "10",
        scenario_based_quote_ceiling: "5", manual_policy_action: "BUY", reason_codes: ["no_ppl_baseline"],
        missing_fields: [], evidence_grade: "owner_confirmed",
        tie_break: { action_precedence: 1, base_profit: "20", downside_profit: "10", total_committed_cost: "10", hs_start: "2026-01-02T03:04:05Z", hs_offer_revision_id: 8, ppl_offer_revision_id_or_zero: 0 },
      }], next_cursor: null,
    });
    expect(decodeSellingPackageReadResponse("get_selling_package_recommendation", recommendation)).toEqual(recommendation);
    const bad = structuredClone(recommendation);
    first(bad.data.items).ppl_all_in_cost = "1";
    expect(() => decodeSellingPackageReadResponse("get_selling_package_recommendation", bad)).toThrow();

    const wrongPrecedence = structuredClone(recommendation);
    first(wrongPrecedence.data.items).tie_break.action_precedence = 2;
    expect(() => decodeSellingPackageReadResponse("get_selling_package_recommendation", wrongPrecedence)).toThrow();

    const wrongDuplicate = structuredClone(recommendation);
    first(wrongDuplicate.data.items).tie_break.base_profit = "19";
    expect(() => decodeSellingPackageReadResponse("get_selling_package_recommendation", wrongDuplicate)).toThrow();

    const incompleteWinnerEligible = structuredClone(recommendation);
    (first(incompleteWinnerEligible.data.items) as { downside_profit: string | null; tie_break: { downside_profit: string | null } }).downside_profit = null;
    (first(incompleteWinnerEligible.data.items) as { tie_break: { downside_profit: string | null } }).tie_break.downside_profit = null;
    expect(() => decodeSellingPackageReadResponse("get_selling_package_recommendation", incompleteWinnerEligible)).toThrow();

    const incompletePplIdentity = structuredClone(recommendation);
    const pplItem = first(incompletePplIdentity.data.items) as {
      ppl_mode: "ppl" | "no_ppl";
      ppl_offer_revision_id: number | null;
      ppl_program_id: number | null;
      ppl_start: string | null;
      ppl_end: string | null;
      ppl_timing_hours: string | null;
      ppl_all_in_cost: string | null;
      tie_break: { ppl_offer_revision_id_or_zero: number };
    };
    pplItem.ppl_mode = "ppl";
    pplItem.ppl_offer_revision_id = 12;
    pplItem.ppl_program_id = 13;
    pplItem.ppl_start = UTC;
    pplItem.ppl_end = "2026-01-02T03:05:05Z";
    pplItem.ppl_timing_hours = "1";
    pplItem.ppl_all_in_cost = "1";
    pplItem.tie_break.ppl_offer_revision_id_or_zero = 12;
    expect(() => decodeSellingPackageReadResponse("get_selling_package_recommendation", incompletePplIdentity)).toThrow();
  });

  it("rejects partial HS revision identifiers", () => {
    const create = structuredClone(packageCommand("record_hs_offer_revision"));
    create.body.hs_offer_id = 1;
    expect(() => decodeSellingPackageCommandRequest("record_hs_offer_revision", create)).toThrow();

    const revise = structuredClone(packageCommand("record_hs_offer_revision"));
    revise.body.mode = "revise";
    revise.body.hs_offer_id = null;
    revise.body.hs_offer_revision_id = 2;
    revise.expected_head_id = 2;
    expect(() => decodeSellingPackageCommandRequest("record_hs_offer_revision", revise)).toThrow();
  });

  it("enforces package candidate and manual-scenario aggregates", () => {
    const duplicateLink = structuredClone(packageCommand("record_selling_package_candidate_links"));
    duplicateLink.body.links.push(structuredClone(first(duplicateLink.body.links)));
    expect(() => decodeSellingPackageCommandRequest("record_selling_package_candidate_links", duplicateLink)).toThrow();

    const manyDeliverables = structuredClone(packageCommand("record_selling_package_candidate_links"));
    (first(manyDeliverables.body.links) as { ppl_deliverable_ids: number[] }).ppl_deliverable_ids = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21];
    expect(() => decodeSellingPackageCommandRequest("record_selling_package_candidate_links", manyDeliverables)).not.toThrow();

    const duplicateBaseline = structuredClone(packageCommand("record_selling_package_manual_scenarios"));
    duplicateBaseline.body.baselines.push(structuredClone(first(duplicateBaseline.body.baselines)));
    expect(() => decodeSellingPackageCommandRequest("record_selling_package_manual_scenarios", duplicateBaseline)).toThrow();

    const missingScenario = structuredClone(packageCommand("record_selling_package_manual_scenarios"));
    missingScenario.body.values.pop();
    expect(() => decodeSellingPackageCommandRequest("record_selling_package_manual_scenarios", missingScenario)).toThrow();

    const descending = structuredClone(packageCommand("record_selling_package_manual_scenarios"));
    first(descending.body.values).value = "30";
    expect(() => decodeSellingPackageCommandRequest("record_selling_package_manual_scenarios", descending)).toThrow();
  });
});
