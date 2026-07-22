import type { ReactNode } from "react";

export type AsyncStateKind = "loading" | "empty" | "unavailable" | "permission" | "offline" | "recovery";

const COPY: Record<AsyncStateKind, string> = {
  loading: "판단 정보를 불러오고 있습니다",
  empty: "판단을 시작할 상품이 없습니다",
  unavailable: "현재 판단 정보를 사용할 수 없습니다",
  permission: "현재 계정은 읽기만 가능합니다",
  offline: "인터넷 연결이 필요합니다",
  recovery: "보류 명령을 먼저 확인해 주세요",
};

export function AsyncState({ kind, children }: { readonly kind: AsyncStateKind; readonly children?: ReactNode }) {
  return (
    <section className={"panel async-state async-state--" + kind} aria-label="판단 상태">
      <p role="status" aria-live="polite">{COPY[kind]}</p>
      {children}
    </section>
  );
}
