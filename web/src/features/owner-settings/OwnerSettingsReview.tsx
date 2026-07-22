import type { OwnerSettingsView } from "../../app/AppController";
import { ConfirmDialog } from "../../components/ConfirmDialog";
import { OWNER_SETTING_COPY } from "./copy";

const GROUPS = [
  { label: "수수료율", headingId: "owner-settings-review-rates" },
  { label: "예산과 위험 한도", headingId: "owner-settings-review-budget-risk" },
] as const;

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

export function OwnerSettingsReview({ view, canMutate, busy, confirming, onReview, onOpenConfirmation, onCancelConfirmation, onActivate }: OwnerSettingsReviewProps) {
  const reviewed = view.draft.draft_state === "reviewed";
  const reviewReady = view.draft.draft_state === "complete" && view.draft.fields_sha256 !== null;

  return (
    <section className="panel owner-settings-review" aria-labelledby="owner-settings-review-title">
      <h2 id="owner-settings-review-title">활성화 전 검토</h2>
      {reviewed ? (
        GROUPS.map(({ label, headingId }) => (
          <section key={headingId} aria-labelledby={headingId}>
            <h3 id={headingId}>{label}</h3>
            <dl>
              {view.draft.fields.filter((field) => OWNER_SETTING_COPY[field.code].group === label).map((field) => {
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
          </section>
        ))
      ) : <p>서버가 검토 가능한 초안을 확인하면 검토를 시작할 수 있습니다.</p>}
      <button className="button-secondary" type="button" disabled={!canMutate || busy || !reviewReady} onClick={() => void onReview()}>
        설정 검토 완료
      </button>
      <button
        className="button-primary"
        type="button"
        disabled={!canMutate || busy || !view.status.activation_ready || !reviewed}
        onClick={onOpenConfirmation}
      >
        정책 활성화
      </button>
      <ConfirmDialog open={confirming} title="정책 활성화 확인" description="검토를 마친 초안을 앞으로의 추천에 사용합니다. 예약이나 결제는 실행하지 않습니다." confirmLabel="활성화 확인" onCancel={onCancelConfirmation} onConfirm={() => void onActivate()} />
    </section>
  );
}
