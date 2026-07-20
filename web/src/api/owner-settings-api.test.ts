import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, relative } from "node:path";
import { pathToFileURL } from "node:url";
import { describe, expect, it, vi } from "vitest";

import { PplInternalError } from "./errors";
import { createOwnerSettingsApi, type OwnerSettingsRpcInvoker } from "./owner-settings-api";
import {
  OWNER_SETTINGS_COMMAND_OPERATIONS,
  OWNER_SETTINGS_READ_RPC_NAMES,
  type OwnerSettingsCommandOperation,
} from "../domain/owner-settings-wire";
import { PPL_COMMAND_OPERATIONS, PPL_READ_RPC_NAMES } from "../domain/ppl-wire";
import { SELLING_PACKAGE_COMMAND_OPERATIONS, SELLING_PACKAGE_READ_RPC_NAMES } from "../domain/selling-package-wire";
import {
  UUID,
  ownerPolicyVersions,
  ownerSettingsCommand,
  ownerSettingsCommandData,
  ownerSettingsDraft,
  ownerSettingsStatus,
  readEnvelope,
} from "../test/synthetic-wire";

const reads = [
  ["status", "get_owner_settings_status", undefined, ownerSettingsStatus],
  ["draft", "get_owner_settings_draft", { schema_version: 1, draft_revision_id: 7 }, ownerSettingsDraft],
  ["policyVersions", "list_owner_policy_versions", { schema_version: 1, limit: 10, after: null }, ownerPolicyVersions],
  ["commandResult", "get_owner_settings_command_result", { schema_version: 1, operation: "save_owner_settings_field", request_id: UUID }, readEnvelope({ state: "confirmed_absent", response: null })],
] as const;

const commandMethods: Record<OwnerSettingsCommandOperation, "saveField" | "reviewDraft" | "activateDraft" | "restoreVersion"> = {
  save_owner_settings_field: "saveField",
  review_owner_settings_draft: "reviewDraft",
  activate_owner_settings_draft: "activateDraft",
  restore_owner_settings_version: "restoreVersion",
};

function filesUnder(path: string): string[] {
  return readdirSync(path).flatMap((name) => {
    const full = join(path, name);
    return statSync(full).isDirectory() ? filesUnder(full) : [full];
  });
}

interface OwnerSourceGuard {
  assertOwnerRpcInventory(source: string, expected: string[], path?: string): string[];
  assertOwnerImportSafety(source: string, ownerSource: boolean, path?: string): void;
}

let ownerSourceGuard: Promise<OwnerSourceGuard> | undefined;
function loadOwnerSourceGuard(): Promise<OwnerSourceGuard> {
  ownerSourceGuard ??= import(pathToFileURL(join(process.cwd(), "scripts/check-pwa-dist.mjs")).href) as Promise<OwnerSourceGuard>;
  return ownerSourceGuard;
}

describe("owner-settings literal adapter", () => {
  it("uses no arguments for status and exactly p_request for the other reads", async () => {
    for (const [method, rpcName, request, response] of reads) {
      const rpc = vi.fn().mockResolvedValue({ data: response, error: null });
      const api = createOwnerSettingsApi({ rpc } satisfies OwnerSettingsRpcInvoker);
      await (api[method] as (request?: unknown) => Promise<unknown>)(request);
      expect(rpc).toHaveBeenCalledExactlyOnceWith(...(request === undefined ? [rpcName] : [rpcName, { p_request: request }]));
    }
  });

  it("uses exactly p_command and one literal RPC for every named command", async () => {
    for (const operation of OWNER_SETTINGS_COMMAND_OPERATIONS) {
      const rpc = vi.fn().mockResolvedValue({ data: { schema_version: 1, request_id: UUID, replayed: false, data: ownerSettingsCommandData[operation], warnings: [] }, error: null });
      const api = createOwnerSettingsApi({ rpc } satisfies OwnerSettingsRpcInvoker);
      const command = ownerSettingsCommand(operation);
      await api[commandMethods[operation]](command);
      expect(rpc).toHaveBeenCalledExactlyOnceWith(operation, { p_command: command });
    }
  });

  it("exposes only the four reads and four named commands", () => {
    const api = createOwnerSettingsApi({ rpc: vi.fn() });
    expect(Object.keys(api)).toEqual(["status", "draft", "policyVersions", "commandResult", "saveField", "reviewDraft", "activateDraft", "restoreVersion"]);
    expect(api).not.toHaveProperty("command");
    expect(api).not.toHaveProperty("rawOperation");
  });

  it("rejects invalid requests before transport and redacts decoder failures", async () => {
    const rpc = vi.fn();
    const api = createOwnerSettingsApi({ rpc });
    const caught = await api.saveField({ ...ownerSettingsCommand("save_owner_settings_field"), schema_version: 2 }).catch((error: unknown) => error);
    expect(caught).toBeInstanceOf(PplInternalError);
    expect(rpc).not.toHaveBeenCalled();

    const secret = "private-rate-123";
    const malformed = createOwnerSettingsApi({ rpc: vi.fn().mockResolvedValue({ data: { secret }, error: null }) });
    const responseError = await malformed.status().catch((error: unknown) => error);
    expect(responseError).toBeInstanceOf(PplInternalError);
    expect(String(responseError)).not.toContain(secret);
  });

  it("redacts transport promise rejections for every read and command", async () => {
    const secret = "https://private.invalid/rpc?body=private-rate-123";
    for (const [method, , request] of reads) {
      const api = createOwnerSettingsApi({ rpc: vi.fn().mockRejectedValue(new Error(secret)) });
      const caught = await (api[method] as (request?: unknown) => Promise<unknown>)(request).catch((error: unknown) => error);
      expect(caught).toBeInstanceOf(PplInternalError);
      expect(String(caught)).not.toContain(secret);
    }
    for (const operation of OWNER_SETTINGS_COMMAND_OPERATIONS) {
      const api = createOwnerSettingsApi({ rpc: vi.fn().mockRejectedValue(new Error(secret)) });
      const caught = await api[commandMethods[operation]](ownerSettingsCommand(operation)).catch((error: unknown) => error);
      expect(caught).toBeInstanceOf(PplInternalError);
      expect(String(caught)).not.toContain(secret);
    }
  });

  it("maps only documented owner errors and never echoes server text or command bodies", async () => {
    const expected = {
      code: "P0001",
      details: JSON.stringify({ code: "PPL_STALE_HEAD", detail: null, message_ko: "설정이 변경되었습니다. 다시 읽어 주세요.", path: "/expected_head_id" }),
      hint: "owner-settings-api-v1",
      message: "PPL_STALE_HEAD",
    };
    const api = createOwnerSettingsApi({ rpc: vi.fn().mockResolvedValue({ data: null, error: expected }) });
    const error = await api.saveField(ownerSettingsCommand("save_owner_settings_field")).catch((caught: unknown) => caught);
    expect(error).toMatchObject({ name: "PplExpectedError", code: "PPL_STALE_HEAD", message: "설정이 변경되었습니다. 다시 읽어 주세요." });

    const secret = "private-rate-123";
    for (const detail of [
      { code: "PPL_STALE_HEAD", detail: { command_body: secret }, message_ko: "설정이 변경되었습니다. 다시 읽어 주세요.", path: "/expected_head_id" },
      { code: "PPL_STALE_HEAD", detail: null, message_ko: secret, path: "/expected_head_id" },
      { code: "PPL_STALE_HEAD", detail: null, message_ko: "설정이 변경되었습니다. 다시 읽어 주세요.", path: `/body/${secret}` },
    ]) {
      const privateApi = createOwnerSettingsApi({ rpc: vi.fn().mockResolvedValue({ data: null, error: { ...expected, details: JSON.stringify(detail) } }) });
      const privateError = await privateApi.saveField(ownerSettingsCommand("save_owner_settings_field")).catch((caught: unknown) => caught);
      expect(privateError).toBeInstanceOf(PplInternalError);
      expect(String(privateError)).not.toContain(secret);
    }
    const unknown = createOwnerSettingsApi({ rpc: vi.fn().mockResolvedValue({ data: null, error: { ...expected, message: "PPL_UNKNOWN", details: secret } }) });
    const unknownError = await unknown.status().catch((caught: unknown) => caught);
    expect(unknownError).toBeInstanceOf(PplInternalError);
    expect(String(unknownError)).not.toContain(secret);
  });

  it("binds command and recovery response identity to the decoded request", async () => {
    const mismatchedCommand = createOwnerSettingsApi({ rpc: vi.fn().mockResolvedValue({ data: { schema_version: 1, request_id: "22222222-2222-4222-8222-222222222222", replayed: false, data: ownerSettingsCommandData.review_owner_settings_draft, warnings: [] }, error: null }) });
    await expect(mismatchedCommand.reviewDraft(ownerSettingsCommand("review_owner_settings_draft"))).rejects.toBeInstanceOf(PplInternalError);

    const wrongRecovery = readEnvelope({ state: "applied", response: { schema_version: 1, request_id: UUID, replayed: true, data: ownerSettingsCommandData.review_owner_settings_draft, warnings: [] } });
    const recoveryApi = createOwnerSettingsApi({ rpc: vi.fn().mockResolvedValue({ data: wrongRecovery, error: null }) });
    await expect(recoveryApi.commandResult({ schema_version: 1, operation: "save_owner_settings_field", request_id: UUID })).rejects.toBeInstanceOf(PplInternalError);

    const staleSaveData = { ...ownerSettingsCommandData.save_owner_settings_field, supersedes_draft_revision_id: 9 };
    const staleSave = createOwnerSettingsApi({ rpc: vi.fn().mockResolvedValue({ data: { schema_version: 1, request_id: UUID, replayed: false, data: staleSaveData, warnings: [] }, error: null }) });
    await expect(staleSave.saveField(ownerSettingsCommand("save_owner_settings_field"))).rejects.toBeInstanceOf(PplInternalError);

    const wrongRestoreData = { ...ownerSettingsCommandData.restore_owner_settings_version, base_activation_id: 2 };
    const wrongRestore = createOwnerSettingsApi({ rpc: vi.fn().mockResolvedValue({ data: { schema_version: 1, request_id: UUID, replayed: false, data: wrongRestoreData, warnings: [] }, error: null }) });
    await expect(wrongRestore.restoreVersion(ownerSettingsCommand("restore_owner_settings_version"))).rejects.toBeInstanceOf(PplInternalError);

    const wrongReviewData = { ...ownerSettingsCommandData.review_owner_settings_draft, review_digest: "b".repeat(64) };
    const wrongReview = createOwnerSettingsApi({ rpc: vi.fn().mockResolvedValue({ data: { schema_version: 1, request_id: UUID, replayed: false, data: wrongReviewData, warnings: [] }, error: null }) });
    await expect(wrongReview.reviewDraft(ownerSettingsCommand("review_owner_settings_draft"))).rejects.toBeInstanceOf(PplInternalError);
  });

  it("confines all production RPC calls to three exact literal inventories", async () => {
    const root = join(process.cwd(), "src");
    const calls: Array<{ file: string; name: string }> = [];
    for (const file of filesUnder(root).filter((path) => /\.tsx?$/.test(path) && !/\.test\./.test(path))) {
      const source = readFileSync(file, "utf8");
      expect(source).not.toContain([".", "from", "("].join(""));
      for (const match of source.matchAll(/\.rpc\(\s*["']([^"']+)["']/g)) calls.push({ file: relative(root, file), name: match[1] ?? "" });
      expect([...source.matchAll(/\.rpc\(/g)]).toHaveLength([...source.matchAll(/\.rpc\(\s*["'][^"']+["']/g)].length);
    }
    expect(calls.every(({ file }) => ["api/ppl-api.ts", "api/selling-package-api.ts"].includes(file))).toBe(true);
    expect(calls.filter(({ file }) => file === "api/ppl-api.ts").map(({ name }) => name)).toEqual([...PPL_READ_RPC_NAMES, ...PPL_COMMAND_OPERATIONS]);
    expect(calls.filter(({ file }) => file === "api/selling-package-api.ts").map(({ name }) => name)).toEqual([...SELLING_PACKAGE_READ_RPC_NAMES, ...SELLING_PACKAGE_COMMAND_OPERATIONS]);
    const ownerSource = readFileSync(join(root, "api/owner-settings-api.ts"), "utf8");
    const guard = await loadOwnerSourceGuard();
    expect(guard.assertOwnerRpcInventory(ownerSource, [...OWNER_SETTINGS_READ_RPC_NAMES, ...OWNER_SETTINGS_COMMAND_OPERATIONS])).toEqual([...OWNER_SETTINGS_READ_RPC_NAMES, ...OWNER_SETTINGS_COMMAND_OPERATIONS]);
    expect(guard.assertOwnerRpcInventory('function createOwnerSettingsApi(invoker: OwnerSettingsRpcInvoker) { const rpc = invoker.rpc.bind(invoker); async function run() { await rpc("a"); return rpc("b"); } const value = rpc("c"); }', ["a", "b", "c"])).toEqual(["a", "b", "c"]);
    expect(() => guard.assertOwnerRpcInventory('function createOwnerSettingsApi(invoker: OwnerSettingsRpcInvoker) { const rpc = invoker.rpc.bind(invoker); rpc(name); }', [])).toThrow("literal string");
  });

  it("rejects aliasing or passing the bound owner RPC identifier", async () => {
    const guard = await loadOwnerSourceGuard();
    expect(() => guard.assertOwnerRpcInventory('function createOwnerSettingsApi(invoker: OwnerSettingsRpcInvoker) { const rpc = invoker.rpc.bind(invoker); const call = rpc; call(dynamicName); }', [])).toThrow("may not be aliased");
    expect(() => guard.assertOwnerRpcInventory('function createOwnerSettingsApi(invoker: OwnerSettingsRpcInvoker) { const rpc = invoker.rpc.bind(invoker); consume(rpc); }', [])).toThrow("may not be aliased");
  });

  it("rejects pre-binding owner RPC references inside the adapter closure", async () => {
    const guard = await loadOwnerSourceGuard();
    const hiddenBeforeBinding = 'function createOwnerSettingsApi(invoker: OwnerSettingsRpcInvoker) { const hidden = () => rpc; hidden(dynamicName); const rpc = invoker.rpc.bind(invoker); return rpc("a"); }';
    expect(() => guard.assertOwnerRpcInventory(hiddenBeforeBinding, ["a"])).toThrow("may not be aliased");
  });

  it("rejects direct invoker RPC bypasses counted as bound calls", async () => {
    const guard = await loadOwnerSourceGuard();
    const directInvoker = 'function createOwnerSettingsApi(invoker: OwnerSettingsRpcInvoker) { const rpc = invoker.rpc.bind(invoker); rpc("a"); invoker.rpc("b"); }';
    expect(() => guard.assertOwnerRpcInventory(directInvoker, ["a", "b"])).toThrow("invoker may only appear");
  });

  it("rejects computed invoker RPC bypasses beside bound calls", async () => {
    const guard = await loadOwnerSourceGuard();
    const computedInvoker = 'function createOwnerSettingsApi(invoker: OwnerSettingsRpcInvoker) { const rpc = invoker.rpc.bind(invoker); rpc("a"); invoker["rpc"](dynamicName); }';
    expect(() => guard.assertOwnerRpcInventory(computedInvoker, ["a"])).toThrow("invoker may only appear");
  });

  it("rejects arguments-based computed RPC bypasses", async () => {
    const guard = await loadOwnerSourceGuard();
    const argumentsBypass = 'function createOwnerSettingsApi(invoker: OwnerSettingsRpcInvoker) { const rpc = invoker.rpc.bind(invoker); rpc("a"); arguments[0]["rpc"](dynamicName); }';
    expect(() => guard.assertOwnerRpcInventory(argumentsBypass, ["a"])).toThrow("arguments is forbidden");
  });

  it("rejects default factory parameter aliases used for computed RPC", async () => {
    const guard = await loadOwnerSourceGuard();
    const defaultAlias = 'function createOwnerSettingsApi(invoker: OwnerSettingsRpcInvoker, alternate = invoker) { const rpc = invoker.rpc.bind(invoker); rpc("a"); alternate["rpc"](dynamicName); }';
    expect(() => guard.assertOwnerRpcInventory(defaultAlias, ["a"])).toThrow("exactly (invoker: OwnerSettingsRpcInvoker)");
  });

  it("rejects dynamic code execution and construction inside the factory", async () => {
    const guard = await loadOwnerSourceGuard();
    const statements = [
      'eval(\'arguments[0]["rpc"](dynamicName)\')',
      'globalThis.eval("hidden")',
      'globalThis["eval"]("hidden")',
      'Function("return hidden")()',
      'globalThis.Function("return hidden")()',
      'globalThis["Function"]("return hidden")()',
    ];
    const accepted = statements.filter((statement) => {
      const source = `function createOwnerSettingsApi(invoker: OwnerSettingsRpcInvoker) { const rpc = invoker.rpc.bind(invoker); rpc("a"); ${statement}; }`;
      try {
        guard.assertOwnerRpcInventory(source, ["a"]);
        return true;
      } catch {
        return false;
      }
    });
    expect(accepted).toEqual([]);
  });

  it("keeps raw operations, persistence, network, and owner imports out of ordinary sources", async () => {
    const root = join(process.cwd(), "src");
    const productionFiles = filesUnder(root).filter((path) => /\.tsx?$/.test(path) && !/\.test\./.test(path));
    const rawOperations = ["create_ppl_formula_version", "approve_ppl_formula_version", "create_ppl_risk_policy", "approve_ppl_risk_policy", "activate_ppl_policy_pair", "record_ppl_initial_format_ruling", "approve_ppl_offer_import"];
    const ownerFiles = productionFiles.filter((path) => path.includes("owner-settings"));
    const guard = await loadOwnerSourceGuard();
    for (const file of ownerFiles) {
      const source = readFileSync(file, "utf8");
      for (const forbidden of [...rawOperations, "localStorage", "sessionStorage", "indexedDB", "caches.", "CacheStorage", "fetch(", "XMLHttpRequest", "sendBeacon", "console.", "logger.", "serviceWorker", "URL(", "createObjectURL", "analytics", "screenshot"]) expect(source).not.toContain(forbidden);
    }
    for (const file of productionFiles.filter((path) => !path.includes("owner-settings"))) {
      expect(() => guard.assertOwnerImportSafety(readFileSync(file, "utf8"), false, file)).not.toThrow();
    }
    expect(() => guard.assertOwnerImportSafety('import("./api/owner-settings-api")', false)).toThrow("owner-settings import edge");
    expect(() => guard.assertOwnerImportSafety('import "./api/owner-settings-api"', false)).toThrow("owner-settings import edge");
  });

  it("rejects template and unprovable dynamic owner adapter imports", async () => {
    const guard = await loadOwnerSourceGuard();
    expect(() => guard.assertOwnerImportSafety('import(`./api/owner-settings-api`)', false)).toThrow("owner-settings import edge");
    expect(() => guard.assertOwnerImportSafety('import(`./api/${moduleName}`)', false)).toThrow("unprovable dynamic import");
    expect(() => guard.assertOwnerImportSafety('import("./local-module")', true)).toThrow("owner-settings dynamic import");
  });

  it("rejects owner adapter re-exports and external owner-source re-exports", async () => {
    const guard = await loadOwnerSourceGuard();
    expect(() => guard.assertOwnerImportSafety('export { createOwnerSettingsApi } from "./api/owner-settings-api"', false)).toThrow("owner-settings import edge");
    expect(() => guard.assertOwnerImportSafety('export * from "./api/owner-settings-api"', false)).toThrow("owner-settings import edge");
    expect(() => guard.assertOwnerImportSafety('export * from "external-package"', true)).toThrow("owner-settings external library");
  });
});
