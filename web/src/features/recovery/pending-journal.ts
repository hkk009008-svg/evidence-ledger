import { canonicalUuid, utcTimestamp, type CanonicalUuid, type UtcTimestamp } from "../../domain/primitives";
import { OWNER_SETTINGS_COMMAND_OPERATIONS, type OwnerSettingsCommandOperation } from "../../domain/owner-settings-wire";
import { SELLING_WORKFLOW_PPL_OPERATIONS, type SellingWorkflowPplCommandOperation } from "../../domain/ppl-wire";
import { SELLING_PACKAGE_COMMAND_OPERATIONS, type SellingPackageCommandOperation } from "../../domain/selling-package-wire";

export type PendingNamespace = "selling_workflow" | "owner_settings";
export type SellingWorkflowCommandOperation = SellingWorkflowPplCommandOperation | SellingPackageCommandOperation;
export type PendingOperation = SellingWorkflowCommandOperation | OwnerSettingsCommandOperation;

export type PendingMetadata =
  | { readonly namespace: "selling_workflow"; readonly operation: SellingWorkflowCommandOperation; readonly request_id: CanonicalUuid | string; readonly created_at: UtcTimestamp | string }
  | { readonly namespace: "owner_settings"; readonly operation: OwnerSettingsCommandOperation; readonly request_id: CanonicalUuid | string; readonly created_at: UtcTimestamp | string };

export interface PendingJournalTransaction {
  read(): PendingMetadata | null;
  begin(value: PendingMetadata): void;
  removeMatching(requestId: string): void;
}

export interface PendingJournal {
  read(actorId: string): PendingMetadata | null;
  withExclusive<T>(
    actorId: string,
    callback: (transaction: PendingJournalTransaction) => T | Promise<T>,
  ): Promise<T>;
}

export interface PendingLockManager {
  request<T>(
    name: string,
    options: { mode: "exclusive" },
    callback: () => T | Promise<T>,
  ): Promise<T>;
}

interface StorageLike {
  getItem(key: string): string | null;
  setItem(key: string, value: string): void;
  removeItem(key: string): void;
}

const KEY_PREFIX = "evidence-ledger:decision-pending:v1:";
const LOCK_PREFIX = "evidence-ledger:decision-pending-lock:v1:";
const sellingOperations = new Set<string>([...SELLING_WORKFLOW_PPL_OPERATIONS, ...SELLING_PACKAGE_COMMAND_OPERATIONS]);
const ownerOperations = new Set<string>(OWNER_SETTINGS_COMMAND_OPERATIONS);

export class InvalidPendingJournalError extends Error {
  constructor() {
    super("보류 명령 메타데이터가 올바르지 않습니다.");
    this.name = "InvalidPendingJournalError";
  }
}

function fail(): never {
  throw new InvalidPendingJournalError();
}

function canonicalActor(actorId: string): string {
  try {
    return canonicalUuid(actorId.toLowerCase());
  } catch {
    return fail();
  }
}

function actorKey(actorId: string): string {
  return `${KEY_PREFIX}${canonicalActor(actorId)}`;
}

function actorLockName(actorId: string): string {
  return `${LOCK_PREFIX}${canonicalActor(actorId)}`;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function decodeMetadata(value: unknown): PendingMetadata {
  if (!isRecord(value)) fail();
  const keys = Object.keys(value);
  if (keys.length !== 4 || keys[0] !== "namespace" || keys[1] !== "operation" || keys[2] !== "request_id" || keys[3] !== "created_at") fail();
  if (value.namespace !== "selling_workflow" && value.namespace !== "owner_settings") fail();
  if (typeof value.operation !== "string") fail();
  const validOperation = value.namespace === "selling_workflow" ? sellingOperations.has(value.operation) : ownerOperations.has(value.operation);
  if (!validOperation) fail();
  try {
    canonicalUuid(value.request_id);
    utcTimestamp(value.created_at);
  } catch {
    return fail();
  }
  return value as PendingMetadata;
}

function browserLockManager(): PendingLockManager | null {
  return (globalThis.navigator as Navigator & { readonly locks?: PendingLockManager }).locks ?? null;
}

export function createPendingJournal(
  storage: StorageLike = window.localStorage,
  locks: PendingLockManager | null = browserLockManager(),
): PendingJournal {
  function read(actorId: string): PendingMetadata | null {
    const raw = storage.getItem(actorKey(actorId));
    if (raw === null) return null;
    try {
      return decodeMetadata(JSON.parse(raw));
    } catch (error: unknown) {
      if (error instanceof InvalidPendingJournalError) throw error;
      return fail();
    }
  }

  function transaction(actorId: string, isActive: () => boolean): PendingJournalTransaction {
    const key = actorKey(actorId);
    const requireActive = () => { if (!isActive()) fail(); };
    return {
      read() {
        requireActive();
        return read(actorId);
      },
      begin(value) {
        requireActive();
        if (read(actorId) !== null) fail();
        const metadata = decodeMetadata(value);
        storage.setItem(key, JSON.stringify({
          namespace: metadata.namespace,
          operation: metadata.operation,
          request_id: metadata.request_id,
          created_at: metadata.created_at,
        }));
      },
      removeMatching(requestId) {
        requireActive();
        let canonicalRequest: string;
        try { canonicalRequest = canonicalUuid(requestId); } catch { return fail(); }
        const pending = read(actorId);
        if (pending === null || pending.request_id !== canonicalRequest) fail();
        storage.removeItem(key);
      },
    };
  }

  return {
    read,
    async withExclusive<T>(
      actorId: string,
      callback: (transaction: PendingJournalTransaction) => T | Promise<T>,
    ): Promise<T> {
      if (locks === null) fail();
      return locks.request(
        actorLockName(actorId),
        { mode: "exclusive" },
        async () => {
          let active = true;
          const current = transaction(actorId, () => active);
          try {
            return await callback(current);
          } finally {
            active = false;
          }
        },
      );
    },
  };
}
