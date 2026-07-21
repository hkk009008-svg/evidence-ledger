import { StatusBadge } from "../../components/StatusBadge";
import type { EvidenceItem } from "./SellingDecisionWorkspace";

export function EvidencePanel({ items }: { readonly items: readonly EvidenceItem[] }) {
  return <section aria-label="증거" className="evidence-panel"><h2>증거</h2>{items.length === 0 ? <p>표시할 증거가 없습니다</p> : <ul>{items.map((item) => <li key={item.evidence_item_id} aria-label={"증거 #" + item.evidence_item_id + " 전체 정보"}><StatusBadge tone={item.disposition === "included" ? "positive" : "caution"}>{item.disposition === "included" ? "포함" : "제외"}</StatusBadge> {item.fact_key}: {item.display_value ?? "정보 없음"} · {item.evidence_grade}<br />평가 배치 {"#" + item.evaluation_batch_id} · 패키지 평가 {item.package_evaluation_id === null ? "전체" : "#" + item.package_evaluation_id} · 구역 {item.section} · 스냅샷 {item.snapshot_at}<br />{item.entity_kind} {"#" + item.entity_id} · 리비전 {item.revision_id === null ? "없음" : "#" + item.revision_id} · 원장 근거 {item.evidence_id === null ? "없음" : "#" + item.evidence_id}<br />출처 {item.source_ref ?? "없음"} · 제외 사유 {item.reason_code ?? "없음"} · 기준 시각 {item.cutoff_at}</li>)}</ul>}</section>;
}
