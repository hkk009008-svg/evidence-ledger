import type { OwnerSettingInput, OwnerSettingsView } from "../../app/AppController";
import type { OwnerSettingFieldCode } from "../../domain/owner-settings-wire";
import { OwnerSettingStep } from "./OwnerSettingStep";
import { OwnerSettingsHistory } from "./OwnerSettingsHistory";
import { OwnerSettingsReview } from "./OwnerSettingsReview";
import { OwnerSettingsStatus } from "./OwnerSettingsStatus";

export type OwnerSettingsPageState =
  | { readonly kind: "loading" }
  | { readonly kind: "error" }
  | { readonly kind: "ready"; readonly view: OwnerSettingsView };

export function OwnerSettingsPage({
  state,
  canMutate,
  busy,
  inputValue,
  selectedFieldCode,
  confirming,
  onInputValueChange,
  onSave,
  onLater,
  onReview,
  onOpenConfirmation,
  onCancelConfirmation,
  onActivate,
  onRestore,
}: {
  readonly state: OwnerSettingsPageState;
  readonly canMutate: boolean;
  readonly busy: boolean;
  readonly inputValue: string;
  readonly selectedFieldCode: OwnerSettingFieldCode | null;
  readonly confirming: boolean;
  readonly onInputValueChange: (value: string) => void;
  readonly onSave: (input: OwnerSettingInput) => Promise<void>;
  readonly onLater: () => void;
  readonly onReview: () => Promise<void>;
  readonly onOpenConfirmation: () => void;
  readonly onCancelConfirmation: () => void;
  readonly onActivate: () => Promise<void>;
  readonly onRestore: (policyActivationId: number) => Promise<void>;
}) {
  if (state.kind === "loading") return <section aria-live="polite">설정을 불러오는 중입니다</section>;
  if (state.kind === "error") return <section role="alert">소유자 설정을 불러올 수 없습니다</section>;

  const nextField = selectedFieldCode === null
    ? null
    : state.view.status.fields.find((field) => field.code === selectedFieldCode && field.state !== "value") ?? null;
  return (
    <section aria-labelledby="owner-settings-title">
      <h1 id="owner-settings-title">필요 정보</h1>
      <OwnerSettingsStatus view={state.view} />
      {nextField === null ? <p>서버가 다음 필요 정보를 표시하지 않았습니다.</p> : (
        <OwnerSettingStep
          key={nextField.code}
          field={nextField}
          canMutate={canMutate}
          busy={busy}
          value={inputValue}
          onValueChange={onInputValueChange}
          onLater={onLater}
          onSave={onSave}
        />
      )}
      <OwnerSettingsReview
        view={state.view}
        canMutate={canMutate}
        busy={busy}
        confirming={confirming}
        onReview={onReview}
        onOpenConfirmation={onOpenConfirmation}
        onCancelConfirmation={onCancelConfirmation}
        onActivate={onActivate}
      />
      <OwnerSettingsHistory
        history={state.view.history}
        canMutate={canMutate}
        busy={busy}
        onRestore={onRestore}
      />
    </section>
  );
}
