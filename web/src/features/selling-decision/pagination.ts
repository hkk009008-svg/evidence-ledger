export interface PagedState<T> {
  readonly filterKey: string;
  readonly headerKey: string;
  readonly snapshotAt: string | null;
  readonly items: readonly T[];
  readonly nextCursor: string | null;
  readonly loading: boolean;
  readonly terminal: boolean;
}

export interface ServerPage<T> {
  readonly snapshot_at: string;
  readonly filter_key: string;
  readonly header_key: string;
  readonly items: readonly T[];
  readonly next_cursor: string | null;
}

export function createPagedState<T>(filterKey: string, headerKey: string): PagedState<T> {
  return { filterKey, headerKey, snapshotAt: null, items: [], nextCursor: null, loading: false, terminal: false };
}

export function beginPageLoad<T>(state: PagedState<T>): PagedState<T> | null {
  if (state.loading || state.terminal) return null;
  return { ...state, loading: true };
}

export function failPageLoad<T>(state: PagedState<T>): PagedState<T> {
  return { ...state, loading: false };
}

export function appendPage<T>(state: PagedState<T>, page: ServerPage<T>, identity: (item: T) => string | number): PagedState<T> {
  if (!state.loading || page.filter_key !== state.filterKey || page.header_key !== state.headerKey ||
      (state.snapshotAt !== null && page.snapshot_at !== state.snapshotAt)) {
    throw new Error("페이지를 추가할 수 없습니다");
  }
  const known = new Set(state.items.map(identity));
  const incoming = new Set<string | number>();
  for (const item of page.items) {
    const id = identity(item);
    if ((typeof id !== "string" && typeof id !== "number") || id === "" || known.has(id) || incoming.has(id)) {
      throw new Error("페이지를 추가할 수 없습니다");
    }
    incoming.add(id);
  }
  return {
    filterKey: state.filterKey,
    headerKey: state.headerKey,
    snapshotAt: state.snapshotAt ?? page.snapshot_at,
    items: [...state.items, ...page.items],
    nextCursor: page.next_cursor,
    loading: false,
    terminal: page.next_cursor === null,
  };
}
