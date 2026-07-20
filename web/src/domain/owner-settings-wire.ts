import type { CanonicalDecimal, CanonicalUuid, PositiveId, Sha256, UtcTimestamp } from "./primitives";

export const OWNER_SETTINGS_READ_RPC_NAMES = [
  "get_owner_settings_status",
  "get_owner_settings_draft",
  "list_owner_policy_versions",
  "get_owner_settings_command_result",
] as const;

export const OWNER_SETTINGS_COMMAND_OPERATIONS = [
  "save_owner_settings_field",
  "review_owner_settings_draft",
  "activate_owner_settings_draft",
  "restore_owner_settings_version",
] as const;

export const OWNER_SETTING_FIELD_CODES = [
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

export type OwnerSettingsReadRpcName = typeof OWNER_SETTINGS_READ_RPC_NAMES[number];
export type OwnerSettingsCommandOperation = typeof OWNER_SETTINGS_COMMAND_OPERATIONS[number];
export type OwnerSettingFieldCode = typeof OWNER_SETTING_FIELD_CODES[number];
export type OwnerSettingsMemberState = "owner" | "viewer" | "nonmember" | "revoked";
export type OwnerSettingsDraftState = "incomplete" | "complete" | "reviewed";
export type OwnerSettingsFormatStatus = "owner_ruling_required" | "manual_only" | "manual_csv_xlsx";

export type OwnerSettingField =
  | { code: OwnerSettingFieldCode; state: "unanswered" | "unknown"; value: null; required_for_activation: true }
  | { code: OwnerSettingFieldCode; state: "value"; value: CanonicalDecimal; required_for_activation: true };

export interface OwnerSettingsReadEnvelope<T> {
  schema_version: 1;
  data: T;
  warnings: [];
}

export interface OwnerSettingsCommand<T> {
  schema_version: 1;
  request_id: CanonicalUuid;
  expected_head_id: PositiveId | null;
  body: T;
}

export interface OwnerSettingsCommandEnvelope<T> {
  schema_version: 1;
  request_id: CanonicalUuid;
  replayed: boolean;
  data: T;
  warnings: [];
}

export interface OwnerSettingsStatus {
  contract_id: "owner-settings-api-v1";
  member_state: OwnerSettingsMemberState;
  can_read: boolean;
  can_mutate: boolean;
  active_formula_version_id: PositiveId | null;
  active_risk_policy_id: PositiveId | null;
  active_policy_activation_id: PositiveId | null;
  active_format_status: OwnerSettingsFormatStatus;
  draft_revision_id: PositiveId | null;
  draft_revision: number;
  draft_state: OwnerSettingsDraftState;
  review_digest: Sha256 | null;
  activation_ready: boolean;
  fields: OwnerSettingField[];
}

export interface OwnerSettingsDraftRequest {
  schema_version: 1;
  draft_revision_id: PositiveId | null;
}

export interface OwnerSettingsDraft {
  draft_revision_id: PositiveId | null;
  supersedes_draft_revision_id: PositiveId | null;
  base_activation_id: PositiveId | null;
  draft_revision: number;
  draft_state: OwnerSettingsDraftState;
  fields_sha256: Sha256 | null;
  fields: OwnerSettingField[];
  created_at: UtcTimestamp | null;
  review_id: PositiveId | null;
  review_digest: Sha256 | null;
  reviewed_at: UtcTimestamp | null;
}

export interface OwnerPolicyVersionsRequest {
  schema_version: 1;
  limit: number;
  after: string | null;
}

export interface OwnerPolicyVersionItem {
  policy_activation_id: PositiveId;
  formula_version_id: PositiveId;
  risk_policy_id: PositiveId;
  activated_by: CanonicalUuid;
  activated_at: UtcTimestamp;
  approval_quorum: "two_owner_v1" | "single_owner_v1";
  format_status: OwnerSettingsFormatStatus;
  changed_field_codes: OwnerSettingFieldCode[];
}

export interface OwnerPolicyVersionsPage {
  snapshot_at: UtcTimestamp;
  items: OwnerPolicyVersionItem[];
  next_cursor: string | null;
}

export interface OwnerSettingsCommandResultRequest {
  schema_version: 1;
  operation: OwnerSettingsCommandOperation;
  request_id: CanonicalUuid;
}

export type SaveOwnerSettingsFieldBody =
  | { field_code: OwnerSettingFieldCode; state: "unknown"; value: null }
  | { field_code: OwnerSettingFieldCode; state: "value"; value: CanonicalDecimal };

export interface ReviewOwnerSettingsDraftBody {
  draft_revision_id: PositiveId;
  fields_sha256: Sha256;
  review_reason: string;
}

export interface ActivateOwnerSettingsDraftBody {
  draft_revision_id: PositiveId;
  review_id: PositiveId;
  review_digest: Sha256;
  activation_reason: string;
}

export interface RestoreOwnerSettingsVersionBody {
  policy_activation_id: PositiveId;
  restore_reason: string;
}

export interface SavedOwnerSettingsDraftResult {
  draft_revision_id: PositiveId;
  supersedes_draft_revision_id: PositiveId | null;
  draft_revision: number;
  fields_sha256: Sha256;
  draft_state: "incomplete" | "complete";
}

export interface ReviewedOwnerSettingsDraftResult {
  review_id: PositiveId;
  draft_revision_id: PositiveId;
  review_digest: Sha256;
  reviewed_at: UtcTimestamp;
}

export interface ActivatedOwnerSettingsDraftResult {
  formula_version_id: PositiveId;
  risk_policy_id: PositiveId;
  formula_approval_id: PositiveId;
  risk_policy_approval_id: PositiveId;
  initial_format_ruling_id: PositiveId;
  policy_activation_id: PositiveId;
  supersedes_activation_id: PositiveId | null;
  approval_quorum: "single_owner_v1";
  format_status: "manual_only";
  activated_at: UtcTimestamp;
}

export interface RestoredOwnerSettingsDraftResult extends SavedOwnerSettingsDraftResult {
  base_activation_id: PositiveId;
  draft_state: "complete";
}

export interface OwnerSettingsCommandBodyByOperation {
  save_owner_settings_field: SaveOwnerSettingsFieldBody;
  review_owner_settings_draft: ReviewOwnerSettingsDraftBody;
  activate_owner_settings_draft: ActivateOwnerSettingsDraftBody;
  restore_owner_settings_version: RestoreOwnerSettingsVersionBody;
}

export interface OwnerSettingsCommandDataByOperation {
  save_owner_settings_field: SavedOwnerSettingsDraftResult;
  review_owner_settings_draft: ReviewedOwnerSettingsDraftResult;
  activate_owner_settings_draft: ActivatedOwnerSettingsDraftResult;
  restore_owner_settings_version: RestoredOwnerSettingsDraftResult;
}

export type OwnerSettingsCommandRequest<O extends OwnerSettingsCommandOperation> = OwnerSettingsCommand<OwnerSettingsCommandBodyByOperation[O]>;
export type OwnerSettingsCommandResponse<O extends OwnerSettingsCommandOperation> = OwnerSettingsCommandEnvelope<OwnerSettingsCommandDataByOperation[O]>;

export interface OwnerSettingsCommandResult<O extends OwnerSettingsCommandOperation> {
  state: "applied" | "confirmed_absent";
  response: OwnerSettingsCommandResponse<O> | null;
}

export interface OwnerSettingsReadRequestByName {
  get_owner_settings_draft: OwnerSettingsDraftRequest;
  list_owner_policy_versions: OwnerPolicyVersionsRequest;
  get_owner_settings_command_result: OwnerSettingsCommandResultRequest;
}

export interface OwnerSettingsReadDataByName {
  get_owner_settings_status: OwnerSettingsStatus;
  get_owner_settings_draft: OwnerSettingsDraft;
  list_owner_policy_versions: OwnerPolicyVersionsPage;
  get_owner_settings_command_result: OwnerSettingsCommandResult<OwnerSettingsCommandOperation>;
}
