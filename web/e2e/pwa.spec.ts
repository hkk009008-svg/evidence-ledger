import { readFileSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";

import { expect, test } from "@playwright/test";

import {
  LOOPBACK_ORIGIN,
  SYNTHETIC_BACKEND_ORIGIN,
  SyntheticOwnerBackend,
} from "../playwright.config";
import {
  buildPwaAssetDigests,
  buildPwaAssetManifest,
  type PwaAssetContent,
} from "../build/pwa-assets";

const EXPECTED_CSP = [
  "default-src 'self'",
  "base-uri 'none'",
  "object-src 'none'",
  "script-src 'self'",
  "style-src 'self'",
  "img-src 'self'",
  "font-src 'self'",
  "manifest-src 'self'",
  "worker-src 'self'",
  `connect-src 'self' ${SYNTHETIC_BACKEND_ORIGIN} wss://synthetic.supabase.co`,
].join("; ");
const DIST_SERVICE_WORKER = resolve(process.cwd(), "dist/sw.js");
const DIST_ASSET_MANIFEST = resolve(process.cwd(), "dist/pwa-assets.json");
const NEXT_BUILD_VERSION = "c".repeat(64);
const LOOPBACK_ORIGIN_PATTERN = LOOPBACK_ORIGIN.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

function materializeSecondPwaBuild(): {
  readonly assetPath: string;
  readonly cacheName: string;
  readonly restore: () => void;
} {
  const originalManifest = readFileSync(DIST_ASSET_MANIFEST);
  const originalWorker = readFileSync(DIST_SERVICE_WORKER);
  const manifest = JSON.parse(originalManifest.toString("utf8")) as { readonly assets: readonly string[] };
  const assetPath = manifest.assets.find((path) => path.endsWith(".js"));
  if (assetPath === undefined) throw new Error("missing built JavaScript asset");
  const assetFile = resolve(process.cwd(), "dist", assetPath.slice(1));
  const originalAsset = readFileSync(assetFile);
  const nextAsset = Buffer.concat([
    originalAsset,
    Buffer.from(`\n/* deterministic-next-pwa-build:${NEXT_BUILD_VERSION} */\n`, "utf8"),
  ]);
  writeFileSync(assetFile, nextAsset);

  const inputs: PwaAssetContent[] = manifest.assets.map((path) => ({
    path,
    content: readFileSync(resolve(process.cwd(), "dist", path.slice(1))),
  }));
  const nextManifest = buildPwaAssetManifest(inputs);
  const nextDigests = buildPwaAssetDigests(inputs);
  let nextWorker = originalWorker.toString("utf8");
  const replacements: readonly [RegExp, string][] = [
    [/^const EXPECTED_CACHE_NAME = "ppl-static-[0-9a-f]{16}";$/m, `const EXPECTED_CACHE_NAME = ${JSON.stringify(nextManifest.cache_name)};`],
    [/^const EXPECTED_ASSET_DIGESTS_JSON = .*;$/m, `const EXPECTED_ASSET_DIGESTS_JSON = ${JSON.stringify(JSON.stringify(nextDigests))};`],
    [/^const EXPECTED_WORKER_VERSION = "[0-9a-f]{64}";$/m, `const EXPECTED_WORKER_VERSION = ${JSON.stringify(NEXT_BUILD_VERSION)};`],
  ];
  for (const [pattern, replacement] of replacements) {
    if (!pattern.test(nextWorker)) throw new Error("missing built PWA worker binding");
    nextWorker = nextWorker.replace(pattern, replacement);
  }
  nextWorker += "\n// deterministic-two-version-update\n";
  writeFileSync(DIST_ASSET_MANIFEST, JSON.stringify(nextManifest) + "\n");
  writeFileSync(DIST_SERVICE_WORKER, nextWorker);

  return {
    assetPath,
    cacheName: nextManifest.cache_name,
    restore: () => {
      writeFileSync(assetFile, originalAsset);
      writeFileSync(DIST_ASSET_MANIFEST, originalManifest);
      writeFileSync(DIST_SERVICE_WORKER, originalWorker);
    },
  };
}

if (process.env.VITEST === "true") {
  const { expect: unitExpect, test: unitTest } = await import("vitest");
  unitTest("keeps the PWA browser contract isolated under the unit-test runner", () => {
    unitExpect(process.env.VITEST).toBe("true");
  });
} else {
  test("the production preview is installable with one static-only cache", async ({ context, page }) => {
    const backend = new SyntheticOwnerBackend();
    await backend.install(page);
    await page.goto("/");
    await expect(page.getByRole("heading", { name: "필요 정보", exact: true })).toBeVisible();

    const contract = await page.evaluate(async () => {
      const manifestResponse = await fetch("/manifest.webmanifest", { cache: "no-store" });
      const assetResponse = await fetch("/pwa-assets.json", { cache: "no-store" });
      const manifest = await manifestResponse.json() as Record<string, unknown>;
      const assetManifest = await assetResponse.json() as {
        schema_version: unknown;
        cache_name: unknown;
        assets: unknown;
      };
      await navigator.serviceWorker.ready;
      if (navigator.serviceWorker.controller === null) {
        await new Promise<void>((resolve) => {
          navigator.serviceWorker.addEventListener("controllerchange", () => resolve(), { once: true });
        });
      }
      const registrations = await navigator.serviceWorker.getRegistrations();
      const cacheNames = await caches.keys();
      const cachedUrls = (await Promise.all(cacheNames.map(async (name) => {
        const cache = await caches.open(name);
        return (await cache.keys()).map((request) => new URL(request.url).pathname);
      }))).flat().sort();
      const iconDimensions = await Promise.all([192, 512].map(async (size) => {
        const response = await fetch(`/icons/icon-${size}.png`);
        const bytes = new Uint8Array(await response.arrayBuffer());
        const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
        return [view.getUint32(16), view.getUint32(20)];
      }));
      return {
        assetManifest,
        cacheNames,
        cachedUrls,
        csp: document.querySelector('meta[http-equiv="Content-Security-Policy"]')?.getAttribute("content"),
        iconDimensions,
        manifest,
        registrations: registrations.map((registration) => ({
          scope: registration.scope,
          scriptURL: registration.active?.scriptURL ?? null,
        })),
        storage: {
          databases: typeof indexedDB.databases === "function"
            ? (await indexedDB.databases()).map((database) => database.name ?? "")
            : [],
          local: Object.keys(localStorage),
          session: Object.keys(sessionStorage),
        },
      };
    });

    expect(contract.csp).toBe(EXPECTED_CSP);
    expect(contract.manifest).toEqual({
      background_color: "#0b1f33",
      display: "standalone",
      icons: [
        { purpose: "any maskable", sizes: "192x192", src: "/icons/icon-192.png", type: "image/png" },
        { purpose: "any maskable", sizes: "512x512", src: "/icons/icon-512.png", type: "image/png" },
      ],
      lang: "ko-KR",
      name: "판매 의사결정",
      scope: "/",
      short_name: "판매 판단",
      start_url: "/",
      theme_color: "#0b1f33",
    });
    expect(contract.iconDimensions).toEqual([[192, 192], [512, 512]]);
    expect(contract.assetManifest).toMatchObject({
      schema_version: 1,
      cache_name: expect.stringMatching(/^ppl-static-[0-9a-f]{16}$/),
      assets: expect.any(Array),
    });
    const assets = contract.assetManifest.assets as string[];
    expect(assets).toEqual([...new Set(assets)].sort());
    expect(assets).toEqual(expect.arrayContaining([
      "/icons/icon-192.png",
      "/icons/icon-512.png",
      "/manifest.webmanifest",
      "/offline.html",
    ]));
    expect(assets.every((asset) => /^\/(?:assets\/[^/?#]+\.(?:js|css)|icons\/icon-(?:192|512)\.png|manifest\.webmanifest|offline\.html)$/.test(asset))).toBe(true);
    expect(contract.cacheNames).toEqual([contract.assetManifest.cache_name]);
    expect(contract.cachedUrls).toEqual(assets);
    expect(contract.registrations).toEqual([{
      scope: LOOPBACK_ORIGIN + "/",
      scriptURL: expect.stringMatching(new RegExp(`^${LOOPBACK_ORIGIN_PATTERN}/sw\\.js\\?v=[0-9a-f]{64}$`)),
    }]);
    expect(contract.storage.local).toEqual([]);
    expect(contract.storage.session).toEqual(["sb-synthetic-auth-token"]);
    expect(contract.storage.databases).toEqual([]);

    const cdp = await context.newCDPSession(page);
    let activeWorkerVersionId: string | null = null;
    cdp.on("ServiceWorker.workerVersionUpdated", ({ versions }) => {
      const active = versions.find((version) => (
        version.scriptURL.includes("/sw.js?v=")
        && version.status === "activated"
        && version.runningStatus === "running"
      ));
      if (active !== undefined) activeWorkerVersionId = active.versionId;
    });
    await cdp.send("ServiceWorker.enable");
    await expect.poll(() => activeWorkerVersionId).not.toBeNull();
    await cdp.send("ServiceWorker.stopWorker", { versionId: activeWorkerVersionId! });
    activeWorkerVersionId = null;
    await cdp.send("ServiceWorker.startWorker", { scopeURL: LOOPBACK_ORIGIN + "/" });
    await expect.poll(() => activeWorkerVersionId).not.toBeNull();

    await context.setOffline(true);
    await page.reload();
    await expect(page).toHaveURL("/offline.html");
    await expect(page.getByText("인터넷 연결이 필요합니다", { exact: true })).toBeVisible();
    await expect(page.getByRole("heading", { name: "필요 정보", exact: true })).toHaveCount(0);
    await context.setOffline(false);
    expect(backend.unexpectedTraffic).toEqual([]);
  });

  test("an old app and offline-shell window keep the exact new worker waiting", async ({ context, page }) => {
    const backend = new SyntheticOwnerBackend();
    await backend.install(page);
    await page.goto("/");
    await expect(page.getByRole("heading", { name: "필요 정보", exact: true })).toBeVisible();
    await page.evaluate(async () => {
      await navigator.serviceWorker.ready;
      if (navigator.serviceWorker.controller === null) {
        await new Promise<void>((resolve) => {
          navigator.serviceWorker.addEventListener("controllerchange", () => resolve(), { once: true });
        });
      }
    });

    const offlinePage = await context.newPage();
    await offlinePage.goto("/offline.html");
    await expect(offlinePage.getByText("인터넷 연결이 필요합니다", { exact: true })).toBeVisible();

    const next = materializeSecondPwaBuild();
    try {
      const updateState = await page.evaluate(async () => {
        const registration = await navigator.serviceWorker.ready;
        const states: string[] = [];
        const terminal = new Promise<void>((resolve) => {
          registration.addEventListener("updatefound", () => {
            const worker = registration.installing;
            if (worker === null) return;
            states.push(worker.state);
            worker.addEventListener("statechange", () => {
              states.push(worker.state);
              if (worker.state === "installed" || worker.state === "redundant") resolve();
            });
          }, { once: true });
        });
        await registration.update();
        await Promise.race([terminal, new Promise<void>((resolve) => setTimeout(resolve, 3_000))]);
        return {
          active: registration.active?.state ?? null,
          installing: registration.installing?.state ?? null,
          states,
          waiting: registration.waiting?.state ?? null,
        };
      });
      expect(updateState.states).toContain("installed");
      expect(updateState.waiting).toBe("installed");
      await expect(page.getByText("열려 있는 모든 증거원장 창을 닫고 프로그램을 다시 여세요", { exact: true })).toBeVisible();
      await expect(page.getByRole("button", { name: "새 버전 적용" })).toHaveCount(0);
      expect(await page.evaluate(async () => (
        (await navigator.serviceWorker.getRegistration("/"))?.waiting?.state ?? null
      ))).toBe("installed");

      await context.setOffline(true);
      await page.reload();
      await expect(page.getByText("인터넷 연결이 필요합니다", { exact: true })).toBeVisible();
      expect(backend.unexpectedTraffic).toEqual([]);
    } finally {
      await context.setOffline(false);
      next.restore();
      await offlinePage.close();
    }
  });

  test("a real waiting worker remains waiting throughout an in-flight command", async ({ page }) => {
    const backend = new SyntheticOwnerBackend();
    await backend.install(page);
    await page.goto("/");
    await expect(page.getByRole("heading", { name: "필요 정보", exact: true })).toBeVisible();
    await page.evaluate(async () => {
      await navigator.serviceWorker.ready;
      if (navigator.serviceWorker.controller === null) {
        await new Promise<void>((resolve) => {
          navigator.serviceWorker.addEventListener("controllerchange", () => resolve(), { once: true });
        });
      }
    });

    const originalWorker = readFileSync(DIST_SERVICE_WORKER);
    try {
      writeFileSync(DIST_SERVICE_WORKER, Buffer.concat([
        originalWorker,
        Buffer.from("\n// deterministic-e2e-update\n", "utf8"),
      ]));
      await page.evaluate(async () => {
        const registration = await navigator.serviceWorker.ready;
        await registration.update();
      });
      await expect(page.getByText("열려 있는 모든 증거원장 창을 닫고 프로그램을 다시 여세요", { exact: true })).toBeVisible();
      await expect(page.getByRole("button", { name: "새 버전 적용" })).toHaveCount(0);
      await expect.poll(() => page.evaluate(async () => (
        (await navigator.serviceWorker.getRegistration("/"))?.waiting !== null
      ))).toBe(true);

      const held = backend.holdNextCommand();
      await page.getByRole("textbox", { name: "정률 수수료율" }).fill("0.21");
      await page.getByRole("button", { name: "초안 저장" }).click();
      await held.started;

      expect(await page.evaluate(async () => (
        (await navigator.serviceWorker.getRegistration("/"))?.waiting !== null
      ))).toBe(true);

      held.release();
      await expect(page.getByRole("button", { name: "초안 저장" })).toBeDisabled();
      await expect(page.getByRole("heading", { name: "필요 정보", exact: true })).toBeVisible();
      expect(await page.evaluate(async () => (
        (await navigator.serviceWorker.getRegistration("/"))?.waiting?.state ?? null
      ))).toBe("installed");
      expect(backend.unexpectedTraffic).toEqual([]);
    } finally {
      writeFileSync(DIST_SERVICE_WORKER, originalWorker);
    }
  });

  test("a waiting worker cannot activate while another app client stays open", async ({ context, page }) => {
    const backend = new SyntheticOwnerBackend();
    await backend.install(page);
    const secondPage = await context.newPage();
    await backend.install(secondPage);
    await Promise.all([page.goto("/"), secondPage.goto("/")]);
    await Promise.all([
      expect(page.getByRole("heading", { name: "필요 정보", exact: true })).toBeVisible(),
      expect(secondPage.getByRole("heading", { name: "필요 정보", exact: true })).toBeVisible(),
    ]);
    await Promise.all([page, secondPage].map((clientPage) => clientPage.evaluate(async () => {
      await navigator.serviceWorker.ready;
      if (navigator.serviceWorker.controller === null) {
        await new Promise<void>((resolve) => {
          navigator.serviceWorker.addEventListener("controllerchange", () => resolve(), { once: true });
        });
      }
    })));
    let primaryLoads = 0;
    page.on("load", () => { primaryLoads += 1; });

    const originalWorker = readFileSync(DIST_SERVICE_WORKER);
    try {
      writeFileSync(DIST_SERVICE_WORKER, Buffer.concat([
        originalWorker,
        Buffer.from("\n// deterministic-e2e-cross-client-update\n", "utf8"),
      ]));
      await page.evaluate(async () => {
        const registration = await navigator.serviceWorker.ready;
        await registration.update();
      });
      await expect(page.getByText("열려 있는 모든 증거원장 창을 닫고 프로그램을 다시 여세요", { exact: true })).toBeVisible();
      await expect(page.getByRole("button", { name: "새 버전 적용" })).toHaveCount(0);

      const held = backend.holdNextCommand();
      await secondPage.getByRole("textbox", { name: "정률 수수료율" }).fill("0.21");
      await secondPage.getByRole("button", { name: "초안 저장" }).click();
      await held.started;

      await page.waitForTimeout(500);
      expect(primaryLoads).toBe(0);
      expect(await page.evaluate(async () => (
        (await navigator.serviceWorker.getRegistration("/"))?.waiting !== null
      ))).toBe(true);

      held.release();
      await expect(secondPage.getByRole("button", { name: "초안 저장" })).toBeDisabled();
      await expect(page.getByText("열려 있는 모든 증거원장 창을 닫고 프로그램을 다시 여세요", { exact: true })).toBeVisible();
      expect(primaryLoads).toBe(0);
      expect(await page.evaluate(async () => (
        (await navigator.serviceWorker.getRegistration("/"))?.waiting?.state ?? null
      ))).toBe("installed");
      expect(backend.unexpectedTraffic).toEqual([]);
    } finally {
      writeFileSync(DIST_SERVICE_WORKER, originalWorker);
      await secondPage.close();
    }
  });

  test("browser-native activation waits for every H1 window before a fresh H2 launch", async ({ context, page }) => {
    const backend = new SyntheticOwnerBackend();
    const observerPage = await context.newPage();
    const cdp = await context.newCDPSession(observerPage);
    const workerVersions = new Map<string, { readonly scriptURL: string; readonly status: string }>();
    cdp.on("ServiceWorker.workerVersionUpdated", ({ versions }) => {
      for (const version of versions) workerVersions.set(version.versionId, version);
    });
    await cdp.send("ServiceWorker.enable");
    await backend.install(page);
    await page.goto("/");
    await expect(page.getByRole("heading", { name: "필요 정보", exact: true })).toBeVisible();
    await page.evaluate(async () => {
      await navigator.serviceWorker.ready;
      if (navigator.serviceWorker.controller === null) {
        await new Promise<void>((resolve) => {
          navigator.serviceWorker.addEventListener("controllerchange", () => resolve(), { once: true });
        });
      }
    });

    const next = materializeSecondPwaBuild();
    let releaseHeld: (() => void) | null = null;
    try {
      await page.evaluate(async () => {
        const registration = await navigator.serviceWorker.ready;
        await registration.update();
      });
      await expect.poll(() => page.evaluate(async () => (
        (await navigator.serviceWorker.getRegistration("/"))?.waiting?.state ?? null
      ))).toBe("installed");
      await expect.poll(() => [...workerVersions.entries()].find(([, version]) => (
        version.scriptURL.includes("/sw.js?v=") && version.status === "installed"
      ))?.[0] ?? null).not.toBeNull();
      const nextWorkerVersionId = [...workerVersions.entries()].find(([, version]) => (
        version.scriptURL.includes("/sw.js?v=") && version.status === "installed"
      ))?.[0];
      if (nextWorkerVersionId === undefined) throw new Error("missing installed H2 worker version");
      await expect(page.getByText("열려 있는 모든 증거원장 창을 닫고 프로그램을 다시 여세요", { exact: true })).toBeVisible();
      await expect(page.getByRole("button", { name: "새 버전 적용" })).toHaveCount(0);

      const latePage = await context.newPage();
      await backend.install(latePage);
      await latePage.goto("/");
      await expect(latePage.getByRole("heading", { name: "필요 정보", exact: true })).toBeVisible();
      await expect(latePage.getByText("열려 있는 모든 증거원장 창을 닫고 프로그램을 다시 여세요", { exact: true })).toBeVisible();

      const offlinePage = await context.newPage();
      await offlinePage.goto("/offline.html");
      await expect(offlinePage.getByText("인터넷 연결이 필요합니다", { exact: true })).toBeVisible();

      const held = backend.holdNextCommand();
      releaseHeld = held.release;
      await latePage.getByRole("textbox", { name: "정률 수수료율" }).fill("0.21");
      await latePage.getByRole("button", { name: "초안 저장" }).click();
      await held.started;
      expect(await latePage.evaluate(async () => (
        (await navigator.serviceWorker.getRegistration("/"))?.waiting?.state ?? null
      ))).toBe("installed");

      await page.close();
      expect(await latePage.evaluate(async () => (
        (await navigator.serviceWorker.getRegistration("/"))?.waiting?.state ?? null
      ))).toBe("installed");

      held.release();
      releaseHeld = null;
      await expect(latePage.getByRole("button", { name: "초안 저장" })).toBeDisabled();
      await latePage.close();
      expect(await offlinePage.evaluate(async () => (
        (await navigator.serviceWorker.getRegistration("/"))?.waiting?.state ?? null
      ))).toBe("installed");
      await offlinePage.close();

      await expect.poll(() => workerVersions.get(nextWorkerVersionId)?.status ?? null).toBe("activated");
      const freshPage = await context.newPage();
      await backend.install(freshPage);
      await freshPage.goto("/");
      await expect(freshPage.getByRole("heading", { name: "필요 정보", exact: true })).toBeVisible();
      await expect.poll(() => freshPage.evaluate(async () => ({
        active: (await navigator.serviceWorker.getRegistration("/"))?.active?.state ?? null,
        cacheNames: await caches.keys(),
        waiting: (await navigator.serviceWorker.getRegistration("/"))?.waiting?.state ?? null,
      }))).toEqual({ active: "activated", cacheNames: [next.cacheName], waiting: null });

      await context.setOffline(true);
      const cachedAsset = await freshPage.evaluate(async (assetPath) => (
        await (await fetch(assetPath)).text()
      ), next.assetPath);
      expect(cachedAsset).toContain(`deterministic-next-pwa-build:${NEXT_BUILD_VERSION}`);
      await freshPage.reload();
      await expect(freshPage.getByText("인터넷 연결이 필요합니다", { exact: true })).toBeVisible();
      expect(backend.unexpectedTraffic).toEqual([]);
    } finally {
      releaseHeld?.();
      await context.setOffline(false);
      next.restore();
      await cdp.detach();
      await observerPage.close();
    }
  });
}
