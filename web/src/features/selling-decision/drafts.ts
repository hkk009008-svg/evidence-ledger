import { percentageToDecimalRate } from "./commission-estimate";

type RequestId = string;
type OptionalText = string | null;
type OptionalId = number | null;

function optional(value: string): OptionalText {
  return value === "" ? null : value;
}

function optionalId(value: number | ""): OptionalId {
  return value === "" ? null : value;
}

export interface SellingCaseDraft {
  readonly caseKey: string;
  readonly productId: number;
  readonly title: string;
  readonly salePrice: string;
  readonly unitOrSetCost: string;
  readonly availableUnits: number | "";
  readonly promotionDescription: string;
  readonly otherConstraints: string;
  readonly decisionDeadline: string;
  readonly sourceRef: string;
  readonly confirmationReason: string;
}

export function mapCreateSellingCaseDraft(requestId: RequestId, draft: SellingCaseDraft) {
  return {
    schema_version: 1 as const,
    request_id: requestId,
    expected_head_id: null,
    body: {
      case_key: draft.caseKey,
      product_id: draft.productId,
      title: draft.title,
      sale_price: draft.salePrice,
      unit_or_set_cost: draft.unitOrSetCost,
      available_units: optionalId(draft.availableUnits),
      promotion_description: optional(draft.promotionDescription),
      other_constraints: optional(draft.otherConstraints),
      decision_deadline: optional(draft.decisionDeadline),
      source_ref: optional(draft.sourceRef),
      confirmation_reason: draft.confirmationReason,
    },
  };
}

export interface SellingCaseRevisionDraft extends Omit<SellingCaseDraft, "caseKey" | "productId"> {
  readonly sellingCaseId: number;
  readonly sellingCaseRevisionId: number;
  readonly revisionReason: string;
}

export function mapReviseSellingCaseDraft(requestId: RequestId, draft: SellingCaseRevisionDraft) {
  return {
    schema_version: 1 as const,
    request_id: requestId,
    expected_head_id: draft.sellingCaseRevisionId,
    body: {
      selling_case_id: draft.sellingCaseId,
      selling_case_revision_id: draft.sellingCaseRevisionId,
      title: draft.title,
      sale_price: draft.salePrice,
      unit_or_set_cost: draft.unitOrSetCost,
      available_units: optionalId(draft.availableUnits),
      promotion_description: optional(draft.promotionDescription),
      other_constraints: optional(draft.otherConstraints),
      decision_deadline: optional(draft.decisionDeadline),
      source_ref: optional(draft.sourceRef),
      confirmation_reason: draft.confirmationReason,
      revision_reason: draft.revisionReason,
    },
  };
}

export interface HsOfferDraft {
  readonly mode: "create" | "revise";
  readonly sellingCaseId: number;
  readonly hsOfferId: number | "";
  readonly hsOfferRevisionId: number | "";
  readonly offerKey: string;
  readonly channelId: number;
  readonly proposedStart: string;
  readonly proposedEnd: string;
  readonly quoteExpiry: string;
  readonly commissionModel: "정률" | "반특" | "완특" | "직매입" | "반반특" | "정액";
  readonly commissionRate: string;
  readonly fixedFee: string;
  readonly perSettledUnitFee: string;
  readonly settlementDays: number | "";
  readonly returnsTerms: string;
  readonly cancellationTerms: string;
  readonly makeGoodTerms: string;
  readonly inventoryTerms: string;
  readonly exclusivityTerms: string;
  readonly otherTerms: string;
  readonly state: "draft" | "confirmed" | "withdrawn" | "expired";
  readonly sourceDocumentSha256: string;
  readonly sourceRef: string;
  readonly confirmationReason: string;
  readonly revisionReason: string;
}

export function mapHsOfferDraft(requestId: RequestId, draft: HsOfferDraft) {
  const head = draft.mode === "revise" ? optionalId(draft.hsOfferRevisionId) : null;
  return {
    schema_version: 1 as const,
    request_id: requestId,
    expected_head_id: head,
    body: {
      mode: draft.mode,
      selling_case_id: draft.sellingCaseId,
      hs_offer_id: optionalId(draft.hsOfferId),
      hs_offer_revision_id: optionalId(draft.hsOfferRevisionId),
      offer_key: draft.offerKey,
      channel_id: draft.channelId,
      proposed_start: draft.proposedStart,
      proposed_end: draft.proposedEnd,
      quote_expiry: optional(draft.quoteExpiry),
      commission_model: draft.commissionModel,
      commission_rate: draft.commissionRate === "" ? null : percentageToDecimalRate(draft.commissionRate),
      fixed_fee: optional(draft.fixedFee),
      per_settled_unit_fee: optional(draft.perSettledUnitFee),
      settlement_days: optionalId(draft.settlementDays),
      returns_terms: optional(draft.returnsTerms),
      cancellation_terms: optional(draft.cancellationTerms),
      make_good_terms: optional(draft.makeGoodTerms),
      inventory_terms: optional(draft.inventoryTerms),
      exclusivity_terms: optional(draft.exclusivityTerms),
      other_terms: optional(draft.otherTerms),
      state: draft.state,
      source_document_sha256: optional(draft.sourceDocumentSha256),
      source_ref: optional(draft.sourceRef),
      confirmation_reason: draft.confirmationReason,
      revision_reason: draft.revisionReason,
    },
  };
}

export interface PplVendorDraft {
  readonly vendorKey: string;
  readonly nameKo: string;
  readonly vendorType: "broadcaster" | "producer" | "agency" | "other";
  readonly contactNote: string;
  readonly sourceRef: string;
  readonly confirmationReason: string;
}

export function mapCreatePplVendorDraft(requestId: RequestId, draft: PplVendorDraft) {
  return { schema_version: 1 as const, request_id: requestId, expected_head_id: null, body: {
    vendor_key: draft.vendorKey, name_ko: draft.nameKo, vendor_type: draft.vendorType,
    contact_note: optional(draft.contactNote), source_ref: optional(draft.sourceRef), confirmation_reason: draft.confirmationReason,
  } };
}

export interface PplVendorRevisionDraft extends PplVendorDraft {
  readonly vendorId: number;
  readonly vendorRevisionId: number;
  readonly active: boolean;
  readonly revisionReason: string;
}

export function mapRevisePplVendorDraft(requestId: RequestId, draft: PplVendorRevisionDraft) {
  return { schema_version: 1 as const, request_id: requestId, expected_head_id: draft.vendorRevisionId, body: {
    vendor_key: draft.vendorKey, name_ko: draft.nameKo, vendor_type: draft.vendorType,
    contact_note: optional(draft.contactNote), source_ref: optional(draft.sourceRef), confirmation_reason: draft.confirmationReason,
    vendor_id: draft.vendorId, vendor_revision_id: draft.vendorRevisionId, active: draft.active, revision_reason: draft.revisionReason,
  } };
}

export interface PplTargetDraft {
  readonly client_ref: string;
  readonly slot_id: number | null;
  readonly window_label: string | null;
  readonly weight: string | null;
  readonly primary_target: boolean;
  readonly commission_model_assumption: "정률" | "반특" | "완특" | "직매입" | "반반특" | "정액" | null;
  readonly source_ref: string | null;
  readonly confirmation_reason: string;
}

export interface PplChoiceSetDraft {
  readonly choiceSetKey: string;
  readonly vendorId: number;
  readonly productId: number;
  readonly title: string;
  readonly objective: "direct_sales" | "brand_awareness" | "hybrid";
  readonly targetWindowStart: string;
  readonly targetWindowEnd: string;
  readonly decisionDeadline: string;
  readonly choiceSetBudgetAmount: string;
  readonly downsideLimitAmount: string;
  readonly experimentalAllowed: boolean;
  readonly targetAudienceDescription: string;
  readonly sourceRef: string;
  readonly confirmationReason: string;
  readonly targets: readonly PplTargetDraft[];
}

function mappedTargets(targets: readonly PplTargetDraft[]) {
  return targets.map((target) => ({
    client_ref: target.client_ref,
    slot_id: target.slot_id,
    window_label: target.window_label,
    weight: target.weight,
    primary_target: target.primary_target,
    commission_model_assumption: target.commission_model_assumption,
    source_ref: target.source_ref,
    confirmation_reason: target.confirmation_reason,
  }));
}

export function mapCreatePplChoiceSetDraft(requestId: RequestId, draft: PplChoiceSetDraft) {
  return { schema_version: 1 as const, request_id: requestId, expected_head_id: null, body: {
    choice_set_key: draft.choiceSetKey, vendor_id: draft.vendorId, product_id: draft.productId, title: draft.title,
    objective: draft.objective, target_window_start: draft.targetWindowStart, target_window_end: draft.targetWindowEnd,
    decision_deadline: optional(draft.decisionDeadline), choice_set_budget_amount: optional(draft.choiceSetBudgetAmount),
    downside_limit_amount: optional(draft.downsideLimitAmount), experimental_allowed: draft.experimentalAllowed,
    target_audience_description: optional(draft.targetAudienceDescription), source_ref: optional(draft.sourceRef),
    confirmation_reason: draft.confirmationReason, targets: mappedTargets(draft.targets),
  } };
}

export interface PplChoiceSetRevisionDraft extends Omit<PplChoiceSetDraft, "choiceSetKey" | "vendorId" | "productId"> {
  readonly choiceSetId: number;
  readonly choiceSetRevisionId: number;
  readonly reopen: boolean;
  readonly revisionReason: string;
}

export function mapRevisePplChoiceSetDraft(requestId: RequestId, draft: PplChoiceSetRevisionDraft) {
  return { schema_version: 1 as const, request_id: requestId, expected_head_id: draft.choiceSetRevisionId, body: {
    title: draft.title, objective: draft.objective, target_window_start: draft.targetWindowStart, target_window_end: draft.targetWindowEnd,
    decision_deadline: optional(draft.decisionDeadline), choice_set_budget_amount: optional(draft.choiceSetBudgetAmount), downside_limit_amount: optional(draft.downsideLimitAmount),
    experimental_allowed: draft.experimentalAllowed, target_audience_description: optional(draft.targetAudienceDescription), source_ref: optional(draft.sourceRef),
    confirmation_reason: draft.confirmationReason, targets: mappedTargets(draft.targets), choice_set_id: draft.choiceSetId,
    choice_set_revision_id: draft.choiceSetRevisionId, reopen: draft.reopen, revision_reason: draft.revisionReason,
  } };
}

export interface PplOfferDraft {
  readonly mode: "create" | "revise";
  readonly choiceSetId: number;
  readonly optionId: number | "";
  readonly offerRevisionId: number | "";
  readonly optionKey: string;
  readonly quoteExpiry: string;
  readonly sourceQuotedAmount: string;
  readonly quotedBaseAmount: string;
  readonly quoteVatBasis: "included" | "excluded" | "not_applicable" | "unknown";
  readonly quotedVatAmount: string;
  readonly nonrecoverableVatAmount: string;
  readonly agencyFee: string;
  readonly productionCost: string;
  readonly otherCost: string;
  readonly state: "draft" | "confirmed" | "withdrawn" | "expired";
  readonly sourceDocumentSha256: string;
  readonly sourceRef: string;
  readonly revisionReason: string;
  readonly deliverables: readonly PplDeliverableDraft[];
  readonly constraintFacts: readonly PplConstraintFactDraft[];
}

export interface PplProgramDraft {
  readonly mode: "canonical" | "keep_raw";
  readonly program_id: number | null;
  readonly raw_title: string | null;
  readonly reason: string | null;
}

export interface PplDeliverableDraft {
  readonly client_ref: string;
  readonly channel_id: number;
  readonly program: PplProgramDraft;
  readonly proposed_air_start: string;
  readonly proposed_air_end: string;
  readonly placement_mode: "studio" | "prerecorded" | "live_remote" | "package" | "other";
  readonly integration_level: "mention" | "close_up" | "demonstration" | "storyline" | "other";
  readonly duration_seconds: number | null;
  readonly exposure_count: number | null;
  readonly product_used_by_cast: boolean | null;
  readonly brand_name_spoken: boolean | null;
  readonly close_up_guaranteed: boolean | null;
  readonly category_exclusivity: string | null;
  readonly replay_included: boolean | null;
  readonly ott_included: boolean | null;
  readonly online_clip_included: boolean | null;
  readonly clip_usage_rights: string | null;
  readonly make_good_terms: string | null;
  readonly cancellation_terms: string | null;
  readonly guarantee_text: string | null;
  readonly notes: string | null;
}

export interface PplConstraintFactDraft {
  readonly constraint_code: "inventory_available" | "timing_operationally_usable" | "regulatory_approved" | "target_audience_fit" | "price_promotion_compatible" | "competing_promotion_clear" | "category_exclusivity_clear" | "required_deliverables_complete" | "make_good_refund_adequate" | "outcome_measurable";
  readonly value: "pass" | "fail" | "unknown";
  readonly scope_type: "offer" | "target" | "deliverable";
  readonly target_id: number | null;
  readonly deliverable_client_ref: string | null;
  readonly source_ref: string | null;
  readonly confirmation_reason: string;
}

export function mapPplOfferDraft(requestId: RequestId, draft: PplOfferDraft) {
  return { schema_version: 1 as const, request_id: requestId, expected_head_id: draft.mode === "revise" ? optionalId(draft.offerRevisionId) : null, body: {
    mode: draft.mode, choice_set_id: draft.choiceSetId, option_id: optionalId(draft.optionId), offer_revision_id: optionalId(draft.offerRevisionId), option_key: draft.optionKey,
    quote_expiry: optional(draft.quoteExpiry), source_quoted_amount: optional(draft.sourceQuotedAmount), quoted_base_amount: optional(draft.quotedBaseAmount),
    quote_vat_basis: draft.quoteVatBasis, quoted_vat_amount: optional(draft.quotedVatAmount), nonrecoverable_vat_amount: optional(draft.nonrecoverableVatAmount),
    agency_fee: optional(draft.agencyFee), production_cost: optional(draft.productionCost), other_cost: optional(draft.otherCost), currency: "KRW" as const,
    state: draft.state, source_document_sha256: optional(draft.sourceDocumentSha256), source_ref: optional(draft.sourceRef), revision_reason: draft.revisionReason,
    deliverables: draft.deliverables.map((entry) => ({
      client_ref: entry.client_ref, channel_id: entry.channel_id,
      program: { mode: entry.program.mode, program_id: entry.program.program_id, raw_title: entry.program.raw_title, reason: entry.program.reason },
      proposed_air_start: entry.proposed_air_start, proposed_air_end: entry.proposed_air_end,
      placement_mode: entry.placement_mode, integration_level: entry.integration_level,
      duration_seconds: entry.duration_seconds, exposure_count: entry.exposure_count,
      product_used_by_cast: entry.product_used_by_cast, brand_name_spoken: entry.brand_name_spoken,
      close_up_guaranteed: entry.close_up_guaranteed, category_exclusivity: entry.category_exclusivity,
      replay_included: entry.replay_included, ott_included: entry.ott_included,
      online_clip_included: entry.online_clip_included, clip_usage_rights: entry.clip_usage_rights,
      make_good_terms: entry.make_good_terms, cancellation_terms: entry.cancellation_terms,
      guarantee_text: entry.guarantee_text, notes: entry.notes,
    })),
    constraint_facts: draft.constraintFacts.map((entry) => ({
      constraint_code: entry.constraint_code, value: entry.value, scope_type: entry.scope_type,
      target_id: entry.target_id, deliverable_client_ref: entry.deliverable_client_ref,
      source_ref: entry.source_ref, confirmation_reason: entry.confirmation_reason,
    })),
  } };
}

export interface CandidateLinkDraft {
  readonly clientRef: string;
  readonly hsOfferRevisionId: number;
  readonly pplChoiceSetRevisionId: number;
  readonly pplOfferRevisionId: number;
  readonly pplDeliverableIds: readonly number[];
  readonly sourceRef: string;
}

export function mapCandidateLinksDraft(requestId: RequestId, sellingCaseRevisionId: number, priorLinkSetId: number | null, links: readonly CandidateLinkDraft[], confirmationReason: string) {
  return { operation: "record_selling_package_candidate_links" as const, command: { schema_version: 1 as const, request_id: requestId, expected_head_id: priorLinkSetId, body: {
    selling_case_revision_id: sellingCaseRevisionId, prior_link_set_id: priorLinkSetId,
    links: links.map((link) => ({ client_ref: link.clientRef, hs_offer_revision_id: link.hsOfferRevisionId, ppl_choice_set_revision_id: link.pplChoiceSetRevisionId, ppl_offer_revision_id: link.pplOfferRevisionId, ppl_deliverable_ids: [...link.pplDeliverableIds], source_ref: optional(link.sourceRef) })),
    confirmation_reason: confirmationReason,
  } } };
}

export interface PackageScenariosDraft {
  readonly sellingCaseRevisionId: number;
  readonly priorScenarioSetId: number | null;
  readonly formulaVersionId: number;
  readonly baselines: readonly PackageBaselineDraft[];
  readonly values: readonly PackageScenarioValueDraft[];
  readonly confirmationReason: string;
}

export interface PackageBaselineDraft {
  readonly client_ref: string;
  readonly hs_offer_revision_id: number;
  readonly ppl_offer_revision_id: number | null;
  readonly ppl_mode: "ppl" | "no_ppl";
  readonly formula_rule_id: number;
  readonly metric_code: string;
  readonly unit_code: string;
  readonly source_ref: string | null;
  readonly assumption_rationale: string;
}

export interface PackageScenarioValueDraft {
  readonly baseline_client_ref: string;
  readonly scenario: "downside" | "base" | "upside";
  readonly value: string;
}

export function mapPackageScenariosDraft(requestId: RequestId, draft: PackageScenariosDraft) {
  return { operation: "record_selling_package_manual_scenarios" as const, command: { schema_version: 1 as const, request_id: requestId, expected_head_id: draft.priorScenarioSetId, body: {
    selling_case_revision_id: draft.sellingCaseRevisionId, prior_scenario_set_id: draft.priorScenarioSetId,
    formula_version_id: draft.formulaVersionId, scenario_mode: "owner_manual_package" as const,
    baselines: draft.baselines.map((entry) => ({
      client_ref: entry.client_ref, hs_offer_revision_id: entry.hs_offer_revision_id,
      ppl_offer_revision_id: entry.ppl_offer_revision_id, ppl_mode: entry.ppl_mode,
      formula_rule_id: entry.formula_rule_id, metric_code: entry.metric_code, unit_code: entry.unit_code,
      source_ref: entry.source_ref, assumption_rationale: entry.assumption_rationale,
    })),
    values: draft.values.map((entry) => ({ baseline_client_ref: entry.baseline_client_ref, scenario: entry.scenario, value: entry.value })),
    confirmation_reason: draft.confirmationReason,
  } } };
}

export function mapSealDraft(requestId: RequestId, sellingCaseId: number, sellingCaseRevisionId: number) {
  return { operation: "seal_selling_package_evaluation" as const, command: { schema_version: 1 as const, request_id: requestId, expected_head_id: sellingCaseRevisionId, body: { selling_case_id: sellingCaseId, selling_case_revision_id: sellingCaseRevisionId } } };
}

export interface OwnerIntentDraft {
  readonly sellingCaseId: number;
  readonly sellingCaseRevisionId: number;
  readonly evaluationBatchId: number;
  readonly packageEvaluationId: number | null;
  readonly ownerAction: "accept" | "negotiate" | "test" | "skip" | "request_info";
  readonly reason: string;
}

export function mapOwnerIntentDraft(requestId: RequestId, draft: OwnerIntentDraft) {
  return { operation: "record_selling_package_owner_decision" as const, command: { schema_version: 1 as const, request_id: requestId, expected_head_id: draft.evaluationBatchId, body: {
    selling_case_id: draft.sellingCaseId, selling_case_revision_id: draft.sellingCaseRevisionId, evaluation_batch_id: draft.evaluationBatchId,
    package_evaluation_id: draft.packageEvaluationId, owner_action: draft.ownerAction, reason: draft.reason,
  } } };
}
