import { describe, expect, it } from "vitest";

import {
  decodeCommandRequest,
  decodeCommandResponse,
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
});
