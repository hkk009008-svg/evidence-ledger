import { createClient } from "@supabase/supabase-js";

import type { AppEnv } from "../config/env";
import { createSessionStorageAdapter, type SessionStorageLike } from "../features/auth/session";

export function createSupabaseAuthOptions(storage: SessionStorageLike = window.sessionStorage) {
  return {
    persistSession: true,
    autoRefreshToken: true,
    detectSessionInUrl: false,
    storage: createSessionStorageAdapter(storage),
  } as const;
}

export function createAppSupabaseClient(env: AppEnv, storage: SessionStorageLike = window.sessionStorage) {
  return createClient(env.supabaseUrl, env.supabasePublishableKey, {
    auth: createSupabaseAuthOptions(storage),
  });
}

export function createAppProductClient(client: ReturnType<typeof createAppSupabaseClient>) {
  return client.schema("biz");
}
