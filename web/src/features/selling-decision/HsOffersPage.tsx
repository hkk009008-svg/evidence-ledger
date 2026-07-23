import { useEffect, useRef, useState } from "react";

import { formatNullableKrw, formatUtc } from "../../components/format";
import { FieldError } from "../../components/FieldError";
import { StatusBadge } from "../../components/StatusBadge";
import { mapHsOfferDraft } from "./drafts";
import { offerStateCopy } from "./selling-copy";
import type { SellingWorkspaceActions, SellingWorkspaceModel } from "./SellingDecisionWorkspace";
import {
  COMMISSION_MODELS,
  commissionEstimateSourceRef,
  decimalRateToPercentage,
  estimateScopeLabel,
  percentageToDecimalRate,
  type CommissionEstimate,
  type CommissionModel,
} from "./commission-estimate";

function present(value: string | null): value is string {
  return value !== null && value.trim() !== "";
}

function validBookingWindow(start: string, end: string): boolean {
  if (!present(start) || !present(end)) return false;
  const startTime = Date.parse(start);
  const endTime = Date.parse(end);
  return Number.isFinite(startTime) && Number.isFinite(endTime) && endTime > startTime;
}

function hasRequiredPrice(model: string, rate: string | null, fixedFee: string | null): boolean {
  return present(model) && (model === "정액" ? present(fixedFee) : present(rate));
}

export function HsOffersPage({ model, canMutate, actions }: { readonly model: SellingWorkspaceModel; readonly canMutate: boolean; readonly actions: SellingWorkspaceActions }) {
  const [channelId, setChannelId] = useState("");
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [commissionRate, setCommissionRate] = useState("");
  const [fixedFee, setFixedFee] = useState("");
  const [perUnitFee, setPerUnitFee] = useState("");
  const [quoteExpiry, setQuoteExpiry] = useState("");
  const [commissionModel, setCommissionModel] = useState<HsOfferViewCommission | "">("");
  const [settlementDays, setSettlementDays] = useState<number | "">("");
  const [returnsTerms, setReturnsTerms] = useState("");
  const [cancellationTerms, setCancellationTerms] = useState("");
  const [makeGoodTerms, setMakeGoodTerms] = useState("");
  const [inventoryTerms, setInventoryTerms] = useState("");
  const [exclusivityTerms, setExclusivityTerms] = useState("");
  const [otherTerms, setOtherTerms] = useState("");
  const [sourceRef, setSourceRef] = useState("");
  const [confirmationReason, setConfirmationReason] = useState("");
  const [estimate, setEstimate] = useState<CommissionEstimate | null>(null);
  const [actualQuote, setActualQuote] = useState(false);
  const [estimateUnavailable, setEstimateUnavailable] = useState(false);
  const [rateOverridden, setRateOverridden] = useState(false);
  const ownerEditedRate = useRef(false);
  const autofilledRate = useRef<string | null>(null);
  const estimateEpoch = useRef(0);
  const caseId = model.sellingCase?.selling_case_id ?? null;
  const caseRevisionId = model.sellingCase?.selling_case_revision_id ?? null;
  const productId = model.sellingCase?.product_id ?? null;
  const selectedChannel = model.channelOptions?.find((item) => String(item.id) === channelId)?.id ?? null;
  const rateModel = commissionModel !== "" && commissionModel !== "정액";
  const estimateAssumption = rateModel && estimate !== null && !actualQuote;
  let validCommissionRate = !rateModel;
  if (rateModel && commissionRate !== "") {
    try { percentageToDecimalRate(commissionRate); validCommissionRate = true; } catch { validCommissionRate = false; }
  }
  const commissionIncomplete = commissionModel === "" || (rateModel ? !validCommissionRate : fixedFee === "");
  const incomplete = selectedChannel === null || start === "" || end === "" || quoteExpiry === "" || commissionIncomplete || settlementDays === "" || returnsTerms === "" || cancellationTerms === "" || makeGoodTerms === "" || inventoryTerms === "" || (!estimateAssumption && sourceRef === "") || confirmationReason === "";

  useEffect(() => {
    const epoch = ++estimateEpoch.current;
    const mayReplacePriorAutofill = autofilledRate.current !== null && commissionRate === autofilledRate.current;
    if (mayReplacePriorAutofill) {
      autofilledRate.current = null;
      setCommissionRate("");
    }
    setEstimate(null);
    setActualQuote(false);
    setEstimateUnavailable(false);
    setRateOverridden(false);
    if (!rateModel || caseRevisionId === null || productId === null || selectedChannel === null || actions.estimateCommissionRate === undefined) return;
    void actions.estimateCommissionRate(productId, selectedChannel, commissionModel).then((next) => {
      if (estimateEpoch.current !== epoch || next.selling_case_revision_id !== caseRevisionId || next.product_id !== productId || next.channel_id !== selectedChannel || next.commission_model !== commissionModel) return;
      if (next.estimate_rate === null || next.sample_count < 1 || next.scope === "no_sample" || next.scope === "fixed_fee") {
        setEstimateUnavailable(true);
        return;
      }
      setEstimate(next);
      if (!ownerEditedRate.current && (commissionRate.trim() === "" || mayReplacePriorAutofill)) {
        const percentage = decimalRateToPercentage(next.estimate_rate);
        autofilledRate.current = percentage;
        setCommissionRate(percentage);
      } else if (ownerEditedRate.current) {
        setRateOverridden(true);
      }
    }, () => { if (estimateEpoch.current === epoch) setEstimateUnavailable(true); });
  }, [actions.estimateCommissionRate, caseRevisionId, commissionModel, productId, rateModel, selectedChannel]);

  function record() {
    if (!canMutate || caseId === null || selectedChannel === null || commissionModel === "" || incomplete) return;
    void actions.execute("record_hs_offer_revision", (requestId) => mapHsOfferDraft(requestId, {
      mode: "create", sellingCaseId: caseId, hsOfferId: "", hsOfferRevisionId: "", offerKey: "hs-" + requestId,
      channelId: selectedChannel,
      proposedStart: start, proposedEnd: end, quoteExpiry, commissionModel, commissionRate,
      fixedFee, perSettledUnitFee: perUnitFee, settlementDays, returnsTerms, cancellationTerms,
      makeGoodTerms, inventoryTerms, exclusivityTerms, otherTerms, state: estimateAssumption ? "draft" : "confirmed",
      sourceDocumentSha256: "", sourceRef: estimateAssumption ? commissionEstimateSourceRef(estimate) : sourceRef,
      confirmationReason, revisionReason: "최초 기록",
    }));
  }

  return (
    <section aria-labelledby="hs-page-title" className="decision-page">
      <header className="page-header"><div><p className="eyebrow">2단계</p><h2 id="hs-page-title">홈쇼핑 제안</h2><p>채널, 날짜, 시간과 조건을 기록하고, 실제 견적이 없으면 엑셀 이력 추정치를 임시로 사용할 수 있습니다.</p></div></header>
      <section className="panel" aria-label="홈쇼핑 제안 입력">
      <div className="form-grid">
        <label>채널<select required aria-invalid={selectedChannel === null} aria-describedby="hs-fields-error" value={channelId} disabled={!canMutate} onChange={(event) => setChannelId(event.currentTarget.value)}><option value="">채널 선택</option>{(model.channelOptions ?? []).map((item) => <option key={item.id} value={item.id}>{item.label}</option>)}</select></label>
        <label>방송 시작 UTC<input required aria-invalid={start === ""} aria-describedby="hs-fields-error" value={start} disabled={!canMutate} placeholder="2030-01-01T10:00:00Z" onChange={(event) => setStart(event.currentTarget.value)} /></label>
        <label>방송 종료 UTC<input required aria-invalid={end === ""} aria-describedby="hs-fields-error" value={end} disabled={!canMutate} placeholder="2030-01-01T11:00:00Z" onChange={(event) => setEnd(event.currentTarget.value)} /></label>
        <label>견적 만료일<input required aria-invalid={quoteExpiry === ""} aria-describedby="hs-fields-error" type="date" value={quoteExpiry} disabled={!canMutate} onChange={(event) => setQuoteExpiry(event.currentTarget.value)} /></label>
        <label>수수료 모델<select required aria-invalid={commissionModel === ""} aria-describedby="hs-fields-error" value={commissionModel} disabled={!canMutate} onChange={(event) => { const value = event.currentTarget.value; setCommissionModel(COMMISSION_MODELS.includes(value as CommissionModel) ? value as CommissionModel : ""); }}><option value="">수수료 모델 선택</option>{COMMISSION_MODELS.map((item) => <option key={item}>{item}</option>)}</select></label>
        <label>수수료율 (%)<input required={rateModel} aria-invalid={rateModel && !validCommissionRate} aria-describedby="hs-fields-error hs-commission-estimate" inputMode="decimal" value={commissionRate} disabled={!canMutate} onChange={(event) => { ownerEditedRate.current = true; autofilledRate.current = null; setRateOverridden(true); setCommissionRate(event.currentTarget.value); }} /></label>
        <label>고정비<input required={commissionModel === "정액"} aria-invalid={commissionModel === "정액" && fixedFee === ""} aria-describedby="hs-fields-error" inputMode="decimal" value={fixedFee} disabled={!canMutate} onChange={(event) => setFixedFee(event.currentTarget.value)} /></label>
        <label>정산 단위당 비용<input inputMode="decimal" value={perUnitFee} disabled={!canMutate} onChange={(event) => setPerUnitFee(event.currentTarget.value)} /></label>
        <label>정산 일수<input required aria-invalid={settlementDays === ""} aria-describedby="hs-fields-error" type="number" min="0" max="365" value={settlementDays} disabled={!canMutate} onChange={(event) => setSettlementDays(event.currentTarget.value === "" ? "" : event.currentTarget.valueAsNumber)} /></label>
        <label>반품 조건<textarea required aria-invalid={returnsTerms === ""} aria-describedby="hs-fields-error" value={returnsTerms} disabled={!canMutate} onChange={(event) => setReturnsTerms(event.currentTarget.value)} /></label>
        <label>취소 조건<textarea required aria-invalid={cancellationTerms === ""} aria-describedby="hs-fields-error" value={cancellationTerms} disabled={!canMutate} onChange={(event) => setCancellationTerms(event.currentTarget.value)} /></label>
        <label>보상 조건<textarea required aria-invalid={makeGoodTerms === ""} aria-describedby="hs-fields-error" value={makeGoodTerms} disabled={!canMutate} onChange={(event) => setMakeGoodTerms(event.currentTarget.value)} /></label>
        <label>재고 조건<textarea required aria-invalid={inventoryTerms === ""} aria-describedby="hs-fields-error" value={inventoryTerms} disabled={!canMutate} onChange={(event) => setInventoryTerms(event.currentTarget.value)} /></label>
        <label>독점 조건<textarea value={exclusivityTerms} disabled={!canMutate} onChange={(event) => setExclusivityTerms(event.currentTarget.value)} /></label>
        <label>기타 조건<textarea value={otherTerms} disabled={!canMutate} onChange={(event) => setOtherTerms(event.currentTarget.value)} /></label>
        <label>견적 출처<input required={!estimateAssumption} aria-invalid={!estimateAssumption && sourceRef === ""} aria-describedby="hs-fields-error" value={sourceRef} disabled={!canMutate || estimateAssumption} onChange={(event) => setSourceRef(event.currentTarget.value)} /></label>
        <label>홈쇼핑 확인 사유<textarea required aria-invalid={confirmationReason === ""} aria-describedby="hs-fields-error" value={confirmationReason} disabled={!canMutate} onChange={(event) => setConfirmationReason(event.currentTarget.value)} /></label>
      </div>
      <div id="hs-commission-estimate" aria-live="polite">
        {estimateAssumption && estimate !== null && estimate.scope !== "no_sample" && estimate.scope !== "fixed_fee" ? <p><strong>엑셀 이력 평균 추정치</strong> · {estimateScopeLabel(estimate.scope)} {estimate.sample_count}건 · {rateOverridden ? "소유자가 수수료율을 직접 수정했습니다. " : ""}실제 견적이 확인되면 교체해 주세요. 추정치로 기록한 제안은 임시 상태이며 추천에 사용되지 않습니다. <button type="button" disabled={!canMutate} onClick={() => setActualQuote(true)}>실제 견적 반영</button></p> : estimateUnavailable && rateModel ? <p>사용 가능한 엑셀 이력 평균 추정치가 없습니다.</p> : actualQuote && estimate !== null ? <p>실제 견적 수수료율과 출처를 입력해 주세요.</p> : null}
      </div>
      <FieldError id="hs-fields-error" message={incomplete ? "채널, 시간, 가격과 필수 조건, 확인 사유를 입력해 주세요" : null} />
      <div className="action-row"><button type="button" disabled={!canMutate || caseId === null || incomplete} onClick={record}>홈쇼핑 제안 기록</button></div>
      </section>
      <section className="panel table-wrap" aria-label="확인된 홈쇼핑 제안"><h3>확인된 제안</h3><table aria-label="홈쇼핑 제안 목록"><thead><tr><th scope="col">채널</th><th scope="col">방송 시간</th><th scope="col">가격</th><th scope="col">상태</th><th scope="col">전체 조건</th></tr></thead><tbody>
        {model.hsOffers.map((offer) => { const channelLabel = model.channelOptions?.find((item) => item.id === offer.channel_id)?.label; const windowComplete = validBookingWindow(offer.proposed_start, offer.proposed_end); const complete = offer.state === "confirmed" && present(channelLabel ?? null) && windowComplete && hasRequiredPrice(offer.commission_model, offer.commission_rate, offer.fixed_fee) && present(offer.quote_expiry) && offer.settlement_days !== null && present(offer.returns_terms) && present(offer.cancellation_terms) && present(offer.make_good_terms) && present(offer.inventory_terms) && present(offer.source_ref); return <tr key={offer.hs_offer_revision_id}><td data-label="채널">{channelLabel ?? "정보 필요"}</td><td data-label="방송 시간">{windowComplete ? `${formatUtc(offer.proposed_start)}~${formatUtc(offer.proposed_end)}` : "정보 필요"}</td><td data-label="가격">{hasRequiredPrice(offer.commission_model, offer.commission_rate, offer.fixed_fee) ? `${offer.commission_model} ${offer.commission_model === "정액" ? formatNullableKrw(offer.fixed_fee) : `${decimalRateToPercentage(offer.commission_rate!)}%`}${present(offer.fixed_fee) && offer.commission_model !== "정액" ? ` · 고정비 ${formatNullableKrw(offer.fixed_fee)}` : ""}` : "정보 필요"}</td><td data-label="상태"><StatusBadge tone={complete ? "positive" : "caution"}>{complete ? offerStateCopy("confirmed") : "정보 필요"}</StatusBadge></td><td data-label="전체 조건"><details><summary>전체 조건</summary>견적 만료 {offer.quote_expiry ?? "정보 없음"} · 정산 {offer.settlement_days === null ? "정보 없음" : `${offer.settlement_days}일`} · 반품 {offer.returns_terms ?? "정보 없음"} · 취소 {offer.cancellation_terms ?? "정보 없음"} · 보상 {offer.make_good_terms ?? "정보 없음"} · 재고 {offer.inventory_terms ?? "정보 없음"} · 출처 {offer.source_ref ?? "정보 없음"} · 서버 상태 {offerStateCopy(offer.state)}</details></td></tr>; })}
      </tbody></table></section>
    </section>
  );
}

type HsOfferViewCommission = CommissionModel;
