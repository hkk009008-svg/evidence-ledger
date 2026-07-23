import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { useState } from "react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { DecisionWorkspaceCenter, ReadyWorkspaceSwitcher, type SellingWorkspaceController } from "../../app/App";
import { AppController } from "../../app/AppController";
import { AmbiguousCommandError } from "../recovery/command-runner";
import { SellingDecisionWorkspace, type SellingWorkspaceModel } from "./SellingDecisionWorkspace";

afterEach(cleanup);

const model: SellingWorkspaceModel = {
  products: [{ product_id: 11, name_ko: "합성 상품" }],
  sellingCase: { selling_case_id: 21, selling_case_revision_id: 22, product_id: 11, product_name_ko: "합성 상품", title: "합성 판매 판단", sale_price: "100000", unit_or_set_cost: "50000", available_units: 10, promotion_description: "합성 프로모션", other_constraints: "합성 제약", decision_deadline: "2030-01-01T00:00:00Z", source_ref: "합성 출처", confirmation_reason: "합성 확인", latest_link_set_id: 71, latest_scenario_set_id: 72, latest_evaluation_batch_id: 81 },
  hsOffers: [{ hs_offer_id: 31, hs_offer_revision_id: 32, channel_id: 33, proposed_start: "2030-01-02T10:00:00Z", proposed_end: "2030-01-02T11:00:00Z", quote_expiry: "2030-01-01", commission_model: "정률", commission_rate: "0.2", fixed_fee: "1000", settlement_days: 30, returns_terms: "합성 반품 조건", cancellation_terms: "합성 취소 조건", make_good_terms: "합성 보상 조건", inventory_terms: "합성 재고 조건", source_ref: "synthetic://hs-offer", state: "confirmed" }],
  scenarioRequirements: [{ candidate_ref: "synthetic-ppl", hs_offer_revision_id: 32, ppl_offer_revision_id: 42, ppl_mode: "ppl", rules: [{ formula_rule_id: 91, metric_code: "sales", unit_code: "krw", input_allowed: true, blocked_reason_code: null }] }, { candidate_ref: "synthetic-no-ppl", hs_offer_revision_id: 32, ppl_offer_revision_id: null, ppl_mode: "no_ppl", rules: [{ formula_rule_id: 91, metric_code: "sales", unit_code: "krw", input_allowed: true, blocked_reason_code: null }] }],
  scenarioRequirementsComplete: true,
  recommendation: { evaluation_batch_id: 81, selling_case_id: 21, selling_case_revision_id: 22, formula_version_id: 91, risk_policy_id: 92, policy_activation_id: 93, decision_cutoff_at: "2030-01-01T00:00:00Z", snapshot_at: "2030-01-01T00:00:01Z", snapshot_sha256: "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", snapshot_hash_contract: "pg-jsonb-text-v1", stale: false, winner: { package_evaluation_id: 101, rank: 1, hs_offer_revision_id: 32, ppl_offer_revision_id: null, ppl_mode: "no_ppl", manual_policy_action: "BUY" }, items: [{ package_evaluation_id: 101, rank: 1, hs_offer_revision_id: 32, ppl_offer_revision_id: null, ppl_mode: "no_ppl", hs_channel_id: 33, hs_start: "2030-01-02T10:00:00Z", hs_end: "2030-01-02T11:00:00Z", ppl_channel_id: null, ppl_program_id: null, ppl_start: null, ppl_end: null, ppl_timing_hours: null, hs_commission_amount: "200", hs_fixed_fee: "1000", ppl_all_in_cost: "0", manual_policy_action: "BUY", total_committed_cost: "1000", downside_contribution: "2200", base_contribution: "2500", upside_contribution: "2800", downside_profit: "1200", base_profit: "1500", upside_profit: "1800", required_contribution_to_break_even: "1000", scenario_based_quote_ceiling: "2000", reason_codes: ["no_ppl_baseline"], missing_fields: [], evidence_grade: "owner_confirmed", tie_break: { action_precedence: 1, base_profit: "1500", downside_profit: "1200", total_committed_cost: "1000", hs_start: "2030-01-02T10:00:00Z", hs_offer_revision_id: 32, ppl_offer_revision_id_or_zero: 0 } }, { package_evaluation_id: 102, rank: 2, hs_offer_revision_id: 32, ppl_offer_revision_id: 42, ppl_mode: "ppl", hs_channel_id: 33, hs_start: "2030-01-02T10:00:00Z", hs_end: "2030-01-02T11:00:00Z", ppl_channel_id: 51, ppl_program_id: 61, ppl_start: "2030-01-01T10:00:00Z", ppl_end: "2030-01-01T10:01:00Z", ppl_timing_hours: "24", hs_commission_amount: "200", hs_fixed_fee: "1000", ppl_all_in_cost: "5000", manual_policy_action: "TEST", total_committed_cost: "6000", downside_contribution: "6900", base_contribution: "7400", upside_contribution: "8000", downside_profit: "900", base_profit: "1400", upside_profit: "2000", required_contribution_to_break_even: "1100", scenario_based_quote_ceiling: "1900", reason_codes: [], missing_fields: [], evidence_grade: "verified_source", tie_break: { action_precedence: 3, base_profit: "1400", downside_profit: "900", total_committed_cost: "6000", hs_start: "2030-01-02T10:00:00Z", hs_offer_revision_id: 32, ppl_offer_revision_id_or_zero: 42 } }] },
  evidence: [{ evaluation_batch_id: 81, package_evaluation_id: 101, section: "ranking", snapshot_at: "2030-01-01T00:00:01Z", evidence_item_id: 111, fact_key: "synthetic.fact", display_value: "합성 근거", entity_kind: "selling_case", entity_id: 21, revision_id: 22, source_ref: "합성 출처", evidence_id: 211, disposition: "included", reason_code: null, cutoff_at: "2030-01-01T00:00:00Z", evidence_grade: "owner_confirmed" }],
  history: [{ history_key: "evaluation:121:81:82:80", history_item_id: 121, kind: "evaluation", entity_id: 81, revision_id: 82, supersedes_revision_id: 80, state: "sealed", reason: "합성 봉인", actor_id: "11111111-1111-4111-8111-111111111111", recorded_at: "2030-01-01T00:00:00Z" }],
  channelOptions: [{ id: 33, label: "합성 홈쇼핑 채널" }],
  programOptions: [{ id: 61, label: "합성 PPL 프로그램" }],
  pplDraftContext: { choiceSets: [{ choiceSetId: 41, choiceSetRevisionId: 43, vendorName: "합성 공급사" }, { choiceSetId: 44, choiceSetRevisionId: 45, vendorName: "두 번째 합성 공급사" }], channelOptions: [{ id: 51, label: "합성 PPL 채널" }] },
  formulaVersionId: 91,
};

function directCommandHarness() {
  const commandRunner = { clearMemory: vi.fn(), pending: vi.fn().mockReturnValue(null), recover: vi.fn(), retryConfirmedAbsent: vi.fn(), retireConfirmedAbsent: vi.fn(), execute: vi.fn() };
  const controller = new AppController({
    auth: { getSession: vi.fn().mockResolvedValue({ data: { session: { user: { id: "11111111-1111-4111-8111-111111111111" } } }, error: null }), signInWithPassword: vi.fn(), signOut: vi.fn(), onAuthStateChange: () => ({ data: { subscription: { unsubscribe: vi.fn() } } }) },
    sensitiveState: { clearAll: vi.fn() }, commandRunner,
    ppl: { capabilities: vi.fn().mockResolvedValue({ schema_version: 1, data: { member_state: "owner", feature_status: "active", can_mutate: true, initial_format_status: "manual_only" }, warnings: [] }) },
    selling: { capabilities: vi.fn().mockResolvedValue({ schema_version: 1, data: { member_state: "owner", feature_status: "active", can_mutate: true, owner_ruling_required: false }, warnings: [] }) },
    owner: { status: vi.fn().mockResolvedValue({ schema_version: 1, data: { member_state: "owner", can_mutate: true }, warnings: [] }) }, isOnline: () => true,
  });
  return { controller, commandRunner };
}

describe("SellingDecisionWorkspace", () => {
  it("keeps the owner workspace as the lazy default until explicit decision navigation", async () => {
    const decisionRender = vi.fn();
    function DecisionProbe() { decisionRender(); return <p>판매 판단 내용</p>; }
    const user = userEvent.setup();
    render(<ReadyWorkspaceSwitcher owner={<p>필요 정보 내용</p>} decision={() => <DecisionProbe />} />);
    expect(screen.getByText("필요 정보 내용")).toBeInTheDocument();
    expect(screen.queryByText("판매 판단 내용")).not.toBeInTheDocument();
    expect(decisionRender).not.toHaveBeenCalled();
    await user.click(screen.getByRole("button", { name: "판매 판단" }));
    expect(screen.getByText("판매 판단 내용")).toBeInTheDocument();
    expect(decisionRender).toHaveBeenCalledOnce();
  });

  it("keeps a visited decision workspace mounted across owner workspace toggles", async () => {
    function StatefulDecision() { const [value, setValue] = useState(""); return <label>임시 판단 메모<input value={value} onChange={(event) => setValue(event.currentTarget.value)} /></label>; }
    const user = userEvent.setup();
    render(<ReadyWorkspaceSwitcher owner={<p>필요 정보 내용</p>} decision={() => <StatefulDecision />} />);
    await user.click(screen.getByRole("button", { name: "판매 판단" }));
    await user.type(screen.getByLabelText("임시 판단 메모"), "보존");
    await user.click(screen.getByRole("button", { name: "필요 정보" }));
    expect(screen.getByLabelText("임시 판단 메모")).not.toBeVisible();
    await user.click(screen.getByRole("button", { name: "근거·이력" }));
    expect(screen.getByLabelText("임시 판단 메모")).toHaveValue("보존");
    await user.click(screen.getByRole("button", { name: "판매 판단" }));
    expect(screen.getByLabelText("임시 판단 메모")).toHaveValue("보존");
  });

  it("keeps the product-first four-step order and renders server order exactly", async () => {
    const user = userEvent.setup();
    render(<SellingDecisionWorkspace state={{ kind: "ready", model }} canMutate actions={{ execute: vi.fn() }} />);
    expect(screen.getAllByRole("navigation")[0]).toHaveTextContent("1. 상품");
    await user.click(screen.getByRole("button", { name: "4. 추천" }));
    expect(screen.getByRole("heading", { name: "서버 봉인 추천" })).toBeInTheDocument();
    const technicalWinner = screen.getByLabelText("서버 우승 후보");
    expect(technicalWinner).toHaveTextContent("홈쇼핑 #32 · PPL 없음 · 진행 권고");
    expect(technicalWinner).not.toBeVisible();
    const rows = screen.getAllByRole("row");
    expect(rows[1]).toHaveTextContent("1");
    expect(rows[1]).toHaveTextContent("PPL 없음");
    expect(rows[2]).toHaveTextContent("2");
    expect(screen.getByRole("region", { name: "계산 결과" })).toBeInTheDocument();
    expect(screen.getByRole("region", { name: "불확실성" })).toBeInTheDocument();
    expect(screen.getByRole("region", { name: "소유자 결정" })).toBeInTheDocument();
  });

  it("switches between workflow and evidence without reloading or losing the selected case draft", async () => {
    const actions = { execute: vi.fn() };
    const user = userEvent.setup();
    const view = render(<SellingDecisionWorkspace surface="workflow" state={{ kind: "ready", model }} canMutate actions={actions} />);
    expect(screen.queryByRole("region", { name: "증거" })).not.toBeInTheDocument();
    await user.clear(screen.getByLabelText("판단 제목"));
    await user.type(screen.getByLabelText("판단 제목"), "화면 전환 중인 판단");

    view.rerender(<SellingDecisionWorkspace surface="evidence" state={{ kind: "ready", model }} canMutate actions={actions} />);
    expect(screen.getByRole("region", { name: "증거" })).toBeInTheDocument();
    expect(screen.getByRole("region", { name: "변경 이력" })).toBeInTheDocument();
    expect(screen.queryByRole("navigation", { name: "판매 판단 단계" })).not.toBeInTheDocument();

    view.rerender(<SellingDecisionWorkspace surface="workflow" state={{ kind: "ready", model }} canMutate actions={actions} />);
    expect(screen.getByLabelText("판단 제목")).toHaveValue("화면 전환 중인 판단");
  });

  it("contains owner-entered history reasons inside technical disclosure", async () => {
    const privateReason = "비공개-수치-777777";
    const user = userEvent.setup();
    render(<SellingDecisionWorkspace surface="evidence" state={{ kind: "ready", model: { ...model, history: [{ ...model.history[0]!, reason: privateReason }] } }} canMutate={false} actions={{ execute: vi.fn() }} />);
    const historyItem = within(screen.getByRole("region", { name: "변경 이력" })).getByRole("listitem");
    expect(within(historyItem).getByText("사유 기록됨")).toBeVisible();
    const privateReasonText = within(historyItem).getByText(privateReason);
    expect(privateReasonText).not.toBeVisible();
    await user.click(within(historyItem).getByText("기술 정보"));
    expect(privateReasonText).toBeVisible();
  });

  it("leads a complete sealed winner with a resolved Korean home-shopping answer", async () => {
    const user = userEvent.setup();
    render(<SellingDecisionWorkspace surface="workflow" state={{ kind: "ready", model }} canMutate={false} actions={{ execute: vi.fn() }} />);
    await user.click(screen.getByRole("button", { name: "4. 추천" }));
    const answer = screen.getByRole("region", { name: "추천 요약" });
    expect(answer).toHaveTextContent("추천: 합성 홈쇼핑 채널");
    expect(answer).toHaveTextContent("2030년 1월 2일 오후 7:00~2030년 1월 2일 오후 8:00");
    expect(answer).toHaveTextContent("PPL 없음");
    expect(answer).toHaveTextContent("진행 권고");
    expect(answer).toHaveTextContent("정률 20% · 고정비 ₩1,000");
    expect(answer).toHaveTextContent("하방 이익 ₩1,200 · 기준 이익 ₩1,500 · 총 약정 비용 ₩1,000");
    expect(answer).toHaveTextContent("정산 30일");
  });

  it("leads a complete PPL winner with both complete booking windows", async () => {
    const user = userEvent.setup();
    const pplItem = model.recommendation!.items[1]!;
    const pplRecommendation = {
      ...model.recommendation!,
      winner: {
        package_evaluation_id: pplItem.package_evaluation_id,
        rank: pplItem.rank,
        hs_offer_revision_id: pplItem.hs_offer_revision_id,
        ppl_offer_revision_id: pplItem.ppl_offer_revision_id,
        ppl_mode: pplItem.ppl_mode,
        manual_policy_action: "TEST" as const,
      },
    };
    render(<SellingDecisionWorkspace surface="workflow" state={{ kind: "ready", model: { ...model, recommendation: pplRecommendation } }} canMutate={false} actions={{ execute: vi.fn() }} />);
    await user.click(screen.getByRole("button", { name: "4. 추천" }));
    const answer = screen.getByRole("region", { name: "추천 요약" });
    expect(answer).toHaveTextContent("2030년 1월 2일 오후 7:00~2030년 1월 2일 오후 8:00 홈쇼핑");
    expect(answer).toHaveTextContent("PPL 합성 PPL 프로그램 · 합성 PPL 채널 · 2030년 1월 1일 오후 7:00~2030년 1월 1일 오후 7:01");
  });

  it("leads an unsealed recommendation page with a neutral information-needed answer", async () => {
    const user = userEvent.setup();
    render(<SellingDecisionWorkspace surface="workflow" state={{ kind: "ready", model: { ...model, recommendation: null } }} canMutate={false} actions={{ execute: vi.fn() }} />);
    await user.click(screen.getByRole("button", { name: "4. 추천" }));
    const answer = screen.getByRole("region", { name: "추천 요약" });
    const scenario = screen.getByRole("region", { name: "시나리오 입력" });
    expect(answer).toHaveTextContent("추천을 완성할 정보가 없습니다");
    expect(answer.compareDocumentPosition(scenario) & Node.DOCUMENT_POSITION_FOLLOWING).not.toBe(0);
  });

  it("fails closed when a sealed winner cannot resolve a complete confirmed offer", async () => {
    const user = userEvent.setup();
    const incompleteOffer = { ...model.hsOffers[0]!, quote_expiry: null };
    render(<SellingDecisionWorkspace surface="workflow" state={{ kind: "ready", model: { ...model, hsOffers: [incompleteOffer] } }} canMutate actions={{ execute: vi.fn() }} />);
    await user.click(screen.getByRole("button", { name: "4. 추천" }));
    expect(screen.getByRole("region", { name: "추천 요약" })).toHaveTextContent("추천을 완성할 정보가 없습니다");
    expect(screen.queryByRole("button", { name: "선택 의향 확인" })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "공동 평가 봉인" })).toBeInTheDocument();
  });

  it.each([
    ["blank start", { proposed_start: "   " }, {}],
    ["blank end", { proposed_end: "" }, {}],
    ["blank commission model", { commission_model: " " }, {}],
    ["missing rate for a rate offer", { commission_rate: null }, {}],
    ["missing fixed fee for a fixed offer", { commission_model: "정액", commission_rate: null, fixed_fee: null }, {}],
    ["missing downside profit", {}, { downside_profit: null }],
    ["missing base profit", {}, { base_profit: null }],
    ["missing total cost", {}, { total_committed_cost: null }],
    ["missing HS commission economics", {}, { hs_commission_amount: null }],
    ["missing no-PPL economics", {}, { ppl_all_in_cost: null }],
  ])("keeps the recommendation neutral for incomplete booking economics: %s", async (_label, offerPatch, itemPatch) => {
    const user = userEvent.setup();
    const recommendation = {
      ...model.recommendation!,
      items: model.recommendation!.items.map((item, index) => index === 0 ? { ...item, ...itemPatch } : item),
    };
    render(<SellingDecisionWorkspace surface="workflow" state={{ kind: "ready", model: { ...model, hsOffers: [{ ...model.hsOffers[0]!, ...offerPatch }], recommendation } }} canMutate actions={{ execute: vi.fn() }} />);
    await user.click(screen.getByRole("button", { name: "4. 추천" }));
    expect(screen.getByRole("region", { name: "추천 요약" })).toHaveTextContent("추천을 완성할 정보가 없습니다");
    expect(screen.queryByRole("button", { name: "선택 의향 확인" })).not.toBeInTheDocument();
  });

  it.each([
    ["no-PPL winner carrying a PPL revision", 0, { ppl_offer_revision_id: 42 }, { ppl_offer_revision_id: 42 }],
    ["no-PPL winner carrying PPL identity fields", 0, { ppl_program_id: 61, ppl_channel_id: 51, ppl_start: "2030-01-01T10:00:00Z", ppl_end: "2030-01-01T10:01:00Z" }, {}],
    ["PPL winner missing its offer revision", 1, { ppl_offer_revision_id: null }, { ppl_offer_revision_id: null }],
  ])("keeps inconsistent winner identity neutral: %s", async (_label, itemIndex, itemPatch, winnerPatch) => {
    const user = userEvent.setup();
    const selected = { ...model.recommendation!.items[itemIndex]!, ...itemPatch };
    const recommendation = {
      ...model.recommendation!,
      winner: {
        package_evaluation_id: selected.package_evaluation_id,
        rank: selected.rank,
        hs_offer_revision_id: selected.hs_offer_revision_id,
        ppl_offer_revision_id: selected.ppl_offer_revision_id,
        ppl_mode: selected.ppl_mode,
        manual_policy_action: selected.manual_policy_action === "TEST" ? "TEST" as const : "BUY" as const,
        ...winnerPatch,
      },
      items: model.recommendation!.items.map((item, index) => index === itemIndex ? selected : item),
    };
    render(<SellingDecisionWorkspace surface="workflow" state={{ kind: "ready", model: { ...model, recommendation } }} canMutate actions={{ execute: vi.fn() }} />);
    await user.click(screen.getByRole("button", { name: "4. 추천" }));
    expect(screen.getByRole("region", { name: "추천 요약" })).toHaveTextContent("추천을 완성할 정보가 없습니다");
    expect(screen.queryByRole("button", { name: "선택 의향 확인" })).not.toBeInTheDocument();
  });

  it("does not mark a confirmed home-shopping card complete when a required term is blank", async () => {
    const user = userEvent.setup();
    const blankTermsOffer = { ...model.hsOffers[0]!, returns_terms: "   " };
    render(<SellingDecisionWorkspace surface="workflow" state={{ kind: "ready", model: { ...model, hsOffers: [blankTermsOffer] } }} canMutate={false} actions={{ execute: vi.fn() }} />);
    await user.click(screen.getByRole("button", { name: "2. 홈쇼핑 제안" }));
    const table = screen.getByRole("table", { name: "홈쇼핑 제안 목록" });
    const statusCell = within(table).getByText("정보 필요").closest("td");
    expect(statusCell).not.toBeNull();
    expect(within(statusCell!).queryByText("조건 확인됨")).not.toBeInTheDocument();
  });

  it.each([
    ["blank start", { proposed_start: " " }],
    ["blank end", { proposed_end: "" }],
    ["blank commission model", { commission_model: " " }],
    ["missing rate", { commission_rate: null }],
    ["missing fixed fee", { commission_model: "정액", commission_rate: null, fixed_fee: null }],
  ])("does not mark incomplete home-shopping economics complete: %s", async (_label, offerPatch) => {
    const user = userEvent.setup();
    render(<SellingDecisionWorkspace surface="workflow" state={{ kind: "ready", model: { ...model, hsOffers: [{ ...model.hsOffers[0]!, ...offerPatch }] } }} canMutate={false} actions={{ execute: vi.fn() }} />);
    await user.click(screen.getByRole("button", { name: "2. 홈쇼핑 제안" }));
    const statusCell = screen.getByRole("table", { name: "홈쇼핑 제안 목록" }).querySelector<HTMLElement>('td[data-label="상태"]');
    expect(statusCell).not.toBeNull();
    expect(within(statusCell!).getByText("정보 필요")).toBeVisible();
    expect(within(statusCell!).queryByText("조건 확인됨")).not.toBeInTheDocument();
  });

  it("renders a blank home-shopping window as information needed on the PPL page", async () => {
    const user = userEvent.setup();
    render(<SellingDecisionWorkspace surface="workflow" state={{ kind: "ready", model: { ...model, hsOffers: [{ ...model.hsOffers[0]!, proposed_start: " " }] } }} canMutate={false} actions={{ execute: vi.fn() }} />);
    await user.click(screen.getByRole("button", { name: "3. PPL 선택지" }));
    expect(screen.getByRole("heading", { name: "합성 홈쇼핑 채널 · 시간 정보 필요" })).toBeVisible();
    expect(screen.getByLabelText("연결할 홈쇼핑 제안")).toHaveTextContent("합성 홈쇼핑 채널 · 시간 정보 필요");
  });

  it("keeps raw selling identifiers inside technical disclosures", async () => {
    const user = userEvent.setup();
    render(<SellingDecisionWorkspace surface="workflow" state={{ kind: "ready", model }} canMutate={false} actions={{ execute: vi.fn() }} />);
    await user.click(screen.getByRole("button", { name: "3. PPL 선택지" }));
    const pplPage = screen.getByRole("region", { name: "PPL 선택지" });
    expect(within(pplPage).getByRole("heading", { name: /합성 홈쇼핑 채널/ })).toBeVisible();
    expect(within(pplPage).getByLabelText("연결할 홈쇼핑 제안")).not.toHaveTextContent("#32");
    expect(within(pplPage).getByText("서버 확인 PPL 후보 있음")).toBeVisible();
    const pplTechnical = within(pplPage).getByText("후보 기술 정보").closest("details");
    expect(pplTechnical).not.toBeNull();
    expect(pplTechnical).toHaveTextContent("홈쇼핑 제안 #32");
    expect(pplTechnical).toHaveTextContent("PPL 제안 #42");

    await user.click(screen.getByRole("button", { name: "4. 추천" }));
    const ranking = screen.getByRole("table", { name: "서버 순위" });
    expect(ranking).not.toHaveTextContent("#32");
    expect(ranking).toHaveTextContent("합성 홈쇼핑 채널");

    const view = screen.getByRole("region", { name: "서버 봉인 추천" });
    const recommendationTechnical = within(view).getByText("기술 정보").closest("details");
    expect(recommendationTechnical).not.toBeNull();
    expect(recommendationTechnical).not.toHaveAttribute("open");
    const recommendationRawIds = within(recommendationTechnical!).getAllByText(/홈쇼핑 제안 #32/);
    expect(recommendationRawIds).not.toHaveLength(0);
    recommendationRawIds.forEach((rawId) => expect(rawId).not.toBeVisible());
  });

  it("keeps raw scenario identities inside technical disclosures", async () => {
    const user = userEvent.setup();
    render(<SellingDecisionWorkspace surface="workflow" state={{ kind: "ready", model: { ...model, recommendation: null } }} canMutate={false} actions={{ execute: vi.fn() }} />);
    await user.click(screen.getByRole("button", { name: "4. 추천" }));
    const scenario = screen.getByRole("region", { name: "시나리오 입력" });
    expect(within(scenario).getByRole("group", { name: /시나리오 1 · 합성 홈쇼핑 채널.*PPL 포함.*매출/ })).toBeVisible();
    expect(within(scenario).getByRole("textbox", { name: /시나리오 1.*하방 값/ })).toBeVisible();
    expect(within(scenario).queryByRole("textbox", { name: /synthetic-ppl|91|sales/ })).not.toBeInTheDocument();
    const technical = within(scenario).getAllByText("시나리오 기술 정보")[0]!.closest("details");
    expect(technical).not.toBeNull();
    expect(technical).not.toHaveAttribute("open");
    expect(within(technical!).getByText(/후보 synthetic-ppl · 수식 규칙 #91 · 지표 sales/)).not.toBeVisible();
  });

  it("rebinds every product form field to the exactly selected selling-case revision", async () => {
    const secondCase = { ...model.sellingCase!, selling_case_id: 23, selling_case_revision_id: 24, title: "두 번째 판매 판단", sale_price: "200000", unit_or_set_cost: "70000", available_units: 4, promotion_description: "두 번째 프로모션", other_constraints: "두 번째 제약", decision_deadline: "2030-02-01T00:00:00Z", source_ref: "두 번째 출처", confirmation_reason: "두 번째 확인" };
    const actions = { execute: vi.fn() };
    const firstModel = { ...model, sellingCases: [model.sellingCase!, secondCase] };
    const view = render(<SellingDecisionWorkspace state={{ kind: "ready", model: firstModel }} canMutate actions={actions} />);
    const user = userEvent.setup();
    await user.clear(screen.getByLabelText("판단 제목"));
    await user.type(screen.getByLabelText("판단 제목"), "저장 전 임시 수정");
    view.rerender(<SellingDecisionWorkspace state={{ kind: "ready", model: { ...firstModel, sellingCase: secondCase } }} canMutate actions={actions} />);
    expect(screen.getByLabelText("기존 판매 판단")).toHaveValue("24");
    expect(screen.getByLabelText("판단 제목")).toHaveValue("두 번째 판매 판단");
    expect(screen.getByLabelText("판매가")).toHaveValue("200000");
    expect(screen.getByLabelText("원가")).toHaveValue("70000");
    expect(screen.getByLabelText("판매 가능 수량")).toHaveValue(4);
    expect(screen.getByLabelText("프로모션")).toHaveValue("두 번째 프로모션");
    expect(screen.getByLabelText("소유자 제약")).toHaveValue("두 번째 제약");
    expect(screen.getByLabelText("판단 기한 UTC")).toHaveValue("2030-02-01T00:00:00Z");
    expect(screen.getByLabelText("출처 참조")).toHaveValue("두 번째 출처");
    expect(screen.getByLabelText("소유자 확인 사유")).toHaveValue("두 번째 확인");
  });

  it("renders complete sealed recommendation and evidence identities", async () => {
    const user = userEvent.setup();
    const view = render(<SellingDecisionWorkspace surface="workflow" state={{ kind: "ready", model }} canMutate={false} actions={{ execute: vi.fn() }} />);
    await user.click(screen.getByRole("button", { name: "4. 추천" }));
    expect(screen.getByLabelText("봉인 메타데이터")).toHaveTextContent("평가 배치 #81");
    expect(screen.getByLabelText("봉인 메타데이터")).toHaveTextContent("정책 활성화 #93");
    expect(screen.getByLabelText("평가 #102 전체 결과")).toHaveTextContent("PPL 프로그램 #61");
    expect(screen.getByLabelText("평가 #102 전체 결과")).toHaveTextContent("기준 기여 ₩7,400");
    expect(screen.getByLabelText("평가 #102 전체 결과")).toHaveTextContent("동률 기준 행동 순서 3");
    view.rerender(<SellingDecisionWorkspace surface="evidence" state={{ kind: "ready", model }} canMutate={false} actions={{ execute: vi.fn() }} />);
    const evidenceItem = screen.getByRole("listitem", { name: "소유자 확인 증거" });
    expect(evidenceItem.getAttribute("aria-label")).not.toContain("111");
    const evidenceTechnical = within(evidenceItem).getByText("기술 정보").closest("details");
    expect(evidenceTechnical).not.toBeNull();
    expect(evidenceTechnical).not.toHaveAttribute("open");
    expect(within(evidenceTechnical!).getByText(/증거 항목 #111/)).not.toBeVisible();
    expect(evidenceItem).toHaveTextContent("평가 배치 #81");
    expect(evidenceItem).toHaveTextContent("selling_case #21 · 리비전 #22");
    expect(evidenceItem).toHaveTextContent("합성 출처");
  });

  it("routes sealing through the package command and shows no optimistic winner", async () => {
    const execute = vi.fn().mockResolvedValue(undefined);
    render(<SellingDecisionWorkspace state={{ kind: "ready", model: { ...model, recommendation: null } }} canMutate actions={{ execute }} />);
    fireEvent.click(screen.getByRole("button", { name: "4. 추천" }));
    expect(screen.getByText("봉인된 추천이 없습니다")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "공동 평가 봉인" }));
    expect(execute).toHaveBeenCalledWith("seal_selling_package_evaluation", expect.any(Function));
    expect(screen.getByText("봉인된 추천이 없습니다")).toBeInTheDocument();
  });

  it("maps product, HS and PPL owner input through the existing runner boundary", async () => {
    let pplReceipt = 401;
    const execute = vi.fn().mockImplementation(async (operation: string) => operation === "record_ppl_offer_revision" ? {
      schema_version: 1,
      request_id: "11111111-1111-4111-8111-111111111111",
      replayed: false,
      data: { choice_set_id: 44, option_id: pplReceipt, offer_revision_id: ++pplReceipt, revision_no: 1, state: "confirmed", deliverable_ids: [{ client_ref: "deliverable", deliverable_id: 500 + pplReceipt }], constraint_fact_ids: [601] },
      warnings: [],
    } : undefined);
    const user = userEvent.setup();
    const productView = render(<SellingDecisionWorkspace state={{ kind: "ready", model: { ...model, sellingCase: null, hsOffers: [], pplDraftContext: null } }} canMutate actions={{ execute }} />);

    await user.selectOptions(screen.getByLabelText("판매 상품"), "11");
    await user.type(screen.getByLabelText("판매 판단 키"), "synthetic-new-case");
    await user.type(screen.getByLabelText("판단 제목"), "합성 신규 판단");
    await user.clear(screen.getByLabelText("판매가"));
    await user.type(screen.getByLabelText("판매가"), "100000");
    await user.clear(screen.getByLabelText("원가"));
    await user.type(screen.getByLabelText("원가"), "50000");
    await user.type(screen.getByLabelText("판매 가능 수량"), "10");
    await user.type(screen.getByLabelText("프로모션"), "합성 프로모션");
    await user.type(screen.getByLabelText("소유자 제약"), "합성 제약");
    await user.type(screen.getByLabelText("소유자 확인 사유"), "합성 확인");
    await user.click(screen.getByRole("button", { name: "상품 판매 구성 저장" }));
    expect(execute).toHaveBeenCalledWith("create_selling_case", expect.any(Function));
    productView.unmount();

    render(<SellingDecisionWorkspace state={{ kind: "ready", model }} canMutate actions={{ execute }} />);

    await user.click(screen.getByRole("button", { name: "2. 홈쇼핑 제안" }));
    await user.selectOptions(screen.getByLabelText("채널"), "33");
    await user.type(screen.getByLabelText("방송 시작 UTC"), "2030-01-02T10:00:00Z");
    await user.type(screen.getByLabelText("방송 종료 UTC"), "2030-01-02T11:00:00Z");
    fireEvent.change(screen.getByLabelText("견적 만료일"), { target: { value: "2030-01-01" } });
    await user.selectOptions(screen.getByLabelText("수수료 모델"), "정률");
    await user.type(screen.getByLabelText("수수료율 (%)"), "20");
    await user.type(screen.getByLabelText("정산 일수"), "30");
    await user.type(screen.getByLabelText("반품 조건"), "합성 반품");
    await user.type(screen.getByLabelText("취소 조건"), "합성 취소");
    await user.type(screen.getByLabelText("보상 조건"), "합성 보상");
    await user.type(screen.getByLabelText("재고 조건"), "합성 재고");
    await user.type(screen.getByLabelText("견적 출처"), "합성 견적");
    await user.type(screen.getByLabelText("홈쇼핑 확인 사유"), "합성 확인");
    await user.click(screen.getByRole("button", { name: "홈쇼핑 제안 기록" }));
    expect(execute).toHaveBeenCalledWith("record_hs_offer_revision", expect.any(Function));

    await user.click(screen.getByRole("button", { name: "3. PPL 선택지" }));
    expect(screen.getByText("서버가 반환한 PPL 없음 대안")).toBeInTheDocument();
    await user.selectOptions(screen.getByLabelText("PPL 공급사 선택"), "45");
    await user.selectOptions(screen.getByLabelText("연결할 홈쇼핑 제안"), "32");
    await user.type(screen.getByLabelText("PPL 프로그램"), "합성 프로그램");
    await user.selectOptions(screen.getByLabelText("PPL 채널"), "51");
    await user.type(screen.getByLabelText("PPL 시작 UTC"), "2030-01-01T10:00:00Z");
    await user.type(screen.getByLabelText("PPL 종료 UTC"), "2030-01-01T10:01:00Z");
    fireEvent.change(screen.getByLabelText("PPL 견적 만료일"), { target: { value: "2030-01-01" } });
    await user.type(screen.getByLabelText("PPL 출처 참조"), "합성 PPL 견적");
    await user.selectOptions(screen.getByLabelText("배치 방식"), "prerecorded");
    await user.selectOptions(screen.getByLabelText("노출 수준"), "mention");
    await user.selectOptions(screen.getByLabelText("운영 가능성"), "pass");
    await user.type(screen.getByLabelText("운영 가능성 확인 사유"), "합성 운영 확인");
    await user.selectOptions(screen.getByLabelText("부가세 기준"), "not_applicable");
    for (const [label, value] of [["원 견적 금액", "1000"], ["기준 금액", "1000"], ["견적 부가세", "0"], ["불공제 부가세", "0"], ["대행 수수료", "0"], ["제작비", "0"], ["기타 비용", "0"]] as const) await user.type(screen.getByLabelText(label), value);
    await user.type(screen.getByLabelText("사용 권리"), "합성 권리");
    await user.type(screen.getByLabelText("PPL 취소 조건"), "합성 취소");
    await user.type(screen.getByLabelText("PPL 보상 조건"), "합성 보상");
    await user.click(screen.getByRole("button", { name: "PPL 제안 기록" }));
    expect(execute).toHaveBeenCalledWith("record_ppl_offer_revision", expect.any(Function));
    const pplMapper = execute.mock.calls.find(([operation]) => operation === "record_ppl_offer_revision")?.[1];
    expect(pplMapper("11111111-1111-4111-8111-111111111111").body.state).toBe("confirmed");
    expect(pplMapper("11111111-1111-4111-8111-111111111111").body.choice_set_id).toBe(44);
    expect(pplMapper("11111111-1111-4111-8111-111111111111").body).toEqual(expect.objectContaining({ quote_expiry: "2030-01-01", source_ref: "합성 PPL 견적", deliverables: [expect.objectContaining({ placement_mode: "prerecorded", integration_level: "mention" })], constraint_facts: [expect.objectContaining({ value: "pass", confirmation_reason: "합성 운영 확인" })] }));
    expect(execute).not.toHaveBeenCalledWith("record_selling_package_candidate_links", expect.any(Function));
    const firstReceiptText = await screen.findByText(/PPL 접수 #402/);
    expect(firstReceiptText).not.toBeVisible();
    const firstReceiptDetails = firstReceiptText.closest("details");
    expect(firstReceiptDetails).not.toBeNull();
    const firstReceiptItem = firstReceiptDetails!.closest("li");
    expect(firstReceiptItem).not.toBeNull();
    expect(within(firstReceiptItem!).getByText("두 번째 합성 공급사 · 합성 프로그램")).toBeVisible();
    await user.click(screen.getByRole("button", { name: "PPL 제안 기록" }));
    expect(await screen.findByText(/PPL 접수 #403/)).toHaveTextContent("합성 PPL 견적");
    await user.type(screen.getByLabelText("후보 세트 확인 사유"), "합성 전체 후보 확인");
    await user.click(screen.getByRole("button", { name: "후보 세트 게시 및 교체" }));
    expect(execute).toHaveBeenCalledWith("record_selling_package_candidate_links", expect.any(Function));
    const linkMapper = execute.mock.calls.find(([operation]) => operation === "record_selling_package_candidate_links")?.[1];
    expect(linkMapper("22222222-2222-4222-8222-222222222222").body).toEqual(expect.objectContaining({ confirmation_reason: "합성 전체 후보 확인", links: [expect.objectContaining({ hs_offer_revision_id: 32, ppl_choice_set_revision_id: 45, ppl_offer_revision_id: 402, ppl_deliverable_ids: [902], source_ref: "합성 PPL 견적" }), expect.objectContaining({ hs_offer_revision_id: 32, ppl_choice_set_revision_id: 45, ppl_offer_revision_id: 403, ppl_deliverable_ids: [903], source_ref: "합성 PPL 견적" })] }));
    await user.click(screen.getByRole("button", { name: "누적 후보 모두 비우기" }));
    expect(screen.getByText("누적된 PPL 후보가 없습니다")).toBeInTheDocument();
    expect(screen.getByLabelText("후보 세트 확인 사유")).toHaveValue("");
    await user.type(screen.getByLabelText("후보 세트 확인 사유"), "합성 빈 후보 교체 확인");
    await user.click(screen.getByRole("button", { name: "후보 세트 게시 및 교체" }));
    const replacementCalls = execute.mock.calls.filter(([operation]) => operation === "record_selling_package_candidate_links");
    expect(replacementCalls).toHaveLength(2);
    expect(replacementCalls[1]?.[1]("77777777-7777-4777-8777-777777777777").body).toEqual(expect.objectContaining({ links: [], confirmation_reason: "합성 빈 후보 교체 확인" }));
    expect(execute.mock.calls.map(([operation]) => operation)).not.toEqual(expect.arrayContaining(["record_ppl_manual_scenarios", "seal_ppl_offer_evaluation", "record_ppl_owner_decision"]));
  });

  it("publishes an explicit empty replacement candidate set for server-owned no-PPL only", async () => {
    const execute = vi.fn().mockResolvedValue(undefined);
    const user = userEvent.setup();
    render(<SellingDecisionWorkspace state={{ kind: "ready", model }} canMutate actions={{ execute }} />);
    await user.click(screen.getByRole("button", { name: "3. PPL 선택지" }));
    await user.type(screen.getByLabelText("후보 세트 확인 사유"), "PPL 없이 비교");
    await user.click(screen.getByRole("button", { name: "후보 세트 게시 및 교체" }));
    const mapper = execute.mock.calls.find(([operation]) => operation === "record_selling_package_candidate_links")?.[1];
    expect(mapper("66666666-6666-4666-8666-666666666666").body).toEqual(expect.objectContaining({ links: [], confirmation_reason: "PPL 없이 비교" }));
  });

  it("does not invent a no-PPL alternative when the server returned none", async () => {
    const user = userEvent.setup();
    render(<SellingDecisionWorkspace state={{ kind: "ready", model: { ...model, scenarioRequirements: model.scenarioRequirements.filter((candidate) => candidate.ppl_mode === "ppl"), recommendation: null } }} canMutate={false} actions={{ execute: vi.fn() }} />);
    await user.click(screen.getByRole("button", { name: "3. PPL 선택지" }));
    expect(screen.getByText("PPL 없음 대안은 아직 서버에서 제공되지 않았습니다")).toBeInTheDocument();
    expect(screen.queryByText("서버가 반환한 PPL 없음 대안")).not.toBeInTheDocument();
  });

  it("records explicit owner intent including skip and request-info without a booking action", async () => {
    const execute = vi.fn().mockResolvedValue(undefined);
    const user = userEvent.setup();
    render(<SellingDecisionWorkspace state={{ kind: "ready", model }} canMutate actions={{ execute }} />);
    await user.click(screen.getByRole("button", { name: "4. 추천" }));
    await user.click(screen.getByRole("button", { name: "건너뛰기" }));
    await user.type(screen.getByLabelText("소유자 의향 사유"), "합성 건너뛰기 사유");
    await user.click(screen.getByRole("button", { name: "선택 의향 확인" }));
    await user.click(screen.getByRole("button", { name: "의향 기록" }));
    const skipMapper = execute.mock.calls.find(([operation]) => operation === "record_selling_package_owner_decision")?.[1];
    expect(skipMapper("33333333-3333-4333-8333-333333333333").body).toEqual(expect.objectContaining({ owner_action: "skip", package_evaluation_id: null, reason: "합성 건너뛰기 사유" }));
    expect(JSON.stringify(skipMapper("33333333-3333-4333-8333-333333333333"))).not.toContain("booking");
  });

  it("keeps decoded confirmed PPL IDs across the DecisionWorkspaceCenter command boundary until linking", async () => {
    const page = (items: readonly unknown[], extra: Record<string, unknown> = {}) => ({ schema_version: 1, data: { snapshot_at: "2030-01-01T00:00:00Z", items, next_cursor: null, ...extra }, warnings: [] });
    const sourceCase = { ...model.sellingCase, latest_evaluation_batch_id: null };
    const sourcePayload = {
      selectedSellingCaseId: 21, selectedSellingCaseRevisionId: 22,
      products: page(model.products), channels: page([{ id: 51, label_ko: "합성 PPL 채널" }]), vendors: page([]), programs: page([]),
      choiceSets: page([{ choice_set_id: 41, choice_set_revision_id: 43, product_id: 11, vendor_name_ko: "합성 공급사" }]), cases: page([sourceCase]),
      hsOffers: page(model.hsOffers), scenarioRequirements: page(model.scenarioRequirements, { formula_version_id: 91 }), recommendation: null, evidence: [], history: [page([])],
    };
    const loadSellingWorkspaceSources = vi.fn().mockResolvedValue(sourcePayload);
    const executeSellingCommand = vi.fn().mockImplementation(async (operation: string) => operation === "record_ppl_offer_revision" ? {
      schema_version: 1,
      request_id: "11111111-1111-4111-8111-111111111111",
      replayed: false,
      data: { choice_set_id: 41, option_id: 401, offer_revision_id: 777, revision_no: 1, state: "confirmed", deliverable_ids: [{ client_ref: "deliverable", deliverable_id: 778 }], constraint_fact_ids: [779] },
      warnings: [],
    } : { schema_version: 1, data: {}, warnings: [] });
    const controller: SellingWorkspaceController = { loadSellingWorkspaceSources, loadSellingWorkspacePage: vi.fn(), executeSellingCommand };
    const user = userEvent.setup();
    render(<DecisionWorkspaceCenter controller={controller} canMutate />);
    await screen.findByText("합성 상품");
    await user.click(screen.getByRole("button", { name: "3. PPL 선택지" }));
    await user.selectOptions(screen.getByLabelText("PPL 공급사 선택"), "43");
    await user.selectOptions(screen.getByLabelText("연결할 홈쇼핑 제안"), "32");
    await user.type(screen.getByLabelText("PPL 프로그램"), "합성 프로그램");
    await user.selectOptions(screen.getByLabelText("PPL 채널"), "51");
    await user.type(screen.getByLabelText("PPL 시작 UTC"), "2030-01-01T10:00:00Z");
    await user.type(screen.getByLabelText("PPL 종료 UTC"), "2030-01-01T10:01:00Z");
    fireEvent.change(screen.getByLabelText("PPL 견적 만료일"), { target: { value: "2030-01-01" } });
    await user.type(screen.getByLabelText("PPL 출처 참조"), "합성 PPL 견적");
    await user.selectOptions(screen.getByLabelText("배치 방식"), "prerecorded");
    await user.selectOptions(screen.getByLabelText("노출 수준"), "mention");
    await user.selectOptions(screen.getByLabelText("운영 가능성"), "pass");
    await user.type(screen.getByLabelText("운영 가능성 확인 사유"), "합성 운영 확인");
    await user.selectOptions(screen.getByLabelText("부가세 기준"), "not_applicable");
    for (const [label, amount] of [["원 견적 금액", "1000"], ["기준 금액", "1000"], ["견적 부가세", "0"], ["불공제 부가세", "0"], ["대행 수수료", "0"], ["제작비", "0"], ["기타 비용", "0"]] as const) await user.type(screen.getByLabelText(label), amount);
    await user.type(screen.getByLabelText("사용 권리"), "합성 권리");
    await user.type(screen.getByLabelText("PPL 취소 조건"), "합성 취소");
    await user.type(screen.getByLabelText("PPL 보상 조건"), "합성 보상");
    await user.click(screen.getByRole("button", { name: "PPL 제안 기록" }));
    await screen.findByText(/PPL 접수 #777/);
    expect(loadSellingWorkspaceSources).toHaveBeenCalledOnce();
    await user.type(screen.getByLabelText("후보 세트 확인 사유"), "합성 전체 후보 확인");
    let releaseRefresh: ((value: typeof sourcePayload) => void) | undefined;
    loadSellingWorkspaceSources.mockImplementationOnce(() => new Promise((resolve) => { releaseRefresh = resolve; }));
    await user.click(screen.getByRole("button", { name: "후보 세트 게시 및 교체" }));
    const linkMapper = executeSellingCommand.mock.calls.find(([operation]) => operation === "record_selling_package_candidate_links")?.[1];
    expect(linkMapper("44444444-4444-4444-8444-444444444444").body.links[0]).toEqual(expect.objectContaining({ hs_offer_revision_id: 32, ppl_offer_revision_id: 777, ppl_deliverable_ids: [778] }));
    expect(screen.getByText(/PPL 접수 #777/)).toHaveTextContent("합성 프로그램");
    await act(async () => releaseRefresh?.(sourcePayload));
    await vi.waitFor(() => expect(loadSellingWorkspaceSources).toHaveBeenCalledTimes(2));
    expect(await screen.findByText(/PPL 접수 #777/)).toHaveTextContent("합성 프로그램");
    await user.click(screen.getByRole("button", { name: "후보 세트 게시 및 교체" }));
    const linkCalls = executeSellingCommand.mock.calls.filter(([operation]) => operation === "record_selling_package_candidate_links");
    expect(linkCalls).toHaveLength(2);
    expect(linkCalls[1]?.[1]("55555555-5555-4555-8555-555555555555").body.links).toEqual([expect.objectContaining({ ppl_offer_revision_id: 777, ppl_deliverable_ids: [778] })]);
  });

  it("keeps the full confirmed PPL replacement set across decision-step navigation", async () => {
    const execute = vi.fn().mockImplementation(async (operation: string) => operation === "record_ppl_offer_revision" ? {
      schema_version: 1, request_id: "11111111-1111-4111-8111-111111111111", replayed: false,
      data: { choice_set_id: 41, option_id: 401, offer_revision_id: 777, revision_no: 1, state: "confirmed", deliverable_ids: [{ client_ref: "deliverable", deliverable_id: 778 }], constraint_fact_ids: [779] }, warnings: [],
    } : undefined);
    const user = userEvent.setup();
    render(<SellingDecisionWorkspace state={{ kind: "ready", model }} canMutate actions={{ execute }} />);
    await user.click(screen.getByRole("button", { name: "3. PPL 선택지" }));
    const values = [["PPL 프로그램", "합성 프로그램"], ["PPL 시작 UTC", "2030-01-01T10:00:00Z"], ["PPL 종료 UTC", "2030-01-01T10:01:00Z"], ["PPL 견적 만료일", "2030-01-01"], ["PPL 출처 참조", "합성 PPL 견적"], ["운영 가능성 확인 사유", "합성 운영 확인"], ["원 견적 금액", "1000"], ["기준 금액", "1000"], ["견적 부가세", "0"], ["불공제 부가세", "0"], ["대행 수수료", "0"], ["제작비", "0"], ["기타 비용", "0"], ["사용 권리", "합성 권리"], ["PPL 취소 조건", "합성 취소"], ["PPL 보상 조건", "합성 보상"]] as const;
    await user.selectOptions(screen.getByLabelText("PPL 공급사 선택"), "43");
    await user.selectOptions(screen.getByLabelText("연결할 홈쇼핑 제안"), "32");
    await user.selectOptions(screen.getByLabelText("PPL 채널"), "51");
    for (const [label, value] of values) fireEvent.change(screen.getByLabelText(label), { target: { value } });
    await user.selectOptions(screen.getByLabelText("배치 방식"), "prerecorded");
    await user.selectOptions(screen.getByLabelText("노출 수준"), "mention");
    await user.selectOptions(screen.getByLabelText("운영 가능성"), "pass");
    await user.selectOptions(screen.getByLabelText("부가세 기준"), "not_applicable");
    await user.click(screen.getByRole("button", { name: "PPL 제안 기록" }));
    expect(await screen.findByText(/PPL 접수 #777/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "4. 추천" }));
    await user.click(screen.getByRole("button", { name: "3. PPL 선택지" }));
    expect(screen.getByText(/PPL 접수 #777/)).toBeInTheDocument();
    await user.type(screen.getByLabelText("후보 세트 확인 사유"), "단계 이동 후 전체 확인");
    await user.click(screen.getByRole("button", { name: "후보 세트 게시 및 교체" }));
    const linkMapper = execute.mock.calls.find(([operation]) => operation === "record_selling_package_candidate_links")?.[1];
    expect(linkMapper("55555555-5555-4555-8555-555555555555").body.links).toEqual([expect.objectContaining({ hs_offer_revision_id: 32, ppl_offer_revision_id: 777, ppl_deliverable_ids: [778] })]);
  });

  it("waits for an explicit selling-case selection before loading downstream data", async () => {
    const page = (items: readonly unknown[], extra: Record<string, unknown> = {}) => ({ schema_version: 1, data: { snapshot_at: "2030-01-01T00:00:00Z", items, next_cursor: null, ...extra }, warnings: [] });
    const initial = {
      products: page(model.products), channels: page([]), vendors: page([]), programs: page([]), choiceSets: page([]), cases: page([model.sellingCase]),
      hsOffers: null, scenarioRequirements: null, recommendation: null, evidence: [], history: [],
    };
    const selected = { ...initial, selectedSellingCaseId: 21, selectedSellingCaseRevisionId: 22, hsOffers: page(model.hsOffers), scenarioRequirements: page(model.scenarioRequirements, { formula_version_id: 91 }) };
    const loadSellingWorkspaceSources = vi.fn().mockResolvedValue(initial);
    const selectSellingCase = vi.fn().mockResolvedValue(selected);
    const controller = { loadSellingWorkspaceSources, selectSellingCase, loadSellingWorkspacePage: vi.fn(), executeSellingCommand: vi.fn() };
    const user = userEvent.setup();
    render(<DecisionWorkspaceCenter controller={controller} canMutate={false} />);
    await screen.findByText("합성 상품");
    expect(selectSellingCase).not.toHaveBeenCalled();
    await user.click(screen.getByRole("button", { name: "2. 홈쇼핑 제안" }));
    expect(screen.getByRole("table", { name: "홈쇼핑 제안 목록" })).not.toHaveTextContent("2030-01-02 10:00:00 UTC");
    await user.click(screen.getByRole("button", { name: "1. 상품" }));
    await user.selectOptions(screen.getByLabelText("기존 판매 판단"), "22");
    expect(selectSellingCase).toHaveBeenCalledWith(21, 22);
    await user.click(screen.getByRole("button", { name: "2. 홈쇼핑 제안" }));
    expect(await screen.findByRole("table", { name: "홈쇼핑 제안 목록" })).toHaveTextContent("2030-01-02 10:00:00 UTC");
  });

  it("updates the controller case inventory before selecting a case from a stable continuation page", async () => {
    const page = (items: readonly unknown[], next_cursor: string | null, extra: Record<string, unknown> = {}) => ({ schema_version: 1, data: { snapshot_at: "2030-01-01T00:00:00Z", items, next_cursor, ...extra }, warnings: [] });
    const firstCase = { ...model.sellingCase, latest_evaluation_batch_id: null };
    const secondCase = { ...firstCase, selling_case_id: 23, selling_case_revision_id: 24, title: "두 번째 판단" };
    const caseCards = vi.fn().mockResolvedValueOnce(page([firstCase], "case-next")).mockResolvedValueOnce(page([secondCase], null));
    const historyKinds = ["selling_case", "hs_offer", "candidate_links", "scenario", "evaluation", "owner_decision"];
    const revisionHistory = vi.fn(({ kind }: { kind: string }) => Promise.resolve(page([], null, { selling_case_id: 23, kind })));
    const controller = new AppController({
      auth: { getSession: vi.fn().mockResolvedValue({ data: { session: { user: { id: "11111111-1111-4111-8111-111111111111" } } }, error: null }), signInWithPassword: vi.fn(), signOut: vi.fn(), onAuthStateChange: () => ({ data: { subscription: { unsubscribe: vi.fn() } } }) },
      sensitiveState: { clearAll: vi.fn() }, commandRunner: { clearMemory: vi.fn(), pending: vi.fn().mockReturnValue(null), recover: vi.fn(), retryConfirmedAbsent: vi.fn(), retireConfirmedAbsent: vi.fn() },
      ppl: { capabilities: vi.fn().mockResolvedValue({ schema_version: 1, data: { member_state: "owner", feature_status: "active", can_mutate: true, initial_format_status: "manual_only" }, warnings: [] }), referenceData: vi.fn().mockResolvedValue(page([], null)), choiceSetCards: vi.fn().mockResolvedValue(page([], null)) },
      selling: { capabilities: vi.fn().mockResolvedValue({ schema_version: 1, data: { member_state: "owner", feature_status: "active", can_mutate: true, owner_ruling_required: false }, warnings: [] }), products: vi.fn().mockResolvedValue(page(model.products, null)), caseCards, hsOfferCards: vi.fn().mockResolvedValue(page([], null, { selling_case_id: 23, selling_case_revision_id: 24 })), scenarioRequirements: vi.fn().mockResolvedValue(page([], null)), revisionHistory },
      owner: { status: vi.fn().mockResolvedValue({ schema_version: 1, data: { member_state: "owner", can_mutate: true }, warnings: [] }) }, isOnline: () => true,
    });
    await controller.start();
    await controller.loadSellingWorkspaceSources();
    await controller.loadSellingWorkspacePage("cases", "case-next");
    const selected = await controller.selectSellingCase(23, 24);
    expect(selected).toMatchObject({ selectedSellingCaseId: 23, selectedSellingCaseRevisionId: 24 });
    expect(revisionHistory.mock.calls.map(([request]) => request.kind)).toEqual(historyKinds);
  });

  it("uses an exact revise receipt as the selected case before refreshing", async () => {
    const page = (items: readonly unknown[], extra: Record<string, unknown> = {}) => ({ schema_version: 1, data: { snapshot_at: "2030-01-01T00:00:00Z", items, next_cursor: null, ...extra }, warnings: [] });
    const revised = { ...model.sellingCase!, selling_case_revision_id: 23, title: "수정된 판단" };
    const base = { selectedSellingCaseId: 21, selectedSellingCaseRevisionId: 22, products: page(model.products), channels: page([]), vendors: page([]), programs: page([]), choiceSets: page([]), cases: page([model.sellingCase]), hsOffers: page(model.hsOffers), scenarioRequirements: page(model.scenarioRequirements, { formula_version_id: 91 }), recommendation: null, evidence: [], history: [] };
    const refreshed = { ...base, selectedSellingCaseRevisionId: undefined, cases: page([model.sellingCase, revised]) };
    const selected = { ...refreshed, selectedSellingCaseId: 21, selectedSellingCaseRevisionId: 23, hsOffers: page([]), scenarioRequirements: page([], { formula_version_id: 91 }) };
    const loadSellingWorkspaceSources = vi.fn().mockResolvedValueOnce(base).mockResolvedValueOnce(refreshed);
    const selectSellingCase = vi.fn().mockResolvedValue(selected);
    const executeSellingCommand = vi.fn().mockResolvedValue({ schema_version: 1, request_id: "44444444-4444-4444-8444-444444444444", replayed: false, data: { selling_case_id: 21, selling_case_revision_id: 23 }, warnings: [] });
    render(<DecisionWorkspaceCenter controller={{ loadSellingWorkspaceSources, selectSellingCase, loadSellingWorkspacePage: vi.fn(), executeSellingCommand }} canMutate />);
    await screen.findByDisplayValue("합성 판매 판단");
    fireEvent.click(screen.getByRole("button", { name: "상품 판매 구성 저장" }));
    await vi.waitFor(() => expect(selectSellingCase).toHaveBeenCalledWith(21, 23));
    expect(await screen.findByDisplayValue("수정된 판단")).toBeInTheDocument();
  });

  it("uses an exact create receipt as the selected case before refreshing", async () => {
    const page = (items: readonly unknown[]) => ({ schema_version: 1, data: { snapshot_at: "2030-01-01T00:00:00Z", items, next_cursor: null }, warnings: [] });
    const created = { ...model.sellingCase!, selling_case_id: 31, selling_case_revision_id: 32, title: "새 판단" };
    const empty = { products: page(model.products), channels: page([]), vendors: page([]), programs: page([]), choiceSets: page([]), cases: page([]), hsOffers: null, scenarioRequirements: null, recommendation: null, evidence: [], history: [] };
    const refreshed = { ...empty, cases: page([created]) };
    const selected = { ...refreshed, selectedSellingCaseId: 31, selectedSellingCaseRevisionId: 32, hsOffers: page([]), scenarioRequirements: { schema_version: 1, data: { snapshot_at: "2030-01-01T00:00:00Z", items: [], next_cursor: null, formula_version_id: 91 }, warnings: [] } };
    const loadSellingWorkspaceSources = vi.fn().mockResolvedValueOnce(empty).mockResolvedValueOnce(refreshed);
    const selectSellingCase = vi.fn().mockResolvedValue(selected);
    const executeSellingCommand = vi.fn().mockResolvedValue({ schema_version: 1, request_id: "44444444-4444-4444-8444-444444444444", replayed: false, data: { selling_case_id: 31, selling_case_revision_id: 32 }, warnings: [] });
    const user = userEvent.setup();
    render(<DecisionWorkspaceCenter controller={{ loadSellingWorkspaceSources, selectSellingCase, loadSellingWorkspacePage: vi.fn(), executeSellingCommand }} canMutate />);
    await screen.findByRole("option", { name: "합성 상품" });
    await user.selectOptions(screen.getByLabelText("판매 상품"), "11");
    await user.type(screen.getByLabelText("판매 판단 키"), "new-case");
    await user.type(screen.getByLabelText("판단 제목"), "새 판단");
    await user.type(screen.getByLabelText("판매가"), "100000");
    await user.type(screen.getByLabelText("원가"), "50000");
    await user.type(screen.getByLabelText("판매 가능 수량"), "10");
    await user.type(screen.getByLabelText("소유자 확인 사유"), "새 판단 확인");
    await user.click(screen.getByRole("button", { name: "상품 판매 구성 저장" }));
    await vi.waitFor(() => expect(selectSellingCase).toHaveBeenCalledWith(31, 32));
    expect(await screen.findByDisplayValue("새 판단")).toBeInTheDocument();
  });

  it("uses the real Load More path once per surface and appends the stable server page", async () => {
    const page = (items: readonly unknown[], next_cursor: string | null, warnings: readonly unknown[] = []) => ({ schema_version: 1, data: { snapshot_at: "2030-01-01T00:00:00Z", items, next_cursor }, warnings });
    const sources = { products: page([{ product_id: 11, name_ko: "첫 상품" }], "cursor-next"), channels: page([], null), vendors: page([], null), programs: page([], null), choiceSets: page([], null), cases: page([], null), hsOffers: null, scenarioRequirements: null, recommendation: null, evidence: [], history: [] };
    let release: ((value: unknown) => void) | undefined;
    const loadSellingWorkspacePage = vi.fn(() => new Promise((resolve) => { release = resolve; }));
    const controller: SellingWorkspaceController = { loadSellingWorkspaceSources: vi.fn().mockResolvedValue(sources), loadSellingWorkspacePage, executeSellingCommand: vi.fn() };
    render(<DecisionWorkspaceCenter controller={controller} canMutate />);
    const continuation = await screen.findByRole("region", { name: "페이지 이어보기" });
    const button = within(continuation).getByRole("button", { name: "더 보기" });
    fireEvent.click(button);
    fireEvent.click(button);
    expect(loadSellingWorkspacePage).toHaveBeenCalledOnce();
    expect(loadSellingWorkspacePage).toHaveBeenCalledWith("products", "cursor-next");
    await act(async () => { release?.(page([{ product_id: 12, name_ko: "둘째 상품" }], null, [{ code: "SP_WARNING_HISTORICAL_SHADOW_ONLY", field: null, message_ko: "과거 비교는 참고 전용입니다" }])); });
    expect(await screen.findByRole("option", { name: "둘째 상품" })).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("과거 비교는 참고 전용입니다");
  });

  it("discards a late continuation after the selected workspace changes", async () => {
    const page = (items: readonly unknown[], next_cursor: string | null) => ({ schema_version: 1, data: { snapshot_at: "2030-01-01T00:00:00Z", items, next_cursor }, warnings: [] });
    const base = { products: page(model.products, "cursor-next"), channels: page([], null), vendors: page([], null), programs: page([], null), choiceSets: page([], null), cases: page([model.sellingCase], null), hsOffers: null, scenarioRequirements: null, recommendation: null, evidence: [], history: [] };
    const selected = { ...base, selectedSellingCaseId: 21, selectedSellingCaseRevisionId: 22, hsOffers: page(model.hsOffers, null), scenarioRequirements: null };
    let release: ((value: unknown) => void) | undefined;
    const controller = { loadSellingWorkspaceSources: vi.fn().mockResolvedValue(base), selectSellingCase: vi.fn().mockResolvedValue(selected), loadSellingWorkspacePage: vi.fn(() => new Promise((resolve) => { release = resolve; })), executeSellingCommand: vi.fn() };
    const user = userEvent.setup();
    render(<DecisionWorkspaceCenter controller={controller} canMutate={false} />);
    const continuation = await screen.findByRole("region", { name: "페이지 이어보기" });
    fireEvent.click(within(continuation).getByRole("button", { name: "더 보기" }));
    await user.selectOptions(screen.getByLabelText("기존 판매 판단"), "22");
    await vi.waitFor(() => expect(screen.getByLabelText("기존 판매 판단")).toHaveValue("22"));
    await act(async () => { release?.(page([{ product_id: 12, name_ko: "늦은 상품" }], null)); });
    expect(screen.queryByRole("option", { name: "늦은 상품" })).not.toBeInTheDocument();
    expect(screen.getByLabelText("기존 판매 판단")).toHaveValue("22");
  });

  it("keeps the prior page and cursor when a continuation snapshot drifts", async () => {
    const page = (snapshot_at: string, items: readonly unknown[], next_cursor: string | null) => ({ schema_version: 1, data: { snapshot_at, items, next_cursor }, warnings: [] });
    const sources = { products: page("2030-01-01T00:00:00Z", [{ product_id: 11, name_ko: "첫 상품" }], "cursor-next"), channels: page("2030-01-01T00:00:00Z", [], null), vendors: page("2030-01-01T00:00:00Z", [], null), programs: page("2030-01-01T00:00:00Z", [], null), choiceSets: page("2030-01-01T00:00:00Z", [], null), cases: page("2030-01-01T00:00:00Z", [], null), hsOffers: null, scenarioRequirements: null, recommendation: null, evidence: [], history: [] };
    const loadSellingWorkspacePage = vi.fn().mockResolvedValue(page("2030-01-02T00:00:00Z", [{ product_id: 12, name_ko: "드리프트 상품" }], null));
    const controller: SellingWorkspaceController = { loadSellingWorkspaceSources: vi.fn().mockResolvedValue(sources), loadSellingWorkspacePage, executeSellingCommand: vi.fn() };
    render(<DecisionWorkspaceCenter controller={controller} canMutate />);
    const continuation = await screen.findByRole("region", { name: "페이지 이어보기" });
    fireEvent.click(within(continuation).getByRole("button", { name: "더 보기" }));
    await vi.waitFor(() => expect(loadSellingWorkspacePage).toHaveBeenCalledOnce());
    expect(screen.getByRole("option", { name: "첫 상품" })).toBeInTheDocument();
    expect(screen.queryByRole("option", { name: "드리프트 상품" })).not.toBeInTheDocument();
    expect(await screen.findByRole("status")).toHaveTextContent("추가 페이지를 검증할 수 없어 기존 결과를 유지합니다");
    await vi.waitFor(() => expect(within(continuation).getByRole("button", { name: "더 보기" })).toBeEnabled());
  });

  it("records every displayed server-required scenario through the package operation", async () => {
    const execute = vi.fn().mockResolvedValue(undefined);
    const user = userEvent.setup();
    render(<SellingDecisionWorkspace state={{ kind: "ready", model: { ...model, recommendation: null } }} canMutate actions={{ execute }} />);
    await user.click(screen.getByRole("button", { name: "4. 추천" }));
    for (const [index] of model.scenarioRequirements.entries()) {
      const group = screen.getByRole("group", { name: new RegExp(`시나리오 ${index + 1} ·`) });
      await user.type(within(group).getByRole("textbox", { name: /하방 값/ }), "10");
      await user.type(within(group).getByRole("textbox", { name: /기준 값/ }), "20");
      await user.type(within(group).getByRole("textbox", { name: /상방 값/ }), "30");
    }
    await user.type(screen.getByLabelText("시나리오 출처 참조"), "합성 시나리오 출처");
    await user.type(screen.getByLabelText("시나리오 가정 근거"), "합성 가정 근거");
    await user.type(screen.getByLabelText("시나리오 확인 사유"), "합성 확인 사유");
    await user.click(screen.getByRole("button", { name: "패키지 시나리오 기록" }));
    expect(execute).toHaveBeenCalledWith("record_selling_package_manual_scenarios", expect.any(Function));
    const mapper = execute.mock.calls.find(([operation]) => operation === "record_selling_package_manual_scenarios")?.[1];
    expect(mapper("55555555-5555-4555-8555-555555555555").body).toEqual(expect.objectContaining({ confirmation_reason: "합성 확인 사유", baselines: expect.arrayContaining([expect.objectContaining({ source_ref: "합성 시나리오 출처", assumption_rationale: "합성 가정 근거" })]) }));
  });

  it("forbids scenario replacement while the server requirements page is nonterminal", async () => {
    const execute = vi.fn().mockResolvedValue(undefined);
    const user = userEvent.setup();
    render(<SellingDecisionWorkspace state={{ kind: "ready", model: { ...model, scenarioRequirementsComplete: false, recommendation: null } }} canMutate actions={{ execute }} />);
    await user.click(screen.getByRole("button", { name: "4. 추천" }));
    for (const [index] of model.scenarioRequirements.entries()) {
      const group = screen.getByRole("group", { name: new RegExp(`시나리오 ${index + 1} ·`) });
      await user.type(within(group).getByRole("textbox", { name: /하방 값/ }), "10");
      await user.type(within(group).getByRole("textbox", { name: /기준 값/ }), "20");
      await user.type(within(group).getByRole("textbox", { name: /상방 값/ }), "30");
    }
    await user.type(screen.getByLabelText("시나리오 출처 참조"), "합성 시나리오 출처");
    await user.type(screen.getByLabelText("시나리오 가정 근거"), "합성 가정 근거");
    await user.type(screen.getByLabelText("시나리오 확인 사유"), "합성 확인 사유");
    expect(screen.getByText("서버 시나리오 요구사항을 완전하게 표시할 수 없습니다")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "패키지 시나리오 기록" })).toBeDisabled();
    expect(execute).not.toHaveBeenCalled();
  });

  it("loads through literal APIs and sends commands with actor-scoped selling_workflow namespace", async () => {
    const commandExecute = vi.fn(async (_actorId: string, _namespace: string, _operation: string, mapper: (requestId: string) => unknown) => {
      const requestId = "44444444-4444-4444-8444-444444444444";
      mapper(requestId);
      return { schema_version: 1, request_id: requestId, replayed: false, data: { selling_case_id: 21, selling_case_revision_id: 22 }, warnings: [] };
    });
    const pendingCommand = { namespace: "selling_workflow" as const, operation: "create_selling_case" as const, request_id: "22222222-2222-4222-8222-222222222222", created_at: "2030-01-01T00:00:00Z" };
    const pending = vi.fn().mockReturnValue(null);
    const recover = vi.fn().mockResolvedValue({ kind: "retryable", pending: pendingCommand });
    const products = vi.fn().mockResolvedValue({ schema_version: 1, data: { snapshot_at: "2030-01-01T00:00:00Z", items: [], next_cursor: null }, warnings: [] });
    const referenceData = vi.fn().mockResolvedValue({ schema_version: 1, data: { kind: "channel", snapshot_at: "2030-01-01T00:00:00Z", items: [], next_cursor: null }, warnings: [] });
    const choiceSetCards = vi.fn().mockResolvedValue({ schema_version: 1, data: { snapshot_at: "2030-01-01T00:00:00Z", items: [], next_cursor: null }, warnings: [] });
    const caseCards = vi.fn().mockResolvedValue({ schema_version: 1, data: { snapshot_at: "2030-01-01T00:00:00Z", items: [], next_cursor: null }, warnings: [] });
    const controller = new AppController({
      auth: { getSession: vi.fn().mockResolvedValue({ data: { session: { user: { id: "11111111-1111-4111-8111-111111111111" } } }, error: null }), signInWithPassword: vi.fn(), signOut: vi.fn(), onAuthStateChange: () => ({ data: { subscription: { unsubscribe: vi.fn() } } }) },
      sensitiveState: { clearAll: vi.fn() },
      commandRunner: { clearMemory: vi.fn(), pending, recover, retryConfirmedAbsent: vi.fn(), retireConfirmedAbsent: vi.fn(), execute: commandExecute },
      ppl: { capabilities: vi.fn().mockResolvedValue({ schema_version: 1, data: { member_state: "owner", feature_status: "active", can_mutate: true, initial_format_status: "manual_only" }, warnings: [] }), referenceData, choiceSetCards },
      selling: { capabilities: vi.fn().mockResolvedValue({ schema_version: 1, data: { member_state: "owner", feature_status: "active", can_mutate: true, owner_ruling_required: false }, warnings: [] }), products, caseCards },
      owner: { status: vi.fn().mockResolvedValue({ schema_version: 1, data: { member_state: "owner", can_mutate: true }, warnings: [] }) },
      isOnline: () => true,
    });
    await controller.start();
    await controller.loadSellingWorkspaceSources();
    expect(products).toHaveBeenCalledWith({ schema_version: 1, query: null, limit: 20, after: null });
    expect(referenceData).toHaveBeenCalledWith({ schema_version: 1, kind: "channel", filters: { query: null, channel_id: null }, limit: 20, after: null });
    expect(choiceSetCards).toHaveBeenCalledWith({ schema_version: 1, statuses: null, limit: 20, after: null });
    expect(caseCards).toHaveBeenCalledWith({ schema_version: 1, product_id: null, query: null, limit: 20, after: null });
    const validCaseBody = { case_key: "synthetic-case", product_id: 11, title: "합성 판단", sale_price: "1000", unit_or_set_cost: "500", available_units: 1, promotion_description: null, other_constraints: null, decision_deadline: null, source_ref: null, confirmation_reason: "합성 확인" };
    await controller.executeSellingCommand("create_selling_case", (requestId) => ({ schema_version: 1, request_id: requestId, expected_head_id: null, body: validCaseBody }));
    expect(commandExecute).toHaveBeenCalledWith("11111111-1111-4111-8111-111111111111", "selling_workflow", "create_selling_case", expect.any(Function));
    commandExecute.mockClear();
    await expect(controller.executeSellingCommand("create_selling_case", (requestId) => ({ schema_version: 1, request_id: requestId, expected_head_id: null, body: { ...validCaseBody, sale_price: "-1" } }))).rejects.toThrow();
    expect(commandExecute).not.toHaveBeenCalled();
    pending.mockReturnValue(pendingCommand);
    commandExecute.mockRejectedValueOnce(new AmbiguousCommandError());
    await expect(controller.executeSellingCommand("create_selling_case", (requestId) => ({ schema_version: 1, request_id: requestId, expected_head_id: null, body: validCaseBody }))).rejects.toThrow("명령 결과를 확인해 주세요");
    expect(recover).toHaveBeenCalledWith("11111111-1111-4111-8111-111111111111");
    expect(controller.getSnapshot()).toMatchObject({ phase: "recovery", canMutateDecision: false, message: "보류 명령을 먼저 확인해 주세요", recovery: { kind: "retryable" } });
    controller.handleOffline();
    await expect(controller.loadSellingWorkspacePage("products", "cursor-next")).rejects.toThrow("판매 판단을 사용할 수 없습니다");
    expect(products).toHaveBeenCalledOnce();
  });

  it("binds a direct selling command response to the request ID actually issued by the runner", async () => {
    const { controller, commandRunner } = directCommandHarness();
    commandRunner.execute.mockImplementationOnce(async (_actorId, _namespace, _operation, mapper) => {
      mapper("33333333-3333-4333-8333-333333333333");
      return { schema_version: 1, request_id: "22222222-2222-4222-8222-222222222222", replayed: false, data: { selling_case_id: 21, selling_case_revision_id: 22 }, warnings: [] };
    });
    await controller.start();
    const body = { case_key: "synthetic-case", product_id: 11, title: "합성 판단", sale_price: "1000", unit_or_set_cost: "500", available_units: 1, promotion_description: null, other_constraints: null, decision_deadline: null, source_ref: null, confirmation_reason: "합성 확인" };
    await expect(controller.executeSellingCommand("create_selling_case", (requestId) => ({ schema_version: 1, request_id: requestId, expected_head_id: null, body }))).rejects.toThrow("판매 판단 명령을 처리할 수 없습니다");
  });

  it("does not publish a late ambiguous-command recovery after the actor goes offline", async () => {
    const { controller, commandRunner } = directCommandHarness();
    await controller.start();
    let releaseRecovery: ((value: unknown) => void) | undefined;
    const pending = { namespace: "selling_workflow" as const, operation: "create_selling_case" as const, request_id: "33333333-3333-4333-8333-333333333333", created_at: "2030-01-01T00:00:00Z" };
    commandRunner.execute.mockRejectedValueOnce(new AmbiguousCommandError());
    commandRunner.pending.mockReturnValue(pending);
    commandRunner.recover.mockReturnValueOnce(new Promise((resolve) => { releaseRecovery = resolve; }));
    const body = { case_key: "synthetic-case", product_id: 11, title: "합성 판단", sale_price: "1000", unit_or_set_cost: "500", available_units: 1, promotion_description: null, other_constraints: null, decision_deadline: null, source_ref: null, confirmation_reason: "합성 확인" };
    const execution = controller.executeSellingCommand("create_selling_case", (requestId) => ({ schema_version: 1, request_id: requestId, expected_head_id: null, body }));
    await vi.waitFor(() => expect(controller.getSnapshot()).toMatchObject({ phase: "recovery", recovery: { kind: "checking" } }));
    controller.handleOffline();
    releaseRecovery?.({ kind: "retryable", pending });
    await expect(execution).rejects.toThrow("명령 결과를 확인해 주세요");
    expect(controller.getSnapshot()).toMatchObject({ phase: "offline", recovery: null });
  });

  it("loads selected-case reads through exact package methods and rejects stale actor transitions", async () => {
    const pendingProducts: { release?: (value: unknown) => void } = {};
    const products = vi.fn(() => new Promise((resolve) => { pendingProducts.release = resolve; }));
    const envelope = (data: Record<string, unknown>) => Promise.resolve({ schema_version: 1, data, warnings: [] });
    const caseItem = { selling_case_id: 21, selling_case_revision_id: 22, latest_evaluation_batch_id: 81 };
    const hsOfferCards = vi.fn(() => envelope({ items: [], snapshot_at: "2030-01-01T00:00:00Z", next_cursor: null }));
    const scenarioRequirements = vi.fn(() => envelope({ items: [], snapshot_at: "2030-01-01T00:00:00Z", next_cursor: null }));
    const recommendation = vi.fn(() => envelope({ items: [], evaluation_batch_id: 81, next_cursor: null }));
    const evidence = vi.fn(() => envelope({ items: [], next_cursor: null }));
    const revisionHistory = vi.fn(() => envelope({ items: [], next_cursor: null }));
    const controller = new AppController({
      auth: { getSession: vi.fn().mockResolvedValue({ data: { session: { user: { id: "11111111-1111-4111-8111-111111111111" } } }, error: null }), signInWithPassword: vi.fn(), signOut: vi.fn(), onAuthStateChange: () => ({ data: { subscription: { unsubscribe: vi.fn() } } }) },
      sensitiveState: { clearAll: vi.fn() }, commandRunner: { clearMemory: vi.fn(), pending: vi.fn().mockReturnValue(null), recover: vi.fn(), retryConfirmedAbsent: vi.fn(), retireConfirmedAbsent: vi.fn() },
      ppl: { capabilities: vi.fn(() => envelope({ member_state: "owner", feature_status: "active", can_mutate: true, initial_format_status: "manual_only" })), referenceData: vi.fn(() => envelope({ items: [] })), choiceSetCards: vi.fn(() => envelope({ items: [] })) },
      selling: { capabilities: vi.fn(() => envelope({ member_state: "owner", feature_status: "active", can_mutate: true, owner_ruling_required: false })), products, caseCards: vi.fn(() => envelope({ items: [caseItem] })), hsOfferCards, scenarioRequirements, recommendation, evidence, revisionHistory },
      owner: { status: vi.fn(() => envelope({ member_state: "owner", can_mutate: true }) as never) }, isOnline: () => true,
    });
    await controller.start();
    const pending = controller.loadSellingWorkspaceSources();
    controller.handleOffline();
    pendingProducts.release?.({ schema_version: 1, data: { items: [] }, warnings: [] });
    await expect(pending).rejects.toThrow("판매 판단을 사용할 수 없습니다");
    expect(hsOfferCards).not.toHaveBeenCalled();
  });

  it("installs case selection only after exact cross-binding and rejects failed or concurrent stale selections", async () => {
    const page = (items: readonly unknown[], extra: Record<string, unknown> = {}) => ({ schema_version: 1, data: { snapshot_at: "2030-01-01T00:00:00Z", items, next_cursor: null, ...extra }, warnings: [] });
    const firstCase = { ...model.sellingCase!, latest_evaluation_batch_id: null };
    const secondCase = { ...firstCase, selling_case_id: 23, selling_case_revision_id: 24, title: "두 번째 판단" };
    let initialRead = 0;
    let releaseStale: ((value: unknown) => void) | undefined;
    const hsOfferCards = vi.fn((request: { selling_case_revision_id: number; state: string | null; after: string | null }) => {
      if (request.after !== null) return Promise.resolve(page([], { selling_case_id: request.selling_case_revision_id === 22 ? 21 : 23, selling_case_revision_id: request.selling_case_revision_id }));
      if (request.state === "confirmed") return Promise.resolve(page([], { selling_case_id: request.selling_case_revision_id === 22 ? 21 : 23, selling_case_revision_id: request.selling_case_revision_id }));
      initialRead += 1;
      if (initialRead === 2) return Promise.resolve(page([], { selling_case_id: 999, selling_case_revision_id: 24 }));
      if (initialRead === 4) return new Promise((resolve) => { releaseStale = resolve; });
      return Promise.resolve(page([], { selling_case_id: request.selling_case_revision_id === 22 ? 21 : 23, selling_case_revision_id: request.selling_case_revision_id }));
    });
    const controller = new AppController({
      auth: { getSession: vi.fn().mockResolvedValue({ data: { session: { user: { id: "11111111-1111-4111-8111-111111111111" } } }, error: null }), signInWithPassword: vi.fn(), signOut: vi.fn(), onAuthStateChange: () => ({ data: { subscription: { unsubscribe: vi.fn() } } }) },
      sensitiveState: { clearAll: vi.fn() }, commandRunner: { clearMemory: vi.fn(), pending: vi.fn().mockReturnValue(null), recover: vi.fn(), retryConfirmedAbsent: vi.fn(), retireConfirmedAbsent: vi.fn() },
      ppl: { capabilities: vi.fn().mockResolvedValue({ schema_version: 1, data: { member_state: "owner", feature_status: "active", can_mutate: true, initial_format_status: "manual_only" }, warnings: [] }), referenceData: vi.fn().mockResolvedValue(page([])), choiceSetCards: vi.fn().mockResolvedValue(page([])) },
      selling: { capabilities: vi.fn().mockResolvedValue({ schema_version: 1, data: { member_state: "owner", feature_status: "active", can_mutate: true, owner_ruling_required: false }, warnings: [] }), products: vi.fn().mockResolvedValue(page(model.products)), caseCards: vi.fn().mockResolvedValue(page([firstCase, secondCase])), hsOfferCards, scenarioRequirements: (() => { let calls = 0; return vi.fn(() => { calls += 1; return Promise.resolve(page(calls === 3 ? [{ candidate_ref: "wrong-hs", hs_offer_revision_id: 999, ppl_offer_revision_id: null, ppl_mode: "no_ppl", rules: [] }] : [])); }); })(), revisionHistory: vi.fn(({ selling_case_id, kind }: { selling_case_id: number; kind: string }) => Promise.resolve(page([], { selling_case_id, kind }))) },
      owner: { status: vi.fn().mockResolvedValue({ schema_version: 1, data: { member_state: "owner", can_mutate: true }, warnings: [] }) }, isOnline: () => true,
    });
    await controller.start();
    await controller.loadSellingWorkspaceSources();
    await controller.selectSellingCase(21, 22);
    await expect(controller.selectSellingCase(23, 24)).rejects.toThrow("판매 판단 응답을 표시할 수 없습니다");
    await expect(controller.selectSellingCase(23, 24)).rejects.toThrow("판매 판단 응답을 표시할 수 없습니다");
    await controller.loadSellingWorkspacePage("hs_offers", "after-first");
    expect(hsOfferCards).toHaveBeenLastCalledWith(expect.objectContaining({ selling_case_revision_id: 22 }));
    const stale = controller.selectSellingCase(21, 22);
    const current = controller.selectSellingCase(23, 24);
    await expect(current).resolves.toMatchObject({ selectedSellingCaseId: 23, selectedSellingCaseRevisionId: 24 });
    releaseStale?.(page([], { selling_case_id: 21, selling_case_revision_id: 22 }));
    await expect(stale).rejects.toThrow("판매 판단을 선택할 수 없습니다");
    await controller.loadSellingWorkspacePage("hs_offers", "after-second");
    expect(hsOfferCards).toHaveBeenLastCalledWith(expect.objectContaining({ selling_case_revision_id: 24 }));
  });

  it("does not append a late PPL receipt after the exact selling-case revision changes", async () => {
    let releaseReceipt: ((value: unknown) => void) | undefined;
    const execute = vi.fn((operation: string) => operation === "record_ppl_offer_revision"
      ? new Promise((resolve) => { releaseReceipt = resolve; })
      : Promise.resolve(undefined));
    const secondCase = { ...model.sellingCase!, selling_case_revision_id: 23, title: "다음 판매 판단" };
    const view = render(<SellingDecisionWorkspace state={{ kind: "ready", model }} canMutate actions={{ execute }} />);
    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: "3. PPL 선택지" }));
    await user.selectOptions(screen.getByLabelText("PPL 공급사 선택"), "43");
    await user.selectOptions(screen.getByLabelText("연결할 홈쇼핑 제안"), "32");
    await user.selectOptions(screen.getByLabelText("PPL 채널"), "51");
    for (const [label, value] of [["PPL 프로그램", "늦은 프로그램"], ["PPL 시작 UTC", "2030-01-01T10:00:00Z"], ["PPL 종료 UTC", "2030-01-01T10:01:00Z"], ["PPL 견적 만료일", "2030-01-01"], ["PPL 출처 참조", "늦은 출처"], ["운영 가능성 확인 사유", "늦은 확인"], ["원 견적 금액", "1000"], ["기준 금액", "1000"], ["견적 부가세", "0"], ["불공제 부가세", "0"], ["대행 수수료", "0"], ["제작비", "0"], ["기타 비용", "0"], ["사용 권리", "늦은 권리"], ["PPL 취소 조건", "늦은 취소"], ["PPL 보상 조건", "늦은 보상"]] as const) fireEvent.change(screen.getByLabelText(label), { target: { value } });
    await user.selectOptions(screen.getByLabelText("배치 방식"), "prerecorded");
    await user.selectOptions(screen.getByLabelText("노출 수준"), "mention");
    await user.selectOptions(screen.getByLabelText("운영 가능성"), "pass");
    await user.selectOptions(screen.getByLabelText("부가세 기준"), "not_applicable");
    await user.click(screen.getByRole("button", { name: "PPL 제안 기록" }));
    await vi.waitFor(() => expect(execute).toHaveBeenCalledOnce());
    view.rerender(<SellingDecisionWorkspace state={{ kind: "ready", model: { ...model, sellingCase: secondCase } }} canMutate actions={{ execute }} />);
    await act(async () => {
      releaseReceipt?.({ schema_version: 1, request_id: "44444444-4444-4444-8444-444444444444", replayed: false, data: { choice_set_id: 41, option_id: 701, offer_revision_id: 702, revision_no: 1, state: "confirmed", deliverable_ids: [{ client_ref: "deliverable", deliverable_id: 703 }], constraint_fact_ids: [704] }, warnings: [] });
      await Promise.resolve();
    });
    expect(screen.queryByText(/PPL 접수 #702/)).not.toBeInTheDocument();
  });

  it("binds scenario requirements to confirmed HS heads beyond the first unfiltered page", async () => {
    const page = (items: readonly unknown[], extra: Record<string, unknown> = {}) => ({ schema_version: 1, data: { snapshot_at: "2030-01-01T00:00:00Z", items, next_cursor: null, ...extra }, warnings: [] });
    const selectedCase = { ...model.sellingCase!, latest_evaluation_batch_id: null };
    const confirmedOffer = { ...model.hsOffers[0], selling_case_id: 21 };
    const newerDraft = { ...confirmedOffer, hs_offer_id: 90, hs_offer_revision_id: 91, state: "draft" };
    const hsOfferCards = vi.fn(({ state }: { state: string | null }) => Promise.resolve(state === "confirmed"
      ? page([confirmedOffer], { selling_case_id: 21, selling_case_revision_id: 22 })
      : page([newerDraft], { selling_case_id: 21, selling_case_revision_id: 22 })));
    const controller = new AppController({
      auth: { getSession: vi.fn().mockResolvedValue({ data: { session: { user: { id: "11111111-1111-4111-8111-111111111111" } } }, error: null }), signInWithPassword: vi.fn(), signOut: vi.fn(), onAuthStateChange: () => ({ data: { subscription: { unsubscribe: vi.fn() } } }) },
      sensitiveState: { clearAll: vi.fn() }, commandRunner: { clearMemory: vi.fn(), pending: vi.fn().mockReturnValue(null), recover: vi.fn(), retryConfirmedAbsent: vi.fn(), retireConfirmedAbsent: vi.fn() },
      ppl: { capabilities: vi.fn().mockResolvedValue({ schema_version: 1, data: { member_state: "owner", feature_status: "active", can_mutate: true, initial_format_status: "manual_only" }, warnings: [] }), referenceData: vi.fn().mockResolvedValue(page([])), choiceSetCards: vi.fn().mockResolvedValue(page([])) },
      selling: { capabilities: vi.fn().mockResolvedValue({ schema_version: 1, data: { member_state: "owner", feature_status: "active", can_mutate: true, owner_ruling_required: false }, warnings: [] }), products: vi.fn().mockResolvedValue(page(model.products)), caseCards: vi.fn().mockResolvedValue(page([selectedCase])), hsOfferCards, scenarioRequirements: vi.fn().mockResolvedValue(page([model.scenarioRequirements[1]])), revisionHistory: vi.fn(({ kind }: { kind: string }) => Promise.resolve(page([], { selling_case_id: 21, kind }))) },
      owner: { status: vi.fn().mockResolvedValue({ schema_version: 1, data: { member_state: "owner", can_mutate: true }, warnings: [] }) }, isOnline: () => true,
    });
    await controller.start();
    await controller.loadSellingWorkspaceSources();
    await expect(controller.selectSellingCase(21, 22)).resolves.toMatchObject({ selectedSellingCaseId: 21, selectedSellingCaseRevisionId: 22 });
    expect(hsOfferCards.mock.calls.map(([request]) => request.state)).toEqual([null, "confirmed"]);
  });

  it("rejects a duplicate case continuation without advancing hidden controller inventory", async () => {
    const page = (items: readonly unknown[], next_cursor: string | null, extra: Record<string, unknown> = {}) => ({ schema_version: 1, data: { snapshot_at: "2030-01-01T00:00:00Z", items, next_cursor, ...extra }, warnings: [] });
    const firstCase = { ...model.sellingCase!, latest_evaluation_batch_id: null };
    const secondCase = { ...firstCase, selling_case_id: 23, selling_case_revision_id: 24 };
    const caseCards = vi.fn().mockResolvedValueOnce(page([firstCase], "case-next")).mockResolvedValueOnce(page([firstCase], "bad-next")).mockResolvedValueOnce(page([secondCase], null));
    const controller = new AppController({
      auth: { getSession: vi.fn().mockResolvedValue({ data: { session: { user: { id: "11111111-1111-4111-8111-111111111111" } } }, error: null }), signInWithPassword: vi.fn(), signOut: vi.fn(), onAuthStateChange: () => ({ data: { subscription: { unsubscribe: vi.fn() } } }) },
      sensitiveState: { clearAll: vi.fn() }, commandRunner: { clearMemory: vi.fn(), pending: vi.fn().mockReturnValue(null), recover: vi.fn(), retryConfirmedAbsent: vi.fn(), retireConfirmedAbsent: vi.fn() },
      ppl: { capabilities: vi.fn().mockResolvedValue({ schema_version: 1, data: { member_state: "owner", feature_status: "active", can_mutate: true, initial_format_status: "manual_only" }, warnings: [] }), referenceData: vi.fn().mockResolvedValue(page([], null)), choiceSetCards: vi.fn().mockResolvedValue(page([], null)) },
      selling: { capabilities: vi.fn().mockResolvedValue({ schema_version: 1, data: { member_state: "owner", feature_status: "active", can_mutate: true, owner_ruling_required: false }, warnings: [] }), products: vi.fn().mockResolvedValue(page(model.products, null)), caseCards, hsOfferCards: vi.fn().mockResolvedValue(page([], null, { selling_case_id: 23, selling_case_revision_id: 24 })), scenarioRequirements: vi.fn().mockResolvedValue(page([], null)), revisionHistory: vi.fn(({ kind }: { kind: string }) => Promise.resolve(page([], null, { selling_case_id: 23, kind }))) },
      owner: { status: vi.fn().mockResolvedValue({ schema_version: 1, data: { member_state: "owner", can_mutate: true }, warnings: [] }) }, isOnline: () => true,
    });
    await controller.start();
    await controller.loadSellingWorkspaceSources();
    await expect(controller.loadSellingWorkspacePage("cases", "case-next")).rejects.toThrow("판매 판단 응답을 표시할 수 없습니다");
    await expect(controller.loadSellingWorkspacePage("cases", "case-next")).resolves.toMatchObject({ data: { items: [expect.objectContaining({ selling_case_revision_id: 24 })] } });
    await expect(controller.selectSellingCase(23, 24)).resolves.toMatchObject({ selectedSellingCaseRevisionId: 24 });
  });

  it("rejects a case page that returns after selection starts without advancing hidden inventory", async () => {
    const page = (items: readonly unknown[], next_cursor: string | null, extra: Record<string, unknown> = {}) => ({ schema_version: 1, data: { snapshot_at: "2030-01-01T00:00:00Z", items, next_cursor, ...extra }, warnings: [] });
    const firstCase = { ...model.sellingCase!, latest_evaluation_batch_id: null };
    const secondCase = { ...firstCase, selling_case_id: 23, selling_case_revision_id: 24 };
    let releaseCasePage: ((value: unknown) => void) | undefined;
    let releaseSelection: ((value: unknown) => void) | undefined;
    const caseCards = vi.fn()
      .mockResolvedValueOnce(page([firstCase], "case-next"))
      .mockImplementationOnce(() => new Promise((resolve) => { releaseCasePage = resolve; }))
      .mockResolvedValueOnce(page([secondCase], null));
    const hsOfferCards = vi.fn(({ state }: { state: string | null }) => state === null
      ? new Promise((resolve) => { releaseSelection = resolve; })
      : Promise.resolve(page([], null, { selling_case_id: 21, selling_case_revision_id: 22 })));
    const controller = new AppController({
      auth: { getSession: vi.fn().mockResolvedValue({ data: { session: { user: { id: "11111111-1111-4111-8111-111111111111" } } }, error: null }), signInWithPassword: vi.fn(), signOut: vi.fn(), onAuthStateChange: () => ({ data: { subscription: { unsubscribe: vi.fn() } } }) },
      sensitiveState: { clearAll: vi.fn() }, commandRunner: { clearMemory: vi.fn(), pending: vi.fn().mockReturnValue(null), recover: vi.fn(), retryConfirmedAbsent: vi.fn(), retireConfirmedAbsent: vi.fn() },
      ppl: { capabilities: vi.fn().mockResolvedValue({ schema_version: 1, data: { member_state: "owner", feature_status: "active", can_mutate: true, initial_format_status: "manual_only" }, warnings: [] }), referenceData: vi.fn().mockResolvedValue(page([], null)), choiceSetCards: vi.fn().mockResolvedValue(page([], null)) },
      selling: { capabilities: vi.fn().mockResolvedValue({ schema_version: 1, data: { member_state: "owner", feature_status: "active", can_mutate: true, owner_ruling_required: false }, warnings: [] }), products: vi.fn().mockResolvedValue(page(model.products, null)), caseCards, hsOfferCards, scenarioRequirements: vi.fn().mockResolvedValue(page([], null)), revisionHistory: vi.fn(({ kind }: { kind: string }) => Promise.resolve(page([], null, { selling_case_id: 21, kind }))) },
      owner: { status: vi.fn().mockResolvedValue({ schema_version: 1, data: { member_state: "owner", can_mutate: true }, warnings: [] }) }, isOnline: () => true,
    });
    await controller.start();
    await controller.loadSellingWorkspaceSources();
    const latePage = controller.loadSellingWorkspacePage("cases", "case-next");
    const selection = controller.selectSellingCase(21, 22);
    releaseCasePage?.(page([secondCase], null));
    const latePageOutcome = await latePage.then(() => "resolved", () => "rejected");
    releaseSelection?.(page([], null, { selling_case_id: 21, selling_case_revision_id: 22 }));
    await selection;
    expect(latePageOutcome).toBe("rejected");
    await expect(controller.loadSellingWorkspacePage("cases", "case-next")).resolves.toMatchObject({ data: { items: [expect.objectContaining({ selling_case_revision_id: 24 })] } });
  });

  it("rehydrates a paged selected case before the post-command refresh", async () => {
    const page = (items: readonly unknown[], next_cursor: string | null) => ({ schema_version: 1, data: { snapshot_at: "2030-01-01T00:00:00Z", items, next_cursor }, warnings: [] });
    const firstCase = { ...model.sellingCase!, latest_evaluation_batch_id: null };
    const secondCase = { ...firstCase, selling_case_id: 23, selling_case_revision_id: 24, title: "페이지 2 판단" };
    const updatedCase = { ...secondCase, title: "갱신된 페이지 2 판단" };
    const base = { products: page(model.products, null), channels: page([], null), vendors: page([], null), programs: page([], null), choiceSets: page([], null), cases: page([firstCase], "case-next"), hsOffers: null, scenarioRequirements: null, recommendation: null, evidence: [], history: [] };
    const pageTwo = page([secondCase], null);
    const refreshedPageTwo = page([updatedCase], null);
    let continuationCalls = 0;
    let refreshedInventory = false;
    const loadSellingWorkspacePage = vi.fn(async () => {
      continuationCalls += 1;
      if (continuationCalls === 2) refreshedInventory = true;
      return continuationCalls === 1 ? pageTwo : refreshedPageTwo;
    });
    const selectedBefore = { ...base, cases: { schema_version: 1, data: { snapshot_at: "2030-01-01T00:00:00Z", items: [firstCase, secondCase], next_cursor: null }, warnings: [] }, selectedSellingCaseId: 23, selectedSellingCaseRevisionId: 24, hsOffers: page([], null), scenarioRequirements: { schema_version: 1, data: { snapshot_at: "2030-01-01T00:00:00Z", items: [], next_cursor: null, formula_version_id: 91 }, warnings: [] } };
    const selectedAfter = { ...selectedBefore, cases: { schema_version: 1, data: { snapshot_at: "2030-01-01T00:00:00Z", items: [firstCase, updatedCase], next_cursor: null }, warnings: [] } };
    let selectionCalls = 0;
    const selectSellingCase = vi.fn(async () => {
      selectionCalls += 1;
      if (selectionCalls === 2 && !refreshedInventory) throw new Error("판매 판단을 선택할 수 없습니다");
      return selectionCalls === 1 ? selectedBefore : selectedAfter;
    });
    const executeSellingCommand = vi.fn().mockResolvedValue({ schema_version: 1, request_id: "44444444-4444-4444-8444-444444444444", replayed: false, data: { selling_case_id: 23, selling_case_revision_id: 24 }, warnings: [] });
    const user = userEvent.setup();
    render(<DecisionWorkspaceCenter controller={{ loadSellingWorkspaceSources: vi.fn().mockResolvedValue(base), loadSellingWorkspacePage, selectSellingCase, executeSellingCommand }} canMutate />);
    const continuation = await screen.findByRole("region", { name: "페이지 이어보기" });
    await user.click(within(continuation).getByRole("button", { name: "더 보기" }));
    await user.selectOptions(screen.getByLabelText("기존 판매 판단"), "24");
    await vi.waitFor(() => expect(screen.getByLabelText("판단 제목")).toHaveValue("페이지 2 판단"));
    await user.click(screen.getByRole("button", { name: "상품 판매 구성 저장" }));
    await vi.waitFor(() => expect(screen.getByLabelText("기존 판매 판단")).toHaveValue("24"));
    expect(screen.getByRole("option", { name: "합성 상품 · 갱신된 페이지 2 판단" })).toBeInTheDocument();
    expect(loadSellingWorkspacePage).toHaveBeenNthCalledWith(2, "cases", "case-next");
  });

  it("serializes selection and command refresh through one decision-operation fence", async () => {
    const page = (items: readonly unknown[]) => ({ schema_version: 1, data: { snapshot_at: "2030-01-01T00:00:00Z", items, next_cursor: null }, warnings: [] });
    const selected = { selectedSellingCaseId: 21, selectedSellingCaseRevisionId: 22, products: page(model.products), channels: page([]), vendors: page([]), programs: page([]), choiceSets: page([]), cases: page([model.sellingCase]), hsOffers: page(model.hsOffers), scenarioRequirements: { schema_version: 1, data: { snapshot_at: "2030-01-01T00:00:00Z", items: [], next_cursor: null, formula_version_id: 91 }, warnings: [] }, recommendation: null, evidence: [], history: [] };
    let release: ((value: unknown) => void) | undefined;
    const executeSellingCommand = vi.fn(() => new Promise((resolve) => { release = resolve; }));
    const controller = { loadSellingWorkspaceSources: vi.fn().mockResolvedValue(selected), selectSellingCase: vi.fn().mockResolvedValue(selected), loadSellingWorkspacePage: vi.fn(), executeSellingCommand };
    render(<DecisionWorkspaceCenter controller={controller} canMutate />);
    await screen.findByDisplayValue("합성 판매 판단");
    fireEvent.click(screen.getByRole("button", { name: "상품 판매 구성 저장" }));
    fireEvent.click(screen.getByRole("button", { name: "상품 판매 구성 저장" }));
    expect(screen.getByLabelText("기존 판매 판단")).toBeDisabled();
    await act(async () => {
      release?.({ schema_version: 1, request_id: "44444444-4444-4444-8444-444444444444", replayed: false, data: { selling_case_id: 21, selling_case_revision_id: 22 }, warnings: [] });
      await Promise.resolve();
    });
    await vi.waitFor(() => expect(screen.getByLabelText("기존 판매 판단")).toBeEnabled());
    expect(executeSellingCommand).toHaveBeenCalledOnce();
  });

  it("clears every keep-mounted case-scoped draft on an exact case revision change", async () => {
    const secondCase = { ...model.sellingCase!, selling_case_revision_id: 23, title: "두 번째 판매 판단" };
    const view = render(<SellingDecisionWorkspace state={{ kind: "ready", model }} canMutate actions={{ execute: vi.fn() }} />);
    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: "2. 홈쇼핑 제안" }));
    await user.type(screen.getByLabelText("방송 시작 UTC"), "임시 홈쇼핑");
    await user.click(screen.getByRole("button", { name: "3. PPL 선택지" }));
    await user.type(screen.getByLabelText("PPL 프로그램"), "임시 PPL");
    await user.click(screen.getByRole("button", { name: "4. 추천" }));
    await user.type(screen.getByLabelText("시나리오 출처 참조"), "임시 시나리오");
    await user.type(screen.getByLabelText("소유자 의향 사유"), "임시 의향");
    view.rerender(<SellingDecisionWorkspace state={{ kind: "ready", model: { ...model, sellingCase: secondCase } }} canMutate actions={{ execute: vi.fn() }} />);
    await user.click(screen.getByRole("button", { name: "2. 홈쇼핑 제안" }));
    expect(screen.getByLabelText("방송 시작 UTC")).toHaveValue("");
    await user.click(screen.getByRole("button", { name: "3. PPL 선택지" }));
    expect(screen.getByLabelText("PPL 프로그램")).toHaveValue("");
    await user.click(screen.getByRole("button", { name: "4. 추천" }));
    expect(screen.getByLabelText("시나리오 출처 참조")).toHaveValue("");
    expect(screen.getByLabelText("소유자 의향 사유")).toHaveValue("");
  });

  it("revalidates a concurrent clear recovery instead of publishing a blank recovery phase", async () => {
    const { controller, commandRunner } = directCommandHarness();
    await controller.start();
    const pending = { namespace: "selling_workflow" as const, operation: "create_selling_case" as const, request_id: "33333333-3333-4333-8333-333333333333", created_at: "2030-01-01T00:00:00Z" };
    commandRunner.execute.mockRejectedValueOnce(new AmbiguousCommandError());
    commandRunner.pending.mockReturnValueOnce(pending).mockReturnValue(null);
    commandRunner.recover.mockResolvedValueOnce({ kind: "clear" });
    const body = { case_key: "synthetic-case", product_id: 11, title: "합성 판단", sale_price: "1000", unit_or_set_cost: "500", available_units: 1, promotion_description: null, other_constraints: null, decision_deadline: null, source_ref: null, confirmation_reason: "합성 확인" };
    await expect(controller.executeSellingCommand("create_selling_case", (requestId) => ({ schema_version: 1, request_id: requestId, expected_head_id: null, body }))).rejects.toThrow("명령 결과를 확인해 주세요");
    expect(controller.getSnapshot()).toMatchObject({ phase: "ready", pending: null, recovery: null, canMutateDecision: true });
  });

  it("preserves complete history identity with collision-safe cross-kind rendering", async () => {
    const page = (items: readonly unknown[], extra: Record<string, unknown> = {}) => ({ schema_version: 1, data: { snapshot_at: "2030-01-01T00:00:00Z", items, next_cursor: null, ...extra }, warnings: [] });
    const historyItem = (kind: string, entityId: number) => ({ history_item_id: 1, kind, entity_id: entityId, revision_id: entityId + 1, supersedes_revision_id: entityId - 1, state: "sealed", reason: "합성 이력", actor_id: "11111111-1111-4111-8111-111111111111", recorded_at: "2030-01-01T00:00:00Z" });
    const sources = { selectedSellingCaseId: 21, selectedSellingCaseRevisionId: 22, products: page(model.products), channels: page([]), vendors: page([]), programs: page([]), choiceSets: page([]), cases: page([model.sellingCase]), hsOffers: page(model.hsOffers), scenarioRequirements: page([], { formula_version_id: 91 }), recommendation: { schema_version: 1, data: { ...model.recommendation!, next_cursor: null }, warnings: [] }, evidence: [], history: [page([historyItem("selling_case", 21)]), page([historyItem("hs_offer", 31)])] };
    render(<DecisionWorkspaceCenter surface="evidence" controller={{ loadSellingWorkspaceSources: vi.fn().mockResolvedValue(sources), loadSellingWorkspacePage: vi.fn(), executeSellingCommand: vi.fn() }} canMutate={false} />);
    await screen.findByDisplayValue("합성 판매 판단");
    const history = screen.getByRole("region", { name: "변경 이력" });
    expect(within(history).getAllByRole("listitem")).toHaveLength(2);
    expect(history).toHaveTextContent("selling_case #21 · 리비전 #22 · 이전 #20");
    expect(history).toHaveTextContent("hs_offer #31 · 리비전 #32 · 이전 #30");
    expect(history).toHaveTextContent("행위자 11111111-1111-4111-8111-111111111111");
  });

  it.each([
    ["loading", "판단 정보를 불러오고 있습니다"], ["empty", "판단을 시작할 상품이 없습니다"],
    ["unavailable", "현재 판단 정보를 사용할 수 없습니다"], ["permission", "현재 계정은 읽기만 가능합니다"],
    ["offline", "인터넷 연결이 필요합니다"], ["recovery", "보류 명령을 먼저 확인해 주세요"],
  ] as const)("fails closed for %s state", (kind, copy) => {
    render(<SellingDecisionWorkspace state={{ kind }} canMutate={false} actions={{ execute: vi.fn() }} />);
    expect(screen.getByText(copy)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "공동 평가 봉인" })).not.toBeInTheDocument();
  });
});
