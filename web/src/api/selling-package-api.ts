import { PplInternalError } from "./errors";
import { decodeHsCommissionRateEstimateRequest, decodeHsCommissionRateEstimateResponse, decodePostgrestError, decodeSellingPackageCommandRequest, decodeSellingPackageCommandResponse, decodeSellingPackageReadRequest, decodeSellingPackageReadResponse } from "./decoders";
import type { SellingPackageCommandOperation } from "../domain/selling-package-wire";
export type { SellingPackageCommandOperation, SellingPackageReadRpcName } from "../domain/selling-package-wire";

export interface RpcInvoker {
  rpc(name: string, args?: Record<string, unknown>): Promise<{ data: unknown; error: unknown }>;
}

export interface SellingPackageApi {
  capabilities(): Promise<unknown>;
  commandResult(request: unknown): Promise<unknown>;
  products(request: unknown): Promise<unknown>;
  caseCards(request: unknown): Promise<unknown>;
  hsOfferCards(request: unknown): Promise<unknown>;
  commissionRateEstimate(request: unknown): Promise<unknown>;
  scenarioRequirements(request: unknown): Promise<unknown>;
  recommendation(request: unknown): Promise<unknown>;
  evidence(request: unknown): Promise<unknown>;
  revisionHistory(request: unknown): Promise<unknown>;
  command<O extends SellingPackageCommandOperation>(operation: O, command: unknown): Promise<unknown>;
}

function expectedOrInternal(errorValue: unknown): never {
  try { throw decodePostgrestError(errorValue, "selling-package-api-v1"); } catch (error: unknown) { if (error instanceof Error && error.name === "PplExpectedError") throw error; throw new PplInternalError(); }
}

async function finishRead(name: Parameters<typeof decodeSellingPackageReadResponse>[0], request: unknown | undefined, result: { data: unknown; error: unknown }) {
  if (result.error !== null) expectedOrInternal(result.error);
  try {
    if (name === "get_selling_package_command_result" && request !== undefined && typeof request === "object" && request !== null && "operation" in request && "request_id" in request && typeof request.operation === "string" && typeof request.request_id === "string") {
      return decodeSellingPackageReadResponse(name, result.data, { operation: request.operation as SellingPackageCommandOperation, request_id: request.request_id });
    }
    if (typeof request === "object" && request !== null && "limit" in request && typeof request.limit === "number") {
      if (name === "list_hs_offer_cards" && "selling_case_revision_id" in request && typeof request.selling_case_revision_id === "number" && "state" in request && (typeof request.state === "string" || request.state === null)) {
        return decodeSellingPackageReadResponse(name, result.data, { selling_case_revision_id: request.selling_case_revision_id, state: request.state, limit: request.limit });
      }
      if (name === "get_selling_package_recommendation" && "evaluation_batch_id" in request && typeof request.evaluation_batch_id === "number") {
        return decodeSellingPackageReadResponse(name, result.data, { evaluation_batch_id: request.evaluation_batch_id, limit: request.limit });
      }
      if (name === "get_selling_package_evidence" && "evaluation_batch_id" in request && typeof request.evaluation_batch_id === "number" && "package_evaluation_id" in request && (typeof request.package_evaluation_id === "number" || request.package_evaluation_id === null) && "section" in request && typeof request.section === "string") {
        return decodeSellingPackageReadResponse(name, result.data, { evaluation_batch_id: request.evaluation_batch_id, package_evaluation_id: request.package_evaluation_id, section: request.section, limit: request.limit });
      }
      if (name === "get_selling_package_revision_history" && "selling_case_id" in request && typeof request.selling_case_id === "number" && "kind" in request && typeof request.kind === "string") {
        return decodeSellingPackageReadResponse(name, result.data, { selling_case_id: request.selling_case_id, kind: request.kind, limit: request.limit });
      }
      return decodeSellingPackageReadResponse(name, result.data, { limit: request.limit });
    }
    return decodeSellingPackageReadResponse(name, result.data);
  } catch { throw new PplInternalError(); }
}

async function finishCommand(operation: SellingPackageCommandOperation, result: { data: unknown; error: unknown }) {
  if (result.error !== null) expectedOrInternal(result.error);
  try { return decodeSellingPackageCommandResponse(operation, result.data); } catch { throw new PplInternalError(); }
}

export function createSellingPackageApi(invoker: RpcInvoker): SellingPackageApi {
  const api: SellingPackageApi = {
    async capabilities() { return finishRead("get_selling_package_capabilities", undefined, await invoker.rpc("get_selling_package_capabilities")); },
    async commandResult(request) { const decoded = decodeSellingPackageReadRequest("get_selling_package_command_result", request); return finishRead("get_selling_package_command_result", decoded, await invoker.rpc("get_selling_package_command_result", { p_request: decoded })); },
    async products(request) { const decoded = decodeSellingPackageReadRequest("list_selling_products", request); return finishRead("list_selling_products", decoded, await invoker.rpc("list_selling_products", { p_request: decoded })); },
    async caseCards(request) { const decoded = decodeSellingPackageReadRequest("list_selling_case_cards", request); return finishRead("list_selling_case_cards", decoded, await invoker.rpc("list_selling_case_cards", { p_request: decoded })); },
    async hsOfferCards(request) {
      const estimateRequest = typeof request === "object" && request !== null && "product_id" in request;
      const decoded = estimateRequest ? decodeHsCommissionRateEstimateRequest(request) : decodeSellingPackageReadRequest("list_hs_offer_cards", request);
      const result = await invoker.rpc("list_hs_offer_cards", { p_request: decoded });
      if (!estimateRequest) return finishRead("list_hs_offer_cards", decoded, result);
      if (result.error !== null) expectedOrInternal(result.error);
      try { return decodeHsCommissionRateEstimateResponse(result.data, decoded as ReturnType<typeof decodeHsCommissionRateEstimateRequest>); } catch { throw new PplInternalError(); }
    },
    async commissionRateEstimate(request) { return api.hsOfferCards(request); },
    async scenarioRequirements(request) { const decoded = decodeSellingPackageReadRequest("get_selling_package_scenario_requirements", request); return finishRead("get_selling_package_scenario_requirements", decoded, await invoker.rpc("get_selling_package_scenario_requirements", { p_request: decoded })); },
    async recommendation(request) { const decoded = decodeSellingPackageReadRequest("get_selling_package_recommendation", request); return finishRead("get_selling_package_recommendation", decoded, await invoker.rpc("get_selling_package_recommendation", { p_request: decoded })); },
    async evidence(request) { const decoded = decodeSellingPackageReadRequest("get_selling_package_evidence", request); return finishRead("get_selling_package_evidence", decoded, await invoker.rpc("get_selling_package_evidence", { p_request: decoded })); },
    async revisionHistory(request) { const decoded = decodeSellingPackageReadRequest("get_selling_package_revision_history", request); return finishRead("get_selling_package_revision_history", decoded, await invoker.rpc("get_selling_package_revision_history", { p_request: decoded })); },
    async command(operation, command) {
      const decoded = decodeSellingPackageCommandRequest(operation, command);
      if (operation === "create_selling_case") return finishCommand(operation, await invoker.rpc("create_selling_case", { p_command: decoded }));
      if (operation === "revise_selling_case") return finishCommand(operation, await invoker.rpc("revise_selling_case", { p_command: decoded }));
      if (operation === "record_hs_offer_revision") return finishCommand(operation, await invoker.rpc("record_hs_offer_revision", { p_command: decoded }));
      if (operation === "record_selling_package_candidate_links") return finishCommand(operation, await invoker.rpc("record_selling_package_candidate_links", { p_command: decoded }));
      if (operation === "record_selling_package_manual_scenarios") return finishCommand(operation, await invoker.rpc("record_selling_package_manual_scenarios", { p_command: decoded }));
      if (operation === "seal_selling_package_evaluation") return finishCommand(operation, await invoker.rpc("seal_selling_package_evaluation", { p_command: decoded }));
      return finishCommand(operation, await invoker.rpc("record_selling_package_owner_decision", { p_command: decoded }));
    },
  };
  return api;
}
