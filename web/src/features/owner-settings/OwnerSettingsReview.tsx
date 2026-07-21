import type { OwnerSettingsView } from "../../app/AppController";
import { OWNER_SETTING_COPY } from "./copy";

export interface OwnerSettingsReviewProps {
  readonly view: OwnerSettingsView;
  readonly canMutate: boolean;
  readonly busy: boolean;
  readonly confirming: boolean;
  readonly onReview: () => Promise<void>;
  readonly onOpenConfirmation: () => void;
  readonly onCancelConfirmation: () => void;
  readonly onActivate: () => Promise<void>;
}

function identity(value: number | null): string {
  return value === null ? "없음" : String(value);
}

export function OwnerSettingsReview({ view, canMutate, busy, confirming, onReview, onOpenConfirmation, onCancelConfirmation, onActivate }: OwnerSettingsReviewProps) {
  const reviewed = view.draft.draft_state === "reviewed";
  const reviewReady = view.draft.draft_state === "complete" && view.draft.fields_sha256 !== null;

  return (
    <section aria-labelledby="owner-settings-review-title">
      <h2 id="owner-settings-review-title">활성화 전 검토</h2>
      {reviewed ? (
        <dl>
          {view.draft.fields.map((field) => {
            const copy = OWNER_SETTING_COPY[field.code];
            const rendered = field.state === "value"
              ? `${field.value}${copy.unit === "KRW" ? " KRW" : ""}`
              : field.state === "unknown" ? "아직 모름" : "입력 필요";
            return (
              <div key={field.code}>
                <dt>{copy.label}</dt>
                <dd>{rendered}</dd>
              </div>
            );
          })}
        </dl>
      ) : <p>서버가 검토 가능한 초안을 확인하면 검토를 시작할 수 있습니다.</p>}
      <button type="button" disabled={!canMutate || busy || !reviewReady} onClick={() => void onReview()}>
        설정 검토
      </button>
      <button
        type="button"
        disabled={!canMutate || busy || !view.status.activation_ready || !reviewed}
        onClick={onOpenConfirmation}
      >
        정책 활성화
      </button>
      {confirming ? (
        <section role="dialog" aria-modal="true" aria-labelledby="activation-confirm-title">
          <h3 id="activation-confirm-title">정책 활성화 확인</h3>
          <p>검토 다이제스트 {view.draft.review_digest ?? "없음"}</p>
          <p>활성 공식 {identity(view.status.active_formula_version_id)}</p>
          <p>활성 위험 정책 {identity(view.status.active_risk_policy_id)}</p>
          <p>활성화 {identity(view.status.active_policy_activation_id)}</p>
          <p>입력 형식 {view.status.active_format_status}</p>
          <p>저장된 초안은 이 확인만으로 자동 활성화되지 않습니다.</p>
          <button type="button" disabled={busy} onClick={onCancelConfirmation}>취소</button>
          <button
            type="button"
            disabled={busy}
            onClick={() => void onActivate()}
          >
            활성화 확인
          </button>
        </section>
      ) : null}
    </section>
  );
}
