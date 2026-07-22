import type { OwnerSettingInput, OwnerSettingsView } from "../../app/AppController";
import { OwnerSettingsForm } from "./OwnerSettingsForm";
import type { OwnerSettingsEditor } from "./owner-settings-form";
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
  editor,
  confirming,
  onEditorChange,
  onSave,
  onReview,
  onOpenConfirmation,
  onCancelConfirmation,
  onActivate,
  onRestore,
}: {
  readonly state: OwnerSettingsPageState;
  readonly canMutate: boolean;
  readonly busy: boolean;
  readonly editor: OwnerSettingsEditor;
  readonly confirming: boolean;
  readonly onEditorChange: (editor: OwnerSettingsEditor) => void;
  readonly onSave: (inputs: readonly OwnerSettingInput[]) => Promise<void>;
  readonly onReview: () => Promise<void>;
  readonly onOpenConfirmation: () => void;
  readonly onCancelConfirmation: () => void;
  readonly onActivate: () => Promise<void>;
  readonly onRestore: (policyActivationId: number) => Promise<void>;
}) {
  if (state.kind === "loading") return <section className="panel" aria-live="polite">설정을 불러오는 중입니다</section>;
  if (state.kind === "error") return <section role="alert">소유자 설정을 불러올 수 없습니다</section>;

  return (
    <section className="owner-settings-page" aria-labelledby="owner-settings-title">
      <div className="page-header"><p className="eyebrow">Required information</p><h1 tabIndex={-1} id="owner-settings-title">필요 정보</h1><p>판매 판단에 필요한 소유자 기준을 검토하고 초안으로 저장합니다.</p></div>
      <OwnerSettingsStatus view={state.view} />
      <OwnerSettingsForm editor={editor} orderedFields={state.view.status.fields} canMutate={canMutate} busy={busy} onEditorChange={onEditorChange} onSave={onSave} />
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
