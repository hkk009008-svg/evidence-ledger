import { useEffect, useRef, useState } from "react";

import type { OwnerSettingInput, OwnerSettingsView } from "./AppController";
import type { OwnerSettingFieldCode } from "../domain/owner-settings-wire";
import { LoginView } from "../features/auth/LoginView";
import { OwnerSettingsPage, type OwnerSettingsPageState } from "../features/owner-settings/OwnerSettingsPage";
import { RecoveryPanel } from "../features/recovery/RecoveryPanel";
import { useAppController } from "./AppContext";

export function App() {
  return <main>설정을 확인할 수 없습니다</main>;
}

export type OwnerSettingsPageController = Pick<
  ReturnType<typeof useAppController>["controller"],
  "loadOwnerSettings" | "saveOwnerSetting" | "reviewOwnerSettings" | "activateOwnerSettings" | "restoreOwnerSettings"
>;

function serverOrderedNextField(view: OwnerSettingsView, after: OwnerSettingFieldCode | null = null): OwnerSettingFieldCode | null {
  const fields = view.status.fields;
  if (fields.length === 0) return null;
  const start = after === null ? -1 : fields.findIndex((field) => field.code === after);
  for (let offset = 1; offset <= fields.length; offset += 1) {
    const field = fields[(start + offset) % fields.length];
    if (field !== undefined && field.state !== "value") return field.code;
  }
  return null;
}

export function OwnerSettingsCenter({
  controller,
  canMutate,
}: {
  readonly controller: OwnerSettingsPageController;
  readonly canMutate: boolean;
}) {
  const [state, setState] = useState<OwnerSettingsPageState>({ kind: "loading" });
  const [busy, setBusy] = useState(false);
  const [inputValue, setInputValue] = useState("");
  const [confirming, setConfirming] = useState(false);
  const [selectedFieldCode, setSelectedFieldCode] = useState<OwnerSettingFieldCode | null>(null);
  const mounted = useRef(true);

  useEffect(() => {
    let current = true;
    mounted.current = true;
    setState({ kind: "loading" });
    void controller.loadOwnerSettings().then(
      (view) => {
        if (!current || !mounted.current) return;
        setInputValue("");
        setSelectedFieldCode(serverOrderedNextField(view));
        setState({ kind: "ready", view });
      },
      () => { if (current && mounted.current) setState({ kind: "error" }); },
    );
    return () => {
      current = false;
      mounted.current = false;
    };
  }, [controller]);

  async function replace(run: () => Promise<OwnerSettingsView>, after: OwnerSettingFieldCode | null = null): Promise<void> {
    if (busy) return;
    setBusy(true);
    try {
      const view = await run();
      if (mounted.current) {
        setInputValue("");
        setSelectedFieldCode(serverOrderedNextField(view, after));
        setState({ kind: "ready", view });
      }
    } catch {
      if (mounted.current) setState({ kind: "error" });
    } finally {
      if (mounted.current) setBusy(false);
    }
  }

  return (
    <OwnerSettingsPage
      state={state}
      canMutate={canMutate}
      busy={busy}
      inputValue={inputValue}
      selectedFieldCode={selectedFieldCode}
      confirming={confirming}
      onInputValueChange={setInputValue}
      onSave={(input: OwnerSettingInput) => replace(() => controller.saveOwnerSetting(input), input.field_code)}
      onLater={() => {
        setInputValue("");
        if (state.kind === "ready") setSelectedFieldCode(serverOrderedNextField(state.view, selectedFieldCode));
      }}
      onReview={() => replace(() => controller.reviewOwnerSettings("설정 검토"))}
      onOpenConfirmation={() => setConfirming(true)}
      onCancelConfirmation={() => setConfirming(false)}
      onActivate={() => {
        setConfirming(false);
        return replace(() => controller.activateOwnerSettings("정책 활성화"));
      }}
      onRestore={(policyActivationId) => replace(() => controller.restoreOwnerSettings(policyActivationId, "이전 정책 복원"))}
    />
  );
}

export function ConfiguredApp() {
  const { controller, snapshot } = useAppController();
  if (snapshot.phase === "signed_out") {
    return <LoginView onLogin={(email, password) => controller.login(email, password)} busy={snapshot.loginBusy} message={snapshot.message} />;
  }
  if (snapshot.phase === "loading") return <main>권한을 확인하고 있습니다</main>;
  if (snapshot.phase === "offline") return <main>인터넷 연결이 필요합니다</main>;
  if (snapshot.phase === "unavailable") return <main>현재 기능을 사용할 수 없습니다</main>;
  if (snapshot.phase === "recovery") {
    return (
      <main>
        <RecoveryPanel
          state={snapshot.recovery ?? { kind: "invalid_journal" }}
          onRetry={() => controller.retryRecovery()}
          onRetire={(confirmation) => controller.retireRecovery(confirmation)}
          onContinue={() => controller.continueRecovery()}
        />
      </main>
    );
  }
  return (
    <main>
      <h1>증거원장</h1>
      {snapshot.message === null ? null : <p>{snapshot.message}</p>}
      <button type="button" disabled={!snapshot.canMutateOwnerSettings}>
        {snapshot.canMutateOwnerSettings ? "소유자 설정 변경" : "소유자 설정 변경 불가"}
      </button>
      <button type="button" disabled={!snapshot.canMutateDecision}>
        {snapshot.canMutateDecision ? "판매 판단 변경" : "판매 판단 변경 불가"}
      </button>
      <OwnerSettingsCenter controller={controller} canMutate={snapshot.canMutateOwnerSettings} />
      <button type="button" onClick={() => void controller.logout()}>로그아웃</button>
    </main>
  );
}
