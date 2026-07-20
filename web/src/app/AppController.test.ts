import { afterEach, describe, expect, it, vi } from "vitest";
import { act, cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { createElement } from "react";

import { AppController, type AppControllerDependencies, type AuthSession } from "./AppController";
import { AppControllerProvider } from "./AppContext";
import { ConfiguredApp } from "./App";
import { ownerSettingsStatus, pplCapabilities, readEnvelope } from "../test/synthetic-wire";
import { AmbiguousCommandError } from "../features/recovery/command-runner";

const OWNER = "11111111-1111-4111-8111-111111111111";
const OTHER = "22222222-2222-4222-8222-222222222222";

afterEach(cleanup);

function session(id = OWNER): AuthSession { return { user: { id } }; }

function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((next) => { resolve = next; });
  return { promise, resolve };
}

function activePpl() {
  return readEnvelope({ ...pplCapabilities.data, feature_status: "active", can_mutate: true, can_approve_policy: true, active_formula_version_id: 1, active_risk_policy_id: 2, active_policy_activation_id: 3, initial_format_status: "manual_only" });
}

function packageCapabilities(overrides: Record<string, unknown> = {}) {
  return readEnvelope({ contract_id: "selling-package-api-v1", feature_status: "active", member_state: "owner", can_read: true, can_mutate: true, ppl_contract_id: "ppl-offer-api-v1", active_formula_version_id: 1, active_risk_policy_id: 2, active_policy_activation_id: 3, owner_ruling_required: false, ...overrides });
}

function harness(overrides: Partial<AppControllerDependencies> = {}) {
  let callback: ((event: string, session: AuthSession | null) => void) | undefined;
  const auth = {
    getSession: vi.fn().mockResolvedValue({ data: { session: session() }, error: null }),
    signInWithPassword: vi.fn().mockResolvedValue({ data: { session: session() }, error: null }),
    signOut: vi.fn().mockResolvedValue({ error: null }),
    onAuthStateChange: vi.fn((next: (event: string, session: AuthSession | null) => void) => { callback = next; return { data: { subscription: { unsubscribe: vi.fn() } } }; }),
  };
  const sensitiveState = { clearAll: vi.fn() };
  const commandRunner = {
    clearMemory: vi.fn(),
    pending: vi.fn().mockReturnValue(null),
    recover: vi.fn(),
    retryConfirmedAbsent: vi.fn(),
    retireConfirmedAbsent: vi.fn(),
  };
  const ppl = { capabilities: vi.fn().mockResolvedValue(activePpl()) };
  const selling = { capabilities: vi.fn().mockResolvedValue(packageCapabilities()) };
  const owner = { status: vi.fn().mockResolvedValue(ownerSettingsStatus) };
  const controller = new AppController({ auth, sensitiveState, commandRunner, ppl, selling, owner, isOnline: () => true, ...overrides });
  return { controller, auth, sensitiveState, commandRunner, ppl, selling, owner, emit: (event: string, next: AuthSession | null) => callback?.(event, next) };
}

describe("session, capability, and transition controller", () => {
  it("loads all three capability surfaces after auth and exposes no controls while they are pending", async () => {
    let resolvePpl!: (value: unknown) => void;
    const ppl = { capabilities: vi.fn(() => new Promise((resolve) => { resolvePpl = resolve; })) };
    const { controller, selling, owner } = harness({ ppl });
    const start = controller.start();

    await vi.waitFor(() => expect(controller.getSnapshot()).toMatchObject({ phase: "loading", canMutateDecision: false, canMutateOwnerSettings: false }));
    expect(selling.capabilities).toHaveBeenCalledOnce();
    expect(owner.status).toHaveBeenCalledOnce();
    resolvePpl(activePpl());
    await start;
    expect(controller.getSnapshot()).toMatchObject({ phase: "ready", canMutateDecision: true, canMutateOwnerSettings: true });
  });

  it("keeps owner-settings mutation independent from inactive selling policy", async () => {
    const { controller } = harness({
      ppl: { capabilities: vi.fn().mockResolvedValue(pplCapabilities) },
      selling: { capabilities: vi.fn().mockResolvedValue(packageCapabilities({ feature_status: "policy_inactive", can_mutate: false, active_formula_version_id: null, active_risk_policy_id: null, active_policy_activation_id: null })) },
    });
    await controller.start();
    expect(controller.getSnapshot()).toMatchObject({ phase: "ready", canMutateDecision: false, canMutateOwnerSettings: true });
  });

  it.each([
    ["viewer", true],
    ["nonmember", false],
    ["revoked", false],
  ] as const)("fails closed for %s capability", async (memberState, canRead) => {
    const { controller } = harness({
      ppl: { capabilities: vi.fn().mockResolvedValue(readEnvelope({ ...pplCapabilities.data, member_state: memberState, can_read: canRead, can_mutate: false, can_approve_policy: false })) },
      selling: { capabilities: vi.fn().mockResolvedValue(packageCapabilities({ member_state: memberState, can_read: canRead, can_mutate: false })) },
      owner: { status: vi.fn().mockResolvedValue(readEnvelope({ ...ownerSettingsStatus.data, member_state: memberState, can_read: false, can_mutate: false, active_formula_version_id: null, active_risk_policy_id: null, active_policy_activation_id: null, active_format_status: "owner_ruling_required", draft_revision_id: null, draft_revision: 0, draft_state: "incomplete", review_digest: null, activation_ready: false, fields: [] })) },
    });
    await controller.start();
    expect(controller.getSnapshot()).toMatchObject({ canMutateDecision: false, canMutateOwnerSettings: false });
  });

  it("lets unresolved recovery override otherwise valid capabilities", async () => {
    const pending = { namespace: "owner_settings", operation: "save_owner_settings_field", request_id: OWNER, created_at: "2026-01-02T03:04:05Z" } as const;
    const commandRunner = {
      clearMemory: vi.fn(), pending: vi.fn().mockReturnValue(pending),
      recover: vi.fn().mockResolvedValue({ kind: "unresolved", pending }),
      retryConfirmedAbsent: vi.fn(), retireConfirmedAbsent: vi.fn(),
    };
    const { controller } = harness({ commandRunner });
    await controller.start();
    expect(controller.getSnapshot()).toMatchObject({ phase: "recovery", canMutateDecision: false, canMutateOwnerSettings: false });
  });

  it("continues from an applied persisted recovery while mutation stays blocked until revalidation", async () => {
    const pending = { namespace: "owner_settings", operation: "save_owner_settings_field", request_id: OWNER, created_at: "2026-01-02T03:04:05Z" } as const;
    const commandRunner = {
      clearMemory: vi.fn(), pending: vi.fn().mockReturnValueOnce(pending).mockReturnValue(null),
      recover: vi.fn().mockResolvedValue({ kind: "applied", pending }),
      retryConfirmedAbsent: vi.fn(), retireConfirmedAbsent: vi.fn(),
    };
    const { controller } = harness({ commandRunner });
    render(createElement(AppControllerProvider, { controller, children: createElement(ConfiguredApp) }));
    await act(async () => controller.start());
    expect(controller.getSnapshot()).toMatchObject({ phase: "recovery", canMutateDecision: false, canMutateOwnerSettings: false, recovery: { kind: "applied" } });

    await userEvent.click(screen.getByRole("button", { name: "계속" }));
    await vi.waitFor(() => expect(controller.getSnapshot()).toMatchObject({ phase: "ready", canMutateDecision: true, canMutateOwnerSettings: true }));
  });

  it("retries a retained confirmed-absent command from persisted recovery before unblocking", async () => {
    const pending = { namespace: "selling_workflow", operation: "create_selling_case", request_id: OWNER, created_at: "2026-01-02T03:04:05Z" } as const;
    let retained = false;
    const commandRunner = {
      clearMemory: vi.fn(() => { retained = false; }),
      pending: vi.fn().mockReturnValueOnce(null).mockReturnValueOnce(pending).mockReturnValue(null),
      recover: vi.fn(async () => retained
        ? { kind: "retryable", pending } as const
        : { kind: "body_lost", pending } as const),
      retryConfirmedAbsent: vi.fn().mockResolvedValue({ kind: "applied" }),
      retireConfirmedAbsent: vi.fn(),
    };
    const { controller, emit } = harness({ commandRunner });
    render(createElement(AppControllerProvider, { controller, children: createElement(ConfiguredApp) }));
    await act(async () => controller.start());
    retained = true;
    const clearCallsBeforeSameActor = commandRunner.clearMemory.mock.calls.length;

    emit("TOKEN_REFRESHED", session(OWNER));
    await vi.waitFor(() => expect(controller.getSnapshot()).toMatchObject({
      phase: "recovery",
      recovery: { kind: "retryable" },
    }));
    expect(commandRunner.clearMemory).toHaveBeenCalledTimes(clearCallsBeforeSameActor);

    await userEvent.click(screen.getByRole("button", { name: "같은 요청으로 재시도" }));
    expect(commandRunner.retryConfirmedAbsent).toHaveBeenCalledExactlyOnceWith(OWNER);
    await vi.waitFor(() => expect(controller.getSnapshot().phase).toBe("ready"));
  });

  it("revalidates terminal retry rejection but keeps an ambiguous retry unresolved", async () => {
    const pending = { namespace: "selling_workflow", operation: "create_selling_case", request_id: OWNER, created_at: "2026-01-02T03:04:05Z" } as const;
    const terminalRunner = {
      clearMemory: vi.fn(), pending: vi.fn().mockReturnValueOnce(pending).mockReturnValue(null),
      recover: vi.fn().mockResolvedValue({ kind: "retryable", pending }),
      retryConfirmedAbsent: vi.fn().mockResolvedValue({ kind: "rejected" }), retireConfirmedAbsent: vi.fn(),
    };
    const terminal = harness({ commandRunner: terminalRunner }).controller;
    await terminal.start();
    await terminal.retryRecovery();
    await vi.waitFor(() => expect(terminal.getSnapshot()).toMatchObject({
      phase: "ready",
      recovery: null,
      pending: null,
    }));

    const ambiguousRunner = {
      clearMemory: vi.fn(), pending: vi.fn().mockReturnValue(pending),
      recover: vi.fn().mockResolvedValue({ kind: "retryable", pending }),
      retryConfirmedAbsent: vi.fn().mockRejectedValue(new AmbiguousCommandError()), retireConfirmedAbsent: vi.fn(),
    };
    const ambiguous = harness({ commandRunner: ambiguousRunner }).controller;
    await ambiguous.start();
    await ambiguous.retryRecovery();
    expect(ambiguous.getSnapshot()).toMatchObject({
      phase: "recovery",
      recovery: { kind: "unresolved", pending },
      pending,
    });
  });

  it("retires body-lost persisted recovery only after a real two-step Korean confirmation", async () => {
    const pending = { namespace: "owner_settings", operation: "save_owner_settings_field", request_id: OWNER, created_at: "2026-01-02T03:04:05Z" } as const;
    const retirementGate = deferred<void>();
    const commandRunner = {
      clearMemory: vi.fn(), pending: vi.fn().mockReturnValueOnce(pending).mockReturnValue(null),
      recover: vi.fn().mockResolvedValue({ kind: "body_lost", pending }),
      retryConfirmedAbsent: vi.fn(),
      retireConfirmedAbsent: vi.fn()
        .mockImplementationOnce(() => retirementGate.promise)
        .mockRejectedValueOnce(new Error("already retired")),
    };
    const { controller } = harness({ commandRunner });
    render(createElement(AppControllerProvider, { controller, children: createElement(ConfiguredApp) }));
    await act(async () => controller.start());
    expect(controller.getSnapshot()).toMatchObject({ phase: "recovery", canMutateDecision: false, canMutateOwnerSettings: false, recovery: { kind: "body_lost" } });

    await userEvent.click(screen.getByRole("button", { name: "보류 명령 폐기" }));
    expect(commandRunner.retireConfirmedAbsent).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole("button", { name: "취소" }));
    expect(commandRunner.retireConfirmedAbsent).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole("button", { name: "보류 명령 폐기" }));
    await userEvent.click(screen.getByRole("button", { name: "폐기 확인" }));
    await vi.waitFor(() => expect(commandRunner.retireConfirmedAbsent).toHaveBeenCalledExactlyOnceWith(OWNER, "보류 명령 폐기"));

    await controller.retireRecovery("보류 명령 폐기");
    expect.soft(commandRunner.retireConfirmedAbsent).toHaveBeenCalledOnce();
    retirementGate.resolve();
    await vi.waitFor(() => expect(controller.getSnapshot()).toMatchObject({
      phase: "ready",
      recovery: null,
      pending: null,
    }));
  });

  it("clears sensitive DTOs and command bodies before SIGNED_OUT and actor changes", async () => {
    const order: string[] = [];
    const sensitiveState = { clearAll: vi.fn(() => order.push("clear")) };
    const commandRunner = {
      clearMemory: vi.fn(() => order.push("memory")), pending: vi.fn().mockReturnValue(null),
      recover: vi.fn(), retryConfirmedAbsent: vi.fn(), retireConfirmedAbsent: vi.fn(),
    };
    const { controller, emit } = harness({ sensitiveState, commandRunner });
    controller.subscribe(() => order.push(`render:${controller.getSnapshot().actorId ?? "none"}`));
    await controller.start();
    order.length = 0;

    emit("SIGNED_OUT", null);
    expect(order.slice(0, 3)).toEqual(["clear", "memory", "render:none"]);

    order.length = 0;
    emit("SIGNED_IN", session(OTHER));
    expect(order.slice(0, 3)).toEqual(["clear", "memory", `render:${OTHER}`]);
  });

  it("clears and fails closed on refresh failure, logout, both pageshow forms, offline, and transport loss", async () => {
    const { controller, auth, sensitiveState, commandRunner, emit } = harness();
    auth.getSession
      .mockResolvedValueOnce({ data: { session: session() }, error: null })
      .mockResolvedValueOnce({ data: { session: session() }, error: null })
      .mockResolvedValueOnce({ data: { session: null }, error: null });
    await controller.start();

    emit("TOKEN_REFRESHED", null);
    expect(controller.getSnapshot().phase).toBe("signed_out");

    await controller.start();
    await controller.logout();
    expect(auth.signOut).toHaveBeenCalledExactlyOnceWith({ scope: "local" });
    expect(controller.getSnapshot().phase).toBe("signed_out");

    await controller.start();
    await controller.handlePageShow({ persisted: true });
    await controller.handlePageShow({ persisted: false });
    controller.handleOffline();
    expect(controller.getSnapshot().phase).toBe("offline");
    controller.handleTransportLoss();
    expect(controller.getSnapshot().phase).toBe("offline");
    expect(sensitiveState.clearAll.mock.calls.length).toBeGreaterThanOrEqual(6);
    expect(commandRunner.clearMemory.mock.calls.length).toBeGreaterThanOrEqual(6);
  });

  it("keeps logout fenced when local session absence is not proven", async () => {
    const cases = [
      { signOut: { error: new Error("server") }, proof: { data: { session: session() }, error: null } },
      { signOut: { error: null }, proof: { data: { session: null }, error: new Error("storage") } },
    ];
    for (const currentCase of cases) {
      const current = harness();
      current.auth.getSession
        .mockResolvedValueOnce({ data: { session: session() }, error: null })
        .mockResolvedValueOnce(currentCase.proof);
      current.auth.signOut.mockResolvedValueOnce(currentCase.signOut);
      await current.controller.start();
      await current.controller.logout();

      expect(current.controller.getSnapshot()).toMatchObject({
        phase: "unavailable",
        actorId: null,
        canMutateDecision: false,
        canMutateOwnerSettings: false,
        message: "로그아웃 상태를 확인할 수 없습니다",
      });
      current.emit("TOKEN_REFRESHED", session(OTHER));
      await Promise.resolve();
      expect(current.controller.getSnapshot()).toMatchObject({
        phase: "unavailable",
        actorId: null,
      });
      await current.controller.login("owner@example.test", "synthetic-password");
      await vi.waitFor(() => expect(current.controller.getSnapshot()).toMatchObject({
        phase: "ready",
        actorId: OWNER,
      }));
    }
  });

  it.each([
    ["null", null],
    ["old actor", session(OWNER)],
  ] as const)("ignores a stale %s getSession result after a newer auth event", async (_label, staleSession) => {
    const pendingSession = deferred<{ data: { session: AuthSession | null }; error: null }>();
    const current = harness();
    current.auth.getSession.mockReturnValueOnce(pendingSession.promise);

    const start = current.controller.start();
    current.emit("SIGNED_IN", session(OTHER));
    await vi.waitFor(() => expect(current.controller.getSnapshot()).toMatchObject({ phase: "ready", actorId: OTHER }));

    pendingSession.resolve({ data: { session: staleSession }, error: null });
    await start;
    expect(current.controller.getSnapshot()).toMatchObject({ phase: "ready", actorId: OTHER });
  });

  it("keeps a newer actor when an older actor capability load resolves last", async () => {
    const oldCapabilities = deferred<unknown>();
    const ppl = { capabilities: vi.fn()
      .mockReturnValueOnce(oldCapabilities.promise)
      .mockResolvedValueOnce(activePpl()) };
    const current = harness({ ppl });
    const start = current.controller.start();
    await vi.waitFor(() => expect(current.controller.getSnapshot()).toMatchObject({ phase: "loading", actorId: OWNER }));

    current.emit("SIGNED_IN", session(OTHER));
    await vi.waitFor(() => expect(current.controller.getSnapshot()).toMatchObject({ phase: "ready", actorId: OTHER }));
    oldCapabilities.resolve(activePpl());
    await start;
    expect(current.controller.getSnapshot()).toMatchObject({ phase: "ready", actorId: OTHER });
  });

  it("coalesces overlapping bootstrap reads", async () => {
    const pendingSession = deferred<{ data: { session: AuthSession | null }; error: null }>();
    const current = harness();
    current.auth.getSession.mockReturnValueOnce(pendingSession.promise);
    const first = current.controller.start();
    const second = current.controller.start();
    expect(current.auth.getSession).toHaveBeenCalledOnce();
    pendingSession.resolve({ data: { session: session() }, error: null });
    await Promise.all([first, second]);
    expect(current.controller.getSnapshot()).toMatchObject({ phase: "ready", actorId: OWNER });
  });

  it("redacts malformed capability failures into fixed unavailable state", async () => {
    const { controller } = harness({ ppl: { capabilities: vi.fn().mockRejectedValue(new Error("private value 123")) } });
    await controller.start();
    expect(controller.getSnapshot()).toMatchObject({ phase: "unavailable", message: "현재 기능을 사용할 수 없습니다", canMutateDecision: false, canMutateOwnerSettings: false });
    expect(JSON.stringify(controller.getSnapshot())).not.toContain("private value 123");
  });

  it("renders capability-gated owner and selling controls from controller state", async () => {
    const { controller } = harness({
      ppl: { capabilities: vi.fn().mockResolvedValue(pplCapabilities) },
      selling: { capabilities: vi.fn().mockResolvedValue(packageCapabilities({ feature_status: "policy_inactive", can_mutate: false, active_formula_version_id: null, active_risk_policy_id: null, active_policy_activation_id: null })) },
    });
    render(createElement(AppControllerProvider, { controller, children: createElement(ConfiguredApp) }));
    await act(async () => controller.start());

    expect(screen.getByRole("button", { name: "소유자 설정 변경" })).toBeEnabled();
    expect(screen.getByRole("button", { name: "판매 판단 변경 불가" })).toBeDisabled();
  });
});
