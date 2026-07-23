import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, relative } from "node:path";
import { describe, expect, it, vi } from "vitest";

import { PplInternalError } from "./errors";
import { createSellingPackageApi, type RpcInvoker, type SellingPackageCommandOperation } from "./selling-package-api";
import { PPL_COMMAND_OPERATIONS, PPL_READ_RPC_NAMES } from "../domain/ppl-wire";
import { SELLING_PACKAGE_COMMAND_OPERATIONS, SELLING_PACKAGE_READ_RPC_NAMES } from "../domain/selling-package-wire";
import { UTC, UUID, commandEnvelope, packageCommand, packageCommandData, readEnvelope } from "../test/synthetic-wire";

const readCases = [
  ["capabilities", "get_selling_package_capabilities", undefined, readEnvelope({ contract_id: "selling-package-api-v1", feature_status: "design_only", member_state: "owner", can_read: true, can_mutate: false, ppl_contract_id: "ppl-offer-api-v1", active_formula_version_id: null, active_risk_policy_id: null, active_policy_activation_id: null, owner_ruling_required: true })],
  ["commandResult", "get_selling_package_command_result", { schema_version: 1, operation: "create_selling_case", request_id: UUID }, readEnvelope({ state: "confirmed_absent", response: null })],
  ["products", "list_selling_products", { schema_version: 1, query: null, limit: 10, after: null }, readEnvelope({ snapshot_at: UTC, items: [], next_cursor: null })],
  ["caseCards", "list_selling_case_cards", { schema_version: 1, product_id: null, query: null, limit: 10, after: null }, readEnvelope({ snapshot_at: UTC, items: [], next_cursor: null })],
  ["hsOfferCards", "list_hs_offer_cards", { schema_version: 1, selling_case_revision_id: 1, state: null, limit: 10, after: null }, readEnvelope({ selling_case_id: 1, selling_case_revision_id: 1, snapshot_at: UTC, items: [], next_cursor: null })],
  ["scenarioRequirements", "get_selling_package_scenario_requirements", { schema_version: 1, selling_case_revision_id: 1, limit: 10, after: null }, readEnvelope({ feature_status: "policy_inactive", formula_version_id: null, risk_policy_id: null, policy_activation_id: null, snapshot_at: UTC, items: [], next_cursor: null })],
  ["recommendation", "get_selling_package_recommendation", { schema_version: 1, evaluation_batch_id: 1, limit: 10, after: null }, readEnvelope({ evaluation_batch_id: 1, selling_case_id: 2, selling_case_revision_id: 3, formula_version_id: 4, risk_policy_id: 5, policy_activation_id: 6, decision_cutoff_at: UTC, snapshot_at: UTC, snapshot_sha256: "a".repeat(64), snapshot_hash_contract: "pg-jsonb-text-v1", stale: false, winner: null, items: [], next_cursor: null })],
  ["evidence", "get_selling_package_evidence", { schema_version: 1, evaluation_batch_id: 1, package_evaluation_id: null, section: "input_bindings", limit: 10, after: null }, readEnvelope({ evaluation_batch_id: 1, package_evaluation_id: null, section: "input_bindings", snapshot_at: UTC, items: [], next_cursor: null })],
  ["revisionHistory", "get_selling_package_revision_history", { schema_version: 1, selling_case_id: 1, kind: "selling_case", limit: 10, after: null }, readEnvelope({ selling_case_id: 1, kind: "selling_case", snapshot_at: UTC, items: [], next_cursor: null })],
] as const;

function filesUnder(path: string): string[] {
  return readdirSync(path).flatMap((name) => {
    const full = join(path, name);
    return statSync(full).isDirectory() ? filesUnder(full) : [full];
  });
}

describe("selling-package literal adapter", () => {
  it("uses zero arguments for capabilities and exact p_request wrappers", async () => {
    for (const [method, name, request, response] of readCases) {
      const rpc = vi.fn().mockResolvedValue({ data: response, error: null });
      const api = createSellingPackageApi({ rpc } satisfies RpcInvoker);
      await (api[method] as (request?: unknown) => Promise<unknown>)(request);
      expect(rpc).toHaveBeenCalledExactlyOnceWith(...(request === undefined ? [name] : [name, { p_request: request }]));
    }
  });

  it("uses one exact p_command wrapper for all seven commands", async () => {
    for (const operation of Object.keys(packageCommandData) as SellingPackageCommandOperation[]) {
      const rpc = vi.fn().mockResolvedValue({ data: commandEnvelope(packageCommandData[operation]), error: null });
      const api = createSellingPackageApi({ rpc } satisfies RpcInvoker);
      const command = packageCommand(operation);
      await api.command(operation, command);
      expect(rpc).toHaveBeenCalledExactlyOnceWith(operation, { p_command: command });
    }
  });

  it("contains the exact frozen literal inventory once", async () => {
    const rpc = vi.fn(async (name: string) => {
      const read = readCases.find((entry) => entry[1] === name);
      if (read) return { data: read[3], error: null };
      const op = name as SellingPackageCommandOperation;
      return { data: commandEnvelope(packageCommandData[op]), error: null };
    });
    const api = createSellingPackageApi({ rpc });
    for (const [method, , request] of readCases) await (api[method] as (request?: unknown) => Promise<unknown>)(request);
    for (const operation of Object.keys(packageCommandData) as SellingPackageCommandOperation[]) await api.command(operation, packageCommand(operation));
    expect(rpc.mock.calls.map(([name]) => name)).toEqual([...readCases.map((entry) => entry[1]), ...Object.keys(packageCommandData)]);
  });

  it("recursively confines every production RPC to its exact literal adapter inventory", () => {
    const root = join(process.cwd(), "src");
    const calls: Array<{ file: string; name: string }> = [];
    for (const file of filesUnder(root).filter((path) => /\.tsx?$/.test(path) && !/\.test\./.test(path))) {
      const source = readFileSync(file, "utf8");
      expect(source).not.toContain([".", "from", "("].join(""));
      for (const match of source.matchAll(/\.rpc\(\s*["']([^"']+)["']/g)) calls.push({ file: relative(root, file), name: match[1] ?? "" });
      const total = [...source.matchAll(/\.rpc\(/g)].length;
      const literal = [...source.matchAll(/\.rpc\(\s*["'][^"']+["']/g)].length;
      expect(literal).toBe(total);
    }
    expect(calls.every(({ file }) => file === "api/ppl-api.ts" || file === "api/selling-package-api.ts")).toBe(true);
    const pplNames = calls.filter(({ file }) => file === "api/ppl-api.ts").map(({ name }) => name);
    const packageNames = calls.filter(({ file }) => file === "api/selling-package-api.ts").map(({ name }) => name);
    expect(pplNames).toEqual([...PPL_READ_RPC_NAMES, ...PPL_COMMAND_OPERATIONS]);
    expect(packageNames).toEqual([...SELLING_PACKAGE_READ_RPC_NAMES, ...SELLING_PACKAGE_COMMAND_OPERATIONS]);
  });

  it("rejects evidence responses that do not echo request context", async () => {
    const evidenceRpc = vi.fn().mockResolvedValue({ data: readEnvelope({ evaluation_batch_id: 1, package_evaluation_id: null, section: "ranking", snapshot_at: UTC, items: [], next_cursor: null }), error: null });
    const evidenceApi = createSellingPackageApi({ rpc: evidenceRpc });
    await expect(evidenceApi.evidence({ schema_version: 1, evaluation_batch_id: 1, package_evaluation_id: null, section: "input_bindings", limit: 10, after: null })).rejects.toBeInstanceOf(PplInternalError);
  });

  it("rejects evidence responses with mismatched evaluation identities", async () => {
    const rpc = vi.fn().mockResolvedValue({ data: readEnvelope({ evaluation_batch_id: 1, package_evaluation_id: 2, section: "input_bindings", snapshot_at: UTC, items: [], next_cursor: null }), error: null });
    const api = createSellingPackageApi({ rpc });
    await expect(api.evidence({ schema_version: 1, evaluation_batch_id: 1, package_evaluation_id: null, section: "input_bindings", limit: 10, after: null })).rejects.toBeInstanceOf(PplInternalError);
  });

  it("rejects history responses that do not echo request context", async () => {
    const historyRpc = vi.fn().mockResolvedValue({ data: readEnvelope({ selling_case_id: 1, kind: "evaluation", snapshot_at: UTC, items: [], next_cursor: null }), error: null });
    const historyApi = createSellingPackageApi({ rpc: historyRpc });
    await expect(historyApi.revisionHistory({ schema_version: 1, selling_case_id: 1, kind: "selling_case", limit: 10, after: null })).rejects.toBeInstanceOf(PplInternalError);
  });

  it("rejects history, recommendation, and HS-card identity mismatches", async () => {
    const historyApi = createSellingPackageApi({ rpc: vi.fn().mockResolvedValue({ data: readEnvelope({ selling_case_id: 1, kind: "selling_case", snapshot_at: UTC, items: [], next_cursor: null }), error: null }) });
    await expect(historyApi.revisionHistory({ schema_version: 1, selling_case_id: 2, kind: "selling_case", limit: 10, after: null })).rejects.toBeInstanceOf(PplInternalError);

    const recommendation = readEnvelope({ evaluation_batch_id: 1, selling_case_id: 2, selling_case_revision_id: 3, formula_version_id: 4, risk_policy_id: 5, policy_activation_id: 6, decision_cutoff_at: UTC, snapshot_at: UTC, snapshot_sha256: "a".repeat(64), snapshot_hash_contract: "pg-jsonb-text-v1", stale: false, winner: null, items: [], next_cursor: null });
    const recommendationApi = createSellingPackageApi({ rpc: vi.fn().mockResolvedValue({ data: recommendation, error: null }) });
    await expect(recommendationApi.recommendation({ schema_version: 1, evaluation_batch_id: 2, limit: 10, after: null })).rejects.toBeInstanceOf(PplInternalError);

    const cards = readEnvelope({ selling_case_id: 1, selling_case_revision_id: 2, snapshot_at: UTC, items: [], next_cursor: null });
    const cardsApi = createSellingPackageApi({ rpc: vi.fn().mockResolvedValue({ data: cards, error: null }) });
    await expect(cardsApi.hsOfferCards({ schema_version: 1, selling_case_revision_id: 3, state: null, limit: 10, after: null })).rejects.toBeInstanceOf(PplInternalError);
  });

  it("rejects malformed or cross-bound commission estimates", async () => {
    const response = readEnvelope({ selling_case_revision_id: 1, product_id: 2, channel_id: 3, commission_model: "정률", estimate_rate: "0.25", sample_count: 4, scope: "product_channel_model", source_kind: "excel_import", provenance_kind: "workbook_history_mean", quote_status: "estimate_not_quote" });
    const api = createSellingPackageApi({ rpc: vi.fn().mockResolvedValue({ data: response, error: null }) });
    await expect(api.commissionRateEstimate({ schema_version: 1, selling_case_revision_id: 1, product_id: 9, channel_id: 3, commission_model: "정률" })).rejects.toBeInstanceOf(PplInternalError);

    const invalidRate = structuredClone(response);
    invalidRate.data.estimate_rate = "25";
    const invalidApi = createSellingPackageApi({ rpc: vi.fn().mockResolvedValue({ data: invalidRate, error: null }) });
    await expect(invalidApi.commissionRateEstimate({ schema_version: 1, selling_case_revision_id: 1, product_id: 2, channel_id: 3, commission_model: "정률" })).rejects.toBeInstanceOf(PplInternalError);
  });

  it("rejects package pages larger than the decoded request limit", async () => {
    const products = readEnvelope({ snapshot_at: UTC, items: [{ product_id: 1, name_ko: "합성 상품 1", created_at: UTC }, { product_id: 2, name_ko: "합성 상품 2", created_at: UTC }], next_cursor: null });
    const api = createSellingPackageApi({ rpc: vi.fn().mockResolvedValue({ data: products, error: null }) });
    await expect(api.products({ schema_version: 1, query: null, limit: 1, after: null })).rejects.toBeInstanceOf(PplInternalError);
  });
});
