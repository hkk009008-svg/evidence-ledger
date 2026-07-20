import { PplExpectedError, PplInternalError } from "./errors";
import {
  decodeOwnerSettingsCommandRequest,
  decodeOwnerSettingsCommandResponse,
  decodeOwnerSettingsPostgrestError,
  decodeOwnerSettingsReadRequest,
  decodeOwnerSettingsReadResponse,
  type OwnerSettingsCommandResponseContext,
  type OwnerSettingsReadResponseContext,
} from "./owner-settings-decoders";
import type {
  OwnerPolicyVersionsPage,
  OwnerSettingsCommandOperation,
  OwnerSettingsCommandResponse,
  OwnerSettingsCommandResult,
  OwnerSettingsDraft,
  OwnerSettingsReadEnvelope,
  OwnerSettingsStatus,
} from "../domain/owner-settings-wire";

export interface OwnerSettingsRpcInvoker {
  rpc(name: string, args?: Record<string, unknown>): Promise<{ data: unknown; error: unknown }>;
}

export interface OwnerSettingsApi {
  status(): Promise<OwnerSettingsReadEnvelope<OwnerSettingsStatus>>;
  draft(request: unknown): Promise<OwnerSettingsReadEnvelope<OwnerSettingsDraft>>;
  policyVersions(request: unknown): Promise<OwnerSettingsReadEnvelope<OwnerPolicyVersionsPage>>;
  commandResult<O extends OwnerSettingsCommandOperation>(request: Record<string, unknown> & { operation: O }): Promise<OwnerSettingsReadEnvelope<OwnerSettingsCommandResult<O>>>;
  saveField(command: unknown): Promise<OwnerSettingsCommandResponse<"save_owner_settings_field">>;
  reviewDraft(command: unknown): Promise<OwnerSettingsCommandResponse<"review_owner_settings_draft">>;
  activateDraft(command: unknown): Promise<OwnerSettingsCommandResponse<"activate_owner_settings_draft">>;
  restoreVersion(command: unknown): Promise<OwnerSettingsCommandResponse<"restore_owner_settings_version">>;
}

type DecodedReadRequest = Record<string, unknown> & { schema_version: 1 };
type DecodedCommand = Record<string, unknown> & { request_id: string; expected_head_id: number | null; body: Record<string, unknown> };

function internalize<T>(decode: () => T): T {
  try {
    return decode();
  } catch {
    throw new PplInternalError();
  }
}

function expectedOrInternal(value: unknown): never {
  try {
    throw decodeOwnerSettingsPostgrestError(value);
  } catch (error: unknown) {
    if (error instanceof PplExpectedError) throw error;
    throw new PplInternalError();
  }
}

function decodeReadRequest(name: "get_owner_settings_draft" | "list_owner_policy_versions" | "get_owner_settings_command_result", value: unknown): DecodedReadRequest {
  return internalize(() => decodeOwnerSettingsReadRequest(name, value) as DecodedReadRequest);
}

function decodeCommandRequest(operation: "save_owner_settings_field" | "review_owner_settings_draft" | "activate_owner_settings_draft" | "restore_owner_settings_version", value: unknown): DecodedCommand {
  return internalize(() => decodeOwnerSettingsCommandRequest(operation, value) as DecodedCommand);
}

async function finishRead<T>(name: "get_owner_settings_status" | "get_owner_settings_draft" | "list_owner_policy_versions" | "get_owner_settings_command_result", context: OwnerSettingsReadResponseContext | undefined, result: { data: unknown; error: unknown }): Promise<T> {
  if (result.error !== null) expectedOrInternal(result.error);
  return internalize(() => decodeOwnerSettingsReadResponse(name, result.data, context) as T);
}

async function finishCommand<T>(operation: "save_owner_settings_field" | "review_owner_settings_draft" | "activate_owner_settings_draft" | "restore_owner_settings_version", context: OwnerSettingsCommandResponseContext, result: { data: unknown; error: unknown }): Promise<T> {
  if (result.error !== null) expectedOrInternal(result.error);
  return internalize(() => decodeOwnerSettingsCommandResponse(operation, result.data, context) as T);
}

function commandContext(command: DecodedCommand): OwnerSettingsCommandResponseContext {
  return { request_id: command.request_id, expected_head_id: command.expected_head_id, body: command.body };
}

async function transport(call: () => Promise<{ data: unknown; error: unknown }>): Promise<{ data: unknown; error: unknown }> {
  try {
    return await call();
  } catch {
    throw new PplInternalError();
  }
}

export function createOwnerSettingsApi(invoker: OwnerSettingsRpcInvoker): OwnerSettingsApi {
  const rpc = invoker.rpc.bind(invoker);
  return {
    async status() {
      return finishRead<OwnerSettingsReadEnvelope<OwnerSettingsStatus>>("get_owner_settings_status", undefined, await transport(() => rpc("get_owner_settings_status")));
    },
    async draft(request) {
      const decoded = decodeReadRequest("get_owner_settings_draft", request);
      const context = { draft_revision_id: decoded.draft_revision_id as number | null };
      return finishRead<OwnerSettingsReadEnvelope<OwnerSettingsDraft>>("get_owner_settings_draft", context, await transport(() => rpc("get_owner_settings_draft", { p_request: decoded })));
    },
    async policyVersions(request) {
      const decoded = decodeReadRequest("list_owner_policy_versions", request);
      const context = { limit: decoded.limit as number };
      return finishRead<OwnerSettingsReadEnvelope<OwnerPolicyVersionsPage>>("list_owner_policy_versions", context, await transport(() => rpc("list_owner_policy_versions", { p_request: decoded })));
    },
    async commandResult<O extends OwnerSettingsCommandOperation>(request: Record<string, unknown> & { operation: O }): Promise<OwnerSettingsReadEnvelope<OwnerSettingsCommandResult<O>>> {
      const decoded = decodeReadRequest("get_owner_settings_command_result", request);
      const context = { operation: decoded.operation as O, request_id: decoded.request_id as string };
      return finishRead<OwnerSettingsReadEnvelope<OwnerSettingsCommandResult<O>>>("get_owner_settings_command_result", context, await transport(() => rpc("get_owner_settings_command_result", { p_request: decoded })));
    },
    async saveField(command) {
      const decoded = decodeCommandRequest("save_owner_settings_field", command);
      return finishCommand<OwnerSettingsCommandResponse<"save_owner_settings_field">>("save_owner_settings_field", commandContext(decoded), await transport(() => rpc("save_owner_settings_field", { p_command: decoded })));
    },
    async reviewDraft(command) {
      const decoded = decodeCommandRequest("review_owner_settings_draft", command);
      return finishCommand<OwnerSettingsCommandResponse<"review_owner_settings_draft">>("review_owner_settings_draft", commandContext(decoded), await transport(() => rpc("review_owner_settings_draft", { p_command: decoded })));
    },
    async activateDraft(command) {
      const decoded = decodeCommandRequest("activate_owner_settings_draft", command);
      return finishCommand<OwnerSettingsCommandResponse<"activate_owner_settings_draft">>("activate_owner_settings_draft", commandContext(decoded), await transport(() => rpc("activate_owner_settings_draft", { p_command: decoded })));
    },
    async restoreVersion(command) {
      const decoded = decodeCommandRequest("restore_owner_settings_version", command);
      return finishCommand<OwnerSettingsCommandResponse<"restore_owner_settings_version">>("restore_owner_settings_version", commandContext(decoded), await transport(() => rpc("restore_owner_settings_version", { p_command: decoded })));
    },
  };
}
