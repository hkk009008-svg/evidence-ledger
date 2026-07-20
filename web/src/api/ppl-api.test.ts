import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, relative } from "node:path";
import { describe, expect, it, vi } from "vitest";

import { PplExpectedError, PplInternalError } from "./errors";
import { createPplApi, createSellingWorkflowPplApi, type PplCommandOperation, type RpcInvoker } from "./ppl-api";
import { PPL_COMMAND_OPERATIONS, PPL_READ_RPC_NAMES } from "../domain/ppl-wire";
import { SELLING_PACKAGE_COMMAND_OPERATIONS, SELLING_PACKAGE_READ_RPC_NAMES } from "../domain/selling-package-wire";
import { UTC, UUID, commandEnvelope, pplCapabilities, pplCommand, pplCommandData, pplComparison, readEnvelope } from "../test/synthetic-wire";

const reads = [
  ["capabilities", "get_ppl_decision_capabilities", undefined, pplCapabilities],
  ["commandResult", "get_ppl_command_result", { schema_version: 1, operation: "create_ppl_vendor", request_id: UUID }, readEnvelope({ state: "confirmed_absent", response: null })],
  ["referenceData", "list_ppl_reference_data", { schema_version: 1, kind: "vendor", filters: { query: null, channel_id: null }, limit: 10, after: null }, readEnvelope({ kind: "vendor", snapshot_at: "2026-01-02T03:04:05Z", items: [], next_cursor: null })],
  ["scenarioRequirements", "get_ppl_scenario_requirements", { schema_version: 1, choice_set_revision_id: 1, offer_revision_id: 2, limit: 10, after: null }, readEnvelope({ feature_status: "policy_inactive", formula_version_id: null, formula_label: null, scenario_mode: null, counterfactual_method: null, scenario_input_scale: null, snapshot_at: "2026-01-02T03:04:05Z", items: [], next_cursor: null })],
  ["choiceSetCards", "list_ppl_choice_set_cards", { schema_version: 1, statuses: null, limit: 10, after: null }, readEnvelope({ snapshot_at: "2026-01-02T03:04:05Z", items: [], next_cursor: null })],
  ["comparison", "get_ppl_offer_comparison", { schema_version: 1, evaluation_batch_id: 1, limit: 10, after: null }, readEnvelope({ evaluation_batch_id: 1, choice_set_id: 2, choice_set_revision_id: 3, formula_version_id: 4, risk_policy_id: 5, policy_activation_id: 6, decision_cutoff_at: "2026-01-02T03:04:05Z", snapshot_sha256: "a".repeat(64), snapshot_hash_contract: "pg-jsonb-text-v1", evidence_mode: "manual_scenarios", stale: false, owner_decision: null, snapshot_at: "2026-01-02T03:04:05Z", items: [], next_cursor: null })],
  ["evidence", "get_ppl_offer_evidence", { schema_version: 1, evaluation_batch_id: 1, section: "input_bindings", limit: 10, after: null }, readEnvelope({ evaluation_batch_id: 1, section: "input_bindings", snapshot_at: "2026-01-02T03:04:05Z", items: [], next_cursor: null })],
  ["revisionHistory", "get_ppl_revision_history", { schema_version: 1, entity_type: "vendor", entity_id: 1, limit: 10, after: null }, readEnvelope({ entity_type: "vendor", entity_id: 1, snapshot_at: "2026-01-02T03:04:05Z", items: [], next_cursor: null })],
] as const;

function filesUnder(path: string): string[] {
  return readdirSync(path).flatMap((name) => {
    const full = join(path, name);
    return statSync(full).isDirectory() ? filesUnder(full) : [full];
  });
}

describe("PPL literal adapter", () => {
  it("uses zero arguments for capabilities and exact p_request wrappers for all other reads", async () => {
    for (const [method, rpcName, request, response] of reads) {
      const rpc = vi.fn().mockResolvedValue({ data: response, error: null });
      const api = createPplApi({ rpc } satisfies RpcInvoker);
      await (api[method] as (request?: unknown) => Promise<unknown>)(request);
      expect(rpc).toHaveBeenCalledOnce();
      expect(rpc).toHaveBeenCalledWith(...(request === undefined ? [rpcName] : [rpcName, { p_request: request }]));
    }
  });

  it("uses one exact p_command wrapper for every ordinary command", async () => {
    for (const operation of Object.keys(pplCommandData) as PplCommandOperation[]) {
      const rpc = vi.fn().mockResolvedValue({ data: commandEnvelope(pplCommandData[operation]), error: null });
      const api = createPplApi({ rpc } satisfies RpcInvoker);
      const command = pplCommand(operation);
      await api.command(operation, command);
      expect(rpc).toHaveBeenCalledExactlyOnceWith(operation, { p_command: command });
    }
  });

  it("provides a five-command selling-workflow facade", async () => {
    const rpc = vi.fn().mockResolvedValue({ data: commandEnvelope(pplCommandData.create_ppl_vendor), error: null });
    const facade = createSellingWorkflowPplApi(createPplApi({ rpc }));
    await facade.command("create_ppl_vendor", pplCommand("create_ppl_vendor"));
    expect(rpc).toHaveBeenCalledExactlyOnceWith("create_ppl_vendor", { p_command: pplCommand("create_ppl_vendor") });
  });

  it("rejects non-workflow recovery before invoking the PPL adapter", async () => {
    const rpc = vi.fn();
    const facade = createSellingWorkflowPplApi(createPplApi({ rpc }));
    await expect(facade.commandResult({ schema_version: 1, operation: "record_ppl_owner_decision", request_id: UUID })).rejects.toBeInstanceOf(PplInternalError);
    expect(rpc).not.toHaveBeenCalled();
  });

  it("maps only valid documented errors and redacts everything else", async () => {
    const expected = { code: "P0001", details: JSON.stringify({ code: "PPL_STALE_HEAD", detail: null, message_ko: "악의적 서버 문구", path: "/expected_head_id" }), hint: "ppl-offer-api-v1", message: "PPL_STALE_HEAD" };
    const api = createPplApi({ rpc: vi.fn().mockResolvedValue({ data: null, error: expected }) });
    await expect(api.capabilities()).rejects.toMatchObject({ constructor: PplExpectedError, message: "최신 개정본이 바뀌었습니다. 다시 확인해 주세요." });

    const secret = "sb_secret_abcdefghijklmnop";
    const broken = createPplApi({ rpc: vi.fn().mockResolvedValue({ data: null, error: new Error(secret) }) });
    const caught = await broken.capabilities().catch((error: unknown) => error);
    expect(caught).toBeInstanceOf(PplInternalError);
    expect(String(caught)).not.toContain(secret);
  });

  it("rejects a reference response whose kind does not echo the request", async () => {
    const rpc = vi.fn().mockResolvedValue({ data: readEnvelope({ kind: "vendor", snapshot_at: "2026-01-02T03:04:05Z", items: [], next_cursor: null }), error: null });
    const api = createPplApi({ rpc });
    await expect(api.referenceData({ schema_version: 1, kind: "channel", filters: { query: null, channel_id: null }, limit: 10, after: null })).rejects.toBeInstanceOf(PplInternalError);
  });

  it("rejects PPL read responses that do not echo complete request identity", async () => {
    const comparisonApi = createPplApi({ rpc: vi.fn().mockResolvedValue({ data: pplComparison, error: null }) });
    await expect(comparisonApi.comparison({ schema_version: 1, evaluation_batch_id: 99, limit: 10, after: null })).rejects.toBeInstanceOf(PplInternalError);

    const evidenceResponse = readEnvelope({ evaluation_batch_id: 1, section: "input_bindings", snapshot_at: UTC, items: [], next_cursor: null });
    const evidenceApi = createPplApi({ rpc: vi.fn().mockResolvedValue({ data: evidenceResponse, error: null }) });
    await expect(evidenceApi.evidence({ schema_version: 1, evaluation_batch_id: 2, section: "input_bindings", limit: 10, after: null })).rejects.toBeInstanceOf(PplInternalError);

    const historyResponse = readEnvelope({ entity_type: "vendor", entity_id: 1, snapshot_at: UTC, items: [], next_cursor: null });
    const historyApi = createPplApi({ rpc: vi.fn().mockResolvedValue({ data: historyResponse, error: null }) });
    await expect(historyApi.revisionHistory({ schema_version: 1, entity_type: "vendor", entity_id: 2, limit: 10, after: null })).rejects.toBeInstanceOf(PplInternalError);
  });

  it("rejects PPL pages larger than the decoded request limit", async () => {
    const response = readEnvelope({ kind: "vendor", snapshot_at: UTC, items: [
      { id: 1, revision_id: 2, key: "vendor_one", label_ko: "합성 공급자 1", channel_id: null, product_id: null, slot_at: null, commission_model: null },
      { id: 3, revision_id: 4, key: "vendor_two", label_ko: "합성 공급자 2", channel_id: null, product_id: null, slot_at: null, commission_model: null },
    ], next_cursor: null });
    const api = createPplApi({ rpc: vi.fn().mockResolvedValue({ data: response, error: null }) });
    await expect(api.referenceData({ schema_version: 1, kind: "vendor", filters: { query: null, channel_id: null }, limit: 1, after: null })).rejects.toBeInstanceOf(PplInternalError);
  });

  it("keeps all production RPC calls in the two literal adapters", () => {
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
});
