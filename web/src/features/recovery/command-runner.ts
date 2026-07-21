import { PplExpectedError } from "../../api/errors";
import { decodeCommandResponse, decodeSellingPackageCommandResponse } from "../../api/decoders";
import { decodeOwnerSettingsCommandResponse } from "../../api/owner-settings-decoders";
import type { OwnerSettingsCommandOperation } from "../../domain/owner-settings-wire";
import { SELLING_WORKFLOW_PPL_OPERATIONS, type SellingWorkflowPplCommandOperation } from "../../domain/ppl-wire";
import { SELLING_PACKAGE_COMMAND_OPERATIONS, type SellingPackageCommandOperation } from "../../domain/selling-package-wire";
import {
  InvalidPendingJournalError,
  type PendingJournal,
  type PendingJournalTransaction,
  type PendingMetadata,
  type PendingNamespace,
  type PendingOperation,
} from "./pending-journal";

interface CommandApi {
  command(operation: never, command: unknown): Promise<unknown>;
  commandResult(request: unknown): Promise<unknown>;
}

interface OwnerCommandApi {
  saveField(command: unknown): Promise<unknown>;
  reviewDraft(command: unknown): Promise<unknown>;
  activateDraft(command: unknown): Promise<unknown>;
  restoreVersion(command: unknown): Promise<unknown>;
  commandResult(request: unknown): Promise<unknown>;
}

export interface CommandRunnerDependencies {
  journal: PendingJournal;
  ppl: CommandApi;
  selling: CommandApi;
  owner: OwnerCommandApi;
  randomUuid(): string;
  now(): string;
  timeoutMs: number;
}

export type RecoveryState =
  | { kind: "clear" }
  | { kind: "checking"; pending: PendingMetadata }
  | { kind: "applied"; pending: PendingMetadata }
  | { kind: "retryable"; pending: PendingMetadata }
  | { kind: "body_lost"; pending: PendingMetadata }
  | { kind: "unresolved"; pending: PendingMetadata }
  | { kind: "invalid_journal" };

export type RetryOutcome =
  | { readonly kind: "applied" }
  | { readonly kind: "rejected" };

type AttemptOutcome =
  | { readonly kind: "applied"; readonly response: unknown }
  | { readonly kind: "rejected"; readonly error: PplExpectedError };

interface RetainedCommand {
  readonly pending: PendingMetadata;
  readonly command: unknown;
}

export class AmbiguousCommandError extends Error {
  constructor() {
    super("명령 결과를 확인할 수 없습니다.");
    this.name = "AmbiguousCommandError";
  }
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function cloneCommand(value: unknown): unknown {
  const cloned = structuredClone(value);
  if (!isRecord(cloned) || typeof cloned.request_id !== "string") throw new Error("명령 형식이 올바르지 않습니다.");
  return cloned;
}

export function createCommandRunner(dependencies: CommandRunnerDependencies) {
  const retained = new Map<string, RetainedCommand>();
  const recoveryByActor = new Map<string, RecoveryState>();

  function actorKey(actorId: string): string {
    return actorId.toLowerCase();
  }

  async function withTimeout<T>(promise: Promise<T>): Promise<T> {
    let timer: ReturnType<typeof setTimeout> | undefined;
    const timeout = new Promise<never>((_resolve, reject) => {
      timer = setTimeout(() => reject(new AmbiguousCommandError()), dependencies.timeoutMs);
    });
    try {
      return await Promise.race([promise, timeout]);
    } finally {
      if (timer !== undefined) clearTimeout(timer);
    }
  }

  function recoveryRequest(pending: PendingMetadata) {
    return { schema_version: 1, operation: pending.operation, request_id: pending.request_id };
  }

  async function send(pending: PendingMetadata, command: unknown): Promise<unknown> {
    if (pending.namespace === "owner_settings") {
      const operation: OwnerSettingsCommandOperation = pending.operation;
      if (operation === "save_owner_settings_field") return dependencies.owner.saveField(command);
      if (operation === "review_owner_settings_draft") return dependencies.owner.reviewDraft(command);
      if (operation === "activate_owner_settings_draft") return dependencies.owner.activateDraft(command);
      return dependencies.owner.restoreVersion(command);
    }
    if (SELLING_WORKFLOW_PPL_OPERATIONS.includes(pending.operation as SellingWorkflowPplCommandOperation)) {
      return dependencies.ppl.command(pending.operation as never, command);
    }
    if (SELLING_PACKAGE_COMMAND_OPERATIONS.includes(pending.operation as SellingPackageCommandOperation)) {
      return dependencies.selling.command(pending.operation as never, command);
    }
    throw new Error("허용되지 않은 명령입니다.");
  }

  function validateDirectResponse(pending: PendingMetadata, response: unknown): unknown {
    if (pending.namespace === "owner_settings") {
      return decodeOwnerSettingsCommandResponse(
        pending.operation as OwnerSettingsCommandOperation,
        response,
        { request_id: pending.request_id },
      );
    }
    if (SELLING_WORKFLOW_PPL_OPERATIONS.includes(pending.operation as SellingWorkflowPplCommandOperation)) {
      const decoded = decodeCommandResponse(pending.operation as SellingWorkflowPplCommandOperation, response);
      if (decoded.request_id !== pending.request_id) throw new Error("요청 ID가 일치하지 않습니다.");
      return decoded;
    }
    if (SELLING_PACKAGE_COMMAND_OPERATIONS.includes(pending.operation as SellingPackageCommandOperation)) {
      const decoded = decodeSellingPackageCommandResponse(pending.operation as SellingPackageCommandOperation, response);
      if (decoded.request_id !== pending.request_id) throw new Error("요청 ID가 일치하지 않습니다.");
      return decoded;
    }
    throw new Error("허용되지 않은 명령입니다.");
  }

  async function attempt(
    pending: PendingMetadata,
    canonicalCommand: unknown,
  ): Promise<AttemptOutcome> {
    try {
      const response = await withTimeout(send(pending, cloneCommand(canonicalCommand)));
      return {
        kind: "applied",
        response: validateDirectResponse(pending, response),
      };
    } catch (error: unknown) {
      if (error instanceof PplExpectedError) return { kind: "rejected", error };
      throw new AmbiguousCommandError();
    }
  }

  function samePending(left: PendingMetadata | null, right: PendingMetadata): boolean {
    return left !== null &&
      left.namespace === right.namespace &&
      left.operation === right.operation &&
      left.request_id === right.request_id &&
      left.created_at === right.created_at;
  }

  function forget(actorId: string) {
    retained.delete(actorKey(actorId));
    recoveryByActor.delete(actorKey(actorId));
  }

  function clearTerminal(
    transaction: PendingJournalTransaction,
    actorId: string,
    pending: PendingMetadata,
  ) {
    try {
      transaction.removeMatching(pending.request_id);
    } catch {
      throw new AmbiguousCommandError();
    }
    forget(actorId);
  }

  async function recoverCall(pending: PendingMetadata): Promise<unknown> {
    const request = recoveryRequest(pending);
    if (pending.namespace === "owner_settings") return withTimeout(dependencies.owner.commandResult(request));
    if (SELLING_WORKFLOW_PPL_OPERATIONS.includes(pending.operation as SellingWorkflowPplCommandOperation)) return withTimeout(dependencies.ppl.commandResult(request));
    return withTimeout(dependencies.selling.commandResult(request));
  }

  function recoveryData(response: unknown): { state: "applied" | "confirmed_absent"; response: unknown } | null {
    if (!isRecord(response) || !isRecord(response.data)) return null;
    const state = response.data.state;
    const recovered = response.data.response;
    if (state === "applied" && recovered !== null) return { state, response: recovered };
    if (state === "confirmed_absent" && recovered === null) return { state, response: recovered };
    return null;
  }

  return {
    pending(actorId: string): PendingMetadata | { readonly invalid: true } | null {
      try { return dependencies.journal.read(actorId); } catch { return { invalid: true }; }
    },
    async execute(
      actorId: string,
      namespace: PendingNamespace,
      operation: PendingOperation,
      mapCommand: (requestId: string) => unknown,
    ): Promise<unknown> {
      const requestId = dependencies.randomUuid();
      const command = cloneCommand(mapCommand(requestId));
      if ((command as Record<string, unknown>).request_id !== requestId) throw new Error("요청 ID가 일치하지 않습니다.");
      const pending = { namespace, operation, request_id: requestId, created_at: dependencies.now() } as PendingMetadata;
      return dependencies.journal.withExclusive(actorId, async (transaction) => {
        if (transaction.read() !== null) throw new InvalidPendingJournalError();
        transaction.begin(pending);
        retained.set(actorKey(actorId), { pending, command });

        const outcome = await attempt(pending, command);
        clearTerminal(transaction, actorId, pending);
        if (outcome.kind === "rejected") throw outcome.error;
        return outcome.response;
      });
    },
    async recover(actorId: string): Promise<RecoveryState> {
      try {
        return await dependencies.journal.withExclusive(actorId, async (transaction) => {
          const pending = transaction.read();
          if (pending === null) {
            forget(actorId);
            return { kind: "clear" };
          }

          const key = actorKey(actorId);
          recoveryByActor.set(key, { kind: "checking", pending });
          let response: unknown;
          try {
            response = await recoverCall(pending);
          } catch {
            const unresolved = { kind: "unresolved", pending } as const;
            recoveryByActor.set(key, unresolved);
            return unresolved;
          }

          const decoded = recoveryData(response);
          if (decoded === null) {
            const unresolved = { kind: "unresolved", pending } as const;
            recoveryByActor.set(key, unresolved);
            return unresolved;
          }
          if (decoded.state === "applied") {
            try {
              clearTerminal(transaction, actorId, pending);
              return { kind: "applied", pending };
            } catch {
              const unresolved = { kind: "unresolved", pending } as const;
              recoveryByActor.set(key, unresolved);
              return unresolved;
            }
          }

          const memory = retained.get(key);
          const next = memory !== undefined && samePending(memory.pending, pending)
            ? { kind: "retryable", pending } as const
            : { kind: "body_lost", pending } as const;
          recoveryByActor.set(key, next);
          return next;
        });
      } catch {
        return { kind: "invalid_journal" };
      }
    },
    async retryConfirmedAbsent(actorId: string): Promise<RetryOutcome> {
      return dependencies.journal.withExclusive(actorId, async (transaction) => {
        const key = actorKey(actorId);
        const recovery = recoveryByActor.get(key);
        const memory = retained.get(key);
        if (recovery?.kind !== "retryable" ||
            memory === undefined ||
            !samePending(transaction.read(), memory.pending) ||
            !samePending(memory.pending, recovery.pending)) {
          throw new Error("재시도할 명령 본문이 없습니다.");
        }

        const outcome = await attempt(memory.pending, memory.command);
        clearTerminal(transaction, actorId, memory.pending);
        return { kind: outcome.kind === "rejected" ? "rejected" : "applied" };
      });
    },
    async retireConfirmedAbsent(actorId: string, confirmation: string): Promise<void> {
      await dependencies.journal.withExclusive(actorId, (transaction) => {
        const key = actorKey(actorId);
        const recovery = recoveryByActor.get(key);
        if (recovery?.kind !== "body_lost" ||
            confirmation !== "보류 명령 폐기" ||
            !samePending(transaction.read(), recovery.pending)) {
          throw new Error("명시적 폐기 확인이 필요합니다.");
        }
        transaction.removeMatching(recovery.pending.request_id);
        forget(actorId);
      });
    },
    clearMemory(): void {
      retained.clear();
      recoveryByActor.clear();
    },
  };
}

export type CommandRunner = ReturnType<typeof createCommandRunner>;
