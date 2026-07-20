import { PplInternalError } from "./errors";
import { decodeCommandRequest, decodeCommandResponse, decodePostgrestError, decodeReadRequest, decodeReadResponse, decodeSellingWorkflowPplCommandResultRequest } from "./decoders";
import { SELLING_WORKFLOW_PPL_OPERATIONS, type PplCommandOperation, type SellingWorkflowPplCommandOperation } from "../domain/ppl-wire";
export type { PplCommandOperation, PplReadRpcName, SellingWorkflowPplCommandOperation } from "../domain/ppl-wire";

export interface RpcInvoker {
  rpc(name: string, args?: Record<string, unknown>): Promise<{ data: unknown; error: unknown }>;
}

export interface PplApi {
  capabilities(): Promise<unknown>;
  commandResult(request: unknown): Promise<unknown>;
  referenceData(request: unknown): Promise<unknown>;
  scenarioRequirements(request: unknown): Promise<unknown>;
  choiceSetCards(request: unknown): Promise<unknown>;
  comparison(request: unknown): Promise<unknown>;
  evidence(request: unknown): Promise<unknown>;
  revisionHistory(request: unknown): Promise<unknown>;
  command<O extends PplCommandOperation>(operation: O, command: unknown): Promise<unknown>;
}

export interface SellingWorkflowPplApi extends Omit<PplApi, "command" | "commandResult"> {
  commandResult(request: unknown): Promise<unknown>;
  command<O extends SellingWorkflowPplCommandOperation>(operation: O, command: unknown): Promise<unknown>;
}

async function finishRead(name: Parameters<typeof decodeReadResponse>[0], request: unknown | undefined, result: { data: unknown; error: unknown }) {
  if (result.error !== null) {
    try { throw decodePostgrestError(result.error); } catch (error: unknown) { if (error instanceof PplInternalError) throw error; if (error instanceof Error && error.name === "PplExpectedError") throw error; throw new PplInternalError(); }
  }
  try {
    if (name === "get_ppl_command_result" && request !== undefined) {
      const decoded = decodeReadRequest(name, request);
      if (typeof decoded === "object" && decoded !== null && "operation" in decoded && "request_id" in decoded && typeof decoded.operation === "string" && typeof decoded.request_id === "string") {
        return decodeReadResponse(name, result.data, { operation: decoded.operation as PplCommandOperation, request_id: decoded.request_id });
      }
    }
    if (typeof request === "object" && request !== null && "limit" in request && typeof request.limit === "number") {
      if (name === "list_ppl_reference_data" && "kind" in request && typeof request.kind === "string") {
        return decodeReadResponse(name, result.data, { reference_kind: request.kind, limit: request.limit });
      }
      if (name === "get_ppl_offer_comparison" && "evaluation_batch_id" in request && typeof request.evaluation_batch_id === "number") {
        return decodeReadResponse(name, result.data, { evaluation_batch_id: request.evaluation_batch_id, limit: request.limit });
      }
      if (name === "get_ppl_offer_evidence" && "evaluation_batch_id" in request && typeof request.evaluation_batch_id === "number" && "section" in request && typeof request.section === "string") {
        return decodeReadResponse(name, result.data, { evaluation_batch_id: request.evaluation_batch_id, section: request.section, limit: request.limit });
      }
      if (name === "get_ppl_revision_history" && "entity_type" in request && typeof request.entity_type === "string" && "entity_id" in request && typeof request.entity_id === "number") {
        return decodeReadResponse(name, result.data, { entity_type: request.entity_type, entity_id: request.entity_id, limit: request.limit });
      }
      return decodeReadResponse(name, result.data, { limit: request.limit });
    }
    return decodeReadResponse(name, result.data);
  } catch (error: unknown) {
    if (error instanceof PplInternalError) throw error;
    throw new PplInternalError();
  }
}

async function finishCommand(operation: PplCommandOperation, result: { data: unknown; error: unknown }) {
  if (result.error !== null) {
    try { throw decodePostgrestError(result.error); } catch (error: unknown) { if (error instanceof Error && error.name === "PplExpectedError") throw error; throw new PplInternalError(); }
  }
  try { return decodeCommandResponse(operation, result.data); } catch { throw new PplInternalError(); }
}

export function createPplApi(invoker: RpcInvoker): PplApi {
  return {
    async capabilities() {
      return finishRead("get_ppl_decision_capabilities", undefined, await invoker.rpc("get_ppl_decision_capabilities"));
    },
    async commandResult(request) {
      const decoded = decodeReadRequest("get_ppl_command_result", request);
      return finishRead("get_ppl_command_result", decoded, await invoker.rpc("get_ppl_command_result", { p_request: decoded }));
    },
    async referenceData(request) {
      const decoded = decodeReadRequest("list_ppl_reference_data", request);
      return finishRead("list_ppl_reference_data", decoded, await invoker.rpc("list_ppl_reference_data", { p_request: decoded }));
    },
    async scenarioRequirements(request) {
      const decoded = decodeReadRequest("get_ppl_scenario_requirements", request);
      return finishRead("get_ppl_scenario_requirements", decoded, await invoker.rpc("get_ppl_scenario_requirements", { p_request: decoded }));
    },
    async choiceSetCards(request) {
      const decoded = decodeReadRequest("list_ppl_choice_set_cards", request);
      return finishRead("list_ppl_choice_set_cards", decoded, await invoker.rpc("list_ppl_choice_set_cards", { p_request: decoded }));
    },
    async comparison(request) {
      const decoded = decodeReadRequest("get_ppl_offer_comparison", request);
      return finishRead("get_ppl_offer_comparison", decoded, await invoker.rpc("get_ppl_offer_comparison", { p_request: decoded }));
    },
    async evidence(request) {
      const decoded = decodeReadRequest("get_ppl_offer_evidence", request);
      return finishRead("get_ppl_offer_evidence", decoded, await invoker.rpc("get_ppl_offer_evidence", { p_request: decoded }));
    },
    async revisionHistory(request) {
      const decoded = decodeReadRequest("get_ppl_revision_history", request);
      return finishRead("get_ppl_revision_history", decoded, await invoker.rpc("get_ppl_revision_history", { p_request: decoded }));
    },
    async command(operation, command) {
      const decoded = decodeCommandRequest(operation, command);
      if (operation === "create_ppl_vendor") return finishCommand(operation, await invoker.rpc("create_ppl_vendor", { p_command: decoded }));
      if (operation === "revise_ppl_vendor") return finishCommand(operation, await invoker.rpc("revise_ppl_vendor", { p_command: decoded }));
      if (operation === "create_ppl_choice_set") return finishCommand(operation, await invoker.rpc("create_ppl_choice_set", { p_command: decoded }));
      if (operation === "revise_ppl_choice_set") return finishCommand(operation, await invoker.rpc("revise_ppl_choice_set", { p_command: decoded }));
      if (operation === "record_ppl_offer_revision") return finishCommand(operation, await invoker.rpc("record_ppl_offer_revision", { p_command: decoded }));
      if (operation === "record_ppl_manual_scenarios") return finishCommand(operation, await invoker.rpc("record_ppl_manual_scenarios", { p_command: decoded }));
      if (operation === "seal_ppl_offer_evaluation") return finishCommand(operation, await invoker.rpc("seal_ppl_offer_evaluation", { p_command: decoded }));
      return finishCommand(operation, await invoker.rpc("record_ppl_owner_decision", { p_command: decoded }));
    },
  };
}

export function createSellingWorkflowPplApi(api: PplApi): SellingWorkflowPplApi {
  return {
    capabilities: () => api.capabilities(), commandResult: async (request) => {
      try { return await api.commandResult(decodeSellingWorkflowPplCommandResultRequest(request)); } catch (error: unknown) { if (error instanceof PplInternalError || (error instanceof Error && error.name === "PplExpectedError")) throw error; throw new PplInternalError(); }
    }, referenceData: (request) => api.referenceData(request),
    scenarioRequirements: (request) => api.scenarioRequirements(request), choiceSetCards: (request) => api.choiceSetCards(request), comparison: (request) => api.comparison(request),
    evidence: (request) => api.evidence(request), revisionHistory: (request) => api.revisionHistory(request),
    command: (operation, command) => {
      if (!SELLING_WORKFLOW_PPL_OPERATIONS.includes(operation)) throw new PplInternalError();
      return api.command(operation, command);
    },
  };
}
