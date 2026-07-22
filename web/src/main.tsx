import { createRoot } from "react-dom/client";

import "./styles/app.css";

import { createOwnerSettingsApi, type OwnerSettingsRpcInvoker } from "./api/owner-settings-api";
import { createPplApi, createSellingWorkflowPplApi, type RpcInvoker as PplRpcInvoker } from "./api/ppl-api";
import { createSellingPackageApi, type RpcInvoker as SellingRpcInvoker } from "./api/selling-package-api";
import { PplInternalError } from "./api/errors";
import { createAppProductClient, createAppSupabaseClient } from "./api/supabase";
import { ConfiguredApp } from "./app/App";
import { AppController } from "./app/AppController";
import { AppControllerProvider } from "./app/AppContext";
import { SensitiveState } from "./app/sensitive-state";
import { readEnv } from "./config/env";
import { AmbiguousCommandError, createCommandRunner } from "./features/recovery/command-runner";
import { createPendingJournal } from "./features/recovery/pending-journal";
import { registerPwa, type PwaRegistrationPort } from "./pwa/register";

const rootElement = document.getElementById("root");

if (rootElement !== null) {
  try {
    const rawMode = import.meta.env.MODE;
    const mode = rawMode === "production" || rawMode === "development" ? rawMode : "test";
    const client = createAppSupabaseClient(readEnv(import.meta.env, mode));
    const invoker = createAppProductClient(client) as unknown as PplRpcInvoker & SellingRpcInvoker & OwnerSettingsRpcInvoker;
    const ppl = createSellingWorkflowPplApi(createPplApi(invoker));
    const selling = createSellingPackageApi(invoker);
    const owner = createOwnerSettingsApi(invoker);
    let commandTransportEpoch = 0;
    const observeCommandTransport = async <T,>(run: () => Promise<T>): Promise<T> => {
      try {
        return await run();
      } catch (error: unknown) {
        if (error instanceof Error && error.name === "PplInternalError") commandTransportEpoch += 1;
        throw error;
      }
    };
    const baseCommandRunner = createCommandRunner({
      journal: createPendingJournal(),
      ppl: {
        command: (operation, command) => observeCommandTransport(() => ppl.command(operation, command)),
        commandResult: (request) => observeCommandTransport(() => ppl.commandResult(request)),
      },
      selling: {
        command: (operation, command) => observeCommandTransport(() => selling.command(operation, command)),
        commandResult: (request) => observeCommandTransport(() => selling.commandResult(request)),
      },
      owner: {
        saveField: (command) => observeCommandTransport(() => owner.saveField(command)),
        reviewDraft: (command) => observeCommandTransport(() => owner.reviewDraft(command)),
        activateDraft: (command) => observeCommandTransport(() => owner.activateDraft(command)),
        restoreVersion: (command) => observeCommandTransport(() => owner.restoreVersion(command)),
        commandResult: (request) => observeCommandTransport(() => owner.commandResult(request as Parameters<typeof owner.commandResult>[0])),
      },
      randomUuid: () => crypto.randomUUID(),
      now: () => new Date().toISOString(),
      timeoutMs: 15_000,
    });
    const commandRunner = {
      ...baseCommandRunner,
      async execute(...args: Parameters<typeof baseCommandRunner.execute>) {
        const startTransportEpoch = commandTransportEpoch;
        try {
          return await baseCommandRunner.execute(...args);
        } catch (error: unknown) {
          if (commandTransportEpoch !== startTransportEpoch && error instanceof AmbiguousCommandError) {
            Object.defineProperty(error, "transportUnavailable", { value: true });
          }
          throw error;
        }
      },
      async recover(...args: Parameters<typeof baseCommandRunner.recover>) {
        const startTransportEpoch = commandTransportEpoch;
        const result = await baseCommandRunner.recover(...args);
        if (commandTransportEpoch !== startTransportEpoch) throw new PplInternalError();
        return result;
      },
      async retryConfirmedAbsent(...args: Parameters<typeof baseCommandRunner.retryConfirmedAbsent>) {
        const startTransportEpoch = commandTransportEpoch;
        try {
          return await baseCommandRunner.retryConfirmedAbsent(...args);
        } catch (error: unknown) {
          if (commandTransportEpoch !== startTransportEpoch && error instanceof AmbiguousCommandError) {
            Object.defineProperty(error, "transportUnavailable", { value: true });
          }
          throw error;
        }
      },
    };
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
    void registerPwa({
      production: import.meta.env.PROD,
      workerVersion: import.meta.env.VITE_PWA_VERSION,
      serviceWorker: "serviceWorker" in navigator
        ? navigator.serviceWorker as unknown as PwaRegistrationPort
        : undefined,
      onUpdateAvailable: controller.offerPwaUpdate,
    }).catch(() => undefined);
  } catch {
    rootElement.textContent = "설정을 확인할 수 없습니다";
  }
}
