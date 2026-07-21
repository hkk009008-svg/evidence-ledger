import type { OwnerPolicyVersionsPage } from "../../domain/owner-settings-wire";
import { OWNER_SETTING_COPY } from "./copy";

export interface OwnerSettingsHistoryProps {
  readonly history: OwnerPolicyVersionsPage;
  readonly canMutate: boolean;
  readonly busy: boolean;
  readonly onRestore: (policyActivationId: number) => Promise<void>;
}

export function OwnerSettingsHistory({ history, canMutate, busy, onRestore }: OwnerSettingsHistoryProps) {
  return (
    <section aria-labelledby="owner-settings-history-title">
      <h2 id="owner-settings-history-title">변경 이력</h2>
      {history.items.length === 0 ? <p>활성화 이력이 없습니다.</p> : (
        <ol>
          {history.items.map((item) => (
            <li key={item.policy_activation_id}>
              <h3>활성화 {item.policy_activation_id}</h3>
              <p>{item.activated_at}</p>
              <p>{item.activated_by}</p>
              <p>{item.approval_quorum} · {item.format_status}</p>
              <p>{item.changed_field_codes.map((code) => OWNER_SETTING_COPY[code].label).join(", ")}</p>
              <button
                type="button"
                disabled={!canMutate || busy}
                onClick={() => void onRestore(item.policy_activation_id)}
              >
                활성화 {item.policy_activation_id}을 초안으로 복사
              </button>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}
