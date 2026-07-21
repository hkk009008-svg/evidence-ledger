import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { useRef, useState } from "react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ConfirmDialog } from "../../components/ConfirmDialog";
import { StatusBadge } from "../../components/StatusBadge";
import { SellingDecisionWorkspace } from "./SellingDecisionWorkspace";

afterEach(cleanup);

describe("selling decision accessibility", () => {
  it("uses labelled regions, live status and keyboard-reachable navigation", async () => {
    const user = userEvent.setup();
    render(<SellingDecisionWorkspace state={{ kind: "ready", model: { products: [], sellingCase: null, hsOffers: [], scenarioRequirements: [], recommendation: null, evidence: [], history: [] } }} canMutate actions={{ execute: vi.fn() }} />);
    expect(screen.getByRole("status")).toHaveAttribute("aria-live", "polite");
    const hsButton = screen.getByRole("button", { name: "2. 홈쇼핑 제안" });
    hsButton.focus();
    await user.keyboard("{Enter}");
    expect(screen.getByRole("heading", { name: "홈쇼핑 제안" })).toBeInTheDocument();
    expect(screen.getByRole("table", { name: "홈쇼핑 제안 목록" })).toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "채널" })).toBeInTheDocument();
  });

  it("restores focus after a native confirmation dialog closes", () => {
    const cancel = vi.fn();
    function Harness() {
      const [open, setOpen] = useState(false);
      const opener = useRef<HTMLButtonElement>(null);
      return <><button ref={opener} type="button" onClick={() => setOpen(true)}>열기</button><ConfirmDialog open={open} title="봉인 확인" description="서버 평가를 봉인합니다" confirmLabel="확인" returnFocusRef={opener} onConfirm={vi.fn()} onCancel={() => { cancel(); setOpen(false); }} /></>;
    }
    render(<Harness />);
    const opener = screen.getByRole("button", { name: "열기" });
    fireEvent.click(opener);
    fireEvent.click(screen.getByRole("button", { name: "취소" }));
    expect(cancel).toHaveBeenCalled();
    expect(opener).toHaveFocus();
  });

  it("routes native Escape cancellation through onCancel and restores focus", () => {
    const cancel = vi.fn();
    function Harness() {
      const [open, setOpen] = useState(false);
      const opener = useRef<HTMLButtonElement>(null);
      return <><button ref={opener} type="button" onClick={() => setOpen(true)}>열기</button><ConfirmDialog open={open} title="봉인 확인" description="서버 평가를 봉인합니다" confirmLabel="확인" returnFocusRef={opener} onConfirm={vi.fn()} onCancel={() => { cancel(); setOpen(false); }} /></>;
    }
    render(<Harness />);
    const opener = screen.getByRole("button", { name: "열기" });
    fireEvent.click(opener);
    const event = new Event("cancel", { bubbles: false, cancelable: true });
    fireEvent(screen.getByRole("dialog"), event);
    expect(event.defaultPrevented).toBe(true);
    expect(cancel).toHaveBeenCalledOnce();
    expect(opener).toHaveFocus();
  });

  it("communicates status with text and an icon independent of color", () => {
    render(<StatusBadge tone="positive">확인됨</StatusBadge>);
    expect(screen.getByText("확인됨")).toBeInTheDocument();
    expect(screen.getByLabelText("상태 아이콘")).toHaveTextContent("✓");
  });

  it("associates required selling inputs with visible validation errors", async () => {
    const user = userEvent.setup();
    render(<SellingDecisionWorkspace state={{ kind: "ready", model: { products: [{ product_id: 11, name_ko: "합성 상품" }], sellingCase: null, hsOffers: [], scenarioRequirements: [], recommendation: null, evidence: [], history: [] } }} canMutate actions={{ execute: vi.fn() }} />);
    expect(screen.getByLabelText("판매 상품")).toHaveAttribute("required");
    expect(screen.getByLabelText("판매 상품")).toHaveAttribute("aria-invalid", "true");
    expect(screen.getByLabelText("판매 상품")).toHaveAttribute("aria-describedby", "product-fields-error");
    expect(screen.getByRole("alert")).toHaveAttribute("id", "product-fields-error");
    await user.click(screen.getByRole("button", { name: "2. 홈쇼핑 제안" }));
    expect(screen.getByLabelText("채널")).toHaveAttribute("required");
    expect(screen.getByLabelText("채널")).toHaveAttribute("aria-invalid", "true");
    expect(screen.getByLabelText("채널")).toHaveAttribute("aria-describedby", "hs-fields-error");
    expect(screen.getByRole("alert")).toHaveAttribute("id", "hs-fields-error");
    await user.click(screen.getByRole("button", { name: "3. PPL 선택지" }));
    expect(screen.getByLabelText("PPL 프로그램")).toHaveAttribute("required");
    expect(screen.getByLabelText("PPL 프로그램")).toHaveAttribute("aria-describedby", "ppl-fields-error");
    expect(screen.getByLabelText("후보 세트 확인 사유")).toHaveAttribute("aria-describedby", "candidate-set-error");
  });
});
