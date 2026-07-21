import { formatUtc } from "../../components/format";
import type { HistoryItem } from "./SellingDecisionWorkspace";

export function RevisionHistory({ items }: { readonly items: readonly HistoryItem[] }) {
  return <section aria-label="변경 이력"><h2>변경 이력</h2>{items.length === 0 ? <p>변경 이력이 없습니다</p> : <ol>{items.map((item) => <li key={item.history_key}>{item.kind} {"#" + item.entity_id} · 리비전 {item.revision_id === null ? "없음" : "#" + item.revision_id} · 이전 {item.supersedes_revision_id === null ? "없음" : "#" + item.supersedes_revision_id} · 행위자 {item.actor_id} · {item.state ?? "상태 없음"} · {item.reason ?? "사유 없음"} · {formatUtc(item.recorded_at)}</li>)}</ol>}</section>;
}
