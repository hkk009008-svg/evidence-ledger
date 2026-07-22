import { readFileSync } from "node:fs";
import { join } from "node:path";

import { afterEach, describe, expect, it, vi } from "vitest";

import * as supabaseModule from "./supabase";
import { createAppSupabaseClient } from "./supabase";

const env = {
  supabaseUrl: "https://synthetic.supabase.test",
  supabasePublishableKey: "sb_publishable_synthetic_biz_schema_test",
};

const storage = {
  getItem: vi.fn().mockReturnValue(null),
  setItem: vi.fn(),
  removeItem: vi.fn(),
};

async function captureRpcHeaders(run: () => PromiseLike<unknown>): Promise<Headers> {
  let headers: Headers | undefined;
  const fetch = vi.fn(async (_input: RequestInfo | URL, init?: RequestInit) => {
    headers = new Headers(init?.headers);
    return new Response("null", {
      status: 200,
      headers: { "Content-Type": "application/json" },
    });
  });
  vi.stubGlobal("fetch", fetch);

  await run();

  expect(fetch).toHaveBeenCalledTimes(1);
  expect(headers).toBeDefined();
  return headers as Headers;
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("Supabase product schema boundary", () => {
  it("proves the base client product RPC selects public", async () => {
    const client = createAppSupabaseClient(env, storage);
    const headers = await captureRpcHeaders(() => client.rpc("get_owner_settings_status"));

    expect(headers.get("Content-Profile")).toBe("public");
    client.auth.stopAutoRefresh();
  });

  it("selects exposed biz for product RPCs without replacing base Auth", async () => {
    const createAppProductClient = Reflect.get(supabaseModule, "createAppProductClient");
    expect(createAppProductClient).toBeTypeOf("function");

    const client = createAppSupabaseClient(env, storage);
    const baseAuth = client.auth;
    const productClient = (createAppProductClient as (value: typeof client) => ReturnType<typeof client.schema>)(client);
    const headers = await captureRpcHeaders(() => productClient.rpc("get_owner_settings_status"));

    expect(headers.get("Content-Profile")).toBe("biz");
    expect(client.auth).toBe(baseAuth);
    client.auth.stopAutoRefresh();
  });

  it("wires all three product adapters to one scoped client and keeps Auth on the base client", () => {
    const source = readFileSync(join(process.cwd(), "src/main.tsx"), "utf8");

    expect(source.match(/createAppProductClient\(client\)/g) ?? []).toHaveLength(1);
    expect(source).toContain("createPplApi(invoker)");
    expect(source).toContain("createSellingPackageApi(invoker)");
    expect(source).toContain("createOwnerSettingsApi(invoker)");
    expect(source).toContain("auth: client.auth");
    expect(source).not.toContain("const invoker = client as unknown");
  });
});
