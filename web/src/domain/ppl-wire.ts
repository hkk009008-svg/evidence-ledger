import type { CanonicalUuid, PositiveId } from "./primitives";

export const PPL_READ_RPC_NAMES = [
  "get_ppl_decision_capabilities",
  "get_ppl_command_result",
  "list_ppl_reference_data",
  "get_ppl_scenario_requirements",
  "list_ppl_choice_set_cards",
  "get_ppl_offer_comparison",
  "get_ppl_offer_evidence",
  "get_ppl_revision_history",
] as const;

export const PPL_COMMAND_OPERATIONS = [
  "create_ppl_vendor",
  "revise_ppl_vendor",
  "create_ppl_choice_set",
  "revise_ppl_choice_set",
  "record_ppl_offer_revision",
  "record_ppl_manual_scenarios",
  "seal_ppl_offer_evaluation",
  "record_ppl_owner_decision",
] as const;

export const SELLING_WORKFLOW_PPL_OPERATIONS = [
  "create_ppl_vendor",
  "revise_ppl_vendor",
  "create_ppl_choice_set",
  "revise_ppl_choice_set",
  "record_ppl_offer_revision",
] as const;

export type PplReadRpcName = typeof PPL_READ_RPC_NAMES[number];
export type PplCommandOperation = typeof PPL_COMMAND_OPERATIONS[number];
export type SellingWorkflowPplCommandOperation = typeof SELLING_WORKFLOW_PPL_OPERATIONS[number];

export interface PplWarning {
  code: "PPL_WARNING_KEEP_RAW_PROGRAM" | "PPL_WARNING_MISSING_OPTIONAL_TERM" | "PPL_WARNING_POLICY_INACTIVE" | "PPL_WARNING_STALE_DISPLAY_ONLY" | "PPL_WARNING_UNSUPPORTED_OBJECTIVE";
  field: string | null;
  message_ko: string;
}

export interface PplReadEnvelope<T> {
  schema_version: 1;
  data: T;
  warnings: PplWarning[];
}

export interface PplCommand<T> {
  schema_version: 1;
  request_id: CanonicalUuid;
  expected_head_id: PositiveId | null;
  body: T;
}

export interface PplCommandEnvelope<T> {
  schema_version: 1;
  request_id: CanonicalUuid;
  replayed: boolean;
  data: T;
  warnings: PplWarning[];
}

export interface PplDecisionCapabilities {
  contract_version: "ppl-offer-api-v1";
  feature_status: "infrastructure_only" | "policy_inactive" | "active";
  member_state: "owner" | "viewer" | "nonmember" | "revoked";
  can_read: boolean;
  can_mutate: boolean;
  can_approve_policy: boolean;
  active_formula_version_id: PositiveId | null;
  active_risk_policy_id: PositiveId | null;
  active_policy_activation_id: PositiveId | null;
  initial_format_status: "owner_ruling_required" | "manual_only" | "manual_csv_xlsx";
}

export interface PplCommandResultRequest {
  schema_version: 1;
  operation: PplCommandOperation;
  request_id: CanonicalUuid;
}

export interface PplReferenceRequest { schema_version: 1; kind: "product" | "eligible_slot" | "vendor" | "channel" | "tv_show"; filters: { query: string | null; channel_id: PositiveId | null }; limit: number; after: string | null }
export interface PplScenarioRequirementsRequest { schema_version: 1; choice_set_revision_id: PositiveId; offer_revision_id: PositiveId; limit: number; after: string | null }
export interface PplChoiceSetCardsRequest { schema_version: 1; statuses: string[] | null; limit: number; after: string | null }
export interface PplComparisonRequest { schema_version: 1; evaluation_batch_id: PositiveId; limit: number; after: string | null }
export interface PplEvidenceRequest { schema_version: 1; evaluation_batch_id: PositiveId; section: "input_bindings" | "constraints" | "scenarios" | "ledger"; limit: number; after: string | null }
export interface PplRevisionHistoryRequest { schema_version: 1; entity_type: "vendor" | "choice_set" | "offer" | "scenario" | "evaluation" | "owner_decision" | "booking"; entity_id: PositiveId; limit: number; after: string | null }

export interface PplCommandResult { state: "applied" | "confirmed_absent"; response: PplCommandEnvelope<unknown> | null }
export interface PplReferencePage { kind: string; snapshot_at: string; items: unknown[]; next_cursor: string | null }
export interface PplScenarioRequirementsPage { feature_status: string; snapshot_at: string; items: unknown[]; next_cursor: string | null }
export interface PplChoiceSetCardPage { snapshot_at: string; items: unknown[]; next_cursor: string | null }
export interface PplComparisonPage { evaluation_batch_id: PositiveId; snapshot_at: string; items: unknown[]; next_cursor: string | null }
export interface PplEvidencePage { evaluation_batch_id: PositiveId; section: string; snapshot_at: string; items: unknown[]; next_cursor: string | null }
export interface PplRevisionHistoryPage { entity_type: string; entity_id: PositiveId; snapshot_at: string; items: unknown[]; next_cursor: string | null }

export type CommandBodyByOperation = { [O in PplCommandOperation]: Record<string, unknown> };
export type CommandResultByOperation = { [O in PplCommandOperation]: Record<string, unknown> };
