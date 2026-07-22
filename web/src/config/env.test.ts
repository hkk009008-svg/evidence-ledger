import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";

import { readEnv } from "./env";
import { App } from "../app/App";

const key = "sb_publishable_synthetic_selling_package_tests";

describe("readEnv", () => {
  it("accepts HTTPS and the exact Mac beta loopback origin", () => {
    expect(readEnv({ VITE_SUPABASE_URL: "https://synthetic.supabase.co", VITE_SUPABASE_PUBLISHABLE_KEY: key }, "production")).toEqual({
      supabaseUrl: "https://synthetic.supabase.co",
      supabasePublishableKey: key,
    });
    expect(readEnv({ VITE_SUPABASE_URL: "http://127.0.0.1:54321", VITE_SUPABASE_PUBLISHABLE_KEY: key }, "production")).toEqual({
      supabaseUrl: "http://127.0.0.1:54321",
      supabasePublishableKey: key,
    });
  });

  it.each([
    [{}, "production"],
    [{ VITE_SUPABASE_URL: "http://synthetic.test", VITE_SUPABASE_PUBLISHABLE_KEY: key }, "production"],
    [{ VITE_SUPABASE_URL: "http://localhost", VITE_SUPABASE_PUBLISHABLE_KEY: key }, "development"],
    [{ VITE_SUPABASE_URL: "http://localhost:54321", VITE_SUPABASE_PUBLISHABLE_KEY: key }, "development"],
    [{ VITE_SUPABASE_URL: "http://127.0.0.1", VITE_SUPABASE_PUBLISHABLE_KEY: key }, "development"],
    [{ VITE_SUPABASE_URL: "http://127.0.0.1:54320", VITE_SUPABASE_PUBLISHABLE_KEY: key }, "production"],
    [{ VITE_SUPABASE_URL: "http://127.0.0.1:54321/", VITE_SUPABASE_PUBLISHABLE_KEY: key }, "production"],
    [{ VITE_SUPABASE_URL: "http://user:pass@127.0.0.1:54321", VITE_SUPABASE_PUBLISHABLE_KEY: key }, "production"],
    [{ VITE_SUPABASE_URL: "http://127.0.0.1:54321/path", VITE_SUPABASE_PUBLISHABLE_KEY: key }, "production"],
    [{ VITE_SUPABASE_URL: "http://127.0.0.1:54321?query", VITE_SUPABASE_PUBLISHABLE_KEY: key }, "production"],
    [{ VITE_SUPABASE_URL: "http://127.0.0.1:54321#fragment", VITE_SUPABASE_PUBLISHABLE_KEY: key }, "production"],
    [{ VITE_SUPABASE_URL: "http://127.0.0.2:54321", VITE_SUPABASE_PUBLISHABLE_KEY: key }, "production"],
    [{ VITE_SUPABASE_URL: "https://user:pass@synthetic.test", VITE_SUPABASE_PUBLISHABLE_KEY: key }, "production"],
    [{ VITE_SUPABASE_URL: "https://synthetic.test/path", VITE_SUPABASE_PUBLISHABLE_KEY: key }, "production"],
    [{ VITE_SUPABASE_URL: "https://synthetic.test", VITE_SUPABASE_PUBLISHABLE_KEY: "sb_secret_abcdefghijklmnop" }, "production"],
    [{ VITE_SUPABASE_URL: "https://synthetic.test", VITE_SUPABASE_PUBLISHABLE_KEY: "aaa.bbb.ccc" }, "production"],
    [{ VITE_SUPABASE_URL: "https://synthetic.test", VITE_SUPABASE_PUBLISHABLE_KEY: key, VITE_SERVICE_ROLE_KEY: "x" }, "production"],
    [{ VITE_SUPABASE_URL: "https://synthetic.test", VITE_SUPABASE_PUBLISHABLE_KEY: key, VITE_PRIVATE_VALUE: "x" }, "production"],
  ])("fails closed for unsafe environment input", (value, mode) => {
    expect(() => readEnv(value, mode as "development" | "production")).toThrow("설정을 확인할 수 없습니다");
  });
});

describe("fail-closed shell", () => {
  it("renders only the unavailable configuration state", () => {
    const { container } = render(App());
    expect(screen.getByText("설정을 확인할 수 없습니다")).toBeInTheDocument();
    expect(container.textContent).toBe("설정을 확인할 수 없습니다");
  });
});
