import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { HsOffersPage } from "./HsOffersPage";
import {
  decimalRateToPercentage,
  commissionEstimateSourceRef,
  percentageToDecimalRate,
  type CommissionEstimate,
} from "./commission-estimate";
import type { SellingWorkspaceModel } from "./SellingDecisionWorkspace";

afterEach(cleanup);

const model: SellingWorkspaceModel = {
  products: [{ product_id: 11, name_ko: "합성 상품" }],
  sellingCase: {
    selling_case_id: 21, selling_case_revision_id: 22, product_id: 11,
    product_name_ko: "합성 상품", title: "합성 판단", sale_price: "100000",
    unit_or_set_cost: "50000", available_units: null,
    promotion_description: null, other_constraints: null,
    decision_deadline: null, source_ref: null, confirmation_reason: "합성 확인",
    latest_link_set_id: null, latest_scenario_set_id: null,
    latest_evaluation_batch_id: null,
  },
  hsOffers: [], scenarioRequirements: [], scenarioRequirementsComplete: true,
  recommendation: null, evidence: [], history: [],
  channelOptions: [{ id: 33, label: "합성 채널" }],
};

const estimate: CommissionEstimate = {
  selling_case_revision_id: 22,
  product_id: 11,
  channel_id: 33,
  commission_model: "정률",
  estimate_rate: "0.25",
  sample_count: 4,
  scope: "product_channel_model",
  source_kind: "excel_import",
  provenance_kind: "workbook_history_mean",
  quote_status: "estimate_not_quote",
};

describe("home-shopping commission estimate", () => {
  it("converts the explicit percent UI unit to the decimal API unit", () => {
    expect(percentageToDecimalRate("25")).toBe("0.25");
    expect(decimalRateToPercentage("0.25")).toBe("25");
    expect(() => percentageToDecimalRate("0.25.0")).toThrow();
    expect(() => percentageToDecimalRate("101")).toThrow();
    expect(commissionEstimateSourceRef(estimate)).toBe(
      "commission-estimate:v1:workbook_history_mean:product_channel_model:4:0.25",
    );
  });

  it("populates only an empty rate and explains its provisional provenance", async () => {
    const user = userEvent.setup();
    const execute = vi.fn();
    render(<HsOffersPage model={model} canMutate actions={{
      execute,
      estimateCommissionRate: vi.fn().mockResolvedValue(estimate),
    }} />);
    await user.click(screen.getByRole("combobox", { name: "채널" }));
    await user.selectOptions(screen.getByRole("combobox", { name: "채널" }), "33");
    await user.selectOptions(screen.getByRole("combobox", { name: "수수료 모델" }), "정률");

    expect(await screen.findByDisplayValue("25")).toBeInTheDocument();
    expect(screen.getByText("엑셀 이력 평균 추정치")).toBeVisible();
    expect(screen.getByText(/상품·채널·모델 4건/)).toBeVisible();
    expect(screen.getByText(/실제 견적이 확인되면 교체/)).toBeVisible();
    expect(screen.getByRole("textbox", { name: "견적 출처" })).toBeDisabled();
    await user.click(screen.getByRole("button", { name: "실제 견적 반영" }));
    expect(screen.getByRole("textbox", { name: "견적 출처" })).toBeEnabled();
    expect(screen.getByText(/실제 견적 수수료율과 출처/)).toBeVisible();
  });

  it("never overwrites an owner edit and suppresses stale estimate responses", async () => {
    const user = userEvent.setup();
    let resolveFirst!: (value: CommissionEstimate) => void;
    const first = new Promise<CommissionEstimate>((resolve) => { resolveFirst = resolve; });
    const estimateCommissionRate = vi.fn()
      .mockReturnValueOnce(first)
      .mockResolvedValueOnce({ ...estimate, commission_model: "반특", estimate_rate: "0.4" });
    render(<HsOffersPage model={model} canMutate actions={{
      execute: vi.fn(), estimateCommissionRate,
    }} />);
    await user.selectOptions(screen.getByRole("combobox", { name: "채널" }), "33");
    await user.selectOptions(screen.getByRole("combobox", { name: "수수료 모델" }), "정률");
    await user.clear(screen.getByRole("textbox", { name: "수수료율 (%)" }));
    await user.type(screen.getByRole("textbox", { name: "수수료율 (%)" }), "31");
    await user.selectOptions(screen.getByRole("combobox", { name: "수수료 모델" }), "반특");
    resolveFirst(estimate);

    expect(await screen.findByText(/상품·채널·모델 4건/)).toBeVisible();
    expect(screen.getByRole("textbox", { name: "수수료율 (%)" })).toHaveValue("31");
  });
});
