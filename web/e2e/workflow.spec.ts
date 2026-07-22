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

  await expect(page.getByText("필요 정보 변경 가능")).toBeVisible();
  await expect(page.getByText("판매 판단 읽기 전용")).toBeVisible();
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

  const capabilityCallsBeforePageShow = backend.calls.filter((call) => call.name === "get_owner_settings_status").length;
  await page.evaluate(() => window.dispatchEvent(new PageTransitionEvent("pageshow", { persisted: true })));
  await expect(page.getByRole("heading", { name: "필요 정보", exact: true })).toBeVisible();
  await expect.poll(() => backend.calls.filter((call) => call.name === "get_owner_settings_status").length)
    .toBeGreaterThan(capabilityCallsBeforePageShow);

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

test("an RPC transport loss clears the ready owner view without a browser offline event", async ({ page }) => {
  const backend = new SyntheticOwnerBackend();
  await backend.install(page);
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "필요 정보", exact: true })).toBeVisible();
  await page.evaluate(() => {
    const monitoredWindow = window as unknown as { syntheticOfflineEvents: number };
    monitoredWindow.syntheticOfflineEvents = 0;
    window.addEventListener("offline", () => {
      monitoredWindow.syntheticOfflineEvents += 1;
    });
  });

  backend.transportFailureRpc = "get_owner_settings_status";
  await page.getByRole("textbox", { name: "정률 수수료율" }).fill(SYNTHETIC_OWNER_VALUE);
  await page.getByRole("button", { name: "초안 저장" }).click();

  await expect(page.getByText("인터넷 연결이 필요합니다", { exact: true })).toBeVisible();
  await expect(page.getByRole("heading", { name: "필요 정보", exact: true })).toHaveCount(0);
  expect(await page.evaluate(() => (window as unknown as { syntheticOfflineEvents: number }).syntheticOfflineEvents)).toBe(0);
  expect(backend.calls.some((call) => call.name === "save_owner_settings_field")).toBe(false);
  expect(backend.unexpectedTraffic).toEqual([]);
});

test("a command-phase transport loss clears the owner view before the promise reports failure", async ({ page }) => {
  const backend = new SyntheticOwnerBackend();
  await backend.install(page);
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "필요 정보", exact: true })).toBeVisible();

  backend.transportFailureRpc = "save_owner_settings_field";
  await page.getByRole("textbox", { name: "정률 수수료율" }).fill(SYNTHETIC_OWNER_VALUE);
  await page.getByRole("button", { name: "초안 저장" }).click();

  await expect(page.getByText("인터넷 연결이 필요합니다", { exact: true })).toBeVisible();
  await expect(page.getByRole("heading", { name: "필요 정보", exact: true })).toHaveCount(0);
  expect(backend.unexpectedTraffic).toEqual([]);
});

test("persisted-command recovery transport loss renders only the static offline shell", async ({ page }) => {
  const backend = new SyntheticOwnerBackend();
  await backend.install(page);
  await page.addInitScript(({ actorId }) => {
    window.localStorage.setItem(`evidence-ledger:decision-pending:v1:${actorId}`, JSON.stringify({
      namespace: "owner_settings",
      operation: "save_owner_settings_field",
      request_id: "33333333-3333-4333-8333-333333333333",
      created_at: "2026-07-21T18:00:00Z",
    }));
  }, { actorId: SYNTHETIC_ACTOR_ID });
  backend.transportFailureRpc = "get_owner_settings_command_result";

  await page.goto("/");

  await expect(page.getByText("인터넷 연결이 필요합니다", { exact: true })).toBeVisible();
  await expect(page.getByRole("heading", { name: "보류 명령", exact: true })).toHaveCount(0);
  await expect(page.getByRole("heading", { name: "필요 정보", exact: true })).toHaveCount(0);
  expect(await page.evaluate(() => Object.values(window.sessionStorage).join("\n"))).not.toContain("0.424242");
  expect(backend.unexpectedTraffic).toEqual([]);
});

test("the product-first workspace paginates, compares one HS offer with PPL and no-PPL, and restores ambiguous recovery", async ({ page }) => {
  const backend = new SyntheticOwnerBackend();
  await backend.install(page);
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "필요 정보", exact: true })).toBeVisible();

  await page.getByRole("button", { name: "판매 판단" }).click();
  await expect(page.getByRole("heading", { name: "상품", exact: true })).toBeVisible();
  await expect(page.getByRole("navigation", { name: "판매 판단 단계" }).getByRole("button")).toHaveText([
    "1. 상품", "2. 홈쇼핑 제안", "3. PPL 선택지", "4. 추천",
  ]);
  const continuation = page.getByRole("region", { name: "페이지 이어보기" }).filter({ hasText: "상품" });
  await continuation.getByRole("button", { name: "더 보기" }).click();
  await expect(page.getByLabel("판매 상품").locator("option", { hasText: "합성 상품 21" })).toHaveCount(1);

  await page.getByLabel("기존 판매 판단").selectOption("22");
  await expect(page.getByLabel("판단 제목")).toHaveValue("합성 판매 판단");
  await page.getByRole("button", { name: "2. 홈쇼핑 제안" }).click();
  await expect(page.getByRole("table", { name: "홈쇼핑 제안 목록" })).toContainText("합성 홈쇼핑 채널");
  await expect(page.getByRole("table", { name: "홈쇼핑 제안 목록" })).toContainText("조건 확인됨");
  await page.getByRole("button", { name: "3. PPL 선택지" }).click();
  await expect(page.getByText("서버가 반환한 PPL 없음 대안")).toBeVisible();
  await expect(page.getByText("서버 확인 PPL 후보 있음")).toBeVisible();
  await expect(page.getByRole("heading", { name: "전체 조건" })).toBeVisible();
  await page.getByRole("button", { name: "4. 추천" }).click();
  await expect(page.getByRole("region", { name: "추천 요약" })).toContainText("추천: 합성 홈쇼핑 채널");
  await expect(page.getByRole("region", { name: "추천 요약" })).toContainText("PPL 없음");
  await expect(page.getByRole("region", { name: "추천 요약" })).toContainText("진행 권고");
  await expect(page.getByRole("table", { name: "서버 순위" })).toContainText("시험 진행");

  const sourceBootstrapCount = backend.calls.filter((call) => call.name === "list_selling_products").length;
  await page.getByRole("button", { name: "근거·이력" }).focus();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("region", { name: "증거" })).toBeVisible();
  await expect(page.getByRole("region", { name: "변경 이력" })).toBeVisible();
  expect(backend.calls.filter((call) => call.name === "list_selling_products")).toHaveLength(sourceBootstrapCount);
  await page.getByRole("button", { name: "판매 판단" }).focus();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("region", { name: "추천 요약" })).toContainText("PPL 없음");
  expect(backend.calls.filter((call) => call.name === "list_selling_products")).toHaveLength(sourceBootstrapCount);

  await page.getByRole("button", { name: "필요 정보" }).click();
  backend.malformedNextOwnerCommand = true;
  await page.getByRole("textbox", { name: "정률 수수료율" }).fill(SYNTHETIC_OWNER_VALUE);
  await page.getByRole("button", { name: "초안 저장" }).click();
  await expect(page.getByText("인터넷 연결이 필요합니다", { exact: true })).toBeVisible();
  await page.reload();
  await expect(page.getByRole("heading", { name: "보류 명령", exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: "보류 명령 폐기" })).toBeVisible();
  expect(backend.unexpectedTraffic).toEqual([]);
});

test("the unified workspace has no horizontal overflow at desktop and narrow teaching widths", async ({ page }) => {
  const backend = new SyntheticOwnerBackend();
  await backend.install(page);
  await page.goto("/");
  await page.getByRole("button", { name: "판매 판단" }).click();
  await page.getByLabel("기존 판매 판단").selectOption("22");

  for (const viewport of [{ width: 1440, height: 900 }, { width: 768, height: 900 }]) {
    await page.setViewportSize(viewport);
    for (const destination of ["필요 정보", "판매 판단", "근거·이력"] as const) {
      const button = page.getByRole("button", { name: destination });
      await button.focus();
      await expect(button).toBeFocused();
    }
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth)).toBe(true);
  }
  expect(backend.unexpectedTraffic).toEqual([]);
});

test("stale commands preserve the unsaved row in memory and unavailable rereads fail closed", async ({ page }) => {
  const backend = new SyntheticOwnerBackend();
  await backend.install(page, { authenticated: false });
  await page.goto("/");
  await signIn(page, SYNTHETIC_ACTOR_ID);

  backend.failNextOwnerCommandAsStale = true;
  await page.getByRole("textbox", { name: "정률 수수료율" }).fill(SYNTHETIC_OWNER_VALUE);
  await page.getByRole("button", { name: "초안 저장" }).click();
  await expect(page.getByText("저장하지 못함", { exact: true })).toBeVisible();
  await expect(page.getByRole("textbox", { name: "정률 수수료율" })).toHaveValue(SYNTHETIC_OWNER_VALUE);
  expect(await page.evaluate(() => Object.keys(window.localStorage))).toEqual([]);

  backend.unavailableRpc = "get_owner_settings_status";
  await page.reload();
  await expect(page.getByText("인터넷 연결이 필요합니다", { exact: true })).toBeVisible();
  await expect(page.getByRole("heading", { name: "필요 정보", exact: true })).toHaveCount(0);
  expect(backend.unexpectedTraffic).toEqual([]);
});
}
