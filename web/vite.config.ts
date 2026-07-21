import react from "@vitejs/plugin-react";
import { loadEnv, type Plugin } from "vite";
import { defineConfig } from "vitest/config";

import { pwaAssetsPlugin } from "./build/pwa-assets";

function cspPlugin(supabaseOrigin: string): Plugin {
  const url = new URL(supabaseOrigin);
  if (
    url.protocol !== "https:"
    || url.username !== ""
    || url.password !== ""
    || url.pathname !== "/"
    || url.search !== ""
    || url.hash !== ""
  ) {
    throw new Error("invalid PWA Supabase origin");
  }
  const content = [
    "default-src 'self'",
    "base-uri 'none'",
    "object-src 'none'",
    "script-src 'self'",
    "style-src 'self'",
    "img-src 'self'",
    "font-src 'self'",
    "manifest-src 'self'",
    "worker-src 'self'",
    `connect-src 'self' ${url.origin} wss://${url.host}`,
  ].join("; ");
  return {
    name: "evidence-ledger-pwa-csp",
    transformIndexHtml: {
      order: "pre",
      handler: () => [{
        tag: "meta",
        attrs: { "http-equiv": "Content-Security-Policy", content },
        injectTo: "head-prepend",
      }],
    },
  };
}

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), "VITE_");
  if (
    typeof env.VITE_SUPABASE_URL !== "string"
    || env.VITE_SUPABASE_URL === ""
    || typeof env.VITE_SUPABASE_PUBLISHABLE_KEY !== "string"
    || env.VITE_SUPABASE_PUBLISHABLE_KEY === ""
  ) {
    throw new Error("missing PWA public configuration");
  }
  return {
    plugins: [react(), cspPlugin(env.VITE_SUPABASE_URL), pwaAssetsPlugin({
      buildSalt: `${env.VITE_SUPABASE_URL}\0${env.VITE_SUPABASE_PUBLISHABLE_KEY}`,
    })],
    build: { sourcemap: false },
    test: {
      environment: "jsdom",
      setupFiles: ["src/test/setup.ts"],
    },
  };
});
