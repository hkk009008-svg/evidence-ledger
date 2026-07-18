import { PplInternalError } from "./errors";
import { decodePostgrestError, decodeSellingPackageCommandRequest, decodeSellingPackageCommandResponse, decodeSellingPackageReadRequest, decodeSellingPackageReadResponse } from "./decoders";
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
    if (name === "get_selling_package_evidence" && typeof request === "object" && request !== null && "section" in request && typeof request.section === "string") {
      return decodeSellingPackageReadResponse(name, result.data, { section: request.section });
    }
    if (name === "get_selling_package_revision_history" && typeof request === "object" && request !== null && "kind" in request && typeof request.kind === "string") {
      return decodeSellingPackageReadResponse(name, result.data, { kind: request.kind });
    }
    return decodeSellingPackageReadResponse(name, result.data);
  } catch { throw new PplInternalError(); }
}

async function finishCommand(operation: SellingPackageCommandOperation, result: { data: unknown; error: unknown }) {
  if (result.error !== null) expectedOrInternal(result.error);
  try { return decodeSellingPackageCommandResponse(operation, result.data); } catch { throw new PplInternalError(); }
}

export function createSellingPackageApi(invoker: RpcInvoker): SellingPackageApi {
  return {
    async capabilities() { return finishRead("get_selling_package_capabilities", undefined, await invoker.rpc("get_selling_package_capabilities")); },
    async commandResult(request) { const decoded = decodeSellingPackageReadRequest("get_selling_package_command_result", request); return finishRead("get_selling_package_command_result", decoded, await invoker.rpc("get_selling_package_command_result", { p_request: decoded })); },
    async products(request) { const decoded = decodeSellingPackageReadRequest("list_selling_products", request); return finishRead("list_selling_products", decoded, await invoker.rpc("list_selling_products", { p_request: decoded })); },
    async caseCards(request) { const decoded = decodeSellingPackageReadRequest("list_selling_case_cards", request); return finishRead("list_selling_case_cards", decoded, await invoker.rpc("list_selling_case_cards", { p_request: decoded })); },
    async hsOfferCards(request) { const decoded = decodeSellingPackageReadRequest("list_hs_offer_cards", request); return finishRead("list_hs_offer_cards", decoded, await invoker.rpc("list_hs_offer_cards", { p_request: decoded })); },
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
}
