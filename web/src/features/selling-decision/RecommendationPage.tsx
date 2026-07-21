import { useState } from "react";

import { formatNullableKrw, formatUtc } from "../../components/format";
import { FieldError } from "../../components/FieldError";
import { StatusBadge } from "../../components/StatusBadge";
import { mapPackageScenariosDraft, mapSealDraft } from "./drafts";
import { OwnerDecisionPanel } from "./OwnerDecisionPanel";
import { RevisionHistory } from "./RevisionHistory";
import type { SellingWorkspaceActions, SellingWorkspaceModel } from "./SellingDecisionWorkspace";

export function RecommendationPage({ model, canMutate, actions }: { readonly model: SellingWorkspaceModel; readonly canMutate: boolean; readonly actions: SellingWorkspaceActions }) {
  const recommendation = model.recommendation;
  const [scenarioValues, setScenarioValues] = useState<Record<string, { readonly downside: string; readonly base: string; readonly upside: string }>>({});
  const [scenarioSourceRef, setScenarioSourceRef] = useState("");
  const [scenarioRationale, setScenarioRationale] = useState("");
  const [scenarioConfirmation, setScenarioConfirmation] = useState("");
  const editableRules = model.scenarioRequirements.flatMap((requirement) => requirement.rules.filter((rule) => rule.input_allowed && rule.formula_rule_id !== null && rule.metric_code !== null && rule.unit_code !== null).map((rule) => ({ requirement, rule, key: requirement.candidate_ref + "-" + rule.formula_rule_id })));
  const structurallyComplete = editableRules.length > 0 && editableRules.every((entry) => {
    const values = scenarioValues[entry.key];
    return values !== undefined && values.downside !== "" && values.base !== "" && values.upside !== "";
  });
  const allServerRulesRepresented = model.scenarioRequirements.length > 0 && model.scenarioRequirements.every((requirement) => requirement.rules.every((rule) => !rule.input_allowed || (rule.formula_rule_id !== null && rule.metric_code !== null && rule.unit_code !== null)));
  const canRecordScenario = canMutate && model.sellingCase !== null && model.formulaVersionId != null && model.scenarioRequirementsComplete && allServerRulesRepresented && structurallyComplete && scenarioSourceRef.trim() !== "" && scenarioRationale.trim() !== "" && scenarioConfirmation.trim() !== "";

  function recordScenarios() {
    const current = model.sellingCase;
    if (!canRecordScenario || current === null || model.formulaVersionId == null) return;
    const formulaVersionId = model.formulaVersionId;
    void actions.execute("record_selling_package_manual_scenarios", (requestId) => mapPackageScenariosDraft(requestId, {
      sellingCaseRevisionId: current.selling_case_revision_id, priorScenarioSetId: current.latest_scenario_set_id,
      formulaVersionId,
      baselines: editableRules.map((entry) => ({ client_ref: entry.key, hs_offer_revision_id: entry.requirement.hs_offer_revision_id, ppl_offer_revision_id: entry.requirement.ppl_offer_revision_id, ppl_mode: entry.requirement.ppl_mode, formula_rule_id: entry.rule.formula_rule_id!, metric_code: entry.rule.metric_code!, unit_code: entry.rule.unit_code!, source_ref: scenarioSourceRef, assumption_rationale: scenarioRationale })),
      values: editableRules.flatMap((entry) => {
        const values = scenarioValues[entry.key]!;
        return [{ baseline_client_ref: entry.key, scenario: "downside" as const, value: values.downside }, { baseline_client_ref: entry.key, scenario: "base" as const, value: values.base }, { baseline_client_ref: entry.key, scenario: "upside" as const, value: values.upside }];
      }),
      confirmationReason: scenarioConfirmation,
    }).command);
  }

  function seal() {
    const current = model.sellingCase;
    if (!canMutate || current === null) return;
    void actions.execute("seal_selling_package_evaluation", (requestId) => mapSealDraft(requestId, current.selling_case_id, current.selling_case_revision_id).command);
  }

  return (
    <section aria-labelledby="recommendation-title">
      <h2 id="recommendation-title">서버 봉인 추천</h2>
      <section aria-label="시나리오 입력"><h3>서버 요구 시나리오</h3>
        {editableRules.map((entry) => { const values = scenarioValues[entry.key] ?? { downside: "", base: "", upside: "" }; const update = (field: "downside" | "base" | "upside", value: string) => setScenarioValues((current) => ({ ...current, [entry.key]: { downside: field === "downside" ? value : values.downside, base: field === "base" ? value : values.base, upside: field === "upside" ? value : values.upside } })); return <fieldset key={entry.key}><legend>{entry.requirement.candidate_ref} · {entry.rule.metric_code}</legend><label>하방 값<input required aria-invalid={values.downside === ""} aria-describedby="scenario-fields-error" aria-label={entry.key + " 하방 값"} inputMode="decimal" value={values.downside} disabled={!canMutate} onChange={(event) => update("downside", event.currentTarget.value)} /></label><label>기준 값<input required aria-invalid={values.base === ""} aria-describedby="scenario-fields-error" aria-label={entry.key + " 기준 값"} inputMode="decimal" value={values.base} disabled={!canMutate} onChange={(event) => update("base", event.currentTarget.value)} /></label><label>상방 값<input required aria-invalid={values.upside === ""} aria-describedby="scenario-fields-error" aria-label={entry.key + " 상방 값"} inputMode="decimal" value={values.upside} disabled={!canMutate} onChange={(event) => update("upside", event.currentTarget.value)} /></label></fieldset>; })}
        <label>시나리오 출처 참조<input required aria-invalid={scenarioSourceRef.trim() === ""} aria-describedby="scenario-fields-error" value={scenarioSourceRef} disabled={!canMutate} onChange={(event) => setScenarioSourceRef(event.currentTarget.value)} /></label><label>시나리오 가정 근거<textarea required aria-invalid={scenarioRationale.trim() === ""} aria-describedby="scenario-fields-error" value={scenarioRationale} disabled={!canMutate} onChange={(event) => setScenarioRationale(event.currentTarget.value)} /></label><label>시나리오 확인 사유<textarea required aria-invalid={scenarioConfirmation.trim() === ""} aria-describedby="scenario-fields-error" value={scenarioConfirmation} disabled={!canMutate} onChange={(event) => setScenarioConfirmation(event.currentTarget.value)} /></label>
        <FieldError id="scenario-fields-error" message={!canRecordScenario ? "서버 요구 시나리오 값과 출처, 근거, 확인 사유를 입력해 주세요" : null} />
        {!model.scenarioRequirementsComplete || !allServerRulesRepresented ? <p role="alert">서버 시나리오 요구사항을 완전하게 표시할 수 없습니다</p> : null}
        <button type="button" disabled={!canRecordScenario} onClick={recordScenarios}>패키지 시나리오 기록</button>
      </section>
      <button type="button" disabled={!canMutate || model.sellingCase === null} onClick={seal}>공동 평가 봉인</button>
      {recommendation === null ? <p>봉인된 추천이 없습니다</p> : <>
        <p><StatusBadge tone={recommendation.stale ? "caution" : "positive"}>{recommendation.stale ? "오래된 봉인" : "봉인됨"}</StatusBadge> 판단 기준 시각 {formatUtc(recommendation.decision_cutoff_at)}</p>
        <section aria-label="봉인 메타데이터"><h3>봉인 메타데이터</h3><p>평가 배치 {"#" + recommendation.evaluation_batch_id} · 판매 판단 {"#" + recommendation.selling_case_id} · 리비전 {"#" + recommendation.selling_case_revision_id} · 공식 {"#" + recommendation.formula_version_id} · 위험 정책 {"#" + recommendation.risk_policy_id} · 정책 활성화 {"#" + recommendation.policy_activation_id}</p><p>스냅샷 {formatUtc(recommendation.snapshot_at)} · {recommendation.snapshot_hash_contract} · {recommendation.snapshot_sha256}</p></section>
        {recommendation.winner === null ? <p>서버 우승 후보가 없습니다</p> : <p aria-label="서버 우승 후보">서버 우승: 홈쇼핑 {"#" + recommendation.winner.hs_offer_revision_id} · {recommendation.winner.ppl_mode === "no_ppl" ? "PPL 없음" : "PPL #" + recommendation.winner.ppl_offer_revision_id} · {recommendation.winner.manual_policy_action}</p>}
        <section aria-label="계산 결과"><h3>계산 결과</h3><table aria-label="서버 순위"><thead><tr><th scope="col">순위</th><th scope="col">홈쇼핑</th><th scope="col">PPL</th><th scope="col">행동</th><th scope="col">총비용</th><th scope="col">하방</th><th scope="col">기준</th><th scope="col">상방</th><th scope="col">손익분기</th><th scope="col">상한</th></tr></thead><tbody>
          {recommendation.items.map((item) => <tr key={item.package_evaluation_id}><td>{item.rank}</td><td>{"#" + item.hs_offer_revision_id}</td><td>{item.ppl_mode === "no_ppl" ? "PPL 없음" : "#" + item.ppl_offer_revision_id}</td><td>{item.manual_policy_action}</td><td>{formatNullableKrw(item.total_committed_cost)}</td><td>{formatNullableKrw(item.downside_profit)}</td><td>{formatNullableKrw(item.base_profit)}</td><td>{formatNullableKrw(item.upside_profit)}</td><td>{formatNullableKrw(item.required_contribution_to_break_even)}</td><td>{formatNullableKrw(item.scenario_based_quote_ceiling)}</td></tr>)}
        </tbody></table></section>
        <section aria-label="전체 평가 결과"><h3>전체 평가 결과</h3>{recommendation.items.map((item) => <article key={item.package_evaluation_id} aria-label={"평가 #" + item.package_evaluation_id + " 전체 결과"}>
          <h4>평가 {"#" + item.package_evaluation_id} · 순위 {item.rank}</h4>
          <p>홈쇼핑 제안 {"#" + item.hs_offer_revision_id} · HS 채널 {"#" + item.hs_channel_id} · {formatUtc(item.hs_start)}~{formatUtc(item.hs_end)}</p>
          <p>{item.ppl_mode === "no_ppl" ? "PPL 없음" : "PPL 제안 #" + item.ppl_offer_revision_id + " · PPL 채널 #" + item.ppl_channel_id + " · PPL 프로그램 #" + item.ppl_program_id + " · " + formatUtc(item.ppl_start!) + "~" + formatUtc(item.ppl_end!) + " · 시간차 " + item.ppl_timing_hours}</p>
          <p>HS 수수료 {formatNullableKrw(item.hs_commission_amount)} · HS 고정비 {formatNullableKrw(item.hs_fixed_fee)} · PPL 총비용 {formatNullableKrw(item.ppl_all_in_cost)} · 총 약정 비용 {formatNullableKrw(item.total_committed_cost)}</p>
          <p>하방 기여 {formatNullableKrw(item.downside_contribution)} · 기준 기여 {formatNullableKrw(item.base_contribution)} · 상방 기여 {formatNullableKrw(item.upside_contribution)} · 하방 이익 {formatNullableKrw(item.downside_profit)} · 기준 이익 {formatNullableKrw(item.base_profit)} · 상방 이익 {formatNullableKrw(item.upside_profit)}</p>
          <p>손익분기 필요 기여 {formatNullableKrw(item.required_contribution_to_break_even)} · 시나리오 견적 상한 {formatNullableKrw(item.scenario_based_quote_ceiling)} · 행동 {item.manual_policy_action} · 근거 등급 {item.evidence_grade}</p>
          <p>동률 기준 행동 순서 {item.tie_break.action_precedence} · 기준 이익 {formatNullableKrw(item.tie_break.base_profit)} · 하방 이익 {formatNullableKrw(item.tie_break.downside_profit)} · 총비용 {formatNullableKrw(item.tie_break.total_committed_cost)} · HS 시작 {formatUtc(item.tie_break.hs_start)} · HS 제안 {"#" + item.tie_break.hs_offer_revision_id} · PPL 제안 또는 0 {item.tie_break.ppl_offer_revision_id_or_zero}</p>
          <p>이유 {item.reason_codes.join(", ") || "없음"} · 누락 {item.missing_fields.map((entry) => entry.code + " " + entry.path + " 범위 " + (entry.scope_id === null ? "없음" : "#" + entry.scope_id)).join(", ") || "없음"}</p>
        </article>)}</section>
        <section aria-label="불확실성"><h3>불확실성</h3>{recommendation.items.map((item) => <p key={item.package_evaluation_id}>{"#" + item.rank} 근거 등급 {item.evidence_grade} · 이유 {item.reason_codes.join(", ") || "없음"} · 누락 {item.missing_fields.map((entry) => entry.code).join(", ") || "없음"}</p>)}</section>
        <RevisionHistory items={model.history} />
        <OwnerDecisionPanel model={model} recommendation={recommendation} canMutate={canMutate} actions={actions} />
      </>}
    </section>
  );
}
