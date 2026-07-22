import { useEffect, useState } from "react";

import { FieldError } from "../../components/FieldError";
import { mapCreateSellingCaseDraft, mapReviseSellingCaseDraft } from "./drafts";
import type { SellingWorkspaceActions, SellingWorkspaceModel } from "./SellingDecisionWorkspace";

export function ProductPage({ model, canMutate, actions }: { readonly model: SellingWorkspaceModel; readonly canMutate: boolean; readonly actions: SellingWorkspaceActions }) {
  const [productId, setProductId] = useState(model.sellingCase?.product_id ?? 0);
  const [selectionError, setSelectionError] = useState<string | null>(null);
  const [caseKey, setCaseKey] = useState("");
  const [title, setTitle] = useState(model.sellingCase?.title ?? "");
  const [salePrice, setSalePrice] = useState(model.sellingCase?.sale_price ?? "");
  const [cost, setCost] = useState(model.sellingCase?.unit_or_set_cost ?? "");
  const [availableUnits, setAvailableUnits] = useState<number | "">(model.sellingCase?.available_units ?? "");
  const [promotion, setPromotion] = useState(model.sellingCase?.promotion_description ?? "");
  const [constraints, setConstraints] = useState(model.sellingCase?.other_constraints ?? "");
  const [deadline, setDeadline] = useState(model.sellingCase?.decision_deadline ?? "");
  const [sourceRef, setSourceRef] = useState(model.sellingCase?.source_ref ?? "");
  const [confirmationReason, setConfirmationReason] = useState(model.sellingCase?.confirmation_reason ?? "");
  const selectedCaseKey = model.sellingCase === null ? "new" : `${model.sellingCase.selling_case_id}:${model.sellingCase.selling_case_revision_id}`;
  useEffect(() => {
    const selected = model.sellingCase;
    setProductId(selected?.product_id ?? 0);
    setSelectionError(null);
    setCaseKey("");
    setTitle(selected?.title ?? "");
    setSalePrice(selected?.sale_price ?? "");
    setCost(selected?.unit_or_set_cost ?? "");
    setAvailableUnits(selected?.available_units ?? "");
    setPromotion(selected?.promotion_description ?? "");
    setConstraints(selected?.other_constraints ?? "");
    setDeadline(selected?.decision_deadline ?? "");
    setSourceRef(selected?.source_ref ?? "");
    setConfirmationReason(selected?.confirmation_reason ?? "");
  }, [selectedCaseKey]);
  const incomplete = productId < 1 || (model.sellingCase === null && caseKey.trim() === "") || title.trim() === "" || salePrice === "" || cost === "" || availableUnits === "" || availableUnits < 1 || confirmationReason.trim() === "";

  function save() {
    if (!canMutate || incomplete) return;
    const current = model.sellingCase;
    if (current === null) {
      void actions.execute("create_selling_case", (requestId) => mapCreateSellingCaseDraft(requestId, {
        caseKey, productId, title, salePrice, unitOrSetCost: cost, availableUnits,
        promotionDescription: promotion, otherConstraints: constraints, decisionDeadline: deadline, sourceRef, confirmationReason,
      }));
      return;
    }
    void actions.execute("revise_selling_case", (requestId) => mapReviseSellingCaseDraft(requestId, {
      sellingCaseId: current.selling_case_id, sellingCaseRevisionId: current.selling_case_revision_id,
      title, salePrice, unitOrSetCost: cost, availableUnits,
      promotionDescription: promotion, otherConstraints: constraints, decisionDeadline: deadline, sourceRef,
      confirmationReason, revisionReason: "판매 구성 수정",
    }));
  }

  return (
    <section aria-labelledby="product-page-title" className="decision-page panel">
      <header className="page-header"><div><p className="eyebrow">1단계</p><h2 id="product-page-title">상품</h2><p>먼저 판매할 기준 상품과 판매 구성을 확인합니다.</p></div></header>
      <label>기존 판매 판단
        <select value={String(model.sellingCase?.selling_case_revision_id ?? "")} disabled={actions.busy === true} onChange={(event) => {
          const selected = model.sellingCases?.find((item) => String(item.selling_case_revision_id) === event.currentTarget.value);
          if (selected === undefined || actions.selectCase === undefined) return;
          setSelectionError(null);
          void actions.selectCase(selected.selling_case_id, selected.selling_case_revision_id).catch(() => setSelectionError("판매 판단을 선택할 수 없습니다"));
        }}>
          <option value="">새 판매 판단</option>
          {model.sellingCases?.map((item) => <option key={item.selling_case_revision_id} value={item.selling_case_revision_id}>{item.product_name_ko} · {item.title}</option>)}
        </select>
      </label>
      {selectionError === null ? null : <p role="alert">{selectionError}</p>}
      <label>판매 상품
        <select required aria-invalid={productId < 1} aria-describedby="product-fields-error" value={String(productId)} disabled={!canMutate || model.sellingCase !== null} onChange={(event) => {
          const selected = model.products.find((product) => String(product.product_id) === event.currentTarget.value);
          if (selected !== undefined) setProductId(selected.product_id);
        }}>
          <option value="0">상품 선택</option>
          {model.products.map((product) => <option key={product.product_id} value={product.product_id}>{product.name_ko}</option>)}
        </select>
      </label>
      {model.sellingCase === null ? <label>판매 판단 키<input required aria-invalid={caseKey.trim() === ""} aria-describedby="product-fields-error" value={caseKey} disabled={!canMutate} onChange={(event) => setCaseKey(event.currentTarget.value)} /></label> : null}
      <label>판단 제목<input required aria-invalid={title.trim() === ""} aria-describedby="product-fields-error" value={title} disabled={!canMutate} onChange={(event) => setTitle(event.currentTarget.value)} /></label>
      <label>판매가<input required aria-invalid={salePrice === ""} aria-describedby="product-fields-error" inputMode="decimal" value={salePrice} disabled={!canMutate} onChange={(event) => setSalePrice(event.currentTarget.value)} /></label>
      <label>원가<input required aria-invalid={cost === ""} aria-describedby="product-fields-error" inputMode="decimal" value={cost} disabled={!canMutate} onChange={(event) => setCost(event.currentTarget.value)} /></label>
      <label>판매 가능 수량<input required aria-invalid={availableUnits === "" || availableUnits < 1} aria-describedby="product-fields-error" type="number" min="1" value={availableUnits} disabled={!canMutate} onChange={(event) => setAvailableUnits(event.currentTarget.value === "" ? "" : event.currentTarget.valueAsNumber)} /></label>
      <label>프로모션<textarea value={promotion} disabled={!canMutate} onChange={(event) => setPromotion(event.currentTarget.value)} /></label>
      <label>소유자 제약<textarea value={constraints} disabled={!canMutate} onChange={(event) => setConstraints(event.currentTarget.value)} /></label>
      <label>판단 기한 UTC<input value={deadline} disabled={!canMutate} placeholder="2030-01-01T00:00:00Z" onChange={(event) => setDeadline(event.currentTarget.value)} /></label>
      <label>출처 참조<input value={sourceRef} disabled={!canMutate} onChange={(event) => setSourceRef(event.currentTarget.value)} /></label>
      <label>소유자 확인 사유<textarea required aria-invalid={confirmationReason.trim() === ""} aria-describedby="product-fields-error" value={confirmationReason} disabled={!canMutate} onChange={(event) => setConfirmationReason(event.currentTarget.value)} /></label>
      <FieldError id="product-fields-error" message={incomplete ? "상품, 제목, 판매가, 원가, 수량, 확인 사유를 입력해 주세요" : null} />
      <div className="action-row"><button type="button" disabled={!canMutate || incomplete} onClick={save}>상품 판매 구성 저장</button></div>
    </section>
  );
}
