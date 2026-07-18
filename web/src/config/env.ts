export interface AppEnv {
  supabaseUrl: string;
  supabasePublishableKey: string;
}

const CONFIG_ERROR = "설정을 확인할 수 없습니다";
const forbiddenName = /(?:SERVICE|SECRET|PRIVATE|ROLE_KEY)/;
const jwtShape = /^[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+$/;

function fail(): never {
  throw new Error(CONFIG_ERROR);
}

export function readEnv(values: Record<string, unknown>, mode: "development" | "production" | "test"): AppEnv {
  for (const [name, value] of Object.entries(values)) {
    if (name.startsWith("VITE_") && forbiddenName.test(name) && value !== undefined) fail();
  }

  const rawUrl = values.VITE_SUPABASE_URL;
  const rawKey = values.VITE_SUPABASE_PUBLISHABLE_KEY;
  if (typeof rawUrl !== "string" || typeof rawKey !== "string") fail();
  if (!rawKey.startsWith("sb_publishable_") || rawKey.length <= "sb_publishable_".length || rawKey.startsWith("sb_secret_") || jwtShape.test(rawKey)) fail();

  if (mode === "development" && (rawUrl === "http://localhost" || rawUrl === "http://127.0.0.1")) {
    return { supabaseUrl: rawUrl, supabasePublishableKey: rawKey };
  }

  let url: URL;
  try { url = new URL(rawUrl); } catch { fail(); }
  if (url.protocol !== "https:" || url.username !== "" || url.password !== "" || url.pathname !== "/" || url.search !== "" || url.hash !== "") fail();
  return { supabaseUrl: rawUrl, supabasePublishableKey: rawKey };
}
