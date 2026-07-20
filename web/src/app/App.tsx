import { LoginView } from "../features/auth/LoginView";
import { RecoveryPanel } from "../features/recovery/RecoveryPanel";
import { useAppController } from "./AppContext";

export function App() {
  return <main>설정을 확인할 수 없습니다</main>;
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
      <button type="button" onClick={() => void controller.logout()}>로그아웃</button>
    </main>
  );
}
