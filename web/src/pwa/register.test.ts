import { describe, expect, it, vi } from "vitest";
import { execFileSync } from "node:child_process";
import { mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

import { registerPwa, type PwaRegistrationPort } from "./register";
import { buildPwaAssetDigests, buildPwaAssetManifest } from "../../build/pwa-assets";

const WORKER_VERSION = "a".repeat(64);
const NEXT_WORKER_VERSION = "b".repeat(64);
const ASSET_CONTENTS = [
  { path: "/assets/index-a.js", content: `register-worker-${WORKER_VERSION}` },
  { path: "/assets/index-b.css", content: "body{color:#000}" },
  { path: "/icons/icon-192.png", content: "icon-192" },
  { path: "/icons/icon-512.png", content: "icon-512" },
  { path: "/manifest.webmanifest", content: "{\"name\":\"test\"}" },
  { path: "/offline.html", content: "<h1>offline</h1>" },
] as const;

function contentTypeFor(path: string): string {
  if (path.endsWith(".js")) return "text/javascript";
  if (path.endsWith(".css")) return "text/css";
  if (path.endsWith(".png")) return "image/png";
  if (path.endsWith(".webmanifest")) return "application/manifest+json";
  if (path.endsWith(".html")) return "text/html";
  return "application/json";
}

function responseForAsset(path: string, content?: string) {
  const value = content ?? ASSET_CONTENTS.find((asset) => asset.path === path)?.content ?? "";
  const bytes = new TextEncoder().encode(value);
  const arrayBuffer = async (): Promise<ArrayBuffer> => bytes.buffer.slice(
    bytes.byteOffset,
    bytes.byteOffset + bytes.byteLength,
  ) as ArrayBuffer;
  return {
    clone: () => ({ arrayBuffer }),
    headers: { get: (): string => contentTypeFor(path) },
    ok: true,
    redirected: false,
    type: "basic",
    url: `https://pwa.invalid${path}`,
  };
}

function harness(
  waiting: { postMessage(message: unknown): void } | null = null,
  installing: { state: string; addEventListener(name: "statechange", listener: () => void): void } | null = null,
) {
  const registrationListeners = new Map<string, () => void>();
  const registration = {
    waiting,
    installing,
    addEventListener: vi.fn((name: string, listener: () => void) => {
      registrationListeners.set(name, listener);
    }),
  };
  const serviceWorker: PwaRegistrationPort = {
    register: vi.fn().mockResolvedValue(registration),
  };
  return { registration, registrationListeners, serviceWorker };
}

describe("registerPwa", () => {
  it("does not register outside production", async () => {
    const { serviceWorker } = harness();

    await registerPwa({
      production: false,
      workerVersion: WORKER_VERSION,
      serviceWorker,
      onUpdateAvailable: vi.fn(),
    });

    expect(serviceWorker.register).not.toHaveBeenCalled();
  });

  it("registers the root worker without exposing a live activation channel", async () => {
    const { serviceWorker } = harness();
    const onUpdateAvailable = vi.fn();

    await registerPwa({
      production: true,
      workerVersion: WORKER_VERSION,
      serviceWorker,
      onUpdateAvailable,
    });

    expect(serviceWorker.register).toHaveBeenCalledExactlyOnceWith(`/sw.js?v=${WORKER_VERSION}`, { scope: "/", updateViaCache: "none" });
    expect(onUpdateAvailable).not.toHaveBeenCalled();
  });

  it("announces an existing waiting worker without messaging or activating it", async () => {
    const worker = { postMessage: vi.fn() };
    const { serviceWorker } = harness(worker);
    const onUpdateAvailable = vi.fn();

    await registerPwa({
      production: true,
      workerVersion: WORKER_VERSION,
      serviceWorker,
      onUpdateAvailable,
    });

    expect(onUpdateAvailable).toHaveBeenCalledOnce();
    expect(onUpdateAvailable).toHaveBeenCalledWith();
    expect(worker.postMessage).not.toHaveBeenCalled();
  });

  it("announces a newly installed waiting worker once and leaves activation to the browser", async () => {
    let stateChange: (() => void) | null = null;
    const installing = {
      state: "installing",
      addEventListener: vi.fn((_name: "statechange", listener: () => void) => { stateChange = listener; }),
    };
    const worker = { postMessage: vi.fn() };
    const { registration, registrationListeners, serviceWorker } = harness(null, installing);
    const onUpdateAvailable = vi.fn();

    await registerPwa({
      production: true,
      workerVersion: WORKER_VERSION,
      serviceWorker,
      onUpdateAvailable,
    });

    registrationListeners.get("updatefound")?.();
    registration.waiting = worker;
    installing.state = "installed";
    (stateChange as unknown as () => void)();
    (stateChange as unknown as () => void)();

    expect(onUpdateAvailable).toHaveBeenCalledOnce();
    expect(onUpdateAvailable).toHaveBeenCalledWith();
    expect(worker.postMessage).not.toHaveBeenCalled();
  });
});

describe("PWA asset manifest", () => {
  it("emits one sorted static-only allowlist and a content-bound cache name", () => {
    const manifest = buildPwaAssetManifest([
      ASSET_CONTENTS[1],
      ASSET_CONTENTS[0],
      ASSET_CONTENTS[1],
      ...ASSET_CONTENTS.slice(2),
    ]);

    expect(manifest).toEqual({
      schema_version: 1,
      cache_name: expect.stringMatching(/^ppl-static-[0-9a-f]{16}$/),
      assets: [
        "/assets/index-a.js",
        "/assets/index-b.css",
        "/icons/icon-192.png",
        "/icons/icon-512.png",
        "/manifest.webmanifest",
        "/offline.html",
      ],
    });
    expect(buildPwaAssetManifest([...ASSET_CONTENTS].reverse()).cache_name).toBe(manifest.cache_name);
    expect(buildPwaAssetManifest(ASSET_CONTENTS.map((asset) => (
      asset.path === "/offline.html" ? { ...asset, content: "<h1>changed</h1>" } : asset
    ))).cache_name).not.toBe(manifest.cache_name);
  });

  it.each([
    "https://unexpected.invalid/app.js",
    "/assets/app.js?stale=1",
    "/assets/app.js#fragment",
    "/rest/v1/private.json",
    "/auth/v1/token",
    "/rpc/private",
    "/assets/../private.js",
    "/assets/app.js.map",
  ])("rejects unsafe asset entry %s", (asset) => {
    expect(() => buildPwaAssetManifest([...ASSET_CONTENTS, { path: asset, content: "poison" }])).toThrow("invalid PWA asset path");
  });
});

describe("deterministic PWA icons", () => {
  it("generates byte-identical opaque PNGs with exact IHDR dimensions", () => {
    const output = mkdtempSync(join(tmpdir(), "evidence-ledger-pwa-icons-"));
    const script = join(process.cwd(), "scripts/generate-icons.mjs");
    try {
      execFileSync(process.execPath, [script, output]);
      const first = [192, 512].map((size) => readFileSync(join(output, `icon-${size}.png`)));
      execFileSync(process.execPath, [script, output]);
      const second = [192, 512].map((size) => readFileSync(join(output, `icon-${size}.png`)));

      for (const [index, size] of [192, 512].entries()) {
        const png = first[index];
        expect(png).toBeDefined();
        expect(png?.subarray(0, 8).toString("hex")).toBe("89504e470d0a1a0a");
        expect(png?.readUInt32BE(16)).toBe(size);
        expect(png?.readUInt32BE(20)).toBe(size);
        expect(png?.[24]).toBe(8);
        expect(png?.[25]).toBe(6);
        expect(second[index]).toEqual(png);
        const chunkTypes: string[] = [];
        for (let offset = 8; png !== undefined && offset < png.length;) {
          const length = png.readUInt32BE(offset);
          chunkTypes.push(png.subarray(offset + 4, offset + 8).toString("ascii"));
          offset += 12 + length;
        }
        expect(chunkTypes).toEqual(["IHDR", "IDAT", "IEND"]);
      }
    } finally {
      rmSync(output, { force: true, recursive: true });
    }
  });
});

interface WorkerTestApi {
  activateStaticCache(): Promise<void>;
  cacheInstallAssets(): Promise<void>;
  classifyRequest(request: { readonly method: string; readonly mode: string; readonly url: string }): "bypass" | "navigation" | "static";
  currentAssetManifest(): Promise<{ readonly cache_name: string; readonly assets: readonly string[] }>;
  networkFirstNavigation(request: { readonly url: string }): Promise<Response>;
  recoverAssetManifestFromCaches(): Promise<{ readonly cache_name: string; readonly assets: readonly string[] }>;
  staticAssetResponse(request: { readonly method: string; readonly mode: string; readonly url: string }): Promise<unknown>;
  validateAssetManifest(value: unknown): Promise<{ readonly cache_name: string; readonly assets: readonly string[] }>;
}

function loadWorkerTestApi(overrides: {
  readonly assetContents?: readonly { readonly path: string; readonly content: string | Uint8Array }[];
  readonly caches?: unknown;
  readonly fetch?: unknown;
  readonly self?: Record<string, unknown>;
} = {}): { readonly api: WorkerTestApi; readonly listenerNames: readonly string[]; readonly listeners: ReadonlyMap<string, (event: Record<string, unknown>) => void> } {
  const boundAssetContents = overrides.assetContents ?? ASSET_CONTENTS;
  const expectedManifest = buildPwaAssetManifest(boundAssetContents);
  const bindings = new Map([
    ['"__PWA_CACHE_NAME__"', JSON.stringify(expectedManifest.cache_name)],
    ['"__PWA_ASSET_DIGESTS__"', JSON.stringify(JSON.stringify(buildPwaAssetDigests(boundAssetContents)))],
    ['"__PWA_WORKER_VERSION__"', JSON.stringify(WORKER_VERSION)],
  ]);
  let source = readFileSync(join(process.cwd(), "public/sw.js"), "utf8");
  for (const [marker, replacement] of bindings) {
    if (source.split(marker).length !== 2) throw new Error("test service-worker binding marker mismatch");
    source = source.replace(marker, replacement);
  }
  const listenerNames: string[] = [];
  const listeners = new Map<string, (event: Record<string, unknown>) => void>();
  const self = {
    addEventListener: (name: string, listener: (event: Record<string, unknown>) => void) => {
      listenerNames.push(name);
      listeners.set(name, listener);
    },
    clients: { claim: vi.fn() },
    location: { href: `https://pwa.invalid/sw.js?v=${WORKER_VERSION}`, origin: "https://pwa.invalid" },
    skipWaiting: vi.fn(),
    ...overrides.self,
  };
  const factory = new Function(
    "self",
    "caches",
    "fetch",
    "crypto",
    "URL",
    "Response",
    `${source}\nreturn { activateStaticCache, cacheInstallAssets, classifyRequest, currentAssetManifest, networkFirstNavigation, recoverAssetManifestFromCaches, staticAssetResponse, validateAssetManifest };`,
  ) as (...args: unknown[]) => WorkerTestApi;
  const api = factory(
    self,
    overrides.caches ?? {},
    overrides.fetch ?? vi.fn(),
    globalThis.crypto,
    URL,
    Response,
  );
  return { api, listenerNames, listeners };
}

describe("service-worker closed boundary", () => {
  it("validates the exact content-bound manifest and rejects poisoned variants", async () => {
    const { api, listenerNames } = loadWorkerTestApi();
    const valid = buildPwaAssetManifest(ASSET_CONTENTS);

    await expect(api.validateAssetManifest(valid)).resolves.toEqual(valid);
    for (const invalid of [
      { ...valid, schema_version: 2 },
      { ...valid, cache_name: "ppl-static-short" },
      { ...valid, assets: [...valid.assets].reverse() },
      { ...valid, assets: [...valid.assets, valid.assets[0]] },
      { ...valid, assets: [...valid.assets, "https://unexpected.invalid/app.js"] },
      { ...valid, assets: [...valid.assets, "/rest/v1/private.js"] },
      { ...valid, assets: [...valid.assets, "/assets/app.js?stale=1"] },
      { ...valid, extra: true },
    ]) {
      await expect(api.validateAssetManifest(invalid)).rejects.toThrow("invalid PWA asset manifest");
    }
    expect(listenerNames).toEqual(["install", "activate", "fetch"]);
  });

  it("bypasses cross-origin, non-GET, and backend requests before respondWith", () => {
    const { api } = loadWorkerTestApi();
    for (const request of [
      { method: "POST", mode: "same-origin", url: "https://pwa.invalid/assets/app.js" },
      { method: "GET", mode: "cors", url: "https://unexpected.invalid/assets/app.js" },
      { method: "GET", mode: "same-origin", url: "https://pwa.invalid/rest/v1/private.js" },
      { method: "GET", mode: "same-origin", url: "https://pwa.invalid/auth/v1/token" },
      { method: "GET", mode: "same-origin", url: "https://pwa.invalid/rpc/private" },
      { method: "GET", mode: "navigate", url: "https://pwa.invalid/r%65st/v1/private" },
    ]) {
      expect(api.classifyRequest(request)).toBe("bypass");
    }
    expect(api.classifyRequest({ method: "GET", mode: "navigate", url: "https://pwa.invalid/decision" })).toBe("navigation");
    expect(api.classifyRequest({ method: "GET", mode: "same-origin", url: "https://pwa.invalid/assets/app.js" })).toBe("static");
  });

  it("pre-caches only validated assets and rolls back an unexpected response", async () => {
    const valid = buildPwaAssetManifest(ASSET_CONTENTS);
    const put = vi.fn();
    const deleteCache = vi.fn().mockResolvedValue(true);
    const fetch = vi.fn(async (input: unknown) => {
      const path = String(input);
      if (path === "/pwa-assets.json") {
        return {
          json: async () => valid,
          headers: { get: (): string => "application/json" },
          ok: true,
          redirected: false,
          type: "basic",
          url: "https://pwa.invalid/pwa-assets.json",
        };
      }
      return responseForAsset(path);
    });
    const caches = {
      delete: deleteCache,
      open: vi.fn().mockResolvedValue({ put }),
    };
    const { api } = loadWorkerTestApi({ caches, fetch });

    await api.cacheInstallAssets();
    expect(fetch.mock.calls.map(([path]) => path)).toEqual(["/pwa-assets.json", ...valid.assets]);
    expect(put.mock.calls.map(([path]) => path)).toEqual(valid.assets);
    expect(deleteCache).not.toHaveBeenCalled();

    const poisonedPut = vi.fn();
    const poisonedDelete = vi.fn().mockResolvedValue(true);
    const poisonedFetch = vi.fn(async (input: unknown) => {
      const path = String(input);
      if (path === "/pwa-assets.json") {
        return {
          json: async () => valid,
          headers: { get: (): string => "application/json" },
          ok: true,
          redirected: false,
          type: "basic",
          url: "https://pwa.invalid/pwa-assets.json",
        };
      }
      return { ...responseForAsset(path), headers: { get: (): string => "text/html" } };
    });
    const poisoned = loadWorkerTestApi({
      caches: { delete: poisonedDelete, open: vi.fn().mockResolvedValue({ put: poisonedPut }) },
      fetch: poisonedFetch,
    });
    await expect(poisoned.api.cacheInstallAssets()).rejects.toThrow("invalid PWA asset response");
    expect(poisonedPut).not.toHaveBeenCalled();
    expect(poisonedDelete).not.toHaveBeenCalled();

    const changedDelete = vi.fn().mockResolvedValue(true);
    const changed = loadWorkerTestApi({
      caches: { delete: changedDelete, open: vi.fn().mockResolvedValue({ put: vi.fn() }) },
      fetch: vi.fn(async (input: unknown) => {
        const path = String(input);
        if (path === "/pwa-assets.json") {
          return {
            json: async () => valid,
            headers: { get: (): string => "application/json" },
            ok: true,
            redirected: false,
            type: "basic",
            url: "https://pwa.invalid/pwa-assets.json",
          };
        }
        return responseForAsset(path, path === "/offline.html" ? "changed offline body" : undefined);
      }),
    });
    await expect(changed.api.cacheInstallAssets()).rejects.toThrow("PWA cache content mismatch");
    expect(changedDelete).not.toHaveBeenCalled();
  });

  it("activation deletes only stale caches in the owned prefix", async () => {
    const valid = buildPwaAssetManifest(ASSET_CONTENTS);
    const cachedResponses = new Map(valid.assets.map((path) => [path, responseForAsset(path)]));
    const remove = vi.fn().mockResolvedValue(true);
    const claim = vi.fn().mockResolvedValue(undefined);
    const { api } = loadWorkerTestApi({
      caches: {
        delete: remove,
        keys: vi.fn().mockResolvedValue([valid.cache_name, "ppl-static-old", "unrelated-cache"]),
        open: vi.fn().mockResolvedValue({
          keys: vi.fn().mockResolvedValue(valid.assets.map((path) => ({ url: `https://pwa.invalid${path}` }))),
          match: vi.fn(async (path: string) => cachedResponses.get(path)),
        }),
      },
      self: { clients: { claim } },
    });

    await api.activateStaticCache();
    expect(remove).toHaveBeenCalledExactlyOnceWith("ppl-static-old");
    expect(claim).toHaveBeenCalledOnce();
  });

  it("re-verifies the waiting cache before destructive activation", async () => {
    const valid = buildPwaAssetManifest(ASSET_CONTENTS);
    const cachedResponses = new Map<string, ReturnType<typeof responseForAsset>>();
    const remove = vi.fn().mockResolvedValue(true);
    const claim = vi.fn().mockResolvedValue(undefined);
    const cache = {
      keys: vi.fn(async () => valid.assets.map((asset) => ({ url: `https://pwa.invalid${asset}` }))),
      match: vi.fn(async (asset: string) => cachedResponses.get(asset)),
      put: vi.fn(async (asset: string, response: ReturnType<typeof responseForAsset>) => {
        cachedResponses.set(asset, response);
      }),
    };
    const fetch = vi.fn(async (input: unknown) => {
      const asset = String(input);
      if (asset === "/pwa-assets.json") {
        return {
          json: async () => valid,
          headers: { get: (): string => "application/json" },
          ok: true,
          redirected: false,
          type: "basic",
          url: "https://pwa.invalid/pwa-assets.json",
        };
      }
      return responseForAsset(asset);
    });
    const { api } = loadWorkerTestApi({
      caches: {
        delete: remove,
        keys: vi.fn().mockResolvedValue([valid.cache_name, "ppl-static-old"]),
        open: vi.fn().mockResolvedValue(cache),
      },
      fetch,
      self: { clients: { claim } },
    });

    await api.cacheInstallAssets();
    cachedResponses.set("/offline.html", responseForAsset("/offline.html", "mutated waiting cache"));

    await expect(api.activateStaticCache()).rejects.toThrow("PWA cache content mismatch");
    expect(remove).not.toHaveBeenCalled();
    expect(claim).not.toHaveBeenCalled();
  });

  it("redirects failed app navigation to an exact offline-shell URL", async () => {
    const valid = buildPwaAssetManifest(ASSET_CONTENTS);
    const cachedResponses = new Map(valid.assets.map((asset) => [asset, responseForAsset(asset)]));
    const { api } = loadWorkerTestApi({
      caches: {
        keys: vi.fn().mockResolvedValue([valid.cache_name]),
        open: vi.fn().mockResolvedValue({
          keys: vi.fn().mockResolvedValue(valid.assets.map((asset) => ({ url: `https://pwa.invalid${asset}` }))),
          match: vi.fn(async (asset: string) => cachedResponses.get(asset)),
        }),
      },
      fetch: vi.fn().mockRejectedValue(new TypeError("offline")),
    });

    const redirect = await api.networkFirstNavigation({ url: "https://pwa.invalid/decision" });
    expect(redirect.status).toBe(302);
    expect(redirect.headers.get("location")).toBe("https://pwa.invalid/offline.html");
    await expect(api.networkFirstNavigation({ url: "https://pwa.invalid/offline.html" }))
      .resolves.toBe(cachedResponses.get("/offline.html"));
  });

  it("recovers the verified descriptor from one owned cache after a worker restart offline", async () => {
    const valid = buildPwaAssetManifest(ASSET_CONTENTS);
    const cachedResponses = new Map(valid.assets.map((path) => [path, responseForAsset(path)]));
    const cache = {
      keys: vi.fn().mockResolvedValue(valid.assets.map((path) => ({ url: `https://pwa.invalid${path}` }))),
      match: vi.fn(async (path: string) => cachedResponses.get(path)),
    };
    const { api } = loadWorkerTestApi({
      caches: {
        keys: vi.fn().mockResolvedValue([valid.cache_name]),
        open: vi.fn().mockResolvedValue(cache),
      },
      fetch: vi.fn().mockRejectedValue(new TypeError("offline")),
    });

    await expect(api.currentAssetManifest()).resolves.toEqual(valid);
    expect(cache.match).toHaveBeenCalledTimes(valid.assets.length);

    const versionIndependentResponses = new Map(valid.assets.map((path) => [
      path,
      responseForAsset(path, path.endsWith(".js") ? "new-bundle-without-old-page-version" : undefined),
    ]));
    const versionIndependentContents = valid.assets.map((path) => ({
      path,
      content: path.endsWith(".js") ? "new-bundle-without-old-page-version" : ASSET_CONTENTS.find((asset) => asset.path === path)?.content ?? "",
    }));
    const versionIndependentManifest = buildPwaAssetManifest(versionIndependentContents);
    const versionIndependent = loadWorkerTestApi({
      assetContents: versionIndependentContents,
      caches: {
        keys: vi.fn().mockResolvedValue([versionIndependentManifest.cache_name]),
        open: vi.fn().mockResolvedValue({
          keys: vi.fn().mockResolvedValue(versionIndependentManifest.assets.map((path) => ({ url: `https://pwa.invalid${path}` }))),
          match: vi.fn(async (path: string) => versionIndependentResponses.get(path)),
        }),
      },
      fetch: vi.fn().mockRejectedValue(new TypeError("offline")),
    });
    await expect(versionIndependent.api.recoverAssetManifestFromCaches()).resolves.toEqual(versionIndependentManifest);
  });

  it("does not trust a fresh network descriptor over a poisoned existing cache", async () => {
    const valid = buildPwaAssetManifest(ASSET_CONTENTS);
    const poisonedResponses = new Map(valid.assets.map((path) => [
      path,
      responseForAsset(path, path === "/offline.html" ? "poisoned offline body" : undefined),
    ]));
    const fetch = vi.fn().mockResolvedValue({
      json: async () => valid,
      headers: { get: (): string => "application/json" },
      ok: true,
      redirected: false,
      type: "basic",
      url: "https://pwa.invalid/pwa-assets.json",
    });
    const poisoned = loadWorkerTestApi({
      caches: {
        keys: vi.fn().mockResolvedValue([valid.cache_name]),
        open: vi.fn().mockResolvedValue({
          keys: vi.fn().mockResolvedValue(valid.assets.map((path) => ({ url: `https://pwa.invalid${path}` }))),
          match: vi.fn(async (path: string) => poisonedResponses.get(path)),
        }),
      },
      fetch,
    });

    await expect(poisoned.api.currentAssetManifest()).rejects.toThrow("PWA cache content mismatch");
  });

  it("rejects a recomputed poisoned cache and never serves an active entry after its body changes", async () => {
    const valid = buildPwaAssetManifest(ASSET_CONTENTS);
    const poisonedContents = ASSET_CONTENTS.map((asset) => (
      asset.path === "/offline.html" ? { ...asset, content: "poisoned offline body" } : asset
    ));
    const recomputedPoison = buildPwaAssetManifest(poisonedContents);
    const poisonedResponses = new Map(recomputedPoison.assets.map((path) => [
      path,
      responseForAsset(path, poisonedContents.find((asset) => asset.path === path)?.content),
    ]));
    const recomputed = loadWorkerTestApi({
      caches: {
        keys: vi.fn().mockResolvedValue([recomputedPoison.cache_name]),
        open: vi.fn().mockResolvedValue({
          keys: vi.fn().mockResolvedValue(recomputedPoison.assets.map((path) => ({ url: `https://pwa.invalid${path}` }))),
          match: vi.fn(async (path: string) => poisonedResponses.get(path)),
        }),
      },
    });
    await expect(recomputed.api.recoverAssetManifestFromCaches()).rejects.toThrow("invalid PWA cache state");

    const liveResponses = new Map(valid.assets.map((path) => [path, responseForAsset(path)]));
    const networkResponse = responseForAsset("/assets/index-a.js", ASSET_CONTENTS[0].content);
    const fetch = vi.fn().mockResolvedValue(networkResponse);
    const live = loadWorkerTestApi({
      caches: {
        keys: vi.fn().mockResolvedValue([valid.cache_name]),
        open: vi.fn().mockResolvedValue({
          keys: vi.fn().mockResolvedValue(valid.assets.map((path) => ({ url: `https://pwa.invalid${path}` }))),
          match: vi.fn(async (path: string) => liveResponses.get(path)),
        }),
      },
      fetch,
    });
    await expect(live.api.currentAssetManifest()).resolves.toEqual(valid);
    const poisonedActiveResponse = responseForAsset("/assets/index-a.js", `poison-${WORKER_VERSION}`);
    liveResponses.set("/assets/index-a.js", poisonedActiveResponse);

    await expect(live.api.staticAssetResponse({
      method: "GET",
      mode: "no-cors",
      url: "https://pwa.invalid/assets/index-a.js",
    })).resolves.toBe(networkResponse);
    expect(fetch).toHaveBeenCalledOnce();
  });

  it("exposes no application message channel or live-activation primitive", () => {
    const skipWaiting = vi.fn();
    const matchAll = vi.fn();
    const { listenerNames, listeners } = loadWorkerTestApi({
      self: { clients: { claim: vi.fn(), matchAll }, skipWaiting },
    });
    const source = readFileSync(join(process.cwd(), "public/sw.js"), "utf8");

    expect(listenerNames).toEqual(["install", "activate", "fetch"]);
    expect(listeners.has("message")).toBe(false);
    expect(matchAll).not.toHaveBeenCalled();
    expect(skipWaiting).not.toHaveBeenCalled();
    expect(source).toContain('self.addEventListener("install"');
    expect(source).toContain('self.addEventListener("activate"');
    for (const forbidden of [
      "SKIP_WAITING",
      "PWA_UPDATE_PREPARE",
      "PWA_UPDATE_READY",
      "PWA_UPDATE_ABORT",
      "skipWaiting",
    ]) expect(source).not.toContain(forbidden);
  });
});
