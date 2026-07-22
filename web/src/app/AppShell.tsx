import type { ReactNode } from "react";

export type PrimaryWorkspace = "owner" | "decision" | "evidence";

export interface AppShellProps {
  readonly workspace: PrimaryWorkspace;
  readonly canMutateOwnerSettings: boolean;
  readonly canMutateDecision: boolean;
  readonly message: string | null;
  readonly onWorkspaceChange: (workspace: PrimaryWorkspace) => void;
  readonly onLogout: () => void;
  readonly children: ReactNode;
}

export function AppShell({
  workspace,
  canMutateOwnerSettings,
  canMutateDecision,
  message,
  onWorkspaceChange,
  onLogout,
  children,
}: AppShellProps) {
  const items = [
    ["owner", "필요 정보"],
    ["decision", "판매 판단"],
    ["evidence", "근거·이력"],
  ] as const;
  return (
    <div className="app-shell">
      <header className="app-topbar">
        <div><strong>판매 의사결정</strong><span>근거원장 로컬 베타</span></div>
        <div className="capability-summary" aria-label="변경 권한">
          <span>{canMutateOwnerSettings ? "필요 정보 변경 가능" : "필요 정보 읽기 전용"}</span>
          <span>{canMutateDecision ? "판매 판단 변경 가능" : "판매 판단 읽기 전용"}</span>
        </div>
      </header>
      <nav className="app-sidebar" aria-label="주요 메뉴">
        {items.map(([id, label]) => (
          <button
            key={id}
            type="button"
            aria-current={workspace === id ? "page" : undefined}
            onClick={() => onWorkspaceChange(id)}
          >
            {label}
          </button>
        ))}
        <button className="button-ghost app-logout" type="button" onClick={onLogout}>로그아웃</button>
      </nav>
      <main className="app-content">
        {message === null ? null : <p className="notice notice--info" role="status">{message}</p>}
        {children}
      </main>
    </div>
  );
}

export function StandaloneShell({ children }: { readonly children: ReactNode }) {
  return (
    <div className="standalone-shell">
      <header className="standalone-topbar"><strong>판매 의사결정</strong></header>
      <main className="standalone-content">{children}</main>
    </div>
  );
}
