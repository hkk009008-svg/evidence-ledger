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
  it("renders the server-ordered status board and focuses the next required field without defaults", async () => {
    const api = controller();
    render(<OwnerSettingsPage controller={api} canMutate />);

    expect(screen.getByText("설정을 불러오는 중입니다")).toBeInTheDocument();
    expect(await screen.findByRole("heading", { name: "필요 정보" })).toBeInTheDocument();
    expect(screen.getByText("설정 필요")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "재무 공식" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "위험·행동 정책" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "입력 방식" })).toBeInTheDocument();
    expect(screen.getByText("활성 정책 13")).toBeInTheDocument();
    expect(screen.getByText("초안 7 · 미완료")).toBeInTheDocument();

    const next = screen.getByRole("textbox", { name: "정률 수수료율" });
    expect(next).toHaveValue("");
    await waitFor(() => expect(next).toHaveFocus());
    const user = userEvent.setup();
    await user.type(next, "0.2");
    await user.tab();
    expect(screen.getByRole("button", { name: "저장하고 다음" })).toHaveFocus();
    expect(screen.getByText("계약서 또는 정산 조건에서 확인해 입력하세요.")).toBeInTheDocument();
    expect(screen.getAllByText("KRW").length).toBeGreaterThan(0);
    expect(document.body.textContent).not.toMatch(/두 번째 소유자|승인 일치|사용자 전환|가입|PIN/i);
  });

  it("saves only the selected field, keeps unknown explicit, and makes later a no-op", async () => {
    const first = incompleteView();
    const second = incompleteView();
    second.status.fields = second.status.fields.map((field, index): OwnerSettingField =>
      index === 0
        ? { code: field.code, state: "value", value: canonicalDecimal("0.25"), required_for_activation: true }
        : index === 2 || index === 3
          ? { code: field.code, state: "unanswered", value: null, required_for_activation: true }
        : field,
    );
    second.draft.fields = second.status.fields;
    const api = controller(first);
    vi.mocked(api.saveOwnerSetting)
      .mockResolvedValueOnce(second)
      .mockResolvedValueOnce(second);
    const user = userEvent.setup();
    render(<OwnerSettingsPage controller={api} canMutate />);

    const input = await screen.findByRole("textbox", { name: "정률 수수료율" });
    await user.type(input, "0.25");
    await user.click(screen.getByRole("button", { name: "저장하고 다음" }));
    expect(api.saveOwnerSetting).toHaveBeenNthCalledWith(1, {
      field_code: "linear_rate_regular",
      state: "value",
      value: "0.25",
    });
    const halfSpecial = await screen.findByRole("textbox", { name: "반특 수수료율" });
    expect(halfSpecial).toHaveValue("");
    expect(halfSpecial).toHaveFocus();

    await user.click(screen.getByRole("button", { name: "아직 모름" }));
    expect(api.saveOwnerSetting).toHaveBeenNthCalledWith(2, {
      field_code: "linear_rate_half_special",
      state: "unknown",
      value: null,
    });
    const fullSpecial = await screen.findByRole("textbox", { name: "완특 수수료율" });
    expect(fullSpecial).toHaveValue("");
    expect(fullSpecial).toHaveFocus();

    await user.click(screen.getByRole("button", { name: "나중에" }));
    expect(api.saveOwnerSetting).toHaveBeenCalledTimes(2);
    expect(await screen.findByRole("textbox", { name: "직매입 수수료율" })).toHaveValue("");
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

    const review = await screen.findByRole("button", { name: "설정 검토" });
    expect(review).toBeEnabled();
    await user.click(review);
    expect(api.reviewOwnerSettings).toHaveBeenCalledExactlyOnceWith("설정 검토");
    expect(await screen.findByRole("heading", { name: "활성화 전 검토" })).toBeInTheDocument();
    expect(screen.getAllByText("정률 수수료율").length).toBeGreaterThan(0);
    expect(screen.getAllByText("0.1")).toHaveLength(5);
    expect(screen.getAllByText("선택 세트 예산").length).toBeGreaterThan(0);
    expect(screen.getAllByText("1000 KRW")).toHaveLength(5);

    await user.click(screen.getByRole("button", { name: "정책 활성화" }));
    expect(api.activateOwnerSettings).not.toHaveBeenCalled();
    const dialog = screen.getByRole("dialog", { name: "정책 활성화 확인" });
    expect(dialog).toHaveTextContent(`검토 다이제스트 ${SHA}`);
    expect(dialog).toHaveTextContent("활성 공식 11");
    expect(dialog).toHaveTextContent("활성 위험 정책 12");
    expect(dialog).toHaveTextContent("활성화 13");
    expect(dialog).toHaveTextContent("입력 형식 manual_only");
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
    expect(within(history).getByText("활성화 1")).toBeInTheDocument();
    expect(within(history).getByText("2026-01-02T03:04:05Z")).toBeInTheDocument();
    expect(within(history).getByText("11111111-1111-4111-8111-111111111111")).toBeInTheDocument();
    expect(within(history).getByText("single_owner_v1 · manual_only")).toBeInTheDocument();
    expect(within(history).getByText(/정률 수수료율/)).toBeInTheDocument();
    expect(within(history).queryByText("0.1")).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "활성화 1을 초안으로 복사" }));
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
    expect(await screen.findByRole("button", { name: "저장하고 다음" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "아직 모름" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "설정 검토" })).toBeDisabled();
  });
});
