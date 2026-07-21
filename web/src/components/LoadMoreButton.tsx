export function LoadMoreButton({ loading, terminal, onLoad }: { readonly loading: boolean; readonly terminal: boolean; readonly onLoad: () => void }) {
  if (terminal) return <p className="page-terminal">마지막 항목입니다</p>;
  return <button type="button" disabled={loading} onClick={onLoad}>{loading ? "불러오는 중" : "더 보기"}</button>;
}
