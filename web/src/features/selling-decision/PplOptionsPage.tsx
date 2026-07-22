import { useEffect, useRef, useState } from "react";
import { decodeCommandResponse } from "../../api/decoders";
import { FieldError } from "../../components/FieldError";
import { StatusBadge } from "../../components/StatusBadge";
import { mapCandidateLinksDraft, mapPplOfferDraft } from "./drafts";
import { formatKoreanDateTime } from "./selling-copy";
import type { SellingWorkspaceActions, SellingWorkspaceModel } from "./SellingDecisionWorkspace";

interface RecordedPplRevision { readonly choiceSetId: number; readonly offerRevisionId: number; readonly deliverableIds: readonly number[] }
interface StagedPplCandidate extends RecordedPplRevision { readonly hsOfferRevisionId: number; readonly choiceSetRevisionId: number; readonly sourceRef: string; readonly vendorName: string; readonly programName: string; readonly channelId: number; readonly start: string; readonly end: string; readonly quoteExpiry: string; readonly sourceQuote: string; readonly baseQuote: string; readonly vatBasis: string; readonly quotedVat: string; readonly nonrecoverableVat: string; readonly agencyFee: string; readonly productionCost: string; readonly otherCost: string; readonly placementMode: string; readonly integrationLevel: string; readonly usageRights: string; readonly cancellationTerms: string; readonly makeGoodTerms: string; readonly constraintValue: string; readonly constraintReason: string }
function isRecord(value: unknown): value is Record<string, unknown> { return typeof value === "object" && value !== null && !Array.isArray(value); }

function bookingLabel(start: string, end: string): string {
  const startTime = Date.parse(start);
  const endTime = Date.parse(end);
  return start.trim() !== "" && end.trim() !== "" && Number.isFinite(startTime) && Number.isFinite(endTime) && endTime > startTime
    ? `${formatKoreanDateTime(start)}~${formatKoreanDateTime(end)}`
    : "시간 정보 필요";
}

function recordedPplRevision(value: unknown): RecordedPplRevision {
  const result = decodeCommandResponse("record_ppl_offer_revision", value).data;
  if (!isRecord(result) || result.state !== "confirmed" || typeof result.offer_revision_id !== "number" || !Array.isArray(result.deliverable_ids)) throw new Error("확정된 PPL 기록만 연결할 수 있습니다");
  const deliverableIds: number[] = [];
  for (const entry of result.deliverable_ids) {
    if (!isRecord(entry) || typeof entry.deliverable_id !== "number") throw new Error("PPL 기록 결과를 표시할 수 없습니다");
    deliverableIds.push(entry.deliverable_id);
  }
  if (typeof result.choice_set_id !== "number") throw new Error("PPL 기록 결과를 표시할 수 없습니다");
  return { choiceSetId: result.choice_set_id, offerRevisionId: result.offer_revision_id, deliverableIds };
}

export function PplOptionsPage({ model, canMutate, actions }: { readonly model: SellingWorkspaceModel; readonly canMutate: boolean; readonly actions: SellingWorkspaceActions }) {
  const context = model.pplDraftContext ?? null;
  const [selectedChoiceSetRevisionId, setSelectedChoiceSetRevisionId] = useState("");
  const [programName, setProgramName] = useState("");
  const [channelId, setChannelId] = useState("");
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [sourceQuote, setSourceQuote] = useState("");
  const [baseQuote, setBaseQuote] = useState("");
  const [vatBasis, setVatBasis] = useState<"included" | "excluded" | "not_applicable" | "unknown" | "">("");
  const [quotedVat, setQuotedVat] = useState("");
  const [nonrecoverableVat, setNonrecoverableVat] = useState("");
  const [agencyFee, setAgencyFee] = useState("");
  const [productionCost, setProductionCost] = useState("");
  const [otherCost, setOtherCost] = useState("");
  const [usageRights, setUsageRights] = useState("");
  const [cancellationTerms, setCancellationTerms] = useState("");
  const [makeGoodTerms, setMakeGoodTerms] = useState("");
  const [quoteExpiry, setQuoteExpiry] = useState("");
  const [sourceRef, setSourceRef] = useState("");
  const [placementMode, setPlacementMode] = useState<"studio" | "prerecorded" | "live_remote" | "package" | "other" | "">("");
  const [integrationLevel, setIntegrationLevel] = useState<"mention" | "close_up" | "demonstration" | "storyline" | "other" | "">("");
  const [constraintValue, setConstraintValue] = useState<"pass" | "fail" | "unknown" | "">("");
  const [constraintReason, setConstraintReason] = useState("");
  const [selectedHsOfferRevisionId, setSelectedHsOfferRevisionId] = useState("");
  const [stagedCandidates, setStagedCandidates] = useState<readonly StagedPplCandidate[]>([]);
  const [candidateSetReason, setCandidateSetReason] = useState("");
  const [commandError, setCommandError] = useState<string | null>(null);
  const stagedCaseRevisionRef = useRef(model.sellingCase?.selling_case_revision_id ?? null);
  useEffect(() => {
    const currentRevision = model.sellingCase?.selling_case_revision_id ?? null;
    if (stagedCaseRevisionRef.current !== currentRevision) {
      stagedCaseRevisionRef.current = currentRevision;
      setStagedCandidates([]);
      setCandidateSetReason("");
      setCommandError(null);
    }
    return () => { stagedCaseRevisionRef.current = null; };
  }, [model.sellingCase?.selling_case_revision_id]);
  const selectedChoiceSet = context?.choiceSets.find((choice) => String(choice.choiceSetRevisionId) === selectedChoiceSetRevisionId) ?? null;
  const selectedChannel = context?.channelOptions.find((item) => String(item.id) === channelId)?.id ?? null;
  const incomplete = selectedChoiceSet === null || programName === "" || selectedChannel === null || start === "" || end === "" || quoteExpiry === "" || sourceRef === "" || placementMode === "" || integrationLevel === "" || constraintValue === "" || constraintReason === "" || vatBasis === "" || sourceQuote === "" || baseQuote === "" || quotedVat === "" || nonrecoverableVat === "" || agencyFee === "" || productionCost === "" || otherCost === "" || usageRights === "" || cancellationTerms === "" || makeGoodTerms === "";
  function record() {
    if (!canMutate || selectedChoiceSet === null || selectedChannel === null || vatBasis === "" || placementMode === "" || integrationLevel === "" || constraintValue === "" || incomplete) return;
    const choiceSetId = selectedChoiceSet.choiceSetId;
    const channel = selectedChannel;
    const hsOfferRevisionId = chosenHsOfferRevisionId;
    const caseRevisionId = stagedCaseRevisionRef.current;
    if (hsOfferRevisionId === null || caseRevisionId === null) return;
    setCommandError(null);
    void actions.execute("record_ppl_offer_revision", (requestId) => mapPplOfferDraft(requestId, {
      mode: "create", choiceSetId, optionId: "", offerRevisionId: "", optionKey: "ppl-" + requestId,
      quoteExpiry, sourceQuotedAmount: sourceQuote, quotedBaseAmount: baseQuote, quoteVatBasis: vatBasis, quotedVatAmount: quotedVat,
      nonrecoverableVatAmount: nonrecoverableVat, agencyFee, productionCost, otherCost, state: "confirmed",
      sourceDocumentSha256: "", sourceRef, revisionReason: "최초 기록", deliverables: [{
        client_ref: "deliverable-" + requestId, channel_id: channel,
        program: { mode: "keep_raw", program_id: null, raw_title: programName, reason: "소유자 입력 프로그램" },
        proposed_air_start: start, proposed_air_end: end, placement_mode: placementMode, integration_level: integrationLevel,
        duration_seconds: null, exposure_count: null, product_used_by_cast: null, brand_name_spoken: null,
        close_up_guaranteed: null, category_exclusivity: null, replay_included: null, ott_included: null,
        online_clip_included: null, clip_usage_rights: usageRights, make_good_terms: makeGoodTerms,
        cancellation_terms: cancellationTerms, guarantee_text: null, notes: null,
      }], constraintFacts: [{ constraint_code: "timing_operationally_usable", value: constraintValue, scope_type: "offer", target_id: null, deliverable_client_ref: null, source_ref: sourceRef, confirmation_reason: constraintReason }],
    })).then((result) => {
      const receipt = recordedPplRevision(result);
      if (receipt.choiceSetId !== choiceSetId || stagedCaseRevisionRef.current !== caseRevisionId) throw new Error("PPL 선택 집합이 일치하지 않습니다");
      setStagedCandidates((current) => [...current, { ...receipt, hsOfferRevisionId, choiceSetRevisionId: selectedChoiceSet.choiceSetRevisionId, sourceRef, vendorName: selectedChoiceSet.vendorName, programName, channelId: channel, start, end, quoteExpiry, sourceQuote, baseQuote, vatBasis, quotedVat, nonrecoverableVat, agencyFee, productionCost, otherCost, placementMode, integrationLevel, usageRights, cancellationTerms, makeGoodTerms, constraintValue, constraintReason }]);
    }).catch(() => setCommandError("PPL 기록 결과를 확인할 수 없습니다"));
  }
  const chosenHsOfferRevisionId = selectedHsOfferRevisionId === "" ? null : model.hsOffers.find((offer) => String(offer.hs_offer_revision_id) === selectedHsOfferRevisionId)?.hs_offer_revision_id ?? null;
  function publishCandidateSet() {
    if (!canMutate || candidateSetReason.trim() === "" || model.sellingCase === null) return;
    const current = model.sellingCase;
    setCommandError(null);
    void actions.execute("record_selling_package_candidate_links", (requestId) => mapCandidateLinksDraft(requestId, current.selling_case_revision_id, current.latest_link_set_id, stagedCandidates.map((candidate, index) => ({ clientRef: "link-" + requestId + "-" + (index + 1), hsOfferRevisionId: candidate.hsOfferRevisionId, pplChoiceSetRevisionId: candidate.choiceSetRevisionId, pplOfferRevisionId: candidate.offerRevisionId, pplDeliverableIds: candidate.deliverableIds, sourceRef: candidate.sourceRef })), candidateSetReason).command).catch(() => setCommandError("후보 세트를 게시할 수 없습니다"));
  }
  return (
    <section aria-labelledby="ppl-page-title" className="decision-page panel">
      <header className="page-header"><div><p className="eyebrow">3단계</p><h2 id="ppl-page-title">PPL 선택지</h2><p>각 홈쇼핑 제안에 연결할 실제 PPL 공급사, 프로그램, 채널, 시간, 가격과 조건을 기록합니다.</p></div></header>
      {model.hsOffers.map((offer) => {
        const channelLabel = model.channelOptions?.find((item) => item.id === offer.channel_id)?.label ?? "홈쇼핑 정보 필요";
        const pplCandidates = model.scenarioRequirements.filter((candidate) => candidate.hs_offer_revision_id === offer.hs_offer_revision_id && candidate.ppl_mode === "ppl");
        const hasNoPpl = model.scenarioRequirements.some((candidate) => candidate.hs_offer_revision_id === offer.hs_offer_revision_id && candidate.ppl_mode === "no_ppl") || model.recommendation?.items.some((candidate) => candidate.hs_offer_revision_id === offer.hs_offer_revision_id && candidate.ppl_mode === "no_ppl") === true;
        return <article key={offer.hs_offer_revision_id} className="option-card"><h3>{channelLabel} · {bookingLabel(offer.proposed_start, offer.proposed_end)}</h3><p>{hasNoPpl ? "서버가 반환한 PPL 없음 대안" : "PPL 없음 대안은 아직 서버에서 제공되지 않았습니다"}</p>{pplCandidates.length === 0 ? <p>서버 확인 PPL 후보 없음</p> : <p>서버 확인 PPL 후보 있음</p>}<details><summary>후보 기술 정보</summary>홈쇼핑 제안 {"#" + offer.hs_offer_revision_id}{pplCandidates.map((candidate) => <span key={candidate.candidate_ref}><br />PPL 제안 {"#" + candidate.ppl_offer_revision_id}</span>)}</details></article>;
      })}
      <section className="panel" aria-labelledby="ppl-full-terms-title"><h3 id="ppl-full-terms-title">전체 조건</h3>
        <div className="form-grid"><label>PPL 공급사 선택<select required aria-invalid={selectedChoiceSet === null} aria-describedby="ppl-fields-error" value={selectedChoiceSetRevisionId} disabled={!canMutate} onChange={(event) => setSelectedChoiceSetRevisionId(event.currentTarget.value)}><option value="">공급사 선택</option>{context?.choiceSets.map((choice) => <option key={choice.choiceSetRevisionId} value={choice.choiceSetRevisionId}>{choice.vendorName}</option>)}</select></label><label>연결할 홈쇼핑 제안<select required aria-invalid={chosenHsOfferRevisionId === null} aria-describedby="ppl-fields-error" value={selectedHsOfferRevisionId} disabled={!canMutate} onChange={(event) => setSelectedHsOfferRevisionId(event.currentTarget.value)}><option value="">홈쇼핑 제안 선택</option>{model.hsOffers.map((offer) => { const label = model.channelOptions?.find((item) => item.id === offer.channel_id)?.label ?? "홈쇼핑 정보 필요"; return <option key={offer.hs_offer_revision_id} value={offer.hs_offer_revision_id}>{label} · {bookingLabel(offer.proposed_start, offer.proposed_end)}</option>; })}</select></label><label>PPL 프로그램<input required aria-invalid={programName === ""} aria-describedby="ppl-fields-error" value={programName} disabled={!canMutate} onChange={(event) => setProgramName(event.currentTarget.value)} /></label><label>PPL 채널<select required aria-invalid={selectedChannel === null} aria-describedby="ppl-fields-error" value={channelId} disabled={!canMutate} onChange={(event) => setChannelId(event.currentTarget.value)}><option value="">채널 선택</option>{context?.channelOptions.map((item) => <option key={item.id} value={item.id}>{item.label}</option>)}</select></label><label>PPL 시작 UTC<input required aria-invalid={start === ""} aria-describedby="ppl-fields-error" value={start} disabled={!canMutate} onChange={(event) => setStart(event.currentTarget.value)} /></label><label>PPL 종료 UTC<input required aria-invalid={end === ""} aria-describedby="ppl-fields-error" value={end} disabled={!canMutate} onChange={(event) => setEnd(event.currentTarget.value)} /></label><label>PPL 견적 만료일<input required aria-invalid={quoteExpiry === ""} aria-describedby="ppl-fields-error" type="date" value={quoteExpiry} disabled={!canMutate} onChange={(event) => setQuoteExpiry(event.currentTarget.value)} /></label><label>PPL 출처 참조<input required aria-invalid={sourceRef === ""} aria-describedby="ppl-fields-error" value={sourceRef} disabled={!canMutate} onChange={(event) => setSourceRef(event.currentTarget.value)} /></label><label>배치 방식<select required aria-invalid={placementMode === ""} aria-describedby="ppl-fields-error" value={placementMode} disabled={!canMutate} onChange={(event) => { const value = event.currentTarget.value; setPlacementMode(value === "studio" || value === "prerecorded" || value === "live_remote" || value === "package" || value === "other" ? value : ""); }}><option value="">배치 방식 선택</option><option value="studio">스튜디오</option><option value="prerecorded">사전 녹화</option><option value="live_remote">원격 생방송</option><option value="package">패키지</option><option value="other">기타</option></select></label><label>노출 수준<select required aria-invalid={integrationLevel === ""} aria-describedby="ppl-fields-error" value={integrationLevel} disabled={!canMutate} onChange={(event) => { const value = event.currentTarget.value; setIntegrationLevel(value === "mention" || value === "close_up" || value === "demonstration" || value === "storyline" || value === "other" ? value : ""); }}><option value="">노출 수준 선택</option><option value="mention">언급</option><option value="close_up">클로즈업</option><option value="demonstration">시연</option><option value="storyline">스토리</option><option value="other">기타</option></select></label><label>운영 가능성<select required aria-invalid={constraintValue === ""} aria-describedby="ppl-fields-error" value={constraintValue} disabled={!canMutate} onChange={(event) => { const value = event.currentTarget.value; setConstraintValue(value === "pass" || value === "fail" || value === "unknown" ? value : ""); }}><option value="">운영 가능성 선택</option><option value="pass">확인</option><option value="fail">불가</option><option value="unknown">미확인</option></select></label><label>운영 가능성 확인 사유<textarea required aria-invalid={constraintReason === ""} aria-describedby="ppl-fields-error" value={constraintReason} disabled={!canMutate} onChange={(event) => setConstraintReason(event.currentTarget.value)} /></label><label>원 견적 금액<input required aria-invalid={sourceQuote === ""} aria-describedby="ppl-fields-error" inputMode="decimal" value={sourceQuote} disabled={!canMutate} onChange={(event) => setSourceQuote(event.currentTarget.value)} /></label><label>기준 금액<input required aria-invalid={baseQuote === ""} aria-describedby="ppl-fields-error" inputMode="decimal" value={baseQuote} disabled={!canMutate} onChange={(event) => setBaseQuote(event.currentTarget.value)} /></label><label>부가세 기준<select required aria-invalid={vatBasis === ""} aria-describedby="ppl-fields-error" value={vatBasis} disabled={!canMutate} onChange={(event) => { const value = event.currentTarget.value; setVatBasis(value === "included" || value === "excluded" || value === "not_applicable" || value === "unknown" ? value : ""); }}><option value="">부가세 기준 선택</option><option value="included">포함</option><option value="excluded">별도</option><option value="not_applicable">해당 없음</option><option value="unknown">미확인</option></select></label><label>견적 부가세<input required aria-invalid={quotedVat === ""} aria-describedby="ppl-fields-error" inputMode="decimal" value={quotedVat} disabled={!canMutate} onChange={(event) => setQuotedVat(event.currentTarget.value)} /></label><label>불공제 부가세<input required aria-invalid={nonrecoverableVat === ""} aria-describedby="ppl-fields-error" inputMode="decimal" value={nonrecoverableVat} disabled={!canMutate} onChange={(event) => setNonrecoverableVat(event.currentTarget.value)} /></label><label>대행 수수료<input required aria-invalid={agencyFee === ""} aria-describedby="ppl-fields-error" inputMode="decimal" value={agencyFee} disabled={!canMutate} onChange={(event) => setAgencyFee(event.currentTarget.value)} /></label><label>제작비<input required aria-invalid={productionCost === ""} aria-describedby="ppl-fields-error" inputMode="decimal" value={productionCost} disabled={!canMutate} onChange={(event) => setProductionCost(event.currentTarget.value)} /></label><label>기타 비용<input required aria-invalid={otherCost === ""} aria-describedby="ppl-fields-error" inputMode="decimal" value={otherCost} disabled={!canMutate} onChange={(event) => setOtherCost(event.currentTarget.value)} /></label><label>사용 권리<textarea required aria-invalid={usageRights === ""} aria-describedby="ppl-fields-error" value={usageRights} disabled={!canMutate} onChange={(event) => setUsageRights(event.currentTarget.value)} /></label><label>PPL 취소 조건<textarea required aria-invalid={cancellationTerms === ""} aria-describedby="ppl-fields-error" value={cancellationTerms} disabled={!canMutate} onChange={(event) => setCancellationTerms(event.currentTarget.value)} /></label><label>PPL 보상 조건<textarea required aria-invalid={makeGoodTerms === ""} aria-describedby="ppl-fields-error" value={makeGoodTerms} disabled={!canMutate} onChange={(event) => setMakeGoodTerms(event.currentTarget.value)} /></label></div>
        <FieldError id="ppl-fields-error" message={incomplete ? "PPL 공급사, 프로그램, 시간, 가격과 필수 조건을 입력해 주세요" : null} />
        <button type="button" disabled={!canMutate || context === null || chosenHsOfferRevisionId === null || incomplete} onClick={record}>PPL 제안 기록</button>
      </section>
      <section aria-label="서버 확인 PPL 후보"><h3>서버 확인 PPL 후보</h3>{stagedCandidates.length === 0 ? <p>누적된 PPL 후보가 없습니다</p> : <ol>{stagedCandidates.map((candidate) => { const candidateChannel = context?.channelOptions.find((item) => item.id === candidate.channelId)?.label ?? "채널 정보 필요"; return <li key={candidate.offerRevisionId}><strong>{candidate.vendorName} · {candidate.programName}</strong><p>{candidateChannel} · {bookingLabel(candidate.start, candidate.end)} · <StatusBadge tone="positive">조건 확인됨</StatusBadge></p><details><summary>접수 기술 정보</summary><p>PPL 접수 {"#" + candidate.offerRevisionId} · 전달 {candidate.deliverableIds.join(", ")} · HS {"#" + candidate.hsOfferRevisionId} · 선택 세트 {"#" + candidate.choiceSetRevisionId} · 공급사 {candidate.vendorName} · 프로그램 {candidate.programName} · 채널 {candidate.channelId} · 만료 {candidate.quoteExpiry} · 원견적 {candidate.sourceQuote} · 기준 {candidate.baseQuote} · VAT {candidate.vatBasis}/{candidate.quotedVat}/{candidate.nonrecoverableVat} · 대행 {candidate.agencyFee} · 제작 {candidate.productionCost} · 기타 {candidate.otherCost} · {candidate.placementMode}/{candidate.integrationLevel} · 권리 {candidate.usageRights} · 취소 {candidate.cancellationTerms} · 보상 {candidate.makeGoodTerms} · 제약 {candidate.constraintValue}/{candidate.constraintReason} · 출처 {candidate.sourceRef}</p></details></li>; })}</ol>}</section>
      {stagedCandidates.length === 0 ? null : <button type="button" disabled={!canMutate} onClick={() => { setStagedCandidates([]); setCandidateSetReason(""); setCommandError(null); }}>누적 후보 모두 비우기</button>}
      <label>후보 세트 확인 사유<textarea required aria-invalid={candidateSetReason.trim() === ""} aria-describedby="candidate-set-error" value={candidateSetReason} disabled={!canMutate} onChange={(event) => setCandidateSetReason(event.currentTarget.value)} /></label>
      <FieldError id="candidate-set-error" message={candidateSetReason.trim() === "" ? "후보 세트 전체를 확인한 사유를 입력해 주세요" : null} />
      <button type="button" disabled={!canMutate || model.sellingCase === null || candidateSetReason.trim() === ""} onClick={publishCandidateSet}>후보 세트 게시 및 교체</button>
      {commandError === null ? null : <p role="alert">{commandError}</p>}
    </section>
  );
}
