export interface PwaWorkerPort {
  readonly state?: string;
}

interface PwaInstallingWorkerPort extends PwaWorkerPort {
  readonly state: string;
  addEventListener(name: "statechange", listener: () => void): void;
}

interface PwaWorkerRegistrationPort {
  readonly waiting: PwaWorkerPort | null;
  readonly installing: PwaInstallingWorkerPort | null;
  addEventListener(name: "updatefound", listener: () => void): void;
}

export interface PwaRegistrationPort {
  register(scriptUrl: string, options: { readonly scope: string; readonly updateViaCache: "none" }): Promise<PwaWorkerRegistrationPort>;
}

export interface RegisterPwaOptions {
  readonly production: boolean;
  readonly workerVersion: string;
  readonly serviceWorker: PwaRegistrationPort | undefined;
  readonly onUpdateAvailable: () => void;
}

export async function registerPwa(options: RegisterPwaOptions): Promise<boolean> {
  if (!options.production || options.serviceWorker === undefined) return false;
  if (!/^[0-9a-f]{64}$/.test(options.workerVersion)) throw new Error("invalid PWA worker version");

  let offeredWorker: PwaWorkerPort | null = null;
  const registration = await options.serviceWorker.register(`/sw.js?v=${options.workerVersion}`, {
    scope: "/",
    updateViaCache: "none",
  });
  const offer = (worker: PwaWorkerPort | null): void => {
    if (worker === null || worker === offeredWorker) return;
    offeredWorker = worker;
    options.onUpdateAvailable();
  };

  offer(registration.waiting);
  registration.addEventListener("updatefound", () => {
    const installing = registration.installing;
    if (installing === null) return;
    installing.addEventListener("statechange", () => {
      if (installing.state === "installed") offer(registration.waiting);
    });
  });
  return true;
}
