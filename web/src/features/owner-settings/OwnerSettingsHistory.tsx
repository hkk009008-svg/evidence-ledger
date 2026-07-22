import type { OwnerPolicyVersionsPage } from "../../domain/owner-settings-wire";
import { formatStatusCopy, OWNER_SETTING_COPY } from "./copy";

export interface OwnerSettingsHistoryProps {
  readonly history: OwnerPolicyVersionsPage;
  readonly canMutate: boolean;
  readonly busy: boolean;
  readonly onRestore: (policyActivationId: number) => Promise<void>;
}

export function OwnerSettingsHistory({ history, canMutate, busy, onRestore }: OwnerSettingsHistoryProps) {
  return (
    <section className="panel owner-settings-history" aria-labelledby="owner-settings-history-title">
      <h2 id="owner-settings-history-title">변경 이력</h2>
      {history.items.length === 0 ? <p>활성화 이력이 없습니다.</p> : (
        <ol className="history-list">
          {history.items.map((item) => (
            <li key={item.policy_activation_id}>
              <h3>정책 활성화 기록</h3>
              <p>{item.activated_at}</p>
              <p>{item.approval_quorum === "single_owner_v1" ? "한 명의 소유자 확인" : "두 명의 소유자 확인"} · {formatStatusCopy(item.format_status)}</p>
              <p>{item.changed_field_codes.map((code) => OWNER_SETTING_COPY[code].label).join(", ")}</p>
              <details className="technical-details">
                <summary>기술 정보</summary>
                <p>정책 활성화 ID {item.policy_activation_id}</p>
                <p>{item.activated_by}</p>
              </details>
              <button
                type="button"
                disabled={!canMutate || busy}
                onClick={() => void onRestore(item.policy_activation_id)}
              >
                이 설정을 초안으로 복사
              </button>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}
