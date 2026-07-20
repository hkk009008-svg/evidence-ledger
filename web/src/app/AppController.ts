import { canonicalUuid } from "../domain/primitives";
import type { RecoveryState, RetryOutcome } from "../features/recovery/command-runner";
import type { PendingMetadata } from "../features/recovery/pending-journal";
import type { SensitiveStatePort } from "./sensitive-state";

export interface AuthSession {
  readonly user: { readonly id: string };
}

interface AuthResult {
  readonly data: { readonly session: AuthSession | null };
  readonly error: unknown;
}

interface AuthPort {
  getSession(): Promise<AuthResult>;
  signInWithPassword(credentials: { email: string; password: string }): Promise<AuthResult>;
  signOut(options: { scope: "local" }): Promise<{ error: unknown }>;
  onAuthStateChange(callback: (event: string, session: AuthSession | null) => void): {
    data: { subscription: { unsubscribe(): void } };
  };
}

interface CapabilityApi {
  capabilities(): Promise<unknown>;
}

interface OwnerSettingsStatusApi {
  status(): Promise<unknown>;
}

interface CommandMemoryPort {
  clearMemory(): void;
  pending(actorId: string): PendingMetadata | { readonly invalid: true } | null;
  recover(actorId: string): Promise<RecoveryState>;
  retryConfirmedAbsent(actorId: string): Promise<RetryOutcome>;
  retireConfirmedAbsent(actorId: string, confirmation: string): Promise<void>;
}

export interface AppControllerDependencies {
  auth: AuthPort;
  sensitiveState: SensitiveStatePort;
  commandRunner: CommandMemoryPort;
  ppl: CapabilityApi;
  selling: CapabilityApi;
  owner: OwnerSettingsStatusApi;
  isOnline(): boolean;
}

export type AppPhase = "signed_out" | "loading" | "ready" | "recovery" | "offline" | "unavailable";

export interface AppSnapshot {
  readonly phase: AppPhase;
  readonly actorId: string | null;
  readonly canMutateDecision: boolean;
  readonly canMutateOwnerSettings: boolean;
  readonly message: string | null;
  readonly pending: PendingMetadata | { readonly invalid: true } | null;
  readonly recovery: RecoveryState | null;
  readonly loginBusy: boolean;
}

const SIGNED_OUT: AppSnapshot = {
  phase: "signed_out",
  actorId: null,
  canMutateDecision: false,
  canMutateOwnerSettings: false,
  message: null,
  pending: null,
  recovery: null,
  loginBusy: false,
};

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function envelopeData(value: unknown): Record<string, unknown> {
  if (!isRecord(value) || value.schema_version !== 1 || !isRecord(value.data) || !Array.isArray(value.warnings)) throw new Error("invalid capability");
  return value.data;
}

function actorFrom(session: AuthSession): string {
  return canonicalUuid(session.user.id);
}

export class AppController {
  private snapshot: AppSnapshot = SIGNED_OUT;
  private readonly listeners = new Set<() => void>();
  private subscription: { unsubscribe(): void } | null = null;
  private generation = 0;
  private authEpoch = 0;
  private logoutFence = false;
  private bootstrap: { readonly epoch: number; readonly promise: Promise<void> } | null = null;

  constructor(private readonly dependencies: AppControllerDependencies) {}

  getSnapshot = (): AppSnapshot => this.snapshot;

  subscribe = (listener: () => void): (() => void) => {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  };

  private publish(snapshot: AppSnapshot) {
    this.snapshot = snapshot;
    for (const listener of this.listeners) listener();
  }

  private beginTransition(clearCommandMemory: boolean) {
    this.generation += 1;
    this.dependencies.sensitiveState.clearAll();
    if (clearCommandMemory) this.dependencies.commandRunner.clearMemory();
  }

  private publishSignedOut(message: string | null = null) {
    this.beginTransition(true);
    this.publish({ ...SIGNED_OUT, message });
  }

  private publishLogoutUnavailable() {
    this.beginTransition(true);
    this.publish({
      ...SIGNED_OUT,
      phase: "unavailable",
      message: "로그아웃 상태를 확인할 수 없습니다",
    });
  }

  private async applySession(session: AuthSession | null, authEpoch: number): Promise<void> {
    if (authEpoch !== this.authEpoch) return;
    if (session === null) {
      this.publishSignedOut();
      return;
    }
    let actorId: string;
    try { actorId = actorFrom(session); } catch {
      this.publishSignedOut("세션을 확인할 수 없습니다");
      return;
    }
    this.beginTransition(this.snapshot.actorId !== actorId);
    const generation = this.generation;
    if (!this.dependencies.isOnline()) {
      this.publish({ ...SIGNED_OUT, phase: "offline", actorId, message: "인터넷 연결이 필요합니다" });
      return;
    }
    this.publish({ ...SIGNED_OUT, phase: "loading", actorId });

    let pending: PendingMetadata | { readonly invalid: true } | null;
    try { pending = this.dependencies.commandRunner.pending(actorId); } catch { pending = { invalid: true }; }

    try {
      const [pplEnvelope, sellingEnvelope, ownerEnvelope] = await Promise.all([
        this.dependencies.ppl.capabilities(),
        this.dependencies.selling.capabilities(),
        this.dependencies.owner.status(),
      ]);
      if (authEpoch !== this.authEpoch || generation !== this.generation) return;
      const ppl = envelopeData(pplEnvelope);
      const selling = envelopeData(sellingEnvelope);
      const owner = envelopeData(ownerEnvelope);
      const canMutateDecision = ppl.member_state === "owner"
        && ppl.feature_status === "active"
        && ppl.can_mutate === true
        && ppl.initial_format_status !== "owner_ruling_required"
        && selling.member_state === "owner"
        && selling.feature_status === "active"
        && selling.can_mutate === true
        && selling.owner_ruling_required === false;
      const canMutateOwnerSettings = owner.member_state === "owner" && owner.can_mutate === true;
      if (pending !== null) {
        if ("invalid" in pending) {
          this.publish({ phase: "recovery", actorId, canMutateDecision: false, canMutateOwnerSettings: false, message: "보류 명령을 먼저 확인해 주세요", pending, recovery: { kind: "invalid_journal" }, loginBusy: false });
          return;
        }
        this.publish({ phase: "recovery", actorId, canMutateDecision: false, canMutateOwnerSettings: false, message: "보류 명령을 먼저 확인해 주세요", pending, recovery: { kind: "checking", pending }, loginBusy: false });
        let recovery: RecoveryState;
        try {
          recovery = await this.dependencies.commandRunner.recover(actorId);
        } catch {
          recovery = { kind: "unresolved", pending };
        }
        if (authEpoch !== this.authEpoch || generation !== this.generation) return;
        if (recovery.kind === "clear") {
          const readOnly = !canMutateDecision && !canMutateOwnerSettings;
          this.publish({ phase: "ready", actorId, canMutateDecision, canMutateOwnerSettings, message: readOnly ? "현재 상태에서는 읽기만 가능합니다" : null, pending: null, recovery: null, loginBusy: false });
          return;
        }
        this.publish({ phase: "recovery", actorId, canMutateDecision: false, canMutateOwnerSettings: false, message: "보류 명령을 먼저 확인해 주세요", pending, recovery, loginBusy: false });
        return;
      }
      const readOnly = !canMutateDecision && !canMutateOwnerSettings;
      this.publish({ phase: "ready", actorId, canMutateDecision, canMutateOwnerSettings, message: readOnly ? "현재 상태에서는 읽기만 가능합니다" : null, pending: null, recovery: null, loginBusy: false });
    } catch {
      if (authEpoch !== this.authEpoch || generation !== this.generation) return;
      this.publish({ phase: "unavailable", actorId, canMutateDecision: false, canMutateOwnerSettings: false, message: "현재 기능을 사용할 수 없습니다", pending, recovery: null, loginBusy: false });
    }
  }

  private async revalidateAfterRecovery(actorId: string): Promise<void> {
    this.authEpoch += 1;
    this.beginTransition(false);
    this.publish({ ...SIGNED_OUT, phase: "loading", actorId });
    await this.start();
  }

  async continueRecovery(): Promise<void> {
    const current = this.snapshot;
    if (current.phase !== "recovery" || current.actorId === null || current.recovery?.kind !== "applied") return;
    await this.revalidateAfterRecovery(current.actorId);
  }

  async retryRecovery(): Promise<void> {
    const current = this.snapshot;
    if (current.phase !== "recovery" || current.actorId === null || current.recovery?.kind !== "retryable") return;
    const actionEpoch = ++this.authEpoch;
    this.publish({ ...current, recovery: { kind: "checking", pending: current.recovery.pending } });
    try {
      await this.dependencies.commandRunner.retryConfirmedAbsent(current.actorId);
    } catch {
      if (actionEpoch !== this.authEpoch) return;
      let stillPending: PendingMetadata | { readonly invalid: true } | null;
      try {
        stillPending = this.dependencies.commandRunner.pending(current.actorId);
      } catch {
        stillPending = { invalid: true };
      }
      if (stillPending !== null &&
          !("invalid" in stillPending) &&
          stillPending.request_id === current.recovery.pending.request_id) {
        this.publish({ ...current, recovery: { kind: "unresolved", pending: current.recovery.pending } });
        return;
      }
    }
    if (actionEpoch === this.authEpoch) await this.revalidateAfterRecovery(current.actorId);
  }

  async retireRecovery(confirmation: string): Promise<void> {
    const current = this.snapshot;
    if (current.phase !== "recovery" || current.actorId === null || current.recovery?.kind !== "body_lost") return;
    const actionEpoch = ++this.authEpoch;
    this.publish({ ...current, recovery: { kind: "checking", pending: current.recovery.pending } });
    try {
      await this.dependencies.commandRunner.retireConfirmedAbsent(current.actorId, confirmation);
    } catch {
      if (actionEpoch === this.authEpoch) this.publish({ ...current, recovery: { kind: "unresolved", pending: current.recovery.pending } });
      return;
    }
    if (actionEpoch === this.authEpoch) await this.revalidateAfterRecovery(current.actorId);
  }

  private async bootstrapSession(authEpoch: number): Promise<void> {
    if (this.subscription === null) {
      this.subscription = this.dependencies.auth.onAuthStateChange((event, session) => {
        if (this.logoutFence) {
          if (event === "SIGNED_OUT") {
            this.authEpoch += 1;
            this.logoutFence = false;
            this.publishSignedOut();
          }
          return;
        }
        const eventEpoch = ++this.authEpoch;
        if (event === "SIGNED_OUT" || session === null) {
          this.publishSignedOut();
          return;
        }
        void this.applySession(session, eventEpoch);
      }).data.subscription;
    }
    let result: AuthResult;
    try { result = await this.dependencies.auth.getSession(); } catch {
      if (authEpoch !== this.authEpoch) return;
      if (this.logoutFence) this.publishLogoutUnavailable();
      else this.publishSignedOut("세션을 확인할 수 없습니다");
      return;
    }
    if (authEpoch !== this.authEpoch) return;
    if (this.logoutFence) {
      if (result.error === null && result.data.session === null) {
        this.logoutFence = false;
        this.publishSignedOut();
      } else {
        this.publishLogoutUnavailable();
      }
      return;
    }
    if (result.error !== null) {
      this.publishSignedOut("세션을 확인할 수 없습니다");
      return;
    }
    await this.applySession(result.data.session, authEpoch);
  }

  start(): Promise<void> {
    if (this.bootstrap?.epoch === this.authEpoch) return this.bootstrap.promise;
    const authEpoch = ++this.authEpoch;
    const promise = this.bootstrapSession(authEpoch).finally(() => {
      if (this.bootstrap?.epoch === authEpoch) this.bootstrap = null;
    });
    this.bootstrap = { epoch: authEpoch, promise };
    return promise;
  }

  async login(email: string, password: string): Promise<void> {
    const wasLogoutFenced = this.logoutFence;
    const authEpoch = ++this.authEpoch;
    this.publish({ ...SIGNED_OUT, phase: "loading", loginBusy: true });
    let result: AuthResult;
    try { result = await this.dependencies.auth.signInWithPassword({ email, password }); } catch {
      if (authEpoch !== this.authEpoch) return;
      if (wasLogoutFenced) this.publishLogoutUnavailable();
      else this.publishSignedOut("로그인할 수 없습니다");
      return;
    }
    if (authEpoch !== this.authEpoch) return;
    if (result.error !== null || result.data.session === null) {
      if (wasLogoutFenced) this.publishLogoutUnavailable();
      else this.publishSignedOut("로그인할 수 없습니다");
      return;
    }
    this.logoutFence = false;
    await this.applySession(result.data.session, authEpoch);
  }

  async logout(): Promise<void> {
    const logoutEpoch = ++this.authEpoch;
    this.logoutFence = true;
    this.beginTransition(true);
    this.publish({ ...SIGNED_OUT, phase: "loading", message: "로그아웃 상태를 확인하고 있습니다" });

    try {
      const result = await this.dependencies.auth.signOut({ scope: "local" });
      if (!this.logoutFence || logoutEpoch !== this.authEpoch) return;
      const proof = await this.dependencies.auth.getSession();
      if (!this.logoutFence || logoutEpoch !== this.authEpoch) return;
      if (result.error === null && proof.error === null && proof.data.session === null) {
        this.logoutFence = false;
        this.publishSignedOut();
        return;
      }
    } catch {
      if (!this.logoutFence || logoutEpoch !== this.authEpoch) return;
    }
    this.publishLogoutUnavailable();
  }

  async handlePageShow(_event: { persisted: boolean }): Promise<void> {
    this.beginTransition(true);
    this.publish({ ...SIGNED_OUT, phase: "loading" });
    await this.start();
  }

  handleOffline(): void {
    this.authEpoch += 1;
    this.beginTransition(true);
    this.publish({ ...SIGNED_OUT, phase: "offline", message: "인터넷 연결이 필요합니다" });
  }

  handleTransportLoss(): void {
    this.handleOffline();
  }

  dispose(): void {
    this.authEpoch += 1;
    this.beginTransition(true);
    this.subscription?.unsubscribe();
    this.subscription = null;
    this.listeners.clear();
  }
}
