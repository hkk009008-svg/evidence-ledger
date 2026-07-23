import { useEffect, useRef, useState, type ReactNode } from "react";

import type { OwnerSettingInput, OwnerSettingsView, SellingWorkspacePageSurface, SellingWorkspaceSources } from "./AppController";
import { LoginView } from "../features/auth/LoginView";
import { editorFromView, markOwnerSettingSaveError, reconcileSavedField, type OwnerSettingsEditor } from "../features/owner-settings/owner-settings-form";
import { OwnerSettingsPage, type OwnerSettingsPageState } from "../features/owner-settings/OwnerSettingsPage";
import { RecoveryPanel } from "../features/recovery/RecoveryPanel";
import { SellingDecisionWorkspace, type NamedOption, type ProductItem, type SellingWorkspaceModel, type SellingWorkspaceState } from "../features/selling-decision/SellingDecisionWorkspace";
import type { CommissionEstimate, CommissionModel, CommissionEstimateScope } from "../features/selling-decision/commission-estimate";
import type { EvidenceGrade, HistoryKind, OfferState } from "../features/selling-decision/selling-copy";
import { appendPage, beginPageLoad, createPagedState } from "../features/selling-decision/pagination";
import { AppShell, StandaloneShell, type PrimaryWorkspace } from "./AppShell";
import { useAppController } from "./AppContext";

export function App() {
  return <main>설정을 확인할 수 없습니다</main>;
}

export type OwnerSettingsPageController = Pick<
  ReturnType<typeof useAppController>["controller"],
  "loadOwnerSettings" | "saveOwnerSetting" | "reviewOwnerSettings" | "activateOwnerSettings" | "restoreOwnerSettings"
>;

export type SellingWorkspaceController = Pick<ReturnType<typeof useAppController>["controller"], "loadSellingWorkspaceSources" | "loadSellingWorkspacePage" | "executeSellingCommand"> & Partial<Pick<ReturnType<typeof useAppController>["controller"], "selectSellingCase" | "loadHsCommissionRateEstimate">>;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function dataOf(value: unknown): Record<string, unknown> {
  if (!isRecord(value) || value.schema_version !== 1 || !isRecord(value.data) || !Array.isArray(value.warnings)) throw new Error("판매 판단 응답을 표시할 수 없습니다");
  return value.data;
}

function recordsOf(value: unknown): Record<string, unknown>[] {
  const data = dataOf(value);
  if (!Array.isArray(data.items)) throw new Error("판매 판단 응답을 표시할 수 없습니다");
  const records: Record<string, unknown>[] = [];
  for (const item of data.items) {
    if (!isRecord(item)) throw new Error("판매 판단 응답을 표시할 수 없습니다");
    records.push(item);
  }
  return records;
}

function warningsOf(value: unknown): { readonly code: string; readonly field: string | null; readonly messageKo: string }[] {
  if (!isRecord(value) || !Array.isArray(value.warnings)) throw new Error("판매 판단 응답을 표시할 수 없습니다");
  return value.warnings.map((warning) => {
    if (!isRecord(warning) || typeof warning.code !== "string" || (warning.field !== null && typeof warning.field !== "string") || typeof warning.message_ko !== "string") throw new Error("판매 판단 응답을 표시할 수 없습니다");
    return { code: warning.code, field: warning.field, messageKo: warning.message_ko };
  });
}

function requiredNumeric(value: unknown): number { if (typeof value !== "number") throw new Error("판매 판단 응답을 표시할 수 없습니다"); return value; }
function nullableNumeric(value: unknown): number | null { if (value !== null && typeof value !== "number") throw new Error("판매 판단 응답을 표시할 수 없습니다"); return value; }
function requiredString(value: unknown): string { if (typeof value !== "string") throw new Error("판매 판단 응답을 표시할 수 없습니다"); return value; }
function nullableString(value: unknown): string | null { if (value !== null && typeof value !== "string") throw new Error("판매 판단 응답을 표시할 수 없습니다"); return value; }
function requiredOneOf<const Values extends readonly string[]>(value: unknown, values: Values): Values[number] {
  const candidate = requiredString(value);
  if (!values.includes(candidate)) throw new Error("판매 판단 응답을 표시할 수 없습니다");
  return candidate as Values[number];
}

function commissionEstimateFromEnvelope(value: unknown): CommissionEstimate {
  const data = dataOf(value);
  return {
    selling_case_revision_id: requiredNumeric(data.selling_case_revision_id),
    product_id: requiredNumeric(data.product_id),
    channel_id: requiredNumeric(data.channel_id),
    commission_model: requiredOneOf(data.commission_model, ["정률", "반특", "완특", "직매입", "반반특", "정액"] as const) satisfies CommissionModel,
    estimate_rate: nullableString(data.estimate_rate),
    sample_count: requiredNumeric(data.sample_count),
    scope: requiredOneOf(data.scope, ["product_channel_model", "product_model", "channel_model", "model", "no_sample", "fixed_fee"] as const) satisfies CommissionEstimateScope | "no_sample" | "fixed_fee",
    source_kind: requiredOneOf(data.source_kind, ["excel_import"] as const),
    provenance_kind: requiredOneOf(data.provenance_kind, ["workbook_history_mean"] as const),
    quote_status: requiredOneOf(data.quote_status, ["estimate_not_quote"] as const),
  };
}

const evidenceSurfaces = ["evidence_input_bindings", "evidence_hs_terms", "evidence_ppl_terms", "evidence_constraints", "evidence_scenarios", "evidence_historical_shadow", "evidence_calculation", "evidence_ranking"] as const;
const historySurfaces = ["history_selling_case", "history_hs_offer", "history_candidate_links", "history_scenario", "history_evaluation", "history_owner_decision"] as const;
const pageLabels: Record<SellingWorkspacePageSurface, string> = {
  products: "상품", channels: "채널", vendors: "PPL 공급사", programs: "TV 프로그램", choice_sets: "PPL 선택 집합", cases: "판매 판단", hs_offers: "홈쇼핑 제안", scenario_requirements: "시나리오 요구", recommendation: "추천",
  evidence_input_bindings: "입력 근거", evidence_hs_terms: "홈쇼핑 조건 근거", evidence_ppl_terms: "PPL 조건 근거", evidence_constraints: "제약 근거", evidence_scenarios: "시나리오 근거", evidence_historical_shadow: "과거 비교 근거", evidence_calculation: "계산 근거", evidence_ranking: "순위 근거",
  history_selling_case: "판매 구성 이력", history_hs_offer: "홈쇼핑 이력", history_candidate_links: "후보 연결 이력", history_scenario: "시나리오 이력", history_evaluation: "평가 이력", history_owner_decision: "소유자 결정 이력",
};

function pageControl(surface: SellingWorkspacePageSurface, envelope: unknown): { surface: SellingWorkspacePageSurface; label: string; after: string } | null {
  const data = dataOf(envelope);
  if (data.next_cursor === null) return null;
  if (typeof data.next_cursor !== "string" || typeof data.snapshot_at !== "string") throw new Error("판매 판단 응답을 표시할 수 없습니다");
  return { surface, label: pageLabels[surface], after: data.next_cursor };
}

function identityField(surface: SellingWorkspacePageSurface): string {
  if (surface === "products") return "product_id";
  if (surface === "channels" || surface === "vendors" || surface === "programs") return "id";
  if (surface === "choice_sets") return "choice_set_revision_id";
  if (surface === "cases") return "selling_case_revision_id";
  if (surface === "hs_offers") return "hs_offer_revision_id";
  if (surface === "scenario_requirements") return "candidate_ref";
  if (surface === "recommendation") return "package_evaluation_id";
  if (surface.startsWith("evidence_")) return "evidence_item_id";
  return "history_item_id";
}

function mergeEnvelope(current: unknown, next: unknown, surface: SellingWorkspacePageSurface): unknown {
  const currentData = dataOf(current);
  const nextData = dataOf(next);
  if (typeof currentData.snapshot_at !== "string" || typeof nextData.snapshot_at !== "string" || !Array.isArray(currentData.items) || !Array.isArray(nextData.items) || (nextData.next_cursor !== null && typeof nextData.next_cursor !== "string")) throw new Error("페이지를 추가할 수 없습니다");
  const field = identityField(surface);
  const bindingFields: readonly string[] = surface === "channels" || surface === "vendors" || surface === "programs" ? ["kind"] : surface === "hs_offers" ? ["selling_case_id", "selling_case_revision_id"] : surface === "scenario_requirements" ? ["feature_status", "formula_version_id", "risk_policy_id", "policy_activation_id"] : surface === "recommendation" ? ["evaluation_batch_id", "selling_case_id", "selling_case_revision_id", "formula_version_id", "risk_policy_id", "policy_activation_id", "decision_cutoff_at", "snapshot_sha256", "snapshot_hash_contract", "stale"] : surface.startsWith("evidence_") ? ["evaluation_batch_id", "package_evaluation_id", "section"] : surface.startsWith("history_") ? ["selling_case_id", "kind"] : [];
  if (bindingFields.some((bindingField) => JSON.stringify(currentData[bindingField]) !== JSON.stringify(nextData[bindingField]))) throw new Error("페이지를 추가할 수 없습니다");
  const identity = (item: unknown): string | number => {
    if (!isRecord(item) || (typeof item[field] !== "string" && typeof item[field] !== "number")) throw new Error("페이지를 추가할 수 없습니다");
    return item[field];
  };
  const base = createPagedState<unknown>(surface, surface);
  const firstLoading = beginPageLoad(base);
  if (firstLoading === null) throw new Error("페이지를 추가할 수 없습니다");
  const first = appendPage(firstLoading, { snapshot_at: currentData.snapshot_at, filter_key: surface, header_key: surface, items: currentData.items, next_cursor: requiredString(currentData.next_cursor) }, identity);
  const nextLoading = beginPageLoad(first);
  if (nextLoading === null) throw new Error("페이지를 추가할 수 없습니다");
  const merged = appendPage(nextLoading, { snapshot_at: nextData.snapshot_at, filter_key: surface, header_key: surface, items: nextData.items, next_cursor: nextData.next_cursor }, identity);
  const warnings = [...warningsOf(current), ...warningsOf(next)].filter((warning, index, all) => all.findIndex((candidate) => candidate.code === warning.code && candidate.field === warning.field && candidate.messageKo === warning.messageKo) === index).sort((left, right) => left.code.localeCompare(right.code) || String(left.field ?? "").localeCompare(String(right.field ?? "")) || left.messageKo.localeCompare(right.messageKo));
  return { schema_version: 1, data: { ...currentData, items: merged.items, next_cursor: merged.nextCursor }, warnings: warnings.map((warning) => ({ code: warning.code, field: warning.field, message_ko: warning.messageKo })) };
}

function mergeWorkspacePage(sources: SellingWorkspaceSources, surface: SellingWorkspacePageSurface, page: unknown): SellingWorkspaceSources {
  if (surface === "products") return { ...sources, products: mergeEnvelope(sources.products, page, surface) };
  if (surface === "channels") return { ...sources, channels: mergeEnvelope(sources.channels, page, surface) };
  if (surface === "vendors") return { ...sources, vendors: mergeEnvelope(sources.vendors, page, surface) };
  if (surface === "programs") return { ...sources, programs: mergeEnvelope(sources.programs, page, surface) };
  if (surface === "choice_sets") return { ...sources, choiceSets: mergeEnvelope(sources.choiceSets, page, surface) };
  if (surface === "cases") return { ...sources, cases: mergeEnvelope(sources.cases, page, surface) };
  if (surface === "hs_offers") return { ...sources, hsOffers: mergeEnvelope(sources.hsOffers, page, surface) };
  if (surface === "scenario_requirements") return { ...sources, scenarioRequirements: mergeEnvelope(sources.scenarioRequirements, page, surface) };
  if (surface === "recommendation") return { ...sources, recommendation: mergeEnvelope(sources.recommendation, page, surface) };
  const evidenceIndex = evidenceSurfaces.indexOf(surface as typeof evidenceSurfaces[number]);
  if (evidenceIndex >= 0) return { ...sources, evidence: sources.evidence.map((entry, index) => index === evidenceIndex ? mergeEnvelope(entry, page, surface) : entry) };
  const historyIndex = historySurfaces.indexOf(surface as typeof historySurfaces[number]);
  if (historyIndex < 0) throw new Error("페이지를 추가할 수 없습니다");
  return { ...sources, history: sources.history.map((entry, index) => index === historyIndex ? mergeEnvelope(entry, page, surface) : entry) };
}

function workspaceModel(value: Awaited<ReturnType<SellingWorkspaceController["loadSellingWorkspaceSources"]>>): SellingWorkspaceModel {
  const products: ProductItem[] = recordsOf(value.products).map((item) => {
    return { product_id: requiredNumeric(item.product_id), name_ko: requiredString(item.name_ko) };
  });
  const channelOptions: NamedOption[] = recordsOf(value.channels).map((item) => {
    return { id: requiredNumeric(item.id), label: requiredString(item.label_ko) };
  });
  const programOptions: NamedOption[] = recordsOf(value.programs).map((item) => {
    return { id: requiredNumeric(item.id), label: requiredString(item.label_ko) };
  });
  const sellingCases = recordsOf(value.cases).map((caseItem) => ({
    selling_case_id: requiredNumeric(caseItem.selling_case_id), selling_case_revision_id: requiredNumeric(caseItem.selling_case_revision_id),
    product_id: requiredNumeric(caseItem.product_id), product_name_ko: requiredString(caseItem.product_name_ko), title: requiredString(caseItem.title),
    sale_price: requiredString(caseItem.sale_price), unit_or_set_cost: requiredString(caseItem.unit_or_set_cost), available_units: nullableNumeric(caseItem.available_units),
    promotion_description: nullableString(caseItem.promotion_description), other_constraints: nullableString(caseItem.other_constraints), decision_deadline: nullableString(caseItem.decision_deadline),
    source_ref: nullableString(caseItem.source_ref), confirmation_reason: requiredString(caseItem.confirmation_reason), latest_link_set_id: nullableNumeric(caseItem.latest_link_set_id),
    latest_scenario_set_id: nullableNumeric(caseItem.latest_scenario_set_id), latest_evaluation_batch_id: nullableNumeric(caseItem.latest_evaluation_batch_id),
  }));
  const sellingCase = sellingCases.find((item) => item.selling_case_id === value.selectedSellingCaseId && item.selling_case_revision_id === value.selectedSellingCaseRevisionId) ?? null;
  const hsOffers = value.hsOffers === null ? [] : recordsOf(value.hsOffers).map((item) => ({
    hs_offer_id: requiredNumeric(item.hs_offer_id), hs_offer_revision_id: requiredNumeric(item.hs_offer_revision_id), channel_id: requiredNumeric(item.channel_id),
    proposed_start: requiredString(item.proposed_start), proposed_end: requiredString(item.proposed_end), quote_expiry: nullableString(item.quote_expiry), commission_model: requiredString(item.commission_model),
    commission_rate: nullableString(item.commission_rate), fixed_fee: nullableString(item.fixed_fee), settlement_days: nullableNumeric(item.settlement_days),
    returns_terms: nullableString(item.returns_terms), cancellation_terms: nullableString(item.cancellation_terms), make_good_terms: nullableString(item.make_good_terms), inventory_terms: nullableString(item.inventory_terms),
    source_ref: nullableString(item.source_ref), state: requiredOneOf(item.state, ["draft", "confirmed", "withdrawn", "expired"] as const) satisfies OfferState,
  }));
  const scenarioData = value.scenarioRequirements === null ? null : dataOf(value.scenarioRequirements);
  const scenarioRequirements = scenarioData === null ? [] : recordsOf(value.scenarioRequirements).map((item) => {
    if (!Array.isArray(item.rules) || item.rules.some((rule) => !isRecord(rule))) throw new Error("판매 판단 응답을 표시할 수 없습니다");
    const mode: "ppl" | "no_ppl" = requiredString(item.ppl_mode) === "ppl" ? "ppl" : requiredString(item.ppl_mode) === "no_ppl" ? "no_ppl" : (() => { throw new Error("판매 판단 응답을 표시할 수 없습니다"); })();
    return { candidate_ref: requiredString(item.candidate_ref), hs_offer_revision_id: requiredNumeric(item.hs_offer_revision_id), ppl_offer_revision_id: nullableNumeric(item.ppl_offer_revision_id), ppl_mode: mode, rules: item.rules.map((rule) => {
      if (!isRecord(rule) || typeof rule.input_allowed !== "boolean") throw new Error("판매 판단 응답을 표시할 수 없습니다");
      return { formula_rule_id: nullableNumeric(rule.formula_rule_id), metric_code: nullableString(rule.metric_code), unit_code: nullableString(rule.unit_code), input_allowed: rule.input_allowed, blocked_reason_code: nullableString(rule.blocked_reason_code) };
    }) };
  });
  const recommendationData = value.recommendation === null ? null : dataOf(value.recommendation);
  const recommendation = recommendationData === null ? null : (() => {
    const action = (candidate: unknown): "BUY" | "NEGOTIATE" | "TEST" | "NEEDS_INFO" | "SKIP" => { const value = requiredString(candidate); if (value === "BUY" || value === "NEGOTIATE" || value === "TEST" || value === "NEEDS_INFO" || value === "SKIP") return value; throw new Error("판매 판단 응답을 표시할 수 없습니다"); };
    const items = recordsOf(value.recommendation).map((item) => {
      const mode: "ppl" | "no_ppl" = requiredString(item.ppl_mode) === "ppl" ? "ppl" : requiredString(item.ppl_mode) === "no_ppl" ? "no_ppl" : (() => { throw new Error("판매 판단 응답을 표시할 수 없습니다"); })();
      if (!Array.isArray(item.reason_codes) || item.reason_codes.some((entry) => typeof entry !== "string") || !Array.isArray(item.missing_fields) || item.missing_fields.some((entry) => !isRecord(entry) || typeof entry.code !== "string")) throw new Error("판매 판단 응답을 표시할 수 없습니다");
      const reasonCodes = item.reason_codes.map(requiredString);
      const missingFields = item.missing_fields.map((entry) => {
        if (!isRecord(entry)) throw new Error("판매 판단 응답을 표시할 수 없습니다");
        return { code: requiredString(entry.code), path: requiredString(entry.path), scope_id: nullableNumeric(entry.scope_id) };
      });
      if (!isRecord(item.tie_break)) throw new Error("판매 판단 응답을 표시할 수 없습니다");
      return { package_evaluation_id: requiredNumeric(item.package_evaluation_id), rank: requiredNumeric(item.rank), hs_offer_revision_id: requiredNumeric(item.hs_offer_revision_id), ppl_offer_revision_id: nullableNumeric(item.ppl_offer_revision_id), ppl_mode: mode,
        hs_channel_id: requiredNumeric(item.hs_channel_id), hs_start: requiredString(item.hs_start), hs_end: requiredString(item.hs_end), ppl_channel_id: nullableNumeric(item.ppl_channel_id), ppl_program_id: nullableNumeric(item.ppl_program_id), ppl_start: nullableString(item.ppl_start), ppl_end: nullableString(item.ppl_end), ppl_timing_hours: nullableString(item.ppl_timing_hours),
        hs_commission_amount: nullableString(item.hs_commission_amount), hs_fixed_fee: nullableString(item.hs_fixed_fee), ppl_all_in_cost: nullableString(item.ppl_all_in_cost), total_committed_cost: nullableString(item.total_committed_cost), downside_contribution: nullableString(item.downside_contribution), base_contribution: nullableString(item.base_contribution), upside_contribution: nullableString(item.upside_contribution), downside_profit: nullableString(item.downside_profit), base_profit: nullableString(item.base_profit), upside_profit: nullableString(item.upside_profit), required_contribution_to_break_even: nullableString(item.required_contribution_to_break_even), scenario_based_quote_ceiling: nullableString(item.scenario_based_quote_ceiling),
        manual_policy_action: action(item.manual_policy_action), reason_codes: reasonCodes, missing_fields: missingFields, evidence_grade: requiredOneOf(item.evidence_grade, ["verified_source", "owner_confirmed", "descriptive_only", "incomplete"] as const) satisfies EvidenceGrade, tie_break: { action_precedence: requiredNumeric(item.tie_break.action_precedence), base_profit: nullableString(item.tie_break.base_profit), downside_profit: nullableString(item.tie_break.downside_profit), total_committed_cost: nullableString(item.tie_break.total_committed_cost), hs_start: requiredString(item.tie_break.hs_start), hs_offer_revision_id: requiredNumeric(item.tie_break.hs_offer_revision_id), ppl_offer_revision_id_or_zero: requiredNumeric(item.tie_break.ppl_offer_revision_id_or_zero) } };
    });
    const rawWinner = recommendationData.winner;
    let winner = null;
    if (rawWinner !== null) {
      if (!isRecord(rawWinner)) throw new Error("판매 판단 응답을 표시할 수 없습니다");
      const mode: "ppl" | "no_ppl" = requiredString(rawWinner.ppl_mode) === "ppl" ? "ppl" : requiredString(rawWinner.ppl_mode) === "no_ppl" ? "no_ppl" : (() => { throw new Error("판매 판단 응답을 표시할 수 없습니다"); })();
      const winnerAction = action(rawWinner.manual_policy_action); if (winnerAction !== "BUY" && winnerAction !== "NEGOTIATE" && winnerAction !== "TEST") throw new Error("판매 판단 응답을 표시할 수 없습니다");
      winner = { package_evaluation_id: requiredNumeric(rawWinner.package_evaluation_id), rank: requiredNumeric(rawWinner.rank), hs_offer_revision_id: requiredNumeric(rawWinner.hs_offer_revision_id), ppl_offer_revision_id: nullableNumeric(rawWinner.ppl_offer_revision_id), ppl_mode: mode, manual_policy_action: winnerAction };
    }
    if (typeof recommendationData.stale !== "boolean") throw new Error("판매 판단 응답을 표시할 수 없습니다");
    return { evaluation_batch_id: requiredNumeric(recommendationData.evaluation_batch_id), selling_case_id: requiredNumeric(recommendationData.selling_case_id), selling_case_revision_id: requiredNumeric(recommendationData.selling_case_revision_id), formula_version_id: requiredNumeric(recommendationData.formula_version_id), risk_policy_id: requiredNumeric(recommendationData.risk_policy_id), policy_activation_id: requiredNumeric(recommendationData.policy_activation_id), decision_cutoff_at: requiredString(recommendationData.decision_cutoff_at), snapshot_at: requiredString(recommendationData.snapshot_at), snapshot_sha256: requiredString(recommendationData.snapshot_sha256), snapshot_hash_contract: requiredString(recommendationData.snapshot_hash_contract), stale: recommendationData.stale, winner, items };
  })();
  const evidence = value.evidence.flatMap((envelope) => { const evidenceData = dataOf(envelope); return recordsOf(envelope).map((item) => {
    const disposition: "included" | "excluded" = requiredString(item.disposition) === "included" ? "included" : requiredString(item.disposition) === "excluded" ? "excluded" : (() => { throw new Error("판매 판단 응답을 표시할 수 없습니다"); })();
    return { evaluation_batch_id: requiredNumeric(evidenceData.evaluation_batch_id), package_evaluation_id: nullableNumeric(evidenceData.package_evaluation_id), section: requiredString(evidenceData.section), snapshot_at: requiredString(evidenceData.snapshot_at), evidence_item_id: requiredNumeric(item.evidence_item_id), fact_key: requiredString(item.fact_key), display_value: nullableString(item.display_value), entity_kind: requiredString(item.entity_kind), entity_id: requiredNumeric(item.entity_id), revision_id: nullableNumeric(item.revision_id), source_ref: nullableString(item.source_ref), evidence_id: nullableNumeric(item.evidence_id), disposition, reason_code: nullableString(item.reason_code), cutoff_at: requiredString(item.cutoff_at), evidence_grade: requiredOneOf(item.evidence_grade, ["verified_source", "owner_confirmed", "descriptive_only", "incomplete"] as const) satisfies EvidenceGrade };
  }); });
  const history = value.history.flatMap((envelope) => recordsOf(envelope).map((item) => {
    const historyItemId = requiredNumeric(item.history_item_id);
    const kind = requiredOneOf(item.kind, ["selling_case", "hs_offer", "candidate_links", "scenario", "evaluation", "owner_decision"] as const) satisfies HistoryKind;
    const entityId = requiredNumeric(item.entity_id);
    const revisionId = nullableNumeric(item.revision_id);
    const supersedesRevisionId = nullableNumeric(item.supersedes_revision_id);
    return { history_key: `${kind}:${historyItemId}:${entityId}:${revisionId ?? "none"}:${supersedesRevisionId ?? "none"}`, history_item_id: historyItemId, kind, entity_id: entityId, revision_id: revisionId, supersedes_revision_id: supersedesRevisionId, state: nullableString(item.state), reason: nullableString(item.reason), actor_id: requiredString(item.actor_id), recorded_at: requiredString(item.recorded_at) };
  }));
  const choiceSets = recordsOf(value.choiceSets).filter((item) => sellingCase !== null && item.product_id === sellingCase.product_id).map((item) => ({ choiceSetId: requiredNumeric(item.choice_set_id), choiceSetRevisionId: requiredNumeric(item.choice_set_revision_id), vendorName: requiredString(item.vendor_name_ko) }));
  const pplDraftContext = choiceSets.length === 0 ? null : { choiceSets, channelOptions };
  const pageControls = [pageControl("products", value.products), pageControl("channels", value.channels), pageControl("vendors", value.vendors), pageControl("programs", value.programs), pageControl("choice_sets", value.choiceSets), pageControl("cases", value.cases)];
  if (value.hsOffers !== null) pageControls.push(pageControl("hs_offers", value.hsOffers));
  if (value.scenarioRequirements !== null) pageControls.push(pageControl("scenario_requirements", value.scenarioRequirements));
  if (value.recommendation !== null) pageControls.push(pageControl("recommendation", value.recommendation));
  value.evidence.forEach((entry, index) => { const surface = evidenceSurfaces[index]; if (surface !== undefined) pageControls.push(pageControl(surface, entry)); });
  value.history.forEach((entry, index) => { const surface = historySurfaces[index]; if (surface !== undefined) pageControls.push(pageControl(surface, entry)); });
  const warningEnvelopes = [value.products, value.channels, value.vendors, value.programs, value.choiceSets, value.cases, value.hsOffers, value.scenarioRequirements, value.recommendation, ...value.evidence, ...value.history].filter((entry) => entry !== null);
  const warnings = warningEnvelopes.flatMap(warningsOf).filter((warning, index, all) => all.findIndex((candidate) => candidate.code === warning.code && candidate.field === warning.field && candidate.messageKo === warning.messageKo) === index);
  return { products, sellingCases, sellingCase, hsOffers, scenarioRequirements, scenarioRequirementsComplete: scenarioData !== null && scenarioData.next_cursor === null, recommendation, evidence, history, channelOptions, programOptions, pplDraftContext, formulaVersionId: scenarioData === null ? null : nullableNumeric(scenarioData.formula_version_id), pageControls: pageControls.filter((control) => control !== null), warnings };
}

export function DecisionWorkspaceCenter({ controller, canMutate, surface = "workflow" }: { readonly controller: SellingWorkspaceController; readonly canMutate: boolean; readonly surface?: "workflow" | "evidence" }) {
  const [state, setState] = useState<SellingWorkspaceState>({ kind: "loading" });
  const [operationBusy, setOperationBusy] = useState(false);
  const [selectionBlocked, setSelectionBlocked] = useState(false);
  const sourcesRef = useRef<SellingWorkspaceSources | null>(null);
  const sourceEpochRef = useRef(0);
  const activeOperationEpochRef = useRef<number | null>(null);
  const activeOperationKindRef = useRef<"read" | "selection" | "command" | null>(null);
  const mountedRef = useRef(false);
  const selectedCaseRef = useRef<{ readonly sellingCaseId: number; readonly sellingCaseRevisionId: number } | null>(null);

  function beginOperation(kind: "read" | "selection" | "command"): number {
    if (activeOperationEpochRef.current !== null && !(kind === "selection" && activeOperationKindRef.current === "read")) throw new Error("판매 판단 작업이 진행 중입니다");
    const epoch = ++sourceEpochRef.current;
    activeOperationEpochRef.current = epoch;
    activeOperationKindRef.current = kind;
    if (mountedRef.current) {
      setOperationBusy(true);
      setSelectionBlocked(kind !== "read");
    }
    return epoch;
  }

  function assertOperation(epoch: number): void {
    if (!mountedRef.current || sourceEpochRef.current !== epoch || activeOperationEpochRef.current !== epoch) throw new Error("판매 판단 작업이 변경되었습니다");
  }

  function finishOperation(epoch: number): void {
    if (activeOperationEpochRef.current !== epoch) return;
    activeOperationEpochRef.current = null;
    activeOperationKindRef.current = null;
    if (mountedRef.current) {
      setOperationBusy(false);
      setSelectionBlocked(false);
    }
  }

  async function rehydrateSelectedCase(sources: SellingWorkspaceSources, selected: { readonly sellingCaseId: number; readonly sellingCaseRevisionId: number }, epoch: number): Promise<SellingWorkspaceSources> {
    let hydrated = sources;
    const seenCursors = new Set<string>();
    while (!recordsOf(hydrated.cases).some((item) => item.selling_case_id === selected.sellingCaseId && item.selling_case_revision_id === selected.sellingCaseRevisionId)) {
      const continuation = pageControl("cases", hydrated.cases);
      if (continuation === null || seenCursors.has(continuation.after)) throw new Error("판매 판단을 선택할 수 없습니다");
      seenCursors.add(continuation.after);
      const page = await controller.loadSellingWorkspacePage("cases", continuation.after);
      assertOperation(epoch);
      hydrated = mergeWorkspacePage(hydrated, "cases", page);
    }
    return hydrated;
  }

  useEffect(() => {
    let current = true;
    mountedRef.current = true;
    activeOperationEpochRef.current = null;
    activeOperationKindRef.current = null;
    setOperationBusy(false);
    setSelectionBlocked(false);
    const loadEpoch = ++sourceEpochRef.current;
    setState({ kind: "loading" });
    void controller.loadSellingWorkspaceSources().then((sources) => {
      if (!current || sourceEpochRef.current !== loadEpoch) return;
      try {
        sourcesRef.current = sources;
        selectedCaseRef.current = sources.selectedSellingCaseId === undefined || sources.selectedSellingCaseRevisionId === undefined ? null : { sellingCaseId: sources.selectedSellingCaseId, sellingCaseRevisionId: sources.selectedSellingCaseRevisionId };
        const model = workspaceModel(sources);
        setState(model.products.length === 0 ? { kind: "empty" } : { kind: "ready", model });
      } catch {
        setState({ kind: "unavailable" });
      }
    }, () => { if (current && sourceEpochRef.current === loadEpoch) setState({ kind: "unavailable" }); });
    return () => {
      current = false;
      mountedRef.current = false;
      activeOperationEpochRef.current = null;
      activeOperationKindRef.current = null;
      sourceEpochRef.current += 1;
    };
  }, [controller]);
  return <SellingDecisionWorkspace surface={surface} state={state} canMutate={canMutate && !operationBusy} actions={{ busy: selectionBlocked, estimateCommissionRate: controller.loadHsCommissionRateEstimate === undefined ? undefined : async (productId, channelId, commissionModel) => commissionEstimateFromEnvelope(await controller.loadHsCommissionRateEstimate!(productId, channelId, commissionModel)), selectCase: async (sellingCaseId, sellingCaseRevisionId) => {
    if (controller.selectSellingCase === undefined) throw new Error("판매 판단을 선택할 수 없습니다");
    const operationEpoch = beginOperation("selection");
    try {
      const sources = await controller.selectSellingCase(sellingCaseId, sellingCaseRevisionId);
      assertOperation(operationEpoch);
      const model = workspaceModel(sources);
      sourcesRef.current = sources;
      selectedCaseRef.current = { sellingCaseId, sellingCaseRevisionId };
      setState({ kind: "ready", model });
    } finally {
      finishOperation(operationEpoch);
    }
  }, loadMore: async (surface, after) => {
    const operationEpoch = beginOperation("read");
    try {
      const current = sourcesRef.current;
      if (current === null) throw new Error("페이지를 추가할 수 없습니다");
      const page = await controller.loadSellingWorkspacePage(surface, after);
      assertOperation(operationEpoch);
      const merged = mergeWorkspacePage(current, surface, page);
      sourcesRef.current = merged;
      setState({ kind: "ready", model: workspaceModel(merged) });
    } finally {
      finishOperation(operationEpoch);
    }
  }, execute: async (operation, mapper) => {
    const operationEpoch = beginOperation("command");
    let refreshStarted = false;
    try {
      const result = await controller.executeSellingCommand(operation, mapper);
      assertOperation(operationEpoch);
      if (operation === "record_ppl_offer_revision") return result;
      let selected = selectedCaseRef.current;
      if (operation === "create_selling_case" || operation === "revise_selling_case") {
        const receipt = dataOf(result);
        selected = { sellingCaseId: requiredNumeric(receipt.selling_case_id), sellingCaseRevisionId: requiredNumeric(receipt.selling_case_revision_id) };
      }
      refreshStarted = true;
      let sources = await controller.loadSellingWorkspaceSources();
      assertOperation(operationEpoch);
      if (selected !== null) {
        sources = await rehydrateSelectedCase(sources, selected, operationEpoch);
        if (controller.selectSellingCase === undefined) {
          if (sources.selectedSellingCaseId !== selected.sellingCaseId || sources.selectedSellingCaseRevisionId !== selected.sellingCaseRevisionId) throw new Error("판매 판단을 선택할 수 없습니다");
        } else {
          sources = await controller.selectSellingCase(selected.sellingCaseId, selected.sellingCaseRevisionId);
          assertOperation(operationEpoch);
        }
      }
      const nextModel = workspaceModel(sources);
      sourcesRef.current = sources;
      selectedCaseRef.current = selected;
      setState(nextModel.products.length === 0 ? { kind: "empty" } : { kind: "ready", model: nextModel });
      return result;
    } catch (error: unknown) {
      if (refreshStarted && mountedRef.current && sourceEpochRef.current === operationEpoch) setState({ kind: "unavailable" });
      throw error;
    } finally {
      finishOperation(operationEpoch);
    }
  } }} />;
}

export function OwnerSettingsCenter({
  controller,
  canMutate,
}: {
  readonly controller: OwnerSettingsPageController;
  readonly canMutate: boolean;
}) {
  const [state, setState] = useState<OwnerSettingsPageState>({ kind: "loading" });
  const [busy, setBusy] = useState(false);
  const [editor, setEditor] = useState<OwnerSettingsEditor | null>(null);
  const [confirming, setConfirming] = useState(false);
  const [failedFieldCode, setFailedFieldCode] = useState<OwnerSettingInput["field_code"] | null>(null);
  const mounted = useRef(true);

  useEffect(() => {
    let current = true;
    mounted.current = true;
    setState({ kind: "loading" });
    void controller.loadOwnerSettings().then(
      (view) => {
        if (!current || !mounted.current) return;
        setEditor(editorFromView(view));
        setState({ kind: "ready", view });
        queueMicrotask(() => document.getElementById("owner-settings-title")?.focus());
      },
      () => { if (current && mounted.current) setState({ kind: "error" }); },
    );
    return () => {
      current = false;
      mounted.current = false;
    };
  }, [controller]);

  useEffect(() => {
    if (busy || failedFieldCode === null) return;
    const valueInput = document.getElementById(`owner-setting-${failedFieldCode}`);
    const unknownToggle = valueInput?.closest(".owner-setting-row")
      ?.querySelector<HTMLInputElement>('input[type="checkbox"]');
    const focusTarget = valueInput instanceof HTMLInputElement && !valueInput.disabled
      ? valueInput
      : unknownToggle;
    focusTarget?.focus();
    setFailedFieldCode(null);
  }, [busy, failedFieldCode]);

  async function replace(run: () => Promise<OwnerSettingsView>): Promise<void> {
    if (busy) return;
    setBusy(true);
    try {
      const view = await run();
      if (mounted.current) {
        setEditor(editorFromView(view));
        setState({ kind: "ready", view });
      }
    } catch {
      if (mounted.current) setState({ kind: "error" });
    } finally {
      if (mounted.current) setBusy(false);
    }
  }

  async function save(inputs: readonly OwnerSettingInput[]): Promise<void> {
    if (busy || state.kind !== "ready") return;
    setBusy(true);
    let latestView = state.view;
    for (const input of inputs) {
      try {
        latestView = await controller.saveOwnerSetting(input);
        if (!mounted.current) return;
        setState({ kind: "ready", view: latestView });
        setEditor((current) => current === null ? editorFromView(latestView) : reconcileSavedField(current, latestView, input.field_code));
      } catch {
        if (mounted.current) {
          setEditor((current) => current === null ? current : markOwnerSettingSaveError(current, input.field_code));
          setFailedFieldCode(input.field_code);
        }
        break;
      }
    }
    if (mounted.current) setBusy(false);
  }

  return (
    <OwnerSettingsPage
      state={state}
      canMutate={canMutate}
      busy={busy}
      editor={editor ?? (state.kind === "ready" ? editorFromView(state.view) : {} as OwnerSettingsEditor)}
      confirming={confirming}
      onEditorChange={setEditor}
      onSave={save}
      onReview={() => replace(() => controller.reviewOwnerSettings("설정 검토"))}
      onOpenConfirmation={() => setConfirming(true)}
      onCancelConfirmation={() => setConfirming(false)}
      onActivate={() => {
        setConfirming(false);
        return replace(() => controller.activateOwnerSettings("정책 활성화"));
      }}
      onRestore={(policyActivationId) => replace(() => controller.restoreOwnerSettings(policyActivationId, "이전 정책 복원"))}
    />
  );
}

export function ConfiguredApp() {
  const { controller, snapshot } = useAppController();
  const restartNotice = snapshot.pwaUpdateAvailable ? (
    <section aria-live="polite">
      <p>새 버전을 사용할 수 있습니다</p>
      <p>열려 있는 모든 증거원장 창을 닫고 프로그램을 다시 여세요</p>
    </section>
  ) : null;
  let content: ReactNode;
  if (snapshot.phase === "signed_out") {
    content = <LoginView onLogin={(email, password) => controller.login(email, password)} busy={snapshot.loginBusy} message={snapshot.message} />;
  } else if (snapshot.phase === "loading") {
    content = <StandaloneShell><section className="panel"><p role="status">권한을 확인하고 있습니다</p></section></StandaloneShell>;
  } else if (snapshot.phase === "offline") {
    content = <StandaloneShell><section className="panel"><p className="notice notice--error" role="status">인터넷 연결이 필요합니다</p></section></StandaloneShell>;
  } else if (snapshot.phase === "unavailable") {
    content = <StandaloneShell><section className="panel"><p className="notice notice--error" role="status">현재 기능을 사용할 수 없습니다</p></section></StandaloneShell>;
  } else if (snapshot.phase === "recovery") {
    content = (
        <RecoveryPanel
          state={snapshot.recovery ?? { kind: "invalid_journal" }}
          onRetry={() => controller.retryRecovery()}
          onRetire={(confirmation) => controller.retireRecovery(confirmation)}
          onContinue={() => controller.continueRecovery()}
        />
    );
  } else {
    content = (
        <ReadyWorkspaceSwitcher
          owner={<OwnerSettingsCenter controller={controller} canMutate={snapshot.canMutateOwnerSettings} />}
          decision={(surface) => <DecisionWorkspaceCenter controller={controller} canMutate={snapshot.canMutateDecision} surface={surface} />}
          canMutateOwnerSettings={snapshot.canMutateOwnerSettings}
          canMutateDecision={snapshot.canMutateDecision}
          message={snapshot.message}
          onLogout={() => void controller.logout()}
        />
    );
  }
  return <>{restartNotice}{content}</>;
}

export function ReadyWorkspaceSwitcher({
  owner,
  decision,
  canMutateOwnerSettings = true,
  canMutateDecision = true,
  message = null,
  onLogout = () => undefined,
}: {
  readonly owner: ReactNode;
  readonly decision: (surface: "workflow" | "evidence") => ReactNode;
  readonly canMutateOwnerSettings?: boolean;
  readonly canMutateDecision?: boolean;
  readonly message?: string | null;
  readonly onLogout?: () => void;
}) {
  const [workspace, setWorkspace] = useState<PrimaryWorkspace>("owner");
  const [decisionVisited, setDecisionVisited] = useState(false);
  function changeWorkspace(next: PrimaryWorkspace): void {
    if (next !== "owner") setDecisionVisited(true);
    setWorkspace(next);
  }
  return (
    <AppShell
      workspace={workspace}
      canMutateOwnerSettings={canMutateOwnerSettings}
      canMutateDecision={canMutateDecision}
      message={message}
      onWorkspaceChange={changeWorkspace}
      onLogout={onLogout}
    >
      <div hidden={workspace !== "owner"}>{owner}</div>
      {decisionVisited ? <div hidden={workspace === "owner"}>{decision(workspace === "evidence" ? "evidence" : "workflow")}</div> : null}
    </AppShell>
  );
}
