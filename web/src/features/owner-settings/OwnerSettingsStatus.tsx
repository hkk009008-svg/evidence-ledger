import type { OwnerSettingsView } from "../../app/AppController";
import { DRAFT_STATE_COPY, fieldStateCopy, formatStatusCopy, OWNER_SETTING_COPY } from "./copy";

const GROUPS = [
  { id: "financial-formula", label: "수수료율" },
  { id: "risk-action-policy", label: "예산과 위험 한도" },
] as const;

export function OwnerSettingsStatus({ view }: { readonly view: OwnerSettingsView }) {
  const { status } = view;
  return (
    <section className="panel owner-settings-status" aria-labelledby="owner-settings-status-title">
      <h2 id="owner-settings-status-title">설정 상태</h2>
      {status.activation_ready && status.active_policy_activation_id !== null ? null : (
        <aside className="notice notice--info" aria-label="설정 필요 안내">
          <strong>설정 필요</strong>
          <p>서버가 표시한 필요한 정보를 저장해도 현재 활성 정책은 바뀌지 않습니다.</p>
        </aside>
      )}
      <p>
        {status.active_policy_activation_id === null
          ? "활성 정책 없음"
          : "활성 정책 적용 중"}
      </p>
      <p>
        {status.draft_revision_id === null
          ? "초안 없음"
          : `저장된 초안 · ${DRAFT_STATE_COPY[status.draft_state]}`}
      </p>
      {status.active_policy_activation_id === null && status.draft_revision_id === null ? null : (
        <details className="technical-details">
          <summary>기술 정보</summary>
          {status.active_policy_activation_id === null ? null : (
            <p>활성 정책 ID {status.active_policy_activation_id}</p>
          )}
          {status.draft_revision_id === null ? null : (
            <p>초안 ID {status.draft_revision_id}</p>
          )}
        </details>
      )}
      {GROUPS.map((group) => (
        <section key={group.id} aria-labelledby={`group-${group.id}`}>
          <h3 id={`group-${group.id}`}>{group.label}</h3>
          <ul>
            {status.fields
              .filter((field) => OWNER_SETTING_COPY[field.code].group === group.label)
              .map((field) => {
                const copy = OWNER_SETTING_COPY[field.code];
                return (
                  <li key={field.code}>
                    <span>{copy.label}</span>{" "}
                    <span>{copy.unit}</span>{" "}
                    <span>{fieldStateCopy(field.state)}</span>
                  </li>
                );
              })}
          </ul>
        </section>
      ))}
      <section aria-labelledby="group-input-format">
        <h3 id="group-input-format">입력 방식</h3>
        <p>{formatStatusCopy(status.active_format_status)}</p>
      </section>
    </section>
  );
}
