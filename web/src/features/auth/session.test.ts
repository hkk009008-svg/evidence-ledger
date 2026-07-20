import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { createElement } from "react";
import { describe, expect, it, vi } from "vitest";

import { LoginView } from "./LoginView";
import { createSessionStorageAdapter } from "./session";
import { createSupabaseAuthOptions } from "../../api/supabase";
import { SensitiveState } from "../../app/sensitive-state";

describe("single-owner session foundation", () => {
  it("uses only the supplied session storage adapter", async () => {
    const storage = {
      getItem: vi.fn().mockReturnValue("stored-session"),
      setItem: vi.fn(),
      removeItem: vi.fn(),
    };
    const adapter = createSessionStorageAdapter(storage);

    await expect(adapter.getItem("auth-key")).resolves.toBe("stored-session");
    await adapter.setItem("auth-key", "next-session");
    await adapter.removeItem("auth-key");

    expect(storage.getItem).toHaveBeenCalledExactlyOnceWith("auth-key");
    expect(storage.setItem).toHaveBeenCalledExactlyOnceWith("auth-key", "next-session");
    expect(storage.removeItem).toHaveBeenCalledExactlyOnceWith("auth-key");
  });

  it("pins persistent auth to the reviewed session adapter without URL session detection", () => {
    const storage = { getItem: vi.fn(), setItem: vi.fn(), removeItem: vi.fn() };
    const options = createSupabaseAuthOptions(storage);
    expect(options).toMatchObject({ persistSession: true, autoRefreshToken: true, detectSessionInUrl: false });
    expect(options.storage).toBeDefined();
  });

  it("synchronously clears business and owner-draft DTOs", () => {
    const state = new SensitiveState();
    state.business = { vendor: "합성 공급자" };
    state.ownerDraft = { privateValue: "1000" };
    state.clearAll();
    expect(state).toMatchObject({ business: null, ownerDraft: null });
  });

  it("renders password login without signup, account switching, PIN, OAuth, magic link, or reset controls", async () => {
    const login = vi.fn().mockResolvedValue(undefined);
    render(createElement(LoginView, { onLogin: login, busy: false, message: null }));

    expect(screen.getByRole("heading", { name: "소유자 로그인" })).toBeInTheDocument();
    expect(screen.queryByText(/가입|계정 전환|PIN|OAuth|매직 링크|비밀번호 재설정/)).not.toBeInTheDocument();

    await userEvent.type(screen.getByLabelText("이메일"), "owner@example.test");
    await userEvent.type(screen.getByLabelText("비밀번호"), "synthetic-password");
    await userEvent.click(screen.getByRole("button", { name: "로그인" }));

    expect(login).toHaveBeenCalledExactlyOnceWith("owner@example.test", "synthetic-password");
  });
});
