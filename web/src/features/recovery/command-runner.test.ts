import { describe, expect, it, vi } from "vitest";
import { createElement } from "react";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { PplExpectedError, PplInternalError } from "../../api/errors";
import {
  AmbiguousCommandError,
  createCommandRunner,
  type CommandRunnerDependencies,
} from "./command-runner";
import { createPendingJournal, type PendingLockManager } from "./pending-journal";
import { RecoveryPanel } from "./RecoveryPanel";
import {
  UTC,
  UUID,
  commandEnvelope,
  ownerSettingsCommandData,
  packageCommand,
  packageCommandData,
  pplCommandData,
  readEnvelope,
} from "../../test/synthetic-wire";

function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((next) => { resolve = next; });
  return { promise, resolve };
}

function immediateLocks(): PendingLockManager {
  return {
    async request<T>(
      _name: string,
      _options: { mode: "exclusive" },
      callback: () => T | Promise<T>,
    ): Promise<T> {
      return callback();
    },
  };
}

const ACTOR_B = "22222222-2222-4222-8222-222222222222";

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

function harness(overrides: Partial<CommandRunnerDependencies> = {}) {
  const values = new Map<string, string>();
  const storage = {
    getItem: vi.fn((key: string) => values.get(key) ?? null),
    setItem: vi.fn((key: string, value: string) => values.set(key, value)),
    removeItem: vi.fn((key: string) => values.delete(key)),
  };
  const ppl = { command: vi.fn().mockResolvedValue(commandEnvelope(pplCommandData.create_ppl_vendor)), commandResult: vi.fn() };
  const selling = { command: vi.fn().mockResolvedValue(commandEnvelope(packageCommandData.create_selling_case)), commandResult: vi.fn() };
  const owner = {
    saveField: vi.fn().mockResolvedValue(commandEnvelope(ownerSettingsCommandData.save_owner_settings_field)),
    reviewDraft: vi.fn(), activateDraft: vi.fn(), restoreVersion: vi.fn(), commandResult: vi.fn(),
  };
  const dependencies: CommandRunnerDependencies = {
    journal: createPendingJournal(storage, immediateLocks()), ppl, selling, owner,
    randomUuid: () => UUID,
    now: () => UTC,
    timeoutMs: 20,
    ...overrides,
  };
  return { runner: createCommandRunner(dependencies), values, storage, ppl, selling, owner };
}

describe("metadata-only ambiguous command runner", () => {
  it("persists before transport, deep-copies the mapped command, and clears on validated success", async () => {
    const { runner, values, storage, selling } = harness();
    const draft = packageCommand("create_selling_case");
    const sent = runner.execute(UUID, "selling_workflow", "create_selling_case", (requestId) => ({ ...draft, request_id: requestId }));
    draft.body.title = "changed after begin";
    await sent;

    expect(storage.setItem.mock.invocationCallOrder[0]).toBeLessThan(selling.command.mock.invocationCallOrder[0]!);
    expect(selling.command.mock.calls[0]![1]).not.toBe(draft);
    expect(selling.command.mock.calls[0]![1].body.title).toBe("합성 판매");
    expect(values.size).toBe(0);
  });

  it("does not send when metadata persistence fails", async () => {
    const storage = { getItem: vi.fn().mockReturnValue(null), setItem: vi.fn(() => { throw new Error("quota"); }), removeItem: vi.fn() };
    const selling = { command: vi.fn(), commandResult: vi.fn() };
    const { runner } = harness({ journal: createPendingJournal(storage, immediateLocks()), selling });
    await expect(runner.execute(UUID, "selling_workflow", "create_selling_case", () => packageCommand("create_selling_case"))).rejects.toThrow();
    expect(selling.command).not.toHaveBeenCalled();
  });

  it("awaits exclusive same-origin pending acquisition before transport", async () => {
    const gate = deferred<void>();
    const request = vi.fn();
    const locks: PendingLockManager = {
      async request<T>(
        name: string,
        options: { mode: "exclusive" },
        callback: () => T | Promise<T>,
      ): Promise<T> {
        request(name, options, callback);
        await gate.promise;
        return callback();
      },
    };
    const values = new Map<string, string>();
    const storage = {
      getItem: vi.fn((key: string) => values.get(key) ?? null),
      setItem: vi.fn((key: string, value: string) => values.set(key, value)),
      removeItem: vi.fn((key: string) => values.delete(key)),
    };
    const selling = { command: vi.fn().mockResolvedValue(commandEnvelope(packageCommandData.create_selling_case)), commandResult: vi.fn() };
    const { runner } = harness({ journal: createPendingJournal(storage, locks), selling });

    const execution = runner.execute(UUID, "selling_workflow", "create_selling_case", () => packageCommand("create_selling_case"));
    await Promise.resolve();
    expect(request).toHaveBeenCalledOnce();
    expect(selling.command).not.toHaveBeenCalled();

    gate.resolve();
    await execution;
    expect(selling.command).toHaveBeenCalledOnce();
  });

  it("clears definitive application rejection but retains network, abort, timeout, and malformed results as ambiguous", async () => {
    const failures: Array<unknown | "timeout"> = [
      new TypeError("network"),
      new DOMException("aborted", "AbortError"),
      new PplInternalError(),
      new AmbiguousCommandError(),
      "timeout",
    ];
    for (const failure of failures) {
      const command = failure === "timeout" ? vi.fn(() => new Promise(() => undefined)) : vi.fn().mockRejectedValue(failure);
      const selling = { command, commandResult: vi.fn() };
      const { runner, values } = harness({ selling });
      await expect(runner.execute(UUID, "selling_workflow", "create_selling_case", () => packageCommand("create_selling_case"))).rejects.toBeInstanceOf(AmbiguousCommandError);
      expect(values.size).toBe(1);
    }

    const expected = new PplExpectedError("PPL_STALE_HEAD", null);
    const selling = { command: vi.fn().mockRejectedValue(expected), commandResult: vi.fn() };
    const { runner, values } = harness({ selling });
    await expect(runner.execute(UUID, "selling_workflow", "create_selling_case", () => packageCommand("create_selling_case"))).rejects.toBe(expected);
    expect(values.size).toBe(0);
  });

  it("retains the initial direct command when a valid response carries another request ID", async () => {
    const response = { ...commandEnvelope(packageCommandData.create_selling_case), request_id: ACTOR_B };
    const selling = { command: vi.fn().mockResolvedValue(response), commandResult: vi.fn() };
    const { runner, values } = harness({ selling });

    await expect(runner.execute(UUID, "selling_workflow", "create_selling_case",
      (requestId) => ({ ...packageCommand("create_selling_case"), request_id: requestId }),
    )).rejects.toBeInstanceOf(AmbiguousCommandError);

    expect(runner.pending(UUID)).toMatchObject({ request_id: UUID, operation: "create_selling_case" });
    expect(values.size).toBe(1);
  });

  it("retains canonical retry bytes when a valid retry response carries another request ID", async () => {
    const mismatched = { ...commandEnvelope(packageCommandData.create_selling_case), request_id: ACTOR_B };
    const selling = {
      command: vi.fn().mockRejectedValueOnce(new TypeError("network")).mockResolvedValueOnce(mismatched),
      commandResult: vi.fn().mockResolvedValue(readEnvelope({ state: "confirmed_absent", response: null })),
    };
    const { runner, values } = harness({ selling });

    await expect(runner.execute(UUID, "selling_workflow", "create_selling_case",
      (requestId) => ({ ...packageCommand("create_selling_case"), request_id: requestId }),
    )).rejects.toBeInstanceOf(AmbiguousCommandError);
    await expect(runner.recover(UUID)).resolves.toMatchObject({ kind: "retryable" });
    await expect(runner.retryConfirmedAbsent(UUID)).rejects.toBeInstanceOf(AmbiguousCommandError);

    expect(runner.pending(UUID)).toMatchObject({ request_id: UUID, operation: "create_selling_case" });
    expect(selling.command.mock.calls[1]![1]).toEqual(selling.command.mock.calls[0]![1]);
    expect(values.size).toBe(1);
  });

  it("routes recovery through only the API matching the namespace and closed operation", async () => {
    const cases = [
      ["selling_workflow", "create_ppl_vendor", "ppl", commandEnvelope(pplCommandData.create_ppl_vendor, true)],
      ["selling_workflow", "create_selling_case", "selling", commandEnvelope(packageCommandData.create_selling_case, true)],
      ["owner_settings", "save_owner_settings_field", "owner", commandEnvelope(ownerSettingsCommandData.save_owner_settings_field, true)],
    ] as const;

    for (const [namespace, operation, target, response] of cases) {
      const current = harness();
      current.values.set(`evidence-ledger:decision-pending:v1:${UUID}`, JSON.stringify({ namespace, operation, request_id: UUID, created_at: UTC }));
      current[target].commandResult.mockResolvedValue(readEnvelope({ state: "applied", response }));

      await expect(current.runner.recover(UUID)).resolves.toMatchObject({ kind: "applied" });
      expect(current[target].commandResult).toHaveBeenCalledExactlyOnceWith({ schema_version: 1, operation, request_id: UUID });
      for (const name of ["ppl", "selling", "owner"] as const) {
        if (name !== target) expect(current[name].commandResult).not.toHaveBeenCalled();
      }
      expect(current.values.size).toBe(0);
    }
  });

  it("retries confirmed-absent only with the retained canonical bytes and blocks body-lost retry", async () => {
    const selling = { command: vi.fn().mockRejectedValueOnce(new TypeError("network")).mockResolvedValueOnce(commandEnvelope(packageCommandData.create_selling_case)), commandResult: vi.fn().mockResolvedValue(readEnvelope({ state: "confirmed_absent", response: null })) };
    const { runner, values } = harness({ selling });
    await expect(runner.execute(UUID, "selling_workflow", "create_selling_case", () => packageCommand("create_selling_case"))).rejects.toBeInstanceOf(AmbiguousCommandError);
    expect(await runner.recover(UUID)).toMatchObject({ kind: "retryable" });
    await expect(runner.retryConfirmedAbsent(UUID)).resolves.toEqual({ kind: "applied" });
    expect(selling.command.mock.calls[1]![1]).not.toBe(selling.command.mock.calls[0]![1]);
    expect(selling.command.mock.calls[1]![1]).toEqual(selling.command.mock.calls[0]![1]);
    expect(values.size).toBe(0);

    const second = harness();
    second.values.set(`evidence-ledger:decision-pending:v1:${UUID}`, JSON.stringify({ namespace: "selling_workflow", operation: "create_selling_case", request_id: UUID, created_at: UTC }));
    second.selling.commandResult.mockResolvedValue(readEnvelope({ state: "confirmed_absent", response: null }));
    expect(await second.runner.recover(UUID)).toMatchObject({ kind: "body_lost" });
    await expect(second.runner.retryConfirmedAbsent(UUID)).rejects.toThrow();
    expect(second.selling.command).not.toHaveBeenCalled();
    await expect(second.runner.retireConfirmedAbsent(UUID, "잘못된 확인")).rejects.toThrow();
    await expect(second.runner.retireConfirmedAbsent(UUID, "보류 명령 폐기")).resolves.toBeUndefined();
    expect(second.values.size).toBe(0);
  });

  it("retries a fresh clone when the first transport mutates its argument", async () => {
    const selling = {
      command: vi.fn()
        .mockImplementationOnce((_operation, command) => {
          command.body.title = "transport mutation";
          return Promise.reject(new TypeError("network"));
        })
        .mockResolvedValueOnce(commandEnvelope(packageCommandData.create_selling_case)),
      commandResult: vi.fn().mockResolvedValue(readEnvelope({ state: "confirmed_absent", response: null })),
    };
    const { runner } = harness({ selling });

    await expect(runner.execute(UUID, "selling_workflow", "create_selling_case",
      (requestId) => ({ ...packageCommand("create_selling_case"), request_id: requestId }),
    )).rejects.toBeInstanceOf(AmbiguousCommandError);
    await expect(runner.recover(UUID)).resolves.toMatchObject({ kind: "retryable" });
    await expect(runner.retryConfirmedAbsent(UUID)).resolves.toEqual({ kind: "applied" });

    expect(selling.command.mock.calls[0]![1]).not.toBe(selling.command.mock.calls[1]![1]);
    expect(selling.command.mock.calls[1]![1].body.title).toBe("합성 판매");
  });

  it("returns a terminal rejection and clears the journal after a definitive retry error", async () => {
    const expected = new PplExpectedError("PPL_STALE_HEAD", null);
    const selling = {
      command: vi.fn()
        .mockRejectedValueOnce(new TypeError("network"))
        .mockRejectedValueOnce(expected),
      commandResult: vi.fn().mockResolvedValue(readEnvelope({ state: "confirmed_absent", response: null })),
    };
    const { runner, values } = harness({ selling });

    await expect(runner.execute(UUID, "selling_workflow", "create_selling_case",
      (requestId) => ({ ...packageCommand("create_selling_case"), request_id: requestId }),
    )).rejects.toBeInstanceOf(AmbiguousCommandError);
    await expect(runner.recover(UUID)).resolves.toMatchObject({ kind: "retryable" });
    await expect(runner.retryConfirmedAbsent(UUID)).resolves.toEqual({ kind: "rejected" });
    expect(values.size).toBe(0);
    expect(runner.pending(UUID)).toBeNull();
  });

  it("serializes retry, retirement, and replacement begin across tabs", async () => {
    const values = new Map<string, string>();
    const storage = {
      getItem: vi.fn((key: string) => values.get(key) ?? null),
      setItem: vi.fn((key: string, value: string) => values.set(key, value)),
      removeItem: vi.fn((key: string) => values.delete(key)),
    };
    const locks = sameOriginLocks();
    const retryGate = deferred<unknown>();
    const selling = {
      command: vi.fn()
        .mockRejectedValueOnce(new TypeError("network"))
        .mockImplementationOnce(() => retryGate.promise)
        .mockResolvedValueOnce({ ...commandEnvelope(packageCommandData.create_selling_case), request_id: ACTOR_B }),
      commandResult: vi.fn().mockResolvedValue(readEnvelope({ state: "confirmed_absent", response: null })),
    };
    const first = harness({ journal: createPendingJournal(storage, locks), selling }).runner;
    const second = harness({ journal: createPendingJournal(storage, locks), selling }).runner;
    const replacement = harness({
      journal: createPendingJournal(storage, locks),
      selling,
      randomUuid: () => ACTOR_B,
    }).runner;

    await expect(first.execute(UUID, "selling_workflow", "create_selling_case",
      (requestId) => ({ ...packageCommand("create_selling_case"), request_id: requestId }),
    )).rejects.toBeInstanceOf(AmbiguousCommandError);
    await expect(first.recover(UUID)).resolves.toMatchObject({ kind: "retryable" });
    await expect(second.recover(UUID)).resolves.toMatchObject({ kind: "body_lost" });

    const retry = first.retryConfirmedAbsent(UUID);
    await Promise.resolve();
    await vi.waitFor(() => expect(selling.command).toHaveBeenCalledTimes(2));
    const observe = second.recover(UUID);
    const retire = second.retireConfirmedAbsent(UUID, "보류 명령 폐기");
    const next = replacement.execute(UUID, "selling_workflow", "create_selling_case",
      (requestId) => ({ ...packageCommand("create_selling_case"), request_id: requestId }),
    );
    await Promise.resolve();
    expect(selling.command).toHaveBeenCalledTimes(2);

    retryGate.resolve(commandEnvelope(packageCommandData.create_selling_case));
    await expect(retry).resolves.toEqual({ kind: "applied" });
    await expect(observe).resolves.toEqual({ kind: "clear" });
    await expect(retire).rejects.toThrow();
    await expect(next).resolves.toBeDefined();
    expect(selling.command).toHaveBeenCalledTimes(3);
  });

  it("retains unknown or timed-out recovery and fails closed on malformed journal", async () => {
    const { runner, values, selling } = harness();
    values.set(`evidence-ledger:decision-pending:v1:${UUID}`, JSON.stringify({ namespace: "selling_workflow", operation: "create_selling_case", request_id: UUID, created_at: UTC }));
    selling.commandResult.mockImplementation(() => new Promise(() => undefined));
    await expect(runner.recover(UUID)).resolves.toMatchObject({ kind: "unresolved" });
    expect(values.size).toBe(1);

    values.set(`evidence-ledger:decision-pending:v1:${UUID}`, "not-json");
    await expect(runner.recover(UUID)).resolves.toEqual({ kind: "invalid_journal" });
  });

  it("shows body-lost metadata only and requires the fixed Korean retirement confirmation", async () => {
    const retire = vi.fn();
    render(createElement(RecoveryPanel, {
      state: { kind: "body_lost", pending: { namespace: "owner_settings", operation: "save_owner_settings_field", request_id: UUID, created_at: UTC } },
      onRetry: vi.fn(),
      onRetire: retire,
      onContinue: vi.fn(),
    }));
    expect(screen.getByText("save_owner_settings_field")).toBeInTheDocument();
    expect(screen.getByText(UTC)).toBeInTheDocument();
    expect(screen.queryByText("0.1")).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "보류 명령 폐기" }));
    expect(retire).not.toHaveBeenCalled();
    expect(screen.getByText("보류 명령을 정말 폐기할까요?")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "취소" }));
    expect(retire).not.toHaveBeenCalled();
    expect(screen.queryByRole("button", { name: "폐기 확인" })).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "보류 명령 폐기" }));
    await userEvent.click(screen.getByRole("button", { name: "폐기 확인" }));
    expect(retire).toHaveBeenCalledExactlyOnceWith("보류 명령 폐기");
  });
});
