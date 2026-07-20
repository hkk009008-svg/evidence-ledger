import { createRoot } from "react-dom/client";

import { createOwnerSettingsApi, type OwnerSettingsRpcInvoker } from "./api/owner-settings-api";
import { createPplApi, createSellingWorkflowPplApi, type RpcInvoker as PplRpcInvoker } from "./api/ppl-api";
import { createSellingPackageApi, type RpcInvoker as SellingRpcInvoker } from "./api/selling-package-api";
import { createAppSupabaseClient } from "./api/supabase";
import { ConfiguredApp } from "./app/App";
import { AppController } from "./app/AppController";
import { AppControllerProvider } from "./app/AppContext";
import { SensitiveState } from "./app/sensitive-state";
import { readEnv } from "./config/env";
import { createCommandRunner } from "./features/recovery/command-runner";
import { createPendingJournal } from "./features/recovery/pending-journal";

const rootElement = document.getElementById("root");

if (rootElement !== null) {
  try {
    const rawMode = import.meta.env.MODE;
    const mode = rawMode === "production" || rawMode === "development" ? rawMode : "test";
    const client = createAppSupabaseClient(readEnv(import.meta.env, mode));
    const invoker = client as unknown as PplRpcInvoker & SellingRpcInvoker & OwnerSettingsRpcInvoker;
    const ppl = createSellingWorkflowPplApi(createPplApi(invoker));
    const selling = createSellingPackageApi(invoker);
    const owner = createOwnerSettingsApi(invoker);
    const commandRunner = createCommandRunner({
      journal: createPendingJournal(),
      ppl,
      selling,
      owner,
      randomUuid: () => crypto.randomUUID(),
      now: () => new Date().toISOString(),
      timeoutMs: 15_000,
    });
    const controller = new AppController({
      auth: client.auth,
      sensitiveState: new SensitiveState(),
      commandRunner,
      ppl,
      selling,
      owner,
      isOnline: () => navigator.onLine,
    });
    window.addEventListener("pageshow", (event) => void controller.handlePageShow(event));
    window.addEventListener("offline", () => controller.handleOffline());
    createRoot(rootElement).render(<AppControllerProvider controller={controller}><ConfiguredApp /></AppControllerProvider>);
    void controller.start();
  } catch {
    rootElement.textContent = "설정을 확인할 수 없습니다";
  }
}
