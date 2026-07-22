import { useState } from "react";

import { StandaloneShell } from "../../app/AppShell";
import type { RecoveryState } from "./command-runner";

export interface RecoveryPanelProps {
  state: RecoveryState;
  onRetry(): void | Promise<void>;
  onRetire(confirmation: string): void;
  onContinue(): void | Promise<void>;
}

export function RecoveryPanel({ state, onRetry, onRetire, onContinue }: RecoveryPanelProps) {
  const [confirmingRetirement, setConfirmingRetirement] = useState(false);
  if (state.kind === "clear") return null;
  if (state.kind === "invalid_journal") return <StandaloneShell><section className="panel recovery-card" aria-label="보류 명령"><h1>작업 복구</h1><p className="notice notice--error">보류 명령 메타데이터를 확인할 수 없습니다.</p></section></StandaloneShell>;

  const pending = state.pending;
  const operationCopy = pending.operation.startsWith("save_owner_settings")
    ? "필요 정보 저장"
    : pending.namespace === "selling_workflow" ? "판매 판단 저장" : "판단 결과 기록";
  return (
    <StandaloneShell>
    <section className="panel recovery-card" aria-label="보류 명령">
      <div className="page-header"><p className="eyebrow">안전한 작업 복구</p><h1>보류 명령</h1></div>
      <p className="status-badge status-badge--caution">{operationCopy}</p>
      {state.kind === "checking" ? <p>적용 여부를 확인하고 있습니다.</p> : null}
      {state.kind === "applied" ? <><p className="notice notice--success">적용된 명령을 확인했습니다.</p><button className="button-primary" type="button" onClick={() => void onContinue()}>계속</button></> : null}
      {state.kind === "unresolved" ? <p>결과를 확인할 수 없어 새 명령을 막았습니다.</p> : null}
      {state.kind === "retryable" ? <button className="button-primary" type="button" onClick={() => void onRetry()}>같은 요청으로 재시도</button> : null}
      {state.kind === "body_lost" ? (
        <>
          <p>명령 본문이 남아 있지 않습니다. 다시 보내지 않습니다.</p>
          {confirmingRetirement ? (
            <div role="group" aria-label="보류 명령 폐기 확인">
              <p>보류 명령을 정말 폐기할까요?</p>
              <button className="button-secondary" type="button" onClick={() => setConfirmingRetirement(false)}>취소</button>
              <button className="button-primary" type="button" onClick={() => onRetire("보류 명령 폐기")}>폐기 확인</button>
            </div>
          ) : <button className="button-secondary" type="button" onClick={() => setConfirmingRetirement(true)}>보류 명령 폐기</button>}
        </>
      ) : null}
      <details className="technical-details"><summary>기술 정보</summary><dl><dt>명령</dt><dd>{pending.operation}</dd><dt>시각</dt><dd>{pending.created_at}</dd></dl></details>
    </section>
    </StandaloneShell>
  );
}
