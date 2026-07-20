import { PplExpectedError, WireContractError, type PplErrorCode } from "./errors";
import { arrayOf, bool, exactObject, failWire, isRecord, literal, nullable, oneOf, stringValue, type Decoder } from "./strict";
import { boundedInteger, canonicalUuid, krwMoney, nonnegativeInteger, positiveId, sha256, text, utcTimestamp } from "../domain/primitives";
import type { CanonicalDecimal } from "../domain/primitives";
import {
  OWNER_SETTING_FIELD_CODES,
  OWNER_SETTINGS_COMMAND_OPERATIONS,
  type OwnerSettingField,
  type OwnerSettingFieldCode,
  type OwnerSettingsCommandOperation,
  type OwnerSettingsReadRpcName,
} from "../domain/owner-settings-wire";

const OWNER_SETTINGS_ERROR_MESSAGES = {
  PPL_NOT_MEMBER: "활성 사용자만 이용할 수 있습니다.",
  PPL_NOT_OWNER: "현재 소유자만 이용할 수 있습니다.",
  PPL_SCHEMA_UNSUPPORTED: "지원하지 않는 설정 스키마 버전입니다.",
  PPL_UNKNOWN_FIELD: "허용되지 않은 설정 필드입니다.",
  PPL_INVALID_TYPE: "설정 값 형식이 올바르지 않습니다.",
  PPL_INVALID_ENUM: "설정 선택값이 올바르지 않습니다.",
  PPL_DUPLICATE_KEY: "설정 필드가 중복되었습니다.",
  PPL_MISSING_INFO: "설정 필요: 모든 필수 값을 입력해야 합니다.",
  PPL_DIGEST_MISMATCH: "검토한 설정과 현재 설정이 일치하지 않습니다.",
  PPL_STALE_HEAD: "설정이 변경되었습니다. 다시 읽어 주세요.",
  PPL_IDEMPOTENCY_CONFLICT: "같은 요청 ID가 다른 설정 명령에 사용되었습니다.",
  PPL_INVALID_CURSOR: "설정 이력 커서가 올바르지 않습니다.",
  PPL_NOT_FOUND: "요청한 설정 기록을 찾을 수 없습니다.",
  PPL_POLICY_INACTIVE: "현재 정책을 복원할 수 없습니다.",
  PPL_INTERNAL: "설정을 처리할 수 없습니다.",
} as const satisfies Partial<Record<PplErrorCode, string>>;

type OwnerSettingsErrorCode = keyof typeof OWNER_SETTINGS_ERROR_MESSAGES;

const nullableId = nullable(positiveId);
const nullableSha = nullable(sha256);
const nullableUtc = nullable(utcTimestamp);
const cursor: Decoder<string> = (value) => {
  const decoded = text(value, 4096);
  const match = /^ppl1\.([A-Za-z0-9_-]+)\.[0-9a-f]{64}$/.exec(decoded);
  if (!match || match[1]!.length % 4 === 1) failWire();
  return decoded;
};
const nullableCursor = nullable(cursor);
const emptyWarnings = arrayOf((_value: unknown) => failWire(), 0, 0);

const OWNER_SETTINGS_ERROR_PATHS = [
  "/schema_version", "/limit", "/after", "/operation", "/request_id", "/expected_head_id", "/draft_revision_id",
  "/body", "/body/field_code", "/body/state", "/body/value", "/body/draft_revision_id", "/body/fields_sha256",
  "/body/review_reason", "/body/review_id", "/body/review_digest", "/body/activation_reason",
  "/body/policy_activation_id", "/body/restore_reason", "/body/action_truth_table",
  "/body/action_truth_table/condition_code", "/body/action_truth_table/precedence",
  "/body/action_truth_table/threshold_source", "/body/business_timezone", "/body/monthly_budget_basis",
  "/fields", "/fields/code", "/fields/required_for_activation", "/fields/state", "/fields/value", "/fields_sha256",
] as const;

function ownerSettingsReadEnvelope<T>(data: Decoder<T>) {
  return exactObject({ schema_version: literal(1), data, warnings: emptyWarnings });
}

function ownerRate(value: unknown): CanonicalDecimal {
  if (typeof value !== "string" || !/^(0|[1-9][0-9]{0,17})(\.[0-9]{1,6})?$/.test(value) || /^0(?:\.0+)?$/.test(value)) failWire();
  return value as CanonicalDecimal;
}

function ownerValue(code: OwnerSettingFieldCode, value: unknown): CanonicalDecimal {
  return code.startsWith("linear_rate_") ? ownerRate(value) : krwMoney(value);
}

const ownerSettingField = (value: unknown): OwnerSettingField => {
  const decoded = exactObject({
    code: oneOf(OWNER_SETTING_FIELD_CODES),
    state: oneOf(["unanswered", "unknown", "value"] as const),
    value: (entry: unknown) => entry,
    required_for_activation: literal(true),
  })(value);
  if (decoded.state === "value") {
    return { ...decoded, state: "value", value: ownerValue(decoded.code, decoded.value) };
  }
  if (decoded.value !== null) failWire();
  return { ...decoded, state: decoded.state, value: null };
};

function ownerSettingsFields(value: unknown, allowEmpty = false): OwnerSettingField[] {
  const fields = arrayOf(ownerSettingField, allowEmpty ? 0 : OWNER_SETTING_FIELD_CODES.length, OWNER_SETTING_FIELD_CODES.length)(value);
  if (allowEmpty && fields.length === 0) return fields;
  if (fields.length !== OWNER_SETTING_FIELD_CODES.length) failWire();
  for (const [index, code] of OWNER_SETTING_FIELD_CODES.entries()) {
    if (fields[index]?.code !== code) failWire();
  }
  return fields;
}

function allValues(fields: OwnerSettingField[]): boolean {
  return fields.every((field) => field.state === "value");
}

function allUnanswered(fields: OwnerSettingField[]): boolean {
  return fields.every((field) => field.state === "unanswered" && field.value === null);
}

const statusShape = exactObject({
  contract_id: literal("owner-settings-api-v1"),
  member_state: oneOf(["owner", "viewer", "nonmember", "revoked"] as const),
  can_read: bool,
  can_mutate: bool,
  active_formula_version_id: nullableId,
  active_risk_policy_id: nullableId,
  active_policy_activation_id: nullableId,
  active_format_status: oneOf(["owner_ruling_required", "manual_only", "manual_csv_xlsx"] as const),
  draft_revision_id: nullableId,
  draft_revision: nonnegativeInteger,
  draft_state: oneOf(["incomplete", "complete", "reviewed"] as const),
  review_digest: nullableSha,
  activation_ready: bool,
  fields: (value: unknown) => ownerSettingsFields(value, true),
});

const ownerSettingsStatus = (value: unknown) => {
  const decoded = statusShape(value);
  const activeIds = [decoded.active_formula_version_id, decoded.active_risk_policy_id, decoded.active_policy_activation_id];
  const noActivePolicy = activeIds.every((entry) => entry === null);
  const completeActivePolicy = activeIds.every((entry) => entry !== null);
  if (!noActivePolicy && !completeActivePolicy) failWire();
  if (noActivePolicy && decoded.active_format_status !== "owner_ruling_required") failWire();

  if (decoded.member_state !== "owner") {
    if (decoded.can_read || decoded.can_mutate || decoded.activation_ready || !noActivePolicy || decoded.draft_revision_id !== null || decoded.draft_revision !== 0 || decoded.draft_state !== "incomplete" || decoded.review_digest !== null || decoded.fields.length !== 0) failWire();
    return decoded;
  }
  if (!decoded.can_read || decoded.fields.length !== OWNER_SETTING_FIELD_CODES.length) failWire();
  if (decoded.draft_revision_id === null) {
    if (decoded.draft_revision !== 0 || decoded.draft_state !== "incomplete" || decoded.review_digest !== null || decoded.activation_ready || !allUnanswered(decoded.fields)) failWire();
    return decoded;
  }
  if (decoded.draft_revision < 1) failWire();
  const complete = allValues(decoded.fields);
  if (decoded.draft_state === "incomplete" && (complete || decoded.review_digest !== null)) failWire();
  if (decoded.draft_state === "complete" && (!complete || decoded.review_digest !== null)) failWire();
  if (decoded.draft_state === "reviewed" && (!complete || decoded.review_digest === null)) failWire();
  if (decoded.activation_ready && (!decoded.can_mutate || decoded.draft_state !== "reviewed" || !complete || decoded.review_digest === null)) failWire();
  return decoded;
};

const draftShape = exactObject({
  draft_revision_id: nullableId,
  supersedes_draft_revision_id: nullableId,
  base_activation_id: nullableId,
  draft_revision: nonnegativeInteger,
  draft_state: oneOf(["incomplete", "complete", "reviewed"] as const),
  fields_sha256: nullableSha,
  fields: ownerSettingsFields,
  created_at: nullableUtc,
  review_id: nullableId,
  review_digest: nullableSha,
  reviewed_at: nullableUtc,
});

const ownerSettingsDraft = (value: unknown) => {
  const decoded = draftShape(value);
  const reviewParts = [decoded.review_id, decoded.review_digest, decoded.reviewed_at];
  const noReview = reviewParts.every((entry) => entry === null);
  const completeReview = reviewParts.every((entry) => entry !== null);
  if (!noReview && !completeReview) failWire();
  if (decoded.draft_revision_id === null) {
    if (decoded.supersedes_draft_revision_id !== null || decoded.base_activation_id !== null || decoded.draft_revision !== 0 || decoded.draft_state !== "incomplete" || decoded.fields_sha256 !== null || decoded.created_at !== null || !noReview || !allUnanswered(decoded.fields)) failWire();
    return decoded;
  }
  if (decoded.draft_revision < 1 || decoded.fields_sha256 === null || decoded.created_at === null) failWire();
  if ((decoded.draft_revision === 1) !== (decoded.supersedes_draft_revision_id === null)) failWire();
  const complete = allValues(decoded.fields);
  if (decoded.draft_state === "incomplete" && (complete || !noReview)) failWire();
  if (decoded.draft_state === "complete" && (!complete || !noReview)) failWire();
  if (decoded.draft_state === "reviewed" && (!complete || !completeReview || decoded.review_digest !== decoded.fields_sha256)) failWire();
  if (decoded.reviewed_at !== null && compareUtcTimestamps(decoded.reviewed_at, decoded.created_at) < 0) failWire();
  return decoded;
};

function orderedChangedFieldCodes(value: unknown): OwnerSettingFieldCode[] {
  const fields = arrayOf(oneOf(OWNER_SETTING_FIELD_CODES), 0, OWNER_SETTING_FIELD_CODES.length)(value);
  let priorIndex = -1;
  for (const field of fields) {
    const index = OWNER_SETTING_FIELD_CODES.indexOf(field);
    if (index <= priorIndex) failWire();
    priorIndex = index;
  }
  return fields;
}

const policyVersionItem = exactObject({
  policy_activation_id: positiveId,
  formula_version_id: positiveId,
  risk_policy_id: positiveId,
  activated_by: canonicalUuid,
  activated_at: utcTimestamp,
  approval_quorum: oneOf(["two_owner_v1", "single_owner_v1"] as const),
  format_status: oneOf(["owner_ruling_required", "manual_only", "manual_csv_xlsx"] as const),
  changed_field_codes: orderedChangedFieldCodes,
});

function compareUtcTimestamps(left: string, right: string): number {
  const leftBody = left.slice(0, -1);
  const rightBody = right.slice(0, -1);
  const [leftSecond = "", leftFraction = ""] = leftBody.split(".");
  const [rightSecond = "", rightFraction = ""] = rightBody.split(".");
  if (leftSecond !== rightSecond) return leftSecond < rightSecond ? -1 : 1;
  const width = Math.max(leftFraction.length, rightFraction.length);
  const leftPadded = leftFraction.padEnd(width, "0");
  const rightPadded = rightFraction.padEnd(width, "0");
  if (leftPadded === rightPadded) return 0;
  return leftPadded < rightPadded ? -1 : 1;
}

const policyVersionsPage = (value: unknown) => {
  const decoded = exactObject({ snapshot_at: utcTimestamp, items: arrayOf(policyVersionItem, 0, 50), next_cursor: nullableCursor })(value);
  for (const [index, item] of decoded.items.entries()) {
    if (compareUtcTimestamps(item.activated_at, decoded.snapshot_at) > 0) failWire();
    const previous = decoded.items[index - 1];
    if (previous !== undefined) {
      const order = compareUtcTimestamps(previous.activated_at, item.activated_at);
      if (order < 0 || (order === 0 && previous.policy_activation_id <= item.policy_activation_id)) failWire();
    }
  }
  return decoded;
};

const ownerSettingsReadRequestDecoders = {
  get_owner_settings_draft: exactObject({ schema_version: literal(1), draft_revision_id: nullableId }),
  list_owner_policy_versions: exactObject({ schema_version: literal(1), limit: (value: unknown) => boundedInteger(value, 1, 50), after: nullableCursor }),
  get_owner_settings_command_result: exactObject({ schema_version: literal(1), operation: oneOf(OWNER_SETTINGS_COMMAND_OPERATIONS), request_id: canonicalUuid }),
} as const satisfies Record<Exclude<OwnerSettingsReadRpcName, "get_owner_settings_status">, Decoder<unknown>>;

export function decodeOwnerSettingsReadRequest(name: Exclude<OwnerSettingsReadRpcName, "get_owner_settings_status">, value: unknown) {
  const decoder: Decoder<unknown> | undefined = ownerSettingsReadRequestDecoders[name];
  if (!decoder) failWire();
  return decoder(value);
}

const saveBody = (value: unknown) => {
  const decoded = exactObject({ field_code: oneOf(OWNER_SETTING_FIELD_CODES), state: oneOf(["unknown", "value"] as const), value: (entry: unknown) => entry })(value);
  if (decoded.state === "unknown") {
    if (decoded.value !== null) failWire();
    return { ...decoded, value: null };
  }
  return { ...decoded, value: ownerValue(decoded.field_code, decoded.value) };
};

const ownerSettingsCommandBodyDecoders = {
  save_owner_settings_field: saveBody,
  review_owner_settings_draft: exactObject({ draft_revision_id: positiveId, fields_sha256: sha256, review_reason: (value: unknown) => text(value, 500) }),
  activate_owner_settings_draft: exactObject({ draft_revision_id: positiveId, review_id: positiveId, review_digest: sha256, activation_reason: (value: unknown) => text(value, 500) }),
  restore_owner_settings_version: exactObject({ policy_activation_id: positiveId, restore_reason: (value: unknown) => text(value, 500) }),
} as const satisfies Record<OwnerSettingsCommandOperation, Decoder<unknown>>;

export function decodeOwnerSettingsCommandRequest(operation: OwnerSettingsCommandOperation, value: unknown) {
  if (!OWNER_SETTINGS_COMMAND_OPERATIONS.includes(operation)) failWire();
  const decoded = exactObject({ schema_version: literal(1), request_id: canonicalUuid, expected_head_id: nullableId, body: ownerSettingsCommandBodyDecoders[operation] })(value);
  if (operation === "review_owner_settings_draft") {
    const body: unknown = decoded.body;
    if (!isRecord(body) || decoded.expected_head_id !== body.draft_revision_id) failWire();
  }
  return decoded;
}

const savedDraftResult = (value: unknown) => {
  const decoded = exactObject({ draft_revision_id: positiveId, supersedes_draft_revision_id: nullableId, draft_revision: (entry: unknown) => boundedInteger(entry, 1, Number.MAX_SAFE_INTEGER), fields_sha256: sha256, draft_state: oneOf(["incomplete", "complete"] as const) })(value);
  if ((decoded.draft_revision === 1) !== (decoded.supersedes_draft_revision_id === null)) failWire();
  return decoded;
};

const reviewedDraftResult = exactObject({ review_id: positiveId, draft_revision_id: positiveId, review_digest: sha256, reviewed_at: utcTimestamp });
const activatedDraftResult = exactObject({
  formula_version_id: positiveId,
  risk_policy_id: positiveId,
  formula_approval_id: positiveId,
  risk_policy_approval_id: positiveId,
  initial_format_ruling_id: positiveId,
  policy_activation_id: positiveId,
  supersedes_activation_id: nullableId,
  approval_quorum: literal("single_owner_v1"),
  format_status: literal("manual_only"),
  activated_at: utcTimestamp,
});
const restoredDraftResult = (value: unknown) => {
  const decoded = exactObject({ draft_revision_id: positiveId, supersedes_draft_revision_id: nullableId, base_activation_id: positiveId, draft_revision: (entry: unknown) => boundedInteger(entry, 1, Number.MAX_SAFE_INTEGER), fields_sha256: sha256, draft_state: literal("complete") })(value);
  if ((decoded.draft_revision === 1) !== (decoded.supersedes_draft_revision_id === null)) failWire();
  return decoded;
};

const ownerSettingsCommandResultDecoders = {
  save_owner_settings_field: savedDraftResult,
  review_owner_settings_draft: reviewedDraftResult,
  activate_owner_settings_draft: activatedDraftResult,
  restore_owner_settings_version: restoredDraftResult,
} as const satisfies Record<OwnerSettingsCommandOperation, Decoder<unknown>>;

export interface OwnerSettingsCommandResponseContext {
  request_id: string;
  expected_head_id?: number | null;
  body?: Record<string, unknown>;
}

function ownerSettingsCommandEnvelope(operation: OwnerSettingsCommandOperation, replayed: Decoder<boolean>, context?: OwnerSettingsCommandResponseContext) {
  return (value: unknown) => {
    const decoded = exactObject({ schema_version: literal(1), request_id: canonicalUuid, replayed, data: ownerSettingsCommandResultDecoders[operation], warnings: emptyWarnings })(value);
    const data: unknown = decoded.data;
    if (!isRecord(data)) failWire();
    if (context && decoded.request_id !== context.request_id) failWire();
    if (context && "expected_head_id" in context) {
      if (operation === "save_owner_settings_field" || operation === "restore_owner_settings_version") {
        if (data.supersedes_draft_revision_id !== context.expected_head_id) failWire();
      } else if (operation === "activate_owner_settings_draft") {
        if (data.supersedes_activation_id !== context.expected_head_id) failWire();
      }
    }
    if (context?.body) {
      if (operation === "review_owner_settings_draft" && (data.draft_revision_id !== context.body.draft_revision_id || data.review_digest !== context.body.fields_sha256)) failWire();
      if (operation === "restore_owner_settings_version" && data.base_activation_id !== context.body.policy_activation_id) failWire();
    }
    return decoded;
  };
}

export function decodeOwnerSettingsCommandResponse(operation: OwnerSettingsCommandOperation, value: unknown, context?: OwnerSettingsCommandResponseContext) {
  if (!OWNER_SETTINGS_COMMAND_OPERATIONS.includes(operation)) failWire();
  return ownerSettingsCommandEnvelope(operation, bool, context)(value);
}

export type OwnerSettingsReadResponseContext =
  | { draft_revision_id: number | null }
  | { limit: number }
  | { operation: OwnerSettingsCommandOperation; request_id: string };

export function decodeOwnerSettingsReadResponse(name: OwnerSettingsReadRpcName, value: unknown, context?: OwnerSettingsReadResponseContext) {
  if (name === "get_owner_settings_status") return ownerSettingsReadEnvelope(ownerSettingsStatus)(value);
  if (name === "get_owner_settings_draft") {
    const decoded = ownerSettingsReadEnvelope(ownerSettingsDraft)(value);
    if (context && "draft_revision_id" in context && context.draft_revision_id !== null && decoded.data.draft_revision_id !== context.draft_revision_id) failWire();
    return decoded;
  }
  if (name === "list_owner_policy_versions") {
    const decoded = ownerSettingsReadEnvelope(policyVersionsPage)(value);
    if (!context || !("limit" in context) || decoded.data.items.length > context.limit || (decoded.data.next_cursor !== null && decoded.data.items.length < context.limit)) failWire();
    return decoded;
  }
  if (name !== "get_owner_settings_command_result" || !context || !("operation" in context)) failWire();
  const recovery = (entry: unknown) => {
    const decoded = exactObject({ state: oneOf(["applied", "confirmed_absent"] as const), response: nullable(ownerSettingsCommandEnvelope(context.operation, literal(true), { request_id: context.request_id })) })(entry);
    if ((decoded.state === "applied") !== (decoded.response !== null)) failWire();
    return decoded;
  };
  return ownerSettingsReadEnvelope(recovery)(value);
}

function isOwnerSettingsErrorCode(value: string): value is OwnerSettingsErrorCode {
  return Object.prototype.hasOwnProperty.call(OWNER_SETTINGS_ERROR_MESSAGES, value);
}

export function decodeOwnerSettingsPostgrestError(value: unknown): PplExpectedError {
  try {
    const outer = exactObject({ code: oneOf(["P0001", "42501"] as const), details: stringValue, hint: literal("owner-settings-api-v1"), message: stringValue })(value);
    if (!isOwnerSettingsErrorCode(outer.message)) failWire();
    const authorization = outer.message === "PPL_NOT_MEMBER" || outer.message === "PPL_NOT_OWNER";
    if ((outer.code === "42501") !== authorization) failWire();
    const parsed: unknown = JSON.parse(outer.details);
    const detail = exactObject({
      code: stringValue,
      detail: literal(null),
      message_ko: (entry: unknown) => text(entry, 500),
      path: nullable(oneOf(OWNER_SETTINGS_ERROR_PATHS)),
    })(parsed);
    if (detail.code !== outer.message || detail.message_ko !== OWNER_SETTINGS_ERROR_MESSAGES[outer.message]) failWire();
    const error = new PplExpectedError(outer.message, detail.path);
    error.message = OWNER_SETTINGS_ERROR_MESSAGES[outer.message];
    return error;
  } catch (error: unknown) {
    if (error instanceof PplExpectedError) return error;
    throw new WireContractError();
  }
}
