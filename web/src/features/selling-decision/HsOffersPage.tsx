import { useState } from "react";

import { formatNullableKrw, formatUtc } from "../../components/format";
import { FieldError } from "../../components/FieldError";
import { mapHsOfferDraft } from "./drafts";
import type { SellingWorkspaceActions, SellingWorkspaceModel } from "./SellingDecisionWorkspace";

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
  const caseId = model.sellingCase?.selling_case_id ?? null;
  const selectedChannel = model.channelOptions?.find((item) => String(item.id) === channelId)?.id ?? null;
  const rateModel = commissionModel !== "" && commissionModel !== "정액";
  const commissionIncomplete = commissionModel === "" || (rateModel ? commissionRate === "" : fixedFee === "");
  const incomplete = selectedChannel === null || start === "" || end === "" || quoteExpiry === "" || commissionIncomplete || settlementDays === "" || returnsTerms === "" || cancellationTerms === "" || makeGoodTerms === "" || inventoryTerms === "" || sourceRef === "" || confirmationReason === "";

  function record() {
    if (!canMutate || caseId === null || selectedChannel === null || commissionModel === "" || incomplete) return;
    void actions.execute("record_hs_offer_revision", (requestId) => mapHsOfferDraft(requestId, {
      mode: "create", sellingCaseId: caseId, hsOfferId: "", hsOfferRevisionId: "", offerKey: "hs-" + requestId,
      channelId: selectedChannel,
      proposedStart: start, proposedEnd: end, quoteExpiry, commissionModel, commissionRate,
      fixedFee, perSettledUnitFee: perUnitFee, settlementDays, returnsTerms, cancellationTerms,
      makeGoodTerms, inventoryTerms, exclusivityTerms, otherTerms, state: "confirmed",
      sourceDocumentSha256: "", sourceRef, confirmationReason, revisionReason: "최초 기록",
    }));
  }

  return (
    <section aria-labelledby="hs-page-title">
      <h2 id="hs-page-title">홈쇼핑 제안</h2>
      <p>실제 제안받은 채널, 날짜, 시간, 가격과 조건만 기록합니다.</p>
      <div className="form-grid">
        <label>채널<select required aria-invalid={selectedChannel === null} aria-describedby="hs-fields-error" value={channelId} disabled={!canMutate} onChange={(event) => setChannelId(event.currentTarget.value)}><option value="">채널 선택</option>{(model.channelOptions ?? []).map((item) => <option key={item.id} value={item.id}>{item.label}</option>)}</select></label>
        <label>방송 시작 UTC<input required aria-invalid={start === ""} aria-describedby="hs-fields-error" value={start} disabled={!canMutate} placeholder="2030-01-01T10:00:00Z" onChange={(event) => setStart(event.currentTarget.value)} /></label>
        <label>방송 종료 UTC<input required aria-invalid={end === ""} aria-describedby="hs-fields-error" value={end} disabled={!canMutate} placeholder="2030-01-01T11:00:00Z" onChange={(event) => setEnd(event.currentTarget.value)} /></label>
        <label>견적 만료일<input required aria-invalid={quoteExpiry === ""} aria-describedby="hs-fields-error" type="date" value={quoteExpiry} disabled={!canMutate} onChange={(event) => setQuoteExpiry(event.currentTarget.value)} /></label>
        <label>수수료 모델<select required aria-invalid={commissionModel === ""} aria-describedby="hs-fields-error" value={commissionModel} disabled={!canMutate} onChange={(event) => { const value = event.currentTarget.value; setCommissionModel(value === "정률" || value === "반특" || value === "완특" || value === "직매입" || value === "반반특" || value === "정액" ? value : ""); }}><option value="">수수료 모델 선택</option>{["정률", "반특", "완특", "직매입", "반반특", "정액"].map((item) => <option key={item}>{item}</option>)}</select></label>
        <label>수수료율<input required={rateModel} aria-invalid={rateModel && commissionRate === ""} aria-describedby="hs-fields-error" inputMode="decimal" value={commissionRate} disabled={!canMutate} onChange={(event) => setCommissionRate(event.currentTarget.value)} /></label>
        <label>고정비<input required={commissionModel === "정액"} aria-invalid={commissionModel === "정액" && fixedFee === ""} aria-describedby="hs-fields-error" inputMode="decimal" value={fixedFee} disabled={!canMutate} onChange={(event) => setFixedFee(event.currentTarget.value)} /></label>
        <label>정산 단위당 비용<input inputMode="decimal" value={perUnitFee} disabled={!canMutate} onChange={(event) => setPerUnitFee(event.currentTarget.value)} /></label>
        <label>정산 일수<input required aria-invalid={settlementDays === ""} aria-describedby="hs-fields-error" type="number" min="0" max="365" value={settlementDays} disabled={!canMutate} onChange={(event) => setSettlementDays(event.currentTarget.value === "" ? "" : event.currentTarget.valueAsNumber)} /></label>
        <label>반품 조건<textarea required aria-invalid={returnsTerms === ""} aria-describedby="hs-fields-error" value={returnsTerms} disabled={!canMutate} onChange={(event) => setReturnsTerms(event.currentTarget.value)} /></label>
        <label>취소 조건<textarea required aria-invalid={cancellationTerms === ""} aria-describedby="hs-fields-error" value={cancellationTerms} disabled={!canMutate} onChange={(event) => setCancellationTerms(event.currentTarget.value)} /></label>
        <label>보상 조건<textarea required aria-invalid={makeGoodTerms === ""} aria-describedby="hs-fields-error" value={makeGoodTerms} disabled={!canMutate} onChange={(event) => setMakeGoodTerms(event.currentTarget.value)} /></label>
        <label>재고 조건<textarea required aria-invalid={inventoryTerms === ""} aria-describedby="hs-fields-error" value={inventoryTerms} disabled={!canMutate} onChange={(event) => setInventoryTerms(event.currentTarget.value)} /></label>
        <label>독점 조건<textarea value={exclusivityTerms} disabled={!canMutate} onChange={(event) => setExclusivityTerms(event.currentTarget.value)} /></label>
        <label>기타 조건<textarea value={otherTerms} disabled={!canMutate} onChange={(event) => setOtherTerms(event.currentTarget.value)} /></label>
        <label>견적 출처<input required aria-invalid={sourceRef === ""} aria-describedby="hs-fields-error" value={sourceRef} disabled={!canMutate} onChange={(event) => setSourceRef(event.currentTarget.value)} /></label>
        <label>홈쇼핑 확인 사유<textarea required aria-invalid={confirmationReason === ""} aria-describedby="hs-fields-error" value={confirmationReason} disabled={!canMutate} onChange={(event) => setConfirmationReason(event.currentTarget.value)} /></label>
      </div>
      <FieldError id="hs-fields-error" message={incomplete ? "채널, 시간, 가격과 필수 조건, 확인 사유를 입력해 주세요" : null} />
      <button type="button" disabled={!canMutate || caseId === null || incomplete} onClick={record}>홈쇼핑 제안 기록</button>
      <table aria-label="홈쇼핑 제안 목록"><thead><tr><th scope="col">채널</th><th scope="col">시작</th><th scope="col">수수료</th><th scope="col">고정비</th><th scope="col">상태</th></tr></thead><tbody>
        {model.hsOffers.map((offer) => <tr key={offer.hs_offer_revision_id}><td>{"#" + offer.channel_id}</td><td>{formatUtc(offer.proposed_start)}</td><td>{offer.commission_rate ?? "정보 없음"}</td><td>{formatNullableKrw(offer.fixed_fee)}</td><td>{offer.state}</td></tr>)}
      </tbody></table>
    </section>
  );
}

type HsOfferViewCommission = "정률" | "반특" | "완특" | "직매입" | "반반특" | "정액";
