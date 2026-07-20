import { useState } from "react";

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
  if (state.kind === "invalid_journal") return <section aria-label="보류 명령"><p>보류 명령 메타데이터를 확인할 수 없습니다.</p></section>;

  const pending = state.pending;
  return (
    <section aria-label="보류 명령">
      <h2>보류 명령</h2>
      <dl>
        <dt>명령</dt><dd>{pending.operation}</dd>
        <dt>시각</dt><dd>{pending.created_at}</dd>
      </dl>
      {state.kind === "checking" ? <p>적용 여부를 확인하고 있습니다.</p> : null}
      {state.kind === "applied" ? <><p>적용된 명령을 확인했습니다.</p><button type="button" onClick={() => void onContinue()}>계속</button></> : null}
      {state.kind === "unresolved" ? <p>결과를 확인할 수 없어 새 명령을 막았습니다.</p> : null}
      {state.kind === "retryable" ? <button type="button" onClick={() => void onRetry()}>같은 요청으로 재시도</button> : null}
      {state.kind === "body_lost" ? (
        <>
          <p>명령 본문이 남아 있지 않습니다. 다시 보내지 않습니다.</p>
          {confirmingRetirement ? (
            <div role="group" aria-label="보류 명령 폐기 확인">
              <p>보류 명령을 정말 폐기할까요?</p>
              <button type="button" onClick={() => setConfirmingRetirement(false)}>취소</button>
              <button type="button" onClick={() => onRetire("보류 명령 폐기")}>폐기 확인</button>
            </div>
          ) : <button type="button" onClick={() => setConfirmingRetirement(true)}>보류 명령 폐기</button>}
        </>
      ) : null}
    </section>
  );
}
