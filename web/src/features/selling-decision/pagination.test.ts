import { describe, expect, it } from "vitest";
import { createElement } from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import { vi } from "vitest";

import { appendPage, beginPageLoad, createPagedState, failPageLoad } from "./pagination";
import { LoadMoreButton } from "../../components/LoadMoreButton";

describe("fail-closed server pagination", () => {
  it("retains the first snapshot, exact filter/header keys and server order", () => {
    const initial = beginPageLoad(createPagedState<{ id: number }>("query=null", "products"));
    expect(initial).not.toBeNull();
    const first = appendPage(initial!, {
      snapshot_at: "2030-01-01T00:00:00Z", filter_key: "query=null", header_key: "products",
      items: [{ id: 2 }, { id: 1 }], next_cursor: "cursor-1",
    }, (item) => item.id);
    const second = appendPage(beginPageLoad(first)!, {
      snapshot_at: "2030-01-01T00:00:00Z", filter_key: "query=null", header_key: "products",
      items: [{ id: 4 }, { id: 3 }], next_cursor: null,
    }, (item) => item.id);
    expect(second.items.map((item) => item.id)).toEqual([2, 1, 4, 3]);
    expect(second.terminal).toBe(true);
    expect(beginPageLoad(second)).toBeNull();
  });

  it.each([
    ["duplicate", [{ id: 1 }], "2030-01-01T00:00:00Z", "query=null", "products"],
    ["snapshot drift", [{ id: 2 }], "2030-01-02T00:00:00Z", "query=null", "products"],
    ["filter drift", [{ id: 2 }], "2030-01-01T00:00:00Z", "query=x", "products"],
    ["header drift", [{ id: 2 }], "2030-01-01T00:00:00Z", "query=null", "cases"],
  ])("rejects a whole %s page without append", (_label, items, snapshotAt, filterKey, headerKey) => {
    const seeded = appendPage(beginPageLoad(createPagedState<{ id: number }>("query=null", "products"))!, {
      snapshot_at: "2030-01-01T00:00:00Z", filter_key: "query=null", header_key: "products",
      items: [{ id: 1 }], next_cursor: "cursor-1",
    }, (item) => item.id);
    const loading = beginPageLoad(seeded)!;
    expect(() => appendPage(loading, {
      snapshot_at: snapshotAt, filter_key: filterKey, header_key: headerKey, items, next_cursor: null,
    }, (item) => item.id)).toThrow("페이지를 추가할 수 없습니다");
    expect(loading.items).toEqual([{ id: 1 }]);
  });

  it("blocks concurrent loads and recovers loading state without changing items", () => {
    const loading = beginPageLoad(createPagedState<{ id: number }>("query=null", "products"))!;
    expect(beginPageLoad(loading)).toBeNull();
    expect(failPageLoad(loading)).toMatchObject({ loading: false, items: [] });
  });

  it("exposes one explicit load-more action and disables duplicate requests", () => {
    const onLoad = vi.fn();
    const view = render(createElement(LoadMoreButton, { loading: false, terminal: false, onLoad }));
    fireEvent.click(screen.getByRole("button", { name: "더 보기" }));
    expect(onLoad).toHaveBeenCalledTimes(1);
    view.rerender(createElement(LoadMoreButton, { loading: true, terminal: false, onLoad }));
    fireEvent.click(screen.getByRole("button", { name: "불러오는 중" }));
    expect(onLoad).toHaveBeenCalledTimes(1);
  });
});
