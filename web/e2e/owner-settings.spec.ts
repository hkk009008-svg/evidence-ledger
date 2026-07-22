import { expect, test } from "@playwright/test";

import {
  SYNTHETIC_OWNER_VALUE,
  SyntheticOwnerBackend,
} from "../playwright.config";

if (process.env.VITEST === "true") {
  const { expect: unitExpect, test: unitTest } = await import("vitest");
  unitTest("keeps this browser contract isolated under the unit-test runner", () => {
    unitExpect(process.env.VITEST).toBe("true");
  });
} else {
  test("one owner session completes the server-owned draft without disturbing the active policy", async ({ page }) => {
  const backend = new SyntheticOwnerBackend();
  await backend.install(page);
  await page.goto("/");

  await expect(page.getByRole("heading", { name: "필요 정보", exact: true })).toBeVisible();
  await expect(page.getByText("설정 필요", { exact: true })).toBeVisible();
  await expect(page.getByText("활성 정책 103", { exact: true })).toBeVisible();
  await expect(page.getByRole("heading", { name: "수수료율" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "예산과 위험 한도" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "입력 방식" })).toBeVisible();
  await expect(page.getByText("직접 입력", { exact: true })).toBeVisible();
  await expect(page.getByRole("textbox")).toHaveCount(10);

  await page.getByRole("textbox", { name: "정률 수수료율" }).fill(SYNTHETIC_OWNER_VALUE);
  await page.getByRole("checkbox", {
    name: "반특 수수료율 아직 모름",
    exact: true,
  }).check();
  await page.getByRole("button", { name: "초안 저장" }).click();
  await expect.poll(
    () => backend.calls.filter((call) => call.name === "save_owner_settings_field"),
  ).toHaveLength(2);
  const firstSaveCalls = backend.calls.filter((call) => call.name === "save_owner_settings_field");
  expect(firstSaveCalls).toHaveLength(2);
  expect(firstSaveCalls[0]?.body).toMatchObject({
    p_command: {
      body: {
        field_code: "linear_rate_regular",
        state: "value",
        value: SYNTHETIC_OWNER_VALUE,
      },
    },
  });
  expect(firstSaveCalls[1]?.body).toMatchObject({ p_command: { body: { field_code: "linear_rate_half_special", state: "unknown", value: null } } });

  await page.getByRole("checkbox", {
    name: "반특 수수료율 아직 모름",
    exact: true,
  }).uncheck();
  await page.getByRole("textbox", { name: "반특 수수료율", exact: true }).fill("0.2");
  await page.getByRole("button", { name: "초안 저장" }).click();
  await expect(page.getByRole("button", { name: "설정 검토 완료" })).toBeEnabled();

  await page.getByRole("button", { name: "설정 검토 완료" }).click();
  await expect(page.getByText(SYNTHETIC_OWNER_VALUE, { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "정책 활성화" }).click();
  const dialog = page.getByRole("dialog", { name: "정책 활성화 확인" });
  await expect(dialog).toBeVisible();
  await expect(dialog).toContainText("앞으로의 추천에 사용합니다");
  await expect(dialog).not.toContainText(SYNTHETIC_OWNER_VALUE);
  await dialog.getByRole("button", { name: "활성화 확인" }).click();

  await expect(page.getByText("활성 정책 203", { exact: true })).toBeVisible();
  const history = page.getByRole("region", { name: "변경 이력" });
  await expect(history.getByText("활성화 203", { exact: true })).toBeVisible();
  await expect(history.getByText("활성화 103", { exact: true })).toBeVisible();
  await history.getByRole("button", { name: "활성화 103을 초안으로 복사" }).click();

  await expect(page.getByText("활성 정책 203", { exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: "설정 검토 완료" })).toBeEnabled();
  await expect(page.getByRole("button", { name: "정책 활성화" })).toBeDisabled();
    expect(backend.unexpectedTraffic).toEqual([]);
  });
}
