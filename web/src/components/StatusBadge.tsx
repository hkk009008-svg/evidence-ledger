import type { ReactNode } from "react";

const ICONS = { positive: "✓", caution: "!", negative: "×", neutral: "•" } as const;

export function StatusBadge({ tone, children }: { readonly tone: keyof typeof ICONS; readonly children: ReactNode }) {
  return <span className={"status-badge status-badge--" + tone}><span aria-label="상태 아이콘">{ICONS[tone]}</span> {children}</span>;
}
