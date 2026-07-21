import { useRef, useState } from "react";

import { ConfirmDialog } from "../../components/ConfirmDialog";
import { FieldError } from "../../components/FieldError";
import type { RecommendationData, SellingWorkspaceActions, SellingWorkspaceModel } from "./SellingDecisionWorkspace";
import { mapOwnerIntentDraft } from "./drafts";

export function OwnerDecisionPanel({ model, recommendation, canMutate, actions }: { readonly model: SellingWorkspaceModel; readonly recommendation: RecommendationData; readonly canMutate: boolean; readonly actions: SellingWorkspaceActions }) {
  const [confirming, setConfirming] = useState(false);
  const [intent, setIntent] = useState<"accept" | "negotiate" | "test" | "skip" | "request_info">("accept");
  const [reason, setReason] = useState("");
  const trigger = useRef<HTMLButtonElement>(null);
  const current = model.sellingCase;
  const winner = recommendation.winner;
  function recordIntent() {
    if (current === null || reason.trim() === "") return;
    const packageEvaluationId = intent === "skip" || intent === "request_info" ? null : winner?.package_evaluation_id ?? null;
    if (packageEvaluationId === null && intent !== "skip" && intent !== "request_info") return;
    void actions.execute("record_selling_package_owner_decision", (requestId) => mapOwnerIntentDraft(requestId, {
      sellingCaseId: current.selling_case_id, sellingCaseRevisionId: current.selling_case_revision_id,
      evaluationBatchId: recommendation.evaluation_batch_id, packageEvaluationId,
      ownerAction: intent,
      reason,
    }).command);
  }
  return <section aria-label="소유자 결정"><h2>소유자 결정</h2><p>이 기록은 의향만 남기며 외부 실행을 수행하지 않습니다.</p><div role="group" aria-label="소유자 의향"><button type="button" aria-pressed={intent === "accept"} onClick={() => setIntent("accept")}>수락</button><button type="button" aria-pressed={intent === "negotiate"} onClick={() => setIntent("negotiate")}>협상</button><button type="button" aria-pressed={intent === "test"} onClick={() => setIntent("test")}>테스트</button><button type="button" aria-pressed={intent === "skip"} onClick={() => setIntent("skip")}>건너뛰기</button><button type="button" aria-pressed={intent === "request_info"} onClick={() => setIntent("request_info")}>정보 요청</button></div><label>소유자 의향 사유<textarea required aria-invalid={reason.trim() === ""} aria-describedby="owner-intent-error" value={reason} disabled={!canMutate} onChange={(event) => setReason(event.currentTarget.value)} /></label><FieldError id="owner-intent-error" message={reason.trim() === "" ? "소유자 의향 사유를 입력해 주세요" : null} /><button ref={trigger} type="button" disabled={!canMutate || reason.trim() === "" || (winner === null && intent !== "skip" && intent !== "request_info")} onClick={() => setConfirming(true)}>선택 의향 확인</button><ConfirmDialog open={confirming} title="소유자 의향 기록" description="봉인된 추천에 대한 의향만 기록합니다." confirmLabel="의향 기록" returnFocusRef={trigger} onCancel={() => setConfirming(false)} onConfirm={() => { setConfirming(false); recordIntent(); }} /></section>;
}
