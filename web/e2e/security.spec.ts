import { expect, test } from "@playwright/test";

import {
  LOOPBACK_ORIGIN,
  parsePlaywrightLoopbackPort,
  SYNTHETIC_ACTOR_ID,
  SYNTHETIC_OWNER_VALUE,
  SyntheticOwnerBackend,
} from "../playwright.config";

if (process.env.VITEST === "true") {
  const { expect: unitExpect, test: unitTest } = await import("vitest");
  unitTest("keeps this browser contract isolated under the unit-test runner", () => {
    unitExpect(process.env.VITEST).toBe("true");
  });
  unitTest("accepts only a bounded numeric Playwright loopback port", () => {
    unitExpect(parsePlaywrightLoopbackPort(undefined)).toBe(4173);
    unitExpect(parsePlaywrightLoopbackPort("4174")).toBe(4174);
    for (const value of ["", "0", "1023", "65536", "4174;touch-x", "+4174", "04174"]) {
      unitExpect(() => parsePlaywrightLoopbackPort(value)).toThrow(
        "invalid Playwright loopback port",
      );
    }
  });
} else {
test("command bodies stay memory-only and all unexpected external traffic is blocked", async ({ browser, page }) => {
  const backend = new SyntheticOwnerBackend();
  const laterUnsavedValue = "0.313131";
  await backend.install(page);
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "필요 정보", exact: true })).toBeVisible();
  await page.evaluate(async () => { await navigator.serviceWorker.ready; });

  const held = backend.holdNextCommand();
  await page.getByRole("textbox", { name: "정률 수수료율" }).fill(SYNTHETIC_OWNER_VALUE);
  await page.getByRole("textbox", { name: "완특 수수료율" }).fill(laterUnsavedValue);
  await page.getByRole("button", { name: "초안 저장" }).click();
  await held.started;

  const duringCommand = await page.evaluate(async () => {
    const cacheNames = await window.caches.keys();
    const cacheEntries = (await Promise.all(cacheNames.map(async (name) => {
      const cache = await window.caches.open(name);
      return Promise.all((await cache.keys()).map(async (request) => ({
        body: await (await cache.match(request))?.text() ?? "",
        path: new URL(request.url).pathname,
      })));
    }))).flat();
    return {
    cacheEntries,
    cacheNames,
    databases: typeof window.indexedDB.databases === "function"
      ? (await window.indexedDB.databases()).map((database) => database.name ?? "")
      : [],
    local: Object.fromEntries(Object.entries(window.localStorage)),
    laterValue: document.querySelector<HTMLInputElement>('[name="linear_rate_full_special"]')?.value ?? null,
    session: Object.fromEntries(Object.entries(window.sessionStorage)),
    url: window.location.href,
    };
  });

  expect(Object.keys(duringCommand.local)).toEqual([
    "evidence-ledger:decision-pending:v1:" + SYNTHETIC_ACTOR_ID,
  ]);
  expect(duringCommand.laterValue).toBe(laterUnsavedValue);
  const pending = JSON.parse(Object.values(duringCommand.local)[0] ?? "{}") as Record<string, unknown>;
  expect(Object.keys(pending)).toEqual(["namespace", "operation", "request_id", "created_at"]);
  expect(pending).toMatchObject({
    namespace: "owner_settings",
    operation: "save_owner_settings_field",
  });
  expect(JSON.stringify(duringCommand.local)).not.toContain(SYNTHETIC_OWNER_VALUE);
  expect(JSON.stringify(duringCommand.local)).not.toContain(laterUnsavedValue);
  expect(JSON.stringify(duringCommand.local)).not.toContain("linear_rate_regular");

  expect(Object.keys(duringCommand.session)).toEqual(["sb-synthetic-auth-token"]);
  const authSession = JSON.parse(duringCommand.session["sb-synthetic-auth-token"] ?? "{}") as Record<string, unknown>;
  expect(authSession).toMatchObject({
    token_type: "bearer",
    user: { id: SYNTHETIC_ACTOR_ID },
  });
  expect(JSON.stringify(duringCommand.session)).not.toContain(SYNTHETIC_OWNER_VALUE);
  expect(JSON.stringify(duringCommand.session)).not.toContain(laterUnsavedValue);
  expect(JSON.stringify(duringCommand.session)).not.toContain("linear_rate_regular");
  expect(duringCommand.databases).toEqual([]);
  expect(duringCommand.cacheNames).toEqual([expect.stringMatching(/^ppl-static-[0-9a-f]{16}$/)]);
  const assetManifest = await page.evaluate(async () => (
    await (await fetch("/pwa-assets.json", { cache: "no-store" })).json()
  )) as { assets: string[] };
  expect(duringCommand.cacheEntries.map((entry) => entry.path).sort()).toEqual(assetManifest.assets);
  expect(JSON.stringify(duringCommand.cacheEntries)).not.toContain(SYNTHETIC_OWNER_VALUE);
  expect(JSON.stringify(duringCommand.cacheEntries)).not.toContain(laterUnsavedValue);
  expect(JSON.stringify(duringCommand.cacheEntries)).not.toContain(String(pending.request_id));
  expect(duringCommand.url).not.toContain(SYNTHETIC_OWNER_VALUE);
  expect(duringCommand.url).not.toContain(laterUnsavedValue);

  held.release();
  await expect(page.getByText("저장됨", { exact: true })).toHaveCount(2);
  expect(await page.evaluate(() => Object.keys(window.localStorage))).toEqual([]);

  const blocked = await page.evaluate(async () => {
    try {
      await fetch("https://unexpected.invalid/managed-probe");
      return false;
    } catch {
      return true;
    }
  });
  expect(blocked).toBe(true);
  expect(backend.unexpectedTraffic).toEqual([]);

  const cleanContext = await browser.newContext();
  const cleanPage = await cleanContext.newPage();
  const cleanBackend = new SyntheticOwnerBackend();
  await cleanBackend.install(cleanPage, { authenticated: false });
  await cleanPage.goto("/");
  await expect(cleanPage.getByRole("heading", { name: "소유자 로그인" })).toBeVisible();
  expect(await cleanPage.evaluate(async () => ({
    databases: typeof indexedDB.databases === "function" ? await indexedDB.databases() : [],
    local: Object.keys(localStorage),
    session: Object.keys(sessionStorage),
  }))).toEqual({ databases: [], local: [], session: [] });
  expect(cleanBackend.unexpectedTraffic).toEqual([]);
  await cleanContext.close();
});

test("unreviewed same-origin requests are aborted and recorded by the synthetic harness", async ({ page }) => {
  const backend = new SyntheticOwnerBackend();
  await backend.install(page, { authenticated: false });
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "소유자 로그인" })).toBeVisible();

  const blocked = await page.evaluate(async () => {
    const results: boolean[] = [];
    try {
      await fetch("/unreviewed-telemetry", {
        body: JSON.stringify({ synthetic: true }),
        headers: { "content-type": "application/json" },
        method: "POST",
      });
      results.push(false);
    } catch {
      results.push(true);
    }
    try {
      await fetch("/assets/unreviewed-aaaaaaaa.js");
      results.push(false);
    } catch {
      results.push(true);
    }
    return results;
  });

  expect(blocked).toEqual([true, true]);
  expect(backend.unexpectedTraffic).toEqual([
    `POST ${LOOPBACK_ORIGIN}/unreviewed-telemetry`,
    `GET ${LOOPBACK_ORIGIN}/assets/unreviewed-aaaaaaaa.js`,
  ]);
});

test("an actively mutated cached bundle is never served as executable content", async ({ page }) => {
  const backend = new SyntheticOwnerBackend();
  await backend.install(page);
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "필요 정보", exact: true })).toBeVisible();

  const result = await page.evaluate(async () => {
    await navigator.serviceWorker.ready;
    const manifest = await (await fetch("/pwa-assets.json", { cache: "no-store" })).json() as {
      assets: string[];
      cache_name: string;
    };
    const asset = manifest.assets.find((path) => path.endsWith(".js"));
    if (asset === undefined) throw new Error("missing JavaScript asset");
    const poison = "globalThis.__synthetic_cache_poison__ = true;";
    const cache = await caches.open(manifest.cache_name);
    await cache.put(asset, new Response(poison, { headers: { "content-type": "text/javascript" } }));
    const served = await (await fetch(asset)).text();
    return { asset, poison, served };
  });

  expect(result.asset).toMatch(/^\/assets\/.+\.js$/);
  expect(result.served).not.toBe(result.poison);
  expect(result.served).not.toContain("__synthetic_cache_poison__");
  expect(backend.unexpectedTraffic).toEqual([]);
});
}
