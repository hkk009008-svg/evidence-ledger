import { expect, test } from "@playwright/test";

import {
  SYNTHETIC_ACTOR_ID,
  SYNTHETIC_OWNER_VALUE,
  SyntheticOwnerBackend,
} from "../playwright.config";

if (process.env.VITEST === "true") {
  const { expect: unitExpect, test: unitTest } = await import("vitest");
  unitTest("keeps this browser contract isolated under the unit-test runner", () => {
    unitExpect(process.env.VITEST).toBe("true");
  });
} else {
test("command bodies stay memory-only and all unexpected external traffic is blocked", async ({ page }) => {
  const backend = new SyntheticOwnerBackend();
  await backend.install(page);
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "필요 정보", exact: true })).toBeVisible();

  const held = backend.holdNextCommand();
  await page.getByRole("textbox", { name: "정률 수수료율" }).fill(SYNTHETIC_OWNER_VALUE);
  await page.getByRole("button", { name: "저장하고 다음" }).click();
  await held.started;

  const duringCommand = await page.evaluate(async () => ({
    cacheNames: await window.caches.keys(),
    databases: typeof window.indexedDB.databases === "function"
      ? (await window.indexedDB.databases()).map((database) => database.name ?? "")
      : [],
    local: Object.fromEntries(Object.entries(window.localStorage)),
    session: Object.fromEntries(Object.entries(window.sessionStorage)),
  }));

  expect(Object.keys(duringCommand.local)).toEqual([
    "evidence-ledger:decision-pending:v1:" + SYNTHETIC_ACTOR_ID,
  ]);
  const pending = JSON.parse(Object.values(duringCommand.local)[0] ?? "{}") as Record<string, unknown>;
  expect(Object.keys(pending)).toEqual(["namespace", "operation", "request_id", "created_at"]);
  expect(pending).toMatchObject({
    namespace: "owner_settings",
    operation: "save_owner_settings_field",
  });
  expect(JSON.stringify(duringCommand.local)).not.toContain(SYNTHETIC_OWNER_VALUE);
  expect(JSON.stringify(duringCommand.local)).not.toContain("linear_rate_regular");

  expect(Object.keys(duringCommand.session)).toEqual(["sb-synthetic-auth-token"]);
  const authSession = JSON.parse(duringCommand.session["sb-synthetic-auth-token"] ?? "{}") as Record<string, unknown>;
  expect(authSession).toMatchObject({
    token_type: "bearer",
    user: { id: SYNTHETIC_ACTOR_ID },
  });
  expect(JSON.stringify(duringCommand.session)).not.toContain(SYNTHETIC_OWNER_VALUE);
  expect(JSON.stringify(duringCommand.session)).not.toContain("linear_rate_regular");
  expect(duringCommand.databases).toEqual([]);
  expect(duringCommand.cacheNames).toEqual([]);

  held.release();
  await expect(page.getByRole("textbox", { name: "반특 수수료율" })).toBeFocused();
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
  expect(backend.unexpectedTraffic).toEqual(["https://unexpected.invalid/managed-probe"]);
});
}
