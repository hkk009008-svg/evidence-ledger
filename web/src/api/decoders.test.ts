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
