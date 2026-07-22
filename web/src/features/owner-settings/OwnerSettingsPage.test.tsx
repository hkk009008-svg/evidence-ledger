import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { decodeOwnerSettingsReadResponse } from "../../api/owner-settings-decoders";
import type { OwnerSettingsView } from "../../app/AppController";
import type {
  OwnerPolicyVersionsPage,
  OwnerSettingField,
  OwnerSettingsDraft,
  OwnerSettingsReadEnvelope,
  OwnerSettingsStatus,
} from "../../domain/owner-settings-wire";
import { canonicalDecimal, positiveId } from "../../domain/primitives";
import {
  ownerPolicyVersions,
  ownerSettingsDraft,
  ownerSettingsStatus,
  SHA,
} from "../../test/synthetic-wire";
import { OwnerSettingsCenter as OwnerSettingsPage, type OwnerSettingsPageController } from "../../app/App";

afterEach(cleanup);

function incompleteView(): OwnerSettingsView {
  const base = decodedView();
  const fields: OwnerSettingField[] = base.status.fields.map((field, index): OwnerSettingField =>
    index === 0
      ? { code: field.code, state: "unanswered", value: null, required_for_activation: true }
      : index === 1
        ? { code: field.code, state: "unknown", value: null, required_for_activation: true }
        : field,
  );
  return {
    status: {
      ...base.status,
      active_formula_version_id: positiveId(11),
      active_risk_policy_id: positiveId(12),
      active_policy_activation_id: positiveId(13),
      active_format_status: "manual_only",
      draft_state: "incomplete",
      review_digest: null,
      activation_ready: false,
      fields,
    },
    draft: {
      ...base.draft,
      draft_state: "incomplete",
      fields,
      review_id: null,
      review_digest: null,
      reviewed_at: null,
    },
    history: base.history,
  };
}

function decodedView(): OwnerSettingsView {
  const status = decodeOwnerSettingsReadResponse("get_owner_settings_status", ownerSettingsStatus) as OwnerSettingsReadEnvelope<OwnerSettingsStatus>;
  const draft = decodeOwnerSettingsReadResponse("get_owner_settings_draft", ownerSettingsDraft, { draft_revision_id: 7 }) as OwnerSettingsReadEnvelope<OwnerSettingsDraft>;
  const history = decodeOwnerSettingsReadResponse("list_owner_policy_versions", ownerPolicyVersions, { limit: 20 }) as OwnerSettingsReadEnvelope<OwnerPolicyVersionsPage>;
  return { status: status.data, draft: draft.data, history: history.data };
}

function reviewedView(): OwnerSettingsView {
  const base = decodedView();
  return {
    status: {
      ...base.status,
      active_formula_version_id: positiveId(11),
      active_risk_policy_id: positiveId(12),
      active_policy_activation_id: positiveId(13),
      active_format_status: "manual_only",
    },
    draft: base.draft,
    history: base.history,
  };
}

function controller(initial: OwnerSettingsView = incompleteView()) {
  const api: OwnerSettingsPageController = {
    loadOwnerSettings: vi.fn().mockResolvedValue(initial),
    saveOwnerSetting: vi.fn().mockResolvedValue(initial),
    reviewOwnerSettings: vi.fn().mockResolvedValue(reviewedView()),
    activateOwnerSettings: vi.fn().mockResolvedValue(reviewedView()),
    restoreOwnerSettings: vi.fn().mockResolvedValue(reviewedView()),
  };
  return api;
}

describe("Korean owner settings center", () => {
  it("renders all ten owner fields together without business defaults", async () => {
    const api = controller();
    const user = userEvent.setup();
    render(<OwnerSettingsPage controller={api} canMutate />);

    expect(screen.getByText("설정을 불러오는 중입니다")).toBeInTheDocument();
    expect(await screen.findByRole("heading", { name: "필요 정보" })).toBeInTheDocument();
    expect(screen.getByText("설정 필요")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "수수료율" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "예산과 위험 한도" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "입력 방식" })).toBeInTheDocument();
    const status = screen.getByRole("region", { name: "설정 상태" });
    expect(within(status).getByText("활성 정책 적용 중")).toBeVisible();
    expect(within(status).getByText("저장된 초안 · 미완료")).toBeVisible();
    const statusDetails = status.querySelector("details.technical-details");
    expect(statusDetails).not.toBeNull();
    expect(statusDetails).not.toHaveAttribute("open");
    expect(within(statusDetails as HTMLElement).getByText("활성 정책 ID 13")).not.toBeVisible();
    expect(within(statusDetails as HTMLElement).getByText("초안 ID 7")).not.toBeVisible();
    await user.click(within(statusDetails as HTMLElement).getByText("기술 정보"));
    expect(within(statusDetails as HTMLElement).getByText("활성 정책 ID 13")).toBeVisible();
    expect(within(statusDetails as HTMLElement).getByText("초안 ID 7")).toBeVisible();

    expect(screen.getAllByRole("textbox")).toHaveLength(10);
    expect(screen.getByRole("textbox", { name: "정률 수수료율" })).toHaveValue("");
    expect(screen.getByRole("textbox", { name: "반특 수수료율" })).toHaveValue("");
    expect(screen.getByRole("textbox", { name: "완특 수수료율" })).toHaveValue("0.1");
    expect(screen.getByRole("checkbox", { name: "반특 수수료율 아직 모름" })).toBeChecked();
    expect(screen.getByRole("button", { name: "초안 저장" })).toBeDisabled();
    expect(screen.getByText("계약서 또는 정산 조건에서 확인해 입력하세요.")).toBeInTheDocument();
    expect(screen.getAllByText("KRW").length).toBeGreaterThan(0);
    expect(document.body.textContent).not.toMatch(/두 번째 소유자|승인 일치|사용자 전환|가입|PIN/i);
  });

  it("saves every dirty row sequentially in server order", async () => {
    const first = incompleteView();
    const second = incompleteView();
    second.status.fields = second.status.fields.map((field, index): OwnerSettingField => index === 0
      ? { code: field.code, state: "value", value: canonicalDecimal("0.25"), required_for_activation: true }
      : field);
    second.draft.fields = second.status.fields;
    const third = incompleteView();
    third.status.fields = third.status.fields.map((field, index): OwnerSettingField => index === 0
      ? { code: field.code, state: "value", value: canonicalDecimal("0.25"), required_for_activation: true }
      : index === 1 ? { code: field.code, state: "value", value: canonicalDecimal("0.2"), required_for_activation: true }
      : field);
    third.draft.fields = third.status.fields;
    const api = controller(first);
    vi.mocked(api.saveOwnerSetting)
      .mockResolvedValueOnce(second)
      .mockResolvedValueOnce(third);
    const user = userEvent.setup();
    render(<OwnerSettingsPage controller={api} canMutate />);

    await user.type(await screen.findByRole("textbox", { name: "정률 수수료율" }), "0.25");
    await user.click(screen.getByRole("checkbox", { name: "반특 수수료율 아직 모름" }));
    await user.type(screen.getByRole("textbox", { name: "반특 수수료율" }), "0.2");
    await user.click(screen.getByRole("button", { name: "초안 저장" }));
    expect(api.saveOwnerSetting).toHaveBeenNthCalledWith(1, {
      field_code: "linear_rate_regular",
      state: "value",
      value: "0.25",
    });
    expect(api.saveOwnerSetting).toHaveBeenNthCalledWith(2, {
      field_code: "linear_rate_half_special",
      state: "value",
      value: "0.2",
    });
    expect(api.saveOwnerSetting).toHaveBeenCalledTimes(2);
    expect(screen.getByText("저장됨", { selector: "#owner-setting-status-linear_rate_regular" })).toBeVisible();
    expect(screen.getByText("저장됨", { selector: "#owner-setting-status-linear_rate_half_special" })).toBeVisible();
  });

  it("stops on the first failed row and preserves the successful and later local rows", async () => {
    const first = incompleteView();
    const afterFirst = incompleteView();
    afterFirst.status.fields = afterFirst.status.fields.map((field, index): OwnerSettingField => index === 0
      ? { code: field.code, state: "value", value: canonicalDecimal("0.25"), required_for_activation: true }
      : field);
    afterFirst.draft.fields = afterFirst.status.fields;
    const api = controller(first);
    vi.mocked(api.saveOwnerSetting).mockResolvedValueOnce(afterFirst).mockRejectedValueOnce(new Error("synthetic failure"));
    const user = userEvent.setup();
    render(<OwnerSettingsPage controller={api} canMutate />);

    await user.type(await screen.findByRole("textbox", { name: "정률 수수료율" }), "0.25");
    await user.click(screen.getByRole("checkbox", { name: "반특 수수료율 아직 모름" }));
    await user.type(screen.getByRole("textbox", { name: "반특 수수료율" }), "0.2");
    await user.clear(screen.getByRole("textbox", { name: "완특 수수료율" }));
    await user.type(screen.getByRole("textbox", { name: "완특 수수료율" }), "0.3");
    await user.click(screen.getByRole("button", { name: "초안 저장" }));

    expect(api.saveOwnerSetting).toHaveBeenCalledTimes(2);
    expect(screen.getByRole("textbox", { name: "정률 수수료율" })).toHaveValue("0.25");
    expect(screen.getByRole("textbox", { name: "완특 수수료율" })).toHaveValue("0.3");
    expect(screen.getByText("저장하지 못함", { selector: "#owner-setting-status-linear_rate_half_special" })).toBeVisible();
    expect(api.reviewOwnerSettings).not.toHaveBeenCalled();
    expect(api.activateOwnerSettings).not.toHaveBeenCalled();
  });

  it("focuses the failed unknown toggle after a partial save", async () => {
    const first = incompleteView();
    first.status.fields = first.status.fields.map((field, index): OwnerSettingField => index === 1
      ? { code: field.code, state: "unanswered", value: null, required_for_activation: true }
      : field);
    first.draft.fields = first.status.fields;
    const afterFirst = incompleteView();
    afterFirst.status.fields = afterFirst.status.fields.map((field, index): OwnerSettingField => index === 0
      ? { code: field.code, state: "value", value: canonicalDecimal("0.25"), required_for_activation: true }
      : index === 1
        ? { code: field.code, state: "unanswered", value: null, required_for_activation: true }
        : field);
    afterFirst.draft.fields = afterFirst.status.fields;
    const api = controller(first);
    vi.mocked(api.saveOwnerSetting).mockResolvedValueOnce(afterFirst).mockRejectedValueOnce(new Error("synthetic failure"));
    const user = userEvent.setup();
    render(<OwnerSettingsPage controller={api} canMutate />);

    await user.type(await screen.findByRole("textbox", { name: "정률 수수료율" }), "0.25");
    const unknownToggle = screen.getByRole("checkbox", {
      name: "반특 수수료율 아직 모름",
    });
    await user.click(unknownToggle);
    await user.click(screen.getByRole("button", { name: "초안 저장" }));

    expect(api.saveOwnerSetting).toHaveBeenCalledTimes(2);
    await waitFor(() => expect(unknownToggle).toHaveFocus());
  });

  it("uses server readiness for review and requires explicit activation confirmation", async () => {
    const complete = incompleteView();
    const completeFields = decodedView().status.fields;
    complete.status.draft_state = "complete";
    complete.status.fields = completeFields;
    complete.draft.draft_state = "complete";
    complete.draft.fields = completeFields;
    const api = controller(complete);
    const user = userEvent.setup();
    render(<OwnerSettingsPage controller={api} canMutate />);

    const review = await screen.findByRole("button", { name: "설정 검토 완료" });
    expect(review).toBeEnabled();
    await user.click(review);
    expect(api.reviewOwnerSettings).toHaveBeenCalledExactlyOnceWith("설정 검토");
    expect(await screen.findByRole("heading", { name: "활성화 전 검토" })).toBeInTheDocument();
    const reviewPanel = screen.getByRole("region", { name: "활성화 전 검토" });
    expect(within(reviewPanel).getByRole("heading", { name: "수수료율" })).toBeInTheDocument();
    expect(within(reviewPanel).getByRole("heading", { name: "예산과 위험 한도" })).toBeInTheDocument();
    expect(within(reviewPanel).getByRole("region", { name: "수수료율" })).toBeInTheDocument();
    expect(within(reviewPanel).getByRole("region", { name: "예산과 위험 한도" })).toBeInTheDocument();
    expect(reviewPanel.querySelectorAll("dl")).toHaveLength(2);
    expect(screen.getAllByText("정률 수수료율").length).toBeGreaterThan(0);
    expect(screen.getAllByText("0.1")).toHaveLength(5);
    expect(screen.getAllByText("선택 세트 예산").length).toBeGreaterThan(0);
    expect(screen.getAllByText("1000 KRW")).toHaveLength(5);

    await user.click(screen.getByRole("button", { name: "정책 활성화" }));
    expect(api.activateOwnerSettings).not.toHaveBeenCalled();
    const dialog = screen.getByRole("dialog", { name: "정책 활성화 확인" });
    expect(dialog).toHaveTextContent("앞으로의 추천에 사용합니다");
    expect(dialog).not.toHaveTextContent(SHA);
    expect(within(dialog).queryByText("0.1")).not.toBeInTheDocument();
    expect(within(dialog).queryByText("1000")).not.toBeInTheDocument();

    await user.click(within(dialog).getByRole("button", { name: "활성화 확인" }));
    expect(api.activateOwnerSettings).toHaveBeenCalledExactlyOnceWith("정책 활성화");
  });

  it("shows immutable history without values and restores only to a new draft", async () => {
    const api = controller(reviewedView());
    const user = userEvent.setup();
    render(<OwnerSettingsPage controller={api} canMutate />);

    await screen.findByRole("heading", { name: "변경 이력" });
    const history = screen.getByRole("region", { name: "변경 이력" });
    const historyItem = within(history).getByRole("listitem");
    expect(within(historyItem).getByRole("heading", { name: "정책 활성화 기록" })).toBeVisible();
    expect(within(historyItem).getByText("2026-01-02T03:04:05Z")).toBeVisible();
    expect(within(historyItem).getByText("한 명의 소유자 확인 · 직접 입력")).toBeVisible();
    expect(within(historyItem).getByText(/정률 수수료율/)).toBeVisible();
    expect(within(historyItem).queryByText("활성화 1", { exact: true })).not.toBeInTheDocument();
    expect(within(historyItem).queryByRole("button", { name: /활성화 1/ })).not.toBeInTheDocument();
    expect(within(historyItem).queryByText("0.1")).not.toBeInTheDocument();

    const historyDetails = historyItem.querySelector("details.technical-details");
    expect(historyDetails).not.toBeNull();
    expect(historyDetails).not.toHaveAttribute("open");
    expect(within(historyDetails as HTMLElement).getByText("정책 활성화 ID 1")).not.toBeVisible();
    expect(within(historyDetails as HTMLElement).getByText("11111111-1111-4111-8111-111111111111")).not.toBeVisible();
    await user.click(within(historyDetails as HTMLElement).getByText("기술 정보"));
    expect(within(historyDetails as HTMLElement).getByText("정책 활성화 ID 1")).toBeVisible();
    expect(within(historyDetails as HTMLElement).getByText("11111111-1111-4111-8111-111111111111")).toBeVisible();

    await user.click(within(historyItem).getByRole("button", { name: "이 설정을 초안으로 복사" }));
    expect(api.restoreOwnerSettings).toHaveBeenCalledExactlyOnceWith(1, "이전 정책 복원");
    expect(await screen.findByRole("heading", { name: "활성화 전 검토" })).toBeInTheDocument();
    expect(api.activateOwnerSettings).not.toHaveBeenCalled();
  });

  it("redacts load errors and disables every mutation when capability is absent", async () => {
    const api = controller();
    vi.mocked(api.loadOwnerSettings).mockRejectedValueOnce(new Error("private-value-should-not-echo"));
    const { rerender } = render(<OwnerSettingsPage controller={api} canMutate />);
    expect(await screen.findByText("소유자 설정을 불러올 수 없습니다")).toBeInTheDocument();
    expect(document.body.textContent).not.toContain("private-value-should-not-echo");

    rerender(<OwnerSettingsPage controller={controller()} canMutate={false} />);
    expect(await screen.findByRole("button", { name: "초안 저장" })).toBeDisabled();
    expect(screen.getAllByRole("checkbox").every((item) => item.hasAttribute("disabled"))).toBe(true);
    expect(screen.getByRole("button", { name: "설정 검토 완료" })).toBeDisabled();
  });
});
