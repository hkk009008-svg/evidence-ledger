import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

import {
  mapCandidateLinksDraft,
  mapCreatePplChoiceSetDraft,
  mapCreatePplVendorDraft,
  mapCreateSellingCaseDraft,
  mapHsOfferDraft,
  mapOwnerIntentDraft,
  mapPackageScenariosDraft,
  mapPplOfferDraft,
  mapSealDraft,
} from "./drafts";

const requestId = "11111111-1111-4111-8111-111111111111";

describe("selling workflow draft mapping", () => {
  it("enumerates the complete selling-case body and required nulls", () => {
    const command = mapCreateSellingCaseDraft(requestId, {
      caseKey: "synthetic-case",
      productId: 11,
      title: "합성 상품 판단",
      salePrice: "12345678901234567890",
      unitOrSetCost: "4567.80",
      availableUnits: "",
      promotionDescription: "",
      otherConstraints: "합성 제약",
      decisionDeadline: "",
      sourceRef: "",
      confirmationReason: "합성 테스트 확인",
    });

    expect(command).toEqual({
      schema_version: 1,
      request_id: requestId,
      expected_head_id: null,
      body: {
        case_key: "synthetic-case",
        product_id: 11,
        title: "합성 상품 판단",
        sale_price: "12345678901234567890",
        unit_or_set_cost: "4567.80",
        available_units: null,
        promotion_description: null,
        other_constraints: "합성 제약",
        decision_deadline: null,
        source_ref: null,
        confirmation_reason: "합성 테스트 확인",
      },
    });
  });

  it("maps explicit HS percentage input to the decimal API unit", () => {
    const hs = mapHsOfferDraft(requestId, {
      mode: "create", sellingCaseId: 21, hsOfferId: "", hsOfferRevisionId: "",
      offerKey: "synthetic-hs", channelId: 31,
      proposedStart: "2030-01-02T10:00:00Z", proposedEnd: "2030-01-02T11:00:00Z",
      quoteExpiry: "2030-01-01", commissionModel: "정률", commissionRate: "20.5",
      fixedFee: "1000000", perSettledUnitFee: "", settlementDays: 30,
      returnsTerms: "반품 조건", cancellationTerms: "취소 조건", makeGoodTerms: "보상 조건",
      inventoryTerms: "재고 조건", exclusivityTerms: "독점 조건", otherTerms: "기타 조건",
      state: "confirmed", sourceDocumentSha256: "", sourceRef: "합성 견적",
      confirmationReason: "소유자 확인", revisionReason: "최초 기록",
    });
    expect(Object.keys(hs.body)).toEqual([
      "mode", "selling_case_id", "hs_offer_id", "hs_offer_revision_id", "offer_key", "channel_id",
      "proposed_start", "proposed_end", "quote_expiry", "commission_model", "commission_rate", "fixed_fee",
      "per_settled_unit_fee", "settlement_days", "returns_terms", "cancellation_terms", "make_good_terms",
      "inventory_terms", "exclusivity_terms", "other_terms", "state", "source_document_sha256", "source_ref",
      "confirmation_reason", "revision_reason",
    ]);
    expect(hs.expected_head_id).toBeNull();
    expect(hs.body.commission_rate).toBe("0.205");

    const ppl = mapPplOfferDraft(requestId, {
      mode: "create", choiceSetId: 41, optionId: "", offerRevisionId: "", optionKey: "synthetic-ppl",
      quoteExpiry: "2030-01-01", sourceQuotedAmount: "2500000", quotedBaseAmount: "2500000",
      quoteVatBasis: "excluded", quotedVatAmount: "250000", nonrecoverableVatAmount: "0",
      agencyFee: "100000", productionCost: "200000", otherCost: "", state: "confirmed",
      sourceDocumentSha256: "", sourceRef: "합성 PPL 견적", revisionReason: "최초 기록",
      deliverables: [{ client_ref: "synthetic-deliverable", channel_id: 51, program: { mode: "keep_raw", program_id: null, raw_title: "합성 프로그램", reason: "합성 테스트" }, proposed_air_start: "2030-01-01T10:00:00Z", proposed_air_end: "2030-01-01T10:01:00Z", placement_mode: "studio", integration_level: "demonstration", duration_seconds: 60, exposure_count: 1, product_used_by_cast: true, brand_name_spoken: true, close_up_guaranteed: true, category_exclusivity: null, replay_included: false, ott_included: false, online_clip_included: false, clip_usage_rights: null, make_good_terms: "보상 조건", cancellation_terms: "취소 조건", guarantee_text: null, notes: null }],
      constraintFacts: [{ constraint_code: "timing_operationally_usable", value: "pass", scope_type: "offer", target_id: null, deliverable_client_ref: null, source_ref: "합성 확인", confirmation_reason: "소유자 확인" }],
    });
    expect(ppl.body.currency).toBe("KRW");
    expect(ppl.body.other_cost).toBeNull();
    expect(ppl.body.deliverables).toHaveLength(1);
    expect(Object.keys(ppl.body.deliverables[0] ?? {})).toEqual([
      "client_ref", "channel_id", "program", "proposed_air_start", "proposed_air_end", "placement_mode",
      "integration_level", "duration_seconds", "exposure_count", "product_used_by_cast", "brand_name_spoken",
      "close_up_guaranteed", "category_exclusivity", "replay_included", "ott_included", "online_clip_included",
      "clip_usage_rights", "make_good_terms", "cancellation_terms", "guarantee_text", "notes",
    ]);
    expect(Object.keys(ppl.body.constraint_facts[0] ?? {})).toEqual([
      "constraint_code", "value", "scope_type", "target_id", "deliverable_client_ref", "source_ref", "confirmation_reason",
    ]);
  });

  it("exposes drafting operations but no raw PPL decision or booking mapper", () => {
    expect(mapCreatePplVendorDraft(requestId, {
      vendorKey: "synthetic-vendor", nameKo: "합성 공급사", vendorType: "agency",
      contactNote: "", sourceRef: "", confirmationReason: "합성 확인",
    }).body.contact_note).toBeNull();
    const choiceSet = mapCreatePplChoiceSetDraft(requestId, {
      choiceSetKey: "synthetic-choice", vendorId: 1, productId: 11, title: "합성 비교", objective: "direct_sales",
      targetWindowStart: "2030-01-01T00:00:00Z", targetWindowEnd: "2030-01-02T00:00:00Z", decisionDeadline: "",
      choiceSetBudgetAmount: "", downsideLimitAmount: "", experimentalAllowed: false, targetAudienceDescription: "",
      sourceRef: "", confirmationReason: "합성 확인", targets: [{ client_ref: "synthetic-target", slot_id: 31,
        window_label: null, weight: null, primary_target: true, commission_model_assumption: null,
        source_ref: null, confirmation_reason: "합성 타깃 확인" }],
    });
    expect(Object.keys(choiceSet.body.targets[0] ?? {})).toEqual([
      "client_ref", "slot_id", "window_label", "weight", "primary_target", "commission_model_assumption", "source_ref", "confirmation_reason",
    ]);
    expect(mapSealDraft(requestId, 61, 62)).toEqual({
      operation: "seal_selling_package_evaluation",
      command: { schema_version: 1, request_id: requestId, expected_head_id: 62, body: { selling_case_id: 61, selling_case_revision_id: 62 } },
    });

    const links = mapCandidateLinksDraft(requestId, 62, null, [{
      clientRef: "synthetic-link", hsOfferRevisionId: 32, pplChoiceSetRevisionId: 41,
      pplOfferRevisionId: 42, pplDeliverableIds: [51], sourceRef: "",
    }], "합성 연결 확인");
    expect(links.operation).toBe("record_selling_package_candidate_links");
    expect(links.command.body.links[0]?.source_ref).toBeNull();

    const scenarios = mapPackageScenariosDraft(requestId, {
      sellingCaseRevisionId: 62, priorScenarioSetId: null, formulaVersionId: 91,
      baselines: [{ client_ref: "synthetic-no-ppl", hs_offer_revision_id: 32, ppl_offer_revision_id: null, ppl_mode: "no_ppl", formula_rule_id: 92, metric_code: "sales", unit_code: "krw", source_ref: null, assumption_rationale: "합성 가정" }],
      values: [{ baseline_client_ref: "synthetic-no-ppl", scenario: "downside", value: "10" }, { baseline_client_ref: "synthetic-no-ppl", scenario: "base", value: "20" }, { baseline_client_ref: "synthetic-no-ppl", scenario: "upside", value: "30" }],
      confirmationReason: "합성 시나리오 확인",
    });
    expect(scenarios.operation).toBe("record_selling_package_manual_scenarios");
    expect(scenarios.command.body.scenario_mode).toBe("owner_manual_package");
    expect(Object.keys(scenarios.command.body.baselines[0] ?? {})).toEqual([
      "client_ref", "hs_offer_revision_id", "ppl_offer_revision_id", "ppl_mode", "formula_rule_id", "metric_code", "unit_code", "source_ref", "assumption_rationale",
    ]);
    expect(Object.keys(scenarios.command.body.values[0] ?? {})).toEqual(["baseline_client_ref", "scenario", "value"]);

    const intent = mapOwnerIntentDraft(requestId, {
      sellingCaseId: 61, sellingCaseRevisionId: 62, evaluationBatchId: 81,
      packageEvaluationId: 101, ownerAction: "accept", reason: "합성 의향 기록",
    });
    expect(intent.operation).toBe("record_selling_package_owner_decision");
    expect(intent.command.body).not.toHaveProperty("booking");

    const source = readFileSync("src/features/selling-decision/drafts.ts", "utf8");
    expect(source).not.toMatch(/record_ppl_manual_scenarios|seal_ppl_offer_evaluation|record_ppl_owner_decision|book(?:ing)?/i);
  });
});
