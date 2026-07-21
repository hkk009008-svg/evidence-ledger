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
  await expect(page.getByRole("heading", { name: "재무 공식" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "위험·행동 정책" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "입력 방식" })).toBeVisible();
  await expect(page.getByText("manual_only", { exact: true })).toBeVisible();

  await page.getByRole("button", { name: "아직 모름" }).click();
  await expect(page.getByRole("textbox", { name: "반특 수수료율" })).toBeFocused();
  await expect(page.getByText("활성 정책 103", { exact: true })).toBeVisible();
  expect(backend.calls.filter((call) => call.name === "save_owner_settings_field")[0]?.body).toMatchObject({
    p_command: {
      body: {
        field_code: "linear_rate_regular",
        state: "unknown",
        value: null,
      },
    },
  });

  await page.getByRole("textbox", { name: "반특 수수료율" }).fill("0.2");
  await page.getByRole("button", { name: "저장하고 다음" }).click();
  await expect(page.getByRole("textbox", { name: "정률 수수료율" })).toBeFocused();

  await page.getByRole("textbox", { name: "정률 수수료율" }).fill(SYNTHETIC_OWNER_VALUE);
  await page.getByRole("button", { name: "저장하고 다음" }).click();
  await expect(page.getByText("서버가 다음 필요 정보를 표시하지 않았습니다.")).toBeVisible();
  await expect(page.getByRole("button", { name: "설정 검토" })).toBeEnabled();

  await page.getByRole("button", { name: "설정 검토" }).click();
  await expect(page.getByText(SYNTHETIC_OWNER_VALUE, { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "정책 활성화" }).click();
  const dialog = page.getByRole("dialog", { name: "정책 활성화 확인" });
  await expect(dialog).toBeVisible();
  await expect(dialog).toContainText("활성화 103");
  await expect(dialog).not.toContainText(SYNTHETIC_OWNER_VALUE);
  await dialog.getByRole("button", { name: "활성화 확인" }).click();

  await expect(page.getByText("활성 정책 203", { exact: true })).toBeVisible();
  const history = page.getByRole("region", { name: "변경 이력" });
  await expect(history.getByText("활성화 203", { exact: true })).toBeVisible();
  await expect(history.getByText("활성화 103", { exact: true })).toBeVisible();
  await history.getByRole("button", { name: "활성화 103을 초안으로 복사" }).click();

  await expect(page.getByText("활성 정책 203", { exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: "설정 검토" })).toBeEnabled();
  await expect(page.getByRole("button", { name: "정책 활성화" })).toBeDisabled();
    expect(backend.unexpectedTraffic).toEqual([]);
  });
}
