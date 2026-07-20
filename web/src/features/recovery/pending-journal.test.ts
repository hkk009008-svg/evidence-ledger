import { describe, expect, it, vi } from "vitest";

import {
  InvalidPendingJournalError,
  createPendingJournal,
  type PendingLockManager,
  type PendingMetadata,
} from "./pending-journal";
import { UTC, UUID } from "../../test/synthetic-wire";

const ACTOR_B = "22222222-2222-4222-8222-222222222222";

function memoryStorage() {
  const values = new Map<string, string>();
  return {
    values,
    storage: {
      getItem: vi.fn((key: string) => values.get(key) ?? null),
      setItem: vi.fn((key: string, value: string) => values.set(key, value)),
      removeItem: vi.fn((key: string) => values.delete(key)),
    },
  };
}

function sameOriginLocks(): PendingLockManager {
  let tail = Promise.resolve();
  return {
    async request<T>(
      _name: string,
      _options: { mode: "exclusive" },
      callback: () => T | Promise<T>,
    ): Promise<T> {
      const predecessor = tail;
      let release!: () => void;
      tail = new Promise<void>((resolve) => { release = resolve; });
      await predecessor;
      try {
        return await callback();
      } finally {
        release();
      }
    },
  };
}

function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((next) => { resolve = next; });
  return { promise, resolve };
}

async function begin(
  journal: ReturnType<typeof createPendingJournal>,
  actorId: string,
  pending: PendingMetadata,
) {
  await journal.withExclusive(actorId, (transaction) => transaction.begin(pending));
}

describe("actor-scoped pending metadata journal", () => {
  it("persists exactly metadata and keeps the actor only in the lowercase storage key", async () => {
    const { values, storage } = memoryStorage();
    const journal = createPendingJournal(storage, sameOriginLocks());
    const pending: PendingMetadata = {
      namespace: "owner_settings",
      operation: "save_owner_settings_field",
      request_id: UUID,
      created_at: UTC,
    };

    const escaped = await journal.withExclusive(UUID.toUpperCase(), (transaction) => {
      transaction.begin(pending);
      return transaction;
    });

    const key = `evidence-ledger:decision-pending:v1:${UUID}`;
    expect([...values.keys()]).toEqual([key]);
    expect(JSON.parse(values.get(key)!)).toEqual(pending);
    expect(values.get(key)).not.toContain(`"actor"`);
    expect(Object.keys(JSON.parse(values.get(key)!))).toEqual([
      "namespace",
      "operation",
      "request_id",
      "created_at",
    ]);

    const accepted: string[] = [];
    try {
      escaped.removeMatching(UUID);
      accepted.push("removeMatching");
    } catch {}
    await journal.withExclusive(UUID, (transaction) => {
      if (transaction.read() !== null) transaction.removeMatching(UUID);
    });
    try {
      escaped.begin(pending);
      accepted.push("begin");
    } catch {}
    expect(accepted).toEqual([]);
    expect(values.size).toBe(0);
  });

  it("separates actors, survives journal recreation and logout-like memory loss, and never enumerates storage", async () => {
    const { storage } = memoryStorage();
    const locks = sameOriginLocks();
    const first = createPendingJournal(storage, locks);
    await begin(first, UUID, { namespace: "selling_workflow", operation: "create_selling_case", request_id: UUID, created_at: UTC });

    const reopened = createPendingJournal(storage, locks);
    expect(reopened.read(UUID)).toMatchObject({ operation: "create_selling_case" });
    expect(reopened.read(ACTOR_B)).toBeNull();
    expect(storage.getItem).toHaveBeenCalledWith(`evidence-ledger:decision-pending:v1:${ACTOR_B}`);
  });

  it("rejects cross-namespace operations, a second pending command, actor mismatches, and mismatched clearing", async () => {
    const { storage } = memoryStorage();
    const journal = createPendingJournal(storage, sameOriginLocks());
    await expect(journal.withExclusive(UUID, (transaction) =>
      transaction.begin({
        namespace: "owner_settings",
        operation: "create_selling_case",
        request_id: UUID,
        created_at: UTC,
      } as never),
    )).rejects.toBeInstanceOf(InvalidPendingJournalError);

    await begin(journal, UUID, { namespace: "selling_workflow", operation: "create_selling_case", request_id: UUID, created_at: UTC });
    await expect(journal.withExclusive(UUID, (transaction) =>
      transaction.begin({ namespace: "selling_workflow", operation: "revise_selling_case", request_id: ACTOR_B, created_at: UTC }),
    )).rejects.toBeInstanceOf(InvalidPendingJournalError);
    await expect(journal.withExclusive(UUID, (transaction) =>
      transaction.removeMatching(ACTOR_B),
    )).rejects.toBeInstanceOf(InvalidPendingJournalError);
    expect(journal.read(UUID)).not.toBeNull();
  });

  it("holds one actor lock through the complete transaction callback", async () => {
    const { storage } = memoryStorage();
    const locks = sameOriginLocks();
    const first = createPendingJournal(storage, locks);
    const second = createPendingJournal(storage, locks);
    const entered = deferred<void>();
    const release = deferred<void>();
    const firstPending = { namespace: "selling_workflow", operation: "create_selling_case", request_id: UUID, created_at: UTC } as const;
    const secondPending = { namespace: "selling_workflow", operation: "revise_selling_case", request_id: ACTOR_B, created_at: UTC } as const;

    const firstTransaction = first.withExclusive(UUID, async (transaction) => {
      transaction.begin(firstPending);
      entered.resolve();
      await release.promise;
      transaction.removeMatching(UUID);
    });
    await entered.promise;

    let secondEntered = false;
    const secondTransaction = second.withExclusive(UUID, (transaction) => {
      secondEntered = true;
      expect(transaction.read()).toBeNull();
      transaction.begin(secondPending);
    });
    await Promise.resolve();
    expect(secondEntered).toBe(false);

    release.resolve();
    await Promise.all([firstTransaction, secondTransaction]);
    expect(second.read(UUID)).toEqual(secondPending);
  });

  it("fails closed for malformed, extra-key, unknown-operation, and namespace-mismatched persisted values", () => {
    const cases: unknown[] = [
      "not-json",
      { namespace: "selling_workflow", operation: "unknown", request_id: UUID, created_at: UTC },
      { namespace: "owner_settings", operation: "create_selling_case", request_id: UUID, created_at: UTC },
      { namespace: "owner_settings", operation: "save_owner_settings_field", request_id: UUID, created_at: UTC, body: { secret: "never" } },
    ];

    for (const value of cases) {
      const { values, storage } = memoryStorage();
      values.set(`evidence-ledger:decision-pending:v1:${UUID}`, typeof value === "string" ? value : JSON.stringify(value));
      expect(() => createPendingJournal(storage).read(UUID)).toThrow(InvalidPendingJournalError);
    }
  });

  it("rejects before persistence when Web Locks are unavailable", async () => {
    const { values, storage } = memoryStorage();
    const journal = createPendingJournal(storage, null);
    const pending = { namespace: "selling_workflow", operation: "create_selling_case", request_id: UUID, created_at: UTC } as const;

    await expect(journal.withExclusive(UUID, (transaction) =>
      transaction.begin(pending),
    )).rejects.toBeInstanceOf(InvalidPendingJournalError);
    expect(storage.setItem).not.toHaveBeenCalled();
    expect(values.size).toBe(0);
  });
});
