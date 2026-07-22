import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { LoginView } from "../features/auth/LoginView";
import { AppShell, type PrimaryWorkspace } from "./AppShell";

afterEach(() => document.body.replaceChildren());

describe("AppShell", () => {
  it("renders one Korean shell with three stable destinations", async () => {
    function Harness() {
      const [workspace, setWorkspace] = useState<PrimaryWorkspace>("owner");
      const body = workspace === "owner"
        ? "필요 정보 내용"
        : workspace === "decision" ? "판매 판단 내용" : "근거와 이력 내용";
      return (
        <AppShell
          workspace={workspace}
          canMutateOwnerSettings
          canMutateDecision
          message={null}
          onWorkspaceChange={setWorkspace}
          onLogout={vi.fn()}
        >
          <p>{body}</p>
        </AppShell>
      );
    }

    const user = userEvent.setup();
    render(<Harness />);
    expect(screen.getByRole("navigation", { name: "주요 메뉴" })).toBeVisible();
    expect(screen.getByRole("button", { name: "필요 정보" })).toHaveAttribute("aria-current", "page");
    await user.click(screen.getByRole("button", { name: "판매 판단" }));
    expect(screen.getByText("판매 판단 내용")).toBeVisible();
    await user.click(screen.getByRole("button", { name: "근거·이력" }));
    expect(screen.getByText("근거와 이력 내용")).toBeVisible();
  });

  it("keeps email and password visible together and toggles only password visibility", async () => {
    render(<LoginView onLogin={vi.fn()} busy={false} message={null} />);
    expect(screen.getByRole("textbox", { name: "이메일" })).toBeVisible();
    const password = screen.getByLabelText("비밀번호");
    expect(password).toHaveAttribute("type", "password");
    await userEvent.click(screen.getByRole("button", { name: "비밀번호 표시" }));
    expect(password).toHaveAttribute("type", "text");
    expect(screen.getByRole("textbox", { name: "이메일" })).toHaveAttribute("type", "email");
  });
});
