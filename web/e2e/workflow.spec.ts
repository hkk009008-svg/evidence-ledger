import { expect, test } from "@playwright/test";

import {
  SECOND_SYNTHETIC_ACTOR_ID,
  SYNTHETIC_ACTOR_ID,
  SYNTHETIC_OWNER_VALUE,
  SyntheticOwnerBackend,
} from "../playwright.config";

const PASSWORD = "synthetic-password";

async function signIn(page: import("@playwright/test").Page, actorId: string): Promise<void> {
  await page.getByRole("textbox", { name: "이메일" }).fill(actorId.slice(0, 8) + "@synthetic.invalid");
  await page.getByLabel("비밀번호").fill(PASSWORD);
  await page.getByRole("button", { name: "로그인" }).click();
  await expect(page.getByRole("heading", { name: "필요 정보", exact: true })).toBeVisible();
}

if (process.env.VITEST === "true") {
  const { expect: unitExpect, test: unitTest } = await import("vitest");
  unitTest("keeps this browser contract isolated under the unit-test runner", () => {
    unitExpect(process.env.VITEST).toBe("true");
  });
} else {
test("sign-in waits for all capabilities and keeps owner setup separate from decision eligibility", async ({ page }) => {
  const backend = new SyntheticOwnerBackend();
  backend.decisionCanMutate = false;
  await backend.install(page, { authenticated: false });
  await page.goto("/");

  await expect(page.getByRole("heading", { name: "소유자 로그인" })).toBeVisible();
  await signIn(page, SYNTHETIC_ACTOR_ID);

  await expect(page.getByRole("button", { name: "소유자 설정 변경" })).toBeEnabled();
  await expect(page.getByRole("button", { name: "판매 판단 변경 불가" })).toBeDisabled();
  await expect(page.getByText(/가입|사용자 전환|두 번째 소유자/)).toHaveCount(0);
  expect(backend.calls.map((call) => call.name)).toEqual(expect.arrayContaining([
    "get_ppl_decision_capabilities",
    "get_selling_package_capabilities",
    "get_owner_settings_status",
  ]));
  expect(backend.unexpectedTraffic).toEqual([]);
});

test("offline, logout, and actor change clear the visible owner state and preserve actor scoping", async ({ context, page }) => {
  const backend = new SyntheticOwnerBackend();
  await backend.install(page, { authenticated: false });
  await page.goto("/");
  await signIn(page, SYNTHETIC_ACTOR_ID);

  await context.setOffline(true);
  await expect(page.getByText("인터넷 연결이 필요합니다", { exact: true })).toBeVisible();
  await expect(page.getByRole("heading", { name: "필요 정보", exact: true })).toHaveCount(0);
  await context.setOffline(false);
  await page.reload();
  await expect(page.getByRole("heading", { name: "필요 정보", exact: true })).toBeVisible();

  await page.evaluate((actorId) => {
    window.localStorage.setItem(
      "evidence-ledger:decision-pending:v1:" + actorId,
      JSON.stringify({
        namespace: "owner_settings",
        operation: "save_owner_settings_field",
        request_id: "33333333-3333-4333-8333-333333333333",
        created_at: "2026-07-21T08:10:00Z",
      }),
    );
  }, SYNTHETIC_ACTOR_ID);

  await page.getByRole("button", { name: "로그아웃" }).click();
  await expect(page.getByRole("heading", { name: "소유자 로그인" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "필요 정보", exact: true })).toHaveCount(0);

  backend.actorId = SECOND_SYNTHETIC_ACTOR_ID;
  await signIn(page, SECOND_SYNTHETIC_ACTOR_ID);
  await expect(page.getByText("보류 명령을 먼저 확인해 주세요")).toHaveCount(0);
  await expect(page.getByRole("heading", { name: "필요 정보", exact: true })).toBeVisible();
  expect(await page.evaluate((actorId) => window.localStorage.getItem(
    "evidence-ledger:decision-pending:v1:" + actorId,
  ), SYNTHETIC_ACTOR_ID)).not.toBeNull();
  expect(backend.unexpectedTraffic).toEqual([]);
});

test("stale commands and unavailable rereads fail closed without echoing the submitted value", async ({ page }) => {
  const backend = new SyntheticOwnerBackend();
  await backend.install(page, { authenticated: false });
  await page.goto("/");
  await signIn(page, SYNTHETIC_ACTOR_ID);

  backend.failNextOwnerCommandAsStale = true;
  await page.getByRole("textbox", { name: "정률 수수료율" }).fill(SYNTHETIC_OWNER_VALUE);
  await page.getByRole("button", { name: "저장하고 다음" }).click();
  await expect(page.getByRole("alert")).toHaveText("소유자 설정을 불러올 수 없습니다");
  await expect(page.locator("body")).not.toContainText(SYNTHETIC_OWNER_VALUE);
  expect(await page.evaluate(() => Object.keys(window.localStorage))).toEqual([]);

  backend.unavailableRpc = "get_owner_settings_status";
  await page.reload();
  await expect(page.getByText("현재 기능을 사용할 수 없습니다", { exact: true })).toBeVisible();
  await expect(page.getByRole("heading", { name: "필요 정보", exact: true })).toHaveCount(0);
  expect(backend.unexpectedTraffic).toEqual([]);
});
}
