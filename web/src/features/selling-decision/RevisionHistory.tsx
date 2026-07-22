import { formatUtc } from "../../components/format";
import { historyKindCopy } from "./selling-copy";
import type { HistoryItem } from "./SellingDecisionWorkspace";

export function RevisionHistory({ items }: { readonly items: readonly HistoryItem[] }) {
  return <section aria-label="변경 이력" className="panel"><h2>변경 이력</h2>{items.length === 0 ? <p>변경 이력이 없습니다</p> : <ol>{items.map((item) => <li key={item.history_key}><strong>{historyKindCopy(item.kind)}</strong> · <span>{item.reason === null ? "사유 없음" : "사유 기록됨"}</span> · {formatUtc(item.recorded_at)}<details><summary>기술 정보</summary>{item.kind} {"#" + item.entity_id} · 리비전 {item.revision_id === null ? "없음" : "#" + item.revision_id} · 이전 {item.supersedes_revision_id === null ? "없음" : "#" + item.supersedes_revision_id} · 행위자 {item.actor_id} · {item.state ?? "상태 없음"}<br />기록 사유 <span>{item.reason ?? "없음"}</span></details></li>)}</ol>}</section>;
}
