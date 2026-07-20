import { createContext, useContext, useSyncExternalStore, type ReactNode } from "react";

import { AppController, type AppSnapshot } from "./AppController";

const ControllerContext = createContext<AppController | null>(null);

export function AppControllerProvider({ controller, children }: { controller: AppController; children: ReactNode }) {
  return <ControllerContext.Provider value={controller}>{children}</ControllerContext.Provider>;
}

export function useAppController(): { controller: AppController; snapshot: AppSnapshot } {
  const controller = useContext(ControllerContext);
  if (controller === null) throw new Error("앱 컨트롤러가 없습니다.");
  const snapshot = useSyncExternalStore(controller.subscribe, controller.getSnapshot, controller.getSnapshot);
  return { controller, snapshot };
}
