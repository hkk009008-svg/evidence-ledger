import { useRef, useState } from "react";

import { AsyncState, type AsyncStateKind } from "../../components/AsyncState";
import { LoadMoreButton } from "../../components/LoadMoreButton";
import type { SellingWorkspacePageSurface } from "../../app/AppController";
import type { SellingPackageCommandOperation } from "../../domain/selling-package-wire";
import type { SellingWorkflowPplCommandOperation } from "../../domain/ppl-wire";
import { EvidencePanel } from "./EvidencePanel";
import { HsOffersPage } from "./HsOffersPage";
import { PplOptionsPage } from "./PplOptionsPage";
import { ProductPage } from "./ProductPage";
import { RecommendationPage } from "./RecommendationPage";
import { RevisionHistory } from "./RevisionHistory";
import type { EvidenceGrade, HistoryKind, OfferState } from "./selling-copy";
import type { CommissionEstimate, CommissionModel } from "./commission-estimate";

export interface ProductItem { readonly product_id: number; readonly name_ko: string }
export interface NamedOption { readonly id: number; readonly label: string }
export interface SellingCaseView { readonly selling_case_id: number; readonly selling_case_revision_id: number; readonly product_id: number; readonly product_name_ko: string; readonly title: string; readonly sale_price: string; readonly unit_or_set_cost: string; readonly available_units: number | null; readonly promotion_description: string | null; readonly other_constraints: string | null; readonly decision_deadline: string | null; readonly source_ref: string | null; readonly confirmation_reason: string; readonly latest_link_set_id: number | null; readonly latest_scenario_set_id: number | null; readonly latest_evaluation_batch_id: number | null }
export interface HsOfferView { readonly hs_offer_id: number; readonly hs_offer_revision_id: number; readonly channel_id: number; readonly proposed_start: string; readonly proposed_end: string; readonly quote_expiry: string | null; readonly commission_model: string; readonly commission_rate: string | null; readonly fixed_fee: string | null; readonly settlement_days: number | null; readonly returns_terms: string | null; readonly cancellation_terms: string | null; readonly make_good_terms: string | null; readonly inventory_terms: string | null; readonly source_ref: string | null; readonly state: OfferState }
export interface ScenarioRule { readonly formula_rule_id: number | null; readonly metric_code: string | null; readonly unit_code: string | null; readonly input_allowed: boolean; readonly blocked_reason_code: string | null }
export interface ScenarioRequirement { readonly candidate_ref: string; readonly hs_offer_revision_id: number; readonly ppl_offer_revision_id: number | null; readonly ppl_mode: "ppl" | "no_ppl"; readonly rules: readonly ScenarioRule[] }
export interface MissingField { readonly code: string; readonly path: string; readonly scope_id: number | null }
export interface RecommendationTieBreak { readonly action_precedence: number; readonly base_profit: string | null; readonly downside_profit: string | null; readonly total_committed_cost: string | null; readonly hs_start: string; readonly hs_offer_revision_id: number; readonly ppl_offer_revision_id_or_zero: number }
export interface RecommendationItem { readonly package_evaluation_id: number; readonly rank: number; readonly hs_offer_revision_id: number; readonly ppl_offer_revision_id: number | null; readonly ppl_mode: "ppl" | "no_ppl"; readonly hs_channel_id: number; readonly hs_start: string; readonly hs_end: string; readonly ppl_channel_id: number | null; readonly ppl_program_id: number | null; readonly ppl_start: string | null; readonly ppl_end: string | null; readonly ppl_timing_hours: string | null; readonly hs_commission_amount: string | null; readonly hs_fixed_fee: string | null; readonly ppl_all_in_cost: string | null; readonly total_committed_cost: string | null; readonly downside_contribution: string | null; readonly base_contribution: string | null; readonly upside_contribution: string | null; readonly downside_profit: string | null; readonly base_profit: string | null; readonly upside_profit: string | null; readonly required_contribution_to_break_even: string | null; readonly scenario_based_quote_ceiling: string | null; readonly manual_policy_action: "BUY" | "NEGOTIATE" | "TEST" | "NEEDS_INFO" | "SKIP"; readonly reason_codes: readonly string[]; readonly missing_fields: readonly MissingField[]; readonly evidence_grade: EvidenceGrade; readonly tie_break: RecommendationTieBreak }
export interface RecommendationWinner { readonly package_evaluation_id: number; readonly rank: number; readonly hs_offer_revision_id: number; readonly ppl_offer_revision_id: number | null; readonly ppl_mode: "ppl" | "no_ppl"; readonly manual_policy_action: "BUY" | "NEGOTIATE" | "TEST" }
export interface RecommendationData { readonly evaluation_batch_id: number; readonly selling_case_id: number; readonly selling_case_revision_id: number; readonly formula_version_id: number; readonly risk_policy_id: number; readonly policy_activation_id: number; readonly decision_cutoff_at: string; readonly snapshot_at: string; readonly snapshot_sha256: string; readonly snapshot_hash_contract: string; readonly stale: boolean; readonly winner: RecommendationWinner | null; readonly items: readonly RecommendationItem[] }
export interface EvidenceItem { readonly evaluation_batch_id: number; readonly package_evaluation_id: number | null; readonly section: string; readonly snapshot_at: string; readonly evidence_item_id: number; readonly fact_key: string; readonly display_value: string | null; readonly entity_kind: string; readonly entity_id: number; readonly revision_id: number | null; readonly source_ref: string | null; readonly evidence_id: number | null; readonly disposition: "included" | "excluded"; readonly reason_code: string | null; readonly cutoff_at: string; readonly evidence_grade: EvidenceGrade }
export interface HistoryItem { readonly history_key: string; readonly history_item_id: number; readonly kind: HistoryKind; readonly entity_id: number; readonly revision_id: number | null; readonly supersedes_revision_id: number | null; readonly state: string | null; readonly reason: string | null; readonly actor_id: string; readonly recorded_at: string }
export interface PplChoiceSetOption { readonly choiceSetId: number; readonly choiceSetRevisionId: number; readonly vendorName: string }
export interface PplDraftContext { readonly choiceSets: readonly PplChoiceSetOption[]; readonly channelOptions: readonly NamedOption[] }

export interface SellingWorkspaceModel {
  readonly products: readonly ProductItem[];
  readonly sellingCases?: readonly SellingCaseView[];
  readonly sellingCase: SellingCaseView | null;
  readonly hsOffers: readonly HsOfferView[];
  readonly scenarioRequirements: readonly ScenarioRequirement[];
  readonly scenarioRequirementsComplete?: boolean;
  readonly recommendation: RecommendationData | null;
  readonly evidence: readonly EvidenceItem[];
  readonly history: readonly HistoryItem[];
  readonly channelOptions?: readonly NamedOption[];
  readonly programOptions?: readonly NamedOption[];
  readonly pplDraftContext?: PplDraftContext | null;
  readonly formulaVersionId?: number | null;
  readonly pageControls?: readonly { readonly surface: SellingWorkspacePageSurface; readonly label: string; readonly after: string }[];
  readonly warnings?: readonly { readonly code: string; readonly field: string | null; readonly messageKo: string }[];
}

export type SellingWorkflowOperation = SellingWorkflowPplCommandOperation | SellingPackageCommandOperation;
export interface SellingWorkspaceActions { readonly busy?: boolean; execute(operation: SellingWorkflowOperation, mapCommand: (requestId: string) => unknown): Promise<unknown>; loadMore?(surface: SellingWorkspacePageSurface, after: string): Promise<void>; selectCase?(sellingCaseId: number, sellingCaseRevisionId: number): Promise<void>; estimateCommissionRate?: ((productId: number, channelId: number, commissionModel: CommissionModel) => Promise<CommissionEstimate>) | undefined }
export type SellingWorkspaceState = { readonly kind: "ready"; readonly model: SellingWorkspaceModel } | { readonly kind: AsyncStateKind };

export function SellingDecisionWorkspace({ state, canMutate, actions, surface = "workflow" }: { readonly state: SellingWorkspaceState; readonly canMutate: boolean; readonly actions: SellingWorkspaceActions; readonly surface?: "workflow" | "evidence" }) {
  type DecisionPage = "product" | "hs" | "ppl" | "recommendation";
  const [page, setPage] = useState<DecisionPage>("product");
  const [visitedPages, setVisitedPages] = useState<readonly DecisionPage[]>(["product"]);
  const [loadingSurface, setLoadingSurface] = useState<SellingWorkspacePageSurface | null>(null);
  const [pageError, setPageError] = useState(false);
  const [commandError, setCommandError] = useState<string | null>(null);
  const loadingSurfaceRef = useRef<SellingWorkspacePageSurface | null>(null);
  if (state.kind !== "ready") return <AsyncState kind={state.kind} />;
  const model: SellingWorkspaceModel = {
    products: state.model.products, sellingCases: state.model.sellingCases ?? [], sellingCase: state.model.sellingCase, hsOffers: state.model.hsOffers,
    scenarioRequirements: state.model.scenarioRequirements,
    scenarioRequirementsComplete: state.model.scenarioRequirementsComplete ?? false,
    recommendation: state.model.recommendation, evidence: state.model.evidence, history: state.model.history,
    channelOptions: state.model.channelOptions ?? [], programOptions: state.model.programOptions ?? [], pplDraftContext: state.model.pplDraftContext ?? null,
    formulaVersionId: state.model.formulaVersionId ?? null,
    pageControls: state.model.pageControls ?? [],
    warnings: state.model.warnings ?? [],
  };
  const pageControls = model.pageControls ?? [];
  const warnings = model.warnings ?? [];
  const caseScopeKey = model.sellingCase === null ? "none" : `${model.sellingCase.selling_case_id}:${model.sellingCase.selling_case_revision_id}`;
  const guardedActions: SellingWorkspaceActions = { ...actions, execute: async (operation, mapper) => { setCommandError(null); try { return await actions.execute(operation, mapper); } catch { setCommandError("판매 판단 작업을 완료할 수 없습니다"); return undefined; } } };
  function visit(next: DecisionPage) { setPage(next); setVisitedPages((current) => current.includes(next) ? current : [...current, next]); }
  const continuation = actions.loadMore !== undefined && pageControls.length > 0 ? (
    <section aria-label="페이지 이어보기">
      {pageControls.map((control) => <div key={control.surface}><span>{control.label}</span> <LoadMoreButton loading={loadingSurface === control.surface} terminal={false} onLoad={() => { if (loadingSurfaceRef.current !== null || actions.loadMore === undefined) return; loadingSurfaceRef.current = control.surface; setPageError(false); setLoadingSurface(control.surface); void actions.loadMore(control.surface, control.after).catch(() => setPageError(true)).finally(() => { loadingSurfaceRef.current = null; setLoadingSurface(null); }); }} /></div>)}
    </section>
  ) : null;
  return <div className={`selling-workspace ${surface === "evidence" ? "selling-workspace--evidence" : ""}`}>
    <div className="workspace-surface" hidden={surface !== "workflow"}>
      <nav aria-label="판매 판단 단계"><button type="button" aria-current={page === "product" ? "step" : undefined} onClick={() => visit("product")}>1. 상품</button><button type="button" aria-current={page === "hs" ? "step" : undefined} onClick={() => visit("hs")}>2. 홈쇼핑 제안</button><button type="button" aria-current={page === "ppl" ? "step" : undefined} onClick={() => visit("ppl")}>3. PPL 선택지</button><button type="button" aria-current={page === "recommendation" ? "step" : undefined} onClick={() => visit("recommendation")}>4. 추천</button></nav>
      <div className="workspace-main"><p role="status" aria-live="polite">{pageError ? "추가 페이지를 검증할 수 없어 기존 결과를 유지합니다" : warnings.length > 0 ? warnings.map((warning) => warning.messageKo).join(" · ") : canMutate ? "소유자 입력 가능" : "읽기 전용"}</p>{commandError === null ? null : <p role="alert">{commandError}</p>}{visitedPages.includes("product") ? <div hidden={page !== "product"}><ProductPage model={model} canMutate={canMutate} actions={guardedActions} /></div> : null}{visitedPages.includes("hs") ? <div hidden={page !== "hs"}><HsOffersPage key={`hs:${caseScopeKey}`} model={model} canMutate={canMutate} actions={guardedActions} /></div> : null}{visitedPages.includes("ppl") ? <div hidden={page !== "ppl"}><PplOptionsPage key={`ppl:${caseScopeKey}`} model={model} canMutate={canMutate} actions={guardedActions} /></div> : null}{visitedPages.includes("recommendation") ? <div hidden={page !== "recommendation"}><RecommendationPage key={`recommendation:${caseScopeKey}`} model={model} canMutate={canMutate} actions={guardedActions} /></div> : null}{continuation}</div>
    </div>
    <div className="workspace-surface" hidden={surface !== "evidence"}>
      <div className="workspace-main"><p role="status" aria-live="polite">{pageError ? "추가 페이지를 검증할 수 없어 기존 결과를 유지합니다" : warnings.length > 0 ? warnings.map((warning) => warning.messageKo).join(" · ") : "근거와 변경 이력"}</p><EvidencePanel items={model.evidence} /><RevisionHistory items={model.history} />{continuation}</div>
    </div>
  </div>;
}
