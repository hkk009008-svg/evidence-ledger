import type { CanonicalUuid, PositiveId } from "./primitives";
import type { PplCommandEnvelope, PplReadEnvelope } from "./ppl-wire";

export const SELLING_PACKAGE_READ_RPC_NAMES = [
  "get_selling_package_capabilities",
  "get_selling_package_command_result",
  "list_selling_products",
  "list_selling_case_cards",
  "list_hs_offer_cards",
  "get_selling_package_scenario_requirements",
  "get_selling_package_recommendation",
  "get_selling_package_evidence",
  "get_selling_package_revision_history",
] as const;

export const SELLING_PACKAGE_COMMAND_OPERATIONS = [
  "create_selling_case",
  "revise_selling_case",
  "record_hs_offer_revision",
  "record_selling_package_candidate_links",
  "record_selling_package_manual_scenarios",
  "seal_selling_package_evaluation",
  "record_selling_package_owner_decision",
] as const;

export type SellingPackageReadRpcName = typeof SELLING_PACKAGE_READ_RPC_NAMES[number];
export type SellingPackageCommandOperation = typeof SELLING_PACKAGE_COMMAND_OPERATIONS[number];

export interface SellingPackageCommand<T> { schema_version: 1; request_id: CanonicalUuid; expected_head_id: PositiveId | null; body: T }
export type SellingPackageReadEnvelope<T> = PplReadEnvelope<T>;
export type SellingPackageCommandEnvelope<T> = PplCommandEnvelope<T>;

export interface SellingPackageCapabilities {
  contract_id: "selling-package-api-v1";
  feature_status: "design_only" | "policy_inactive" | "active";
  member_state: "owner" | "viewer" | "nonmember" | "revoked";
  can_read: boolean;
  can_mutate: boolean;
  ppl_contract_id: "ppl-offer-api-v1";
  active_formula_version_id: PositiveId | null;
  active_risk_policy_id: PositiveId | null;
  active_policy_activation_id: PositiveId | null;
  owner_ruling_required: boolean;
}

export interface SellingPackageCommandResultRequest { schema_version: 1; operation: SellingPackageCommandOperation; request_id: CanonicalUuid }
export interface SellingProductsRequest { schema_version: 1; query: string | null; limit: number; after: string | null }
export interface SellingCaseCardsRequest { schema_version: 1; product_id: PositiveId | null; query: string | null; limit: number; after: string | null }
export interface HsOfferCardsRequest { schema_version: 1; selling_case_revision_id: PositiveId; state: "draft" | "confirmed" | "withdrawn" | "expired" | null; limit: number; after: string | null }
export interface HsCommissionRateEstimateRequest { schema_version: 1; selling_case_revision_id: PositiveId; product_id: PositiveId; channel_id: PositiveId; commission_model: "정률" | "반특" | "완특" | "직매입" | "반반특" | "정액" }
export interface SellingPackageScenarioRequirementsRequest { schema_version: 1; selling_case_revision_id: PositiveId; limit: number; after: string | null }
export interface SellingPackageRecommendationRequest { schema_version: 1; evaluation_batch_id: PositiveId; limit: number; after: string | null }
export interface SellingPackageEvidenceRequest { schema_version: 1; evaluation_batch_id: PositiveId; package_evaluation_id: PositiveId | null; section: "input_bindings" | "hs_terms" | "ppl_terms" | "constraints" | "scenarios" | "historical_shadow" | "calculation" | "ranking"; limit: number; after: string | null }
export interface SellingPackageRevisionHistoryRequest { schema_version: 1; selling_case_id: PositiveId; kind: "selling_case" | "hs_offer" | "candidate_links" | "scenario" | "evaluation" | "owner_decision"; limit: number; after: string | null }
export interface SellingPackageCommandResult { state: "applied" | "confirmed_absent"; response: SellingPackageCommandEnvelope<unknown> | null }

export type SellingPackageCommandBodyByOperation = { [O in SellingPackageCommandOperation]: Record<string, unknown> };
export type SellingPackageCommandResultByOperation = { [O in SellingPackageCommandOperation]: Record<string, unknown> };
