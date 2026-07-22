import { afterEach, describe, expect, it, vi } from "vitest";
import { act, cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { createElement } from "react";

import { AppController, type AppControllerDependencies, type AuthSession } from "./AppController";
import { AppControllerProvider } from "./AppContext";
import { ConfiguredApp } from "./App";
import {
  ownerPolicyVersions,
  ownerSettingsDraft,
  ownerSettingsFields,
  ownerSettingsStatus,
  pplCapabilities,
  readEnvelope,
  SHA,
} from "../test/synthetic-wire";
import { decodeReadResponse, decodeSellingPackageReadResponse } from "../api/decoders";
import { AmbiguousCommandError } from "../features/recovery/command-runner";
import { PplInternalError } from "../api/errors";

const OWNER = "11111111-1111-4111-8111-111111111111";
const OTHER = "22222222-2222-4222-8222-222222222222";
const REQUEST = "33333333-3333-4333-8333-333333333333";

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
    execute: vi.fn(async (_actorId: string, _namespace: string, _operation: string, mapCommand: (requestId: string) => unknown) => mapCommand(REQUEST)),
  };
  const ppl = { capabilities: vi.fn().mockResolvedValue(activePpl()) };
  const selling = { capabilities: vi.fn().mockResolvedValue(packageCapabilities()) };
  const owner = {
    status: vi.fn().mockResolvedValue(ownerSettingsStatus),
    draft: vi.fn().mockResolvedValue(ownerSettingsDraft),
    policyVersions: vi.fn().mockResolvedValue(ownerPolicyVersions),
  };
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

  it("boots decoded policy-inactive owner capabilities into the blank required-info page", async () => {
    const pplWire = structuredClone(pplCapabilities);
    pplWire.data.can_mutate = true;
    pplWire.data.can_approve_policy = true;
    const sellingWire = packageCapabilities({
      feature_status: "policy_inactive",
      can_mutate: true,
      active_formula_version_id: null,
      active_risk_policy_id: null,
      active_policy_activation_id: null,
      owner_ruling_required: true,
    });
    const blankStatus = readEnvelope({
      ...ownerSettingsStatus.data,
      draft_revision_id: null,
      draft_revision: 0,
      draft_state: "incomplete",
      review_digest: null,
      activation_ready: false,
      fields: ownerSettingsFields("unanswered"),
    });
    const blankDraft = readEnvelope({
      draft_revision_id: null,
      supersedes_draft_revision_id: null,
      base_activation_id: null,
      draft_revision: 0,
      draft_state: "incomplete",
      fields_sha256: null,
      fields: ownerSettingsFields("unanswered"),
      created_at: null,
      review_id: null,
      review_digest: null,
      reviewed_at: null,
    });
    const emptyHistory = readEnvelope({ ...ownerPolicyVersions.data, items: [] });
    const { controller } = harness({
      ppl: { capabilities: vi.fn(async () => decodeReadResponse("get_ppl_decision_capabilities", pplWire)) },
      selling: { capabilities: vi.fn(async () => decodeSellingPackageReadResponse("get_selling_package_capabilities", sellingWire)) },
      owner: {
        status: vi.fn().mockResolvedValue(blankStatus),
        draft: vi.fn().mockResolvedValue(blankDraft),
        policyVersions: vi.fn().mockResolvedValue(emptyHistory),
      },
    });
    render(createElement(AppControllerProvider, { controller, children: createElement(ConfiguredApp) }));

    await act(async () => controller.start());

    expect(controller.getSnapshot()).toMatchObject({ phase: "ready", canMutateDecision: false, canMutateOwnerSettings: true });
    expect(await screen.findByRole("heading", { name: "필요 정보" })).toBeInTheDocument();
    expect(screen.queryByText("인터넷 연결이 필요합니다")).not.toBeInTheDocument();
  });

  it("delegates owner reads only for the current ready actor with exact requests", async () => {
    const { controller, owner } = harness();
    await expect(controller.loadOwnerSettings()).rejects.toThrow("소유자 설정을 사용할 수 없습니다");
    await controller.start();
    owner.status.mockClear();

    const view = await controller.loadOwnerSettings();

    expect(view).toEqual({
      status: ownerSettingsStatus.data,
      draft: ownerSettingsDraft.data,
      history: ownerPolicyVersions.data,
    });
    expect(owner.status).toHaveBeenCalledOnce();
    expect(owner.draft).toHaveBeenCalledExactlyOnceWith({ schema_version: 1, draft_revision_id: 7 });
    expect(owner.policyVersions).toHaveBeenCalledExactlyOnceWith({ schema_version: 1, limit: 20, after: null });
  });

  it("runs every owner mutation through the actor-scoped runner and rereads server truth", async () => {
    const { controller, commandRunner, owner } = harness();
    await controller.start();
    owner.status.mockClear();
    owner.draft.mockClear();
    owner.policyVersions.mockClear();

    await controller.saveOwnerSetting({ field_code: "linear_rate_regular", state: "value", value: "0.25" });
    await controller.reviewOwnerSettings("설정 검토");
    await controller.activateOwnerSettings("정책 활성화");
    await controller.restoreOwnerSettings(1, "이전 정책 복원");

    expect(commandRunner.execute).toHaveBeenCalledTimes(4);
    const commands = commandRunner.execute.mock.calls.map(([actorId, namespace, operation, mapCommand]) => ({
      actorId,
      namespace,
      operation,
      command: mapCommand(REQUEST),
    }));
    expect(commands).toEqual([
      {
        actorId: OWNER,
        namespace: "owner_settings",
        operation: "save_owner_settings_field",
        command: {
          schema_version: 1,
          request_id: REQUEST,
          expected_head_id: 7,
          body: { field_code: "linear_rate_regular", state: "value", value: "0.25" },
        },
      },
      {
        actorId: OWNER,
        namespace: "owner_settings",
        operation: "review_owner_settings_draft",
        command: {
          schema_version: 1,
          request_id: REQUEST,
          expected_head_id: 7,
          body: { draft_revision_id: 7, fields_sha256: SHA, review_reason: "설정 검토" },
        },
      },
      {
        actorId: OWNER,
        namespace: "owner_settings",
        operation: "activate_owner_settings_draft",
        command: {
          schema_version: 1,
          request_id: REQUEST,
          expected_head_id: null,
          body: { draft_revision_id: 7, review_id: 8, review_digest: SHA, activation_reason: "정책 활성화" },
        },
      },
      {
        actorId: OWNER,
        namespace: "owner_settings",
        operation: "restore_owner_settings_version",
        command: {
          schema_version: 1,
          request_id: REQUEST,
          expected_head_id: 7,
          body: { policy_activation_id: 1, restore_reason: "이전 정책 복원" },
        },
      },
    ]);
    expect(owner.status).toHaveBeenCalledTimes(8);
    expect(owner.draft).toHaveBeenCalledTimes(8);
    expect(owner.policyVersions).toHaveBeenCalledTimes(8);
  });

  it("blocks owner mutations without capability and rejects stale in-flight results after sign-out", async () => {
    const blocked = harness({
      owner: {
        status: vi.fn().mockResolvedValue(readEnvelope({ ...ownerSettingsStatus.data, can_mutate: false })),
        draft: vi.fn().mockResolvedValue(ownerSettingsDraft),
        policyVersions: vi.fn().mockResolvedValue(ownerPolicyVersions),
      },
    });
    await blocked.controller.start();
    await expect(blocked.controller.saveOwnerSetting({ field_code: "linear_rate_regular", state: "unknown", value: null }))
      .rejects.toThrow("소유자 설정을 변경할 수 없습니다");
    expect(blocked.commandRunner.execute).not.toHaveBeenCalled();

    const gate = deferred<unknown>();
    const current = harness();
    current.commandRunner.execute.mockImplementationOnce(async (_actorId, _namespace, _operation, mapCommand) => {
      mapCommand(REQUEST);
      return gate.promise;
    });
    await current.controller.start();
    const saving = current.controller.saveOwnerSetting({ field_code: "linear_rate_regular", state: "unknown", value: null });
    await vi.waitFor(() => expect(current.commandRunner.execute).toHaveBeenCalledOnce());
    current.emit("SIGNED_OUT", null);
    gate.resolve({ applied: true });
    await expect(saving).rejects.toThrow("소유자 설정을 사용할 수 없습니다");
    expect(current.controller.getSnapshot().phase).toBe("signed_out");
  });

  it("shows restart-only PWA guidance without an activation action or private-state mutation", async () => {
    const gate = deferred<unknown>();
    const clearAll = vi.fn();
    const current = harness({ sensitiveState: { clearAll } });
    current.commandRunner.execute.mockImplementationOnce(async (_actorId, _namespace, _operation, mapCommand) => {
      mapCommand(REQUEST);
      return gate.promise;
    });
    await current.controller.start();
    render(createElement(AppControllerProvider, { controller: current.controller, children: createElement(ConfiguredApp) }));
    clearAll.mockClear();
    act(() => current.controller.offerPwaUpdate());
    expect(screen.getByText("새 버전을 사용할 수 있습니다", { exact: true })).toBeVisible();
    expect(screen.getByText("열려 있는 모든 증거원장 창을 닫고 프로그램을 다시 여세요", { exact: true })).toBeVisible();
    expect(screen.queryByRole("button", { name: "새 버전 적용" })).toBeNull();

    const saving = current.controller.saveOwnerSetting({
      field_code: "linear_rate_regular",
      state: "unknown",
      value: null,
    });
    await vi.waitFor(() => expect(current.controller.isCommandInFlight()).toBe(true));
    expect(current.controller.getSnapshot()).toMatchObject({
      pwaUpdateAvailable: true,
    });
    expect(clearAll).not.toHaveBeenCalled();

    gate.resolve({ applied: true });
    await saving;
    expect(current.controller.isCommandInFlight()).toBe(false);
    expect(current.controller.getSnapshot()).toMatchObject({
      phase: "ready",
      pwaUpdateAvailable: true,
    });
    expect(clearAll).not.toHaveBeenCalled();
  });

  it("keeps restart-only PWA guidance visible during a retained recovery retry", async () => {
    const pending = { namespace: "selling_workflow", operation: "create_selling_case", request_id: OWNER, created_at: "2026-01-02T03:04:05Z" } as const;
    const retry = deferred<{ kind: "applied" }>();
    const order: string[] = [];
    const commandRunner = {
      clearMemory: vi.fn(() => order.push("memory")),
      pending: vi.fn().mockReturnValueOnce(pending).mockReturnValue(null),
      recover: vi.fn().mockResolvedValue({ kind: "retryable", pending }),
      retryConfirmedAbsent: vi.fn(() => retry.promise),
      retireConfirmedAbsent: vi.fn(),
    };
    const current = harness({
      commandRunner,
      sensitiveState: { clearAll: vi.fn(() => order.push("clear")) },
    });
    await current.controller.start();
    render(createElement(AppControllerProvider, { controller: current.controller, children: createElement(ConfiguredApp) }));
    act(() => current.controller.offerPwaUpdate());
    expect(screen.getByText("새 버전을 사용할 수 있습니다", { exact: true })).toBeVisible();
    expect(screen.getByText("열려 있는 모든 증거원장 창을 닫고 프로그램을 다시 여세요", { exact: true })).toBeVisible();
    order.length = 0;

    const retrying = current.controller.retryRecovery();
    await vi.waitFor(() => expect(commandRunner.retryConfirmedAbsent).toHaveBeenCalledOnce());
    expect(current.controller.isCommandInFlight()).toBe(true);
    expect(current.controller.getSnapshot().pwaUpdateAvailable).toBe(true);
    expect(screen.getByText("열려 있는 모든 증거원장 창을 닫고 프로그램을 다시 여세요", { exact: true })).toBeVisible();
    expect(order).toEqual([]);

    retry.resolve({ kind: "applied" });
    await retrying;
    expect(current.controller.isCommandInFlight()).toBe(false);
  });

  it("clears to static offline state when a command reports transport unavailability", async () => {
    const current = harness();
    await current.controller.start();
    const error = Object.assign(new AmbiguousCommandError(), { transportUnavailable: true as const });
    current.commandRunner.execute.mockRejectedValueOnce(error);

    await expect(current.controller.saveOwnerSetting({
      field_code: "linear_rate_regular",
      state: "unknown",
      value: null,
    })).rejects.toThrow();

    expect(current.controller.getSnapshot()).toMatchObject({
      phase: "offline",
      actorId: null,
      canMutateDecision: false,
      canMutateOwnerSettings: false,
      message: "인터넷 연결이 필요합니다",
    });
    expect(current.sensitiveState.clearAll).toHaveBeenCalled();
    expect(current.commandRunner.clearMemory).toHaveBeenCalled();
  });

  it("clears to static offline state when persisted recovery loses transport", async () => {
    const pending = { namespace: "owner_settings", operation: "save_owner_settings_field", request_id: OWNER, created_at: "2026-01-02T03:04:05Z" } as const;
    const commandRunner = {
      clearMemory: vi.fn(),
      pending: vi.fn().mockReturnValue(pending),
      recover: vi.fn().mockRejectedValue(new PplInternalError()),
      retryConfirmedAbsent: vi.fn(),
      retireConfirmedAbsent: vi.fn(),
    };
    const current = harness({ commandRunner });

    await current.controller.start();

    expect(current.controller.getSnapshot()).toMatchObject({
      phase: "offline",
      actorId: null,
      message: "인터넷 연결이 필요합니다",
    });
    expect(commandRunner.clearMemory).toHaveBeenCalled();
  });

  it("clears to static offline state when a retained recovery retry loses transport", async () => {
    const pending = { namespace: "selling_workflow", operation: "create_selling_case", request_id: OWNER, created_at: "2026-01-02T03:04:05Z" } as const;
    const transportError = Object.assign(new AmbiguousCommandError(), { transportUnavailable: true as const });
    const commandRunner = {
      clearMemory: vi.fn(),
      pending: vi.fn().mockReturnValue(pending),
      recover: vi.fn().mockResolvedValue({ kind: "retryable", pending }),
      retryConfirmedAbsent: vi.fn().mockRejectedValue(transportError),
      retireConfirmedAbsent: vi.fn(),
    };
    const current = harness({ commandRunner });
    await current.controller.start();

    await current.controller.retryRecovery();

    expect(current.controller.getSnapshot()).toMatchObject({
      phase: "offline",
      actorId: null,
      message: "인터넷 연결이 필요합니다",
    });
    expect(commandRunner.clearMemory).toHaveBeenCalled();
  });

  it("keeps a waiting PWA update visible across a capability revalidation", async () => {
    const current = harness();
    await current.controller.start();
    current.controller.offerPwaUpdate();

    await current.controller.handlePageShow({ persisted: true });

    expect(current.controller.getSnapshot()).toMatchObject({
      phase: "ready",
      pwaUpdateAvailable: true,
    });
  });

  it("clears private state when an in-scope read loses its transport", async () => {
    const current = harness();
    await current.controller.start();
    current.owner.status.mockRejectedValueOnce(new PplInternalError());

    await expect(current.controller.loadOwnerSettings()).rejects.toBeInstanceOf(PplInternalError);

    expect(current.controller.getSnapshot()).toMatchObject({
      phase: "offline",
      actorId: null,
      canMutateDecision: false,
      canMutateOwnerSettings: false,
      message: "인터넷 연결이 필요합니다",
    });
    expect(current.sensitiveState.clearAll).toHaveBeenCalled();
    expect(current.commandRunner.clearMemory).toHaveBeenCalled();
  });

  it("rechecks fresh owner mutation capability before dispatch", async () => {
    const current = harness();
    await current.controller.start();
    current.owner.status.mockResolvedValueOnce(readEnvelope({
      ...ownerSettingsStatus.data,
      can_mutate: false,
    }));

    await expect(current.controller.saveOwnerSetting({
      field_code: "linear_rate_regular",
      state: "unknown",
      value: null,
    })).rejects.toThrow("소유자 설정을 변경할 수 없습니다");
    expect(current.commandRunner.execute).not.toHaveBeenCalled();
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

  it("unmounts private owner values when the app goes offline", async () => {
    const { controller, sensitiveState, commandRunner } = harness();
    render(createElement(AppControllerProvider, { controller, children: createElement(ConfiguredApp) }));
    await act(async () => controller.start());
    expect(await screen.findAllByText("0.1")).toHaveLength(5);

    act(() => controller.handleOffline());

    expect(screen.getByText("인터넷 연결이 필요합니다")).toBeInTheDocument();
    expect(screen.queryByText("0.1")).not.toBeInTheDocument();
    expect(sensitiveState.clearAll).toHaveBeenCalled();
    expect(commandRunner.clearMemory).toHaveBeenCalled();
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

  it("starts a replacement bootstrap when pageshow invalidates an in-flight capability load", async () => {
    const oldCapabilities = deferred<unknown>();
    const current = harness({
      ppl: {
        capabilities: vi.fn()
          .mockReturnValueOnce(oldCapabilities.promise)
          .mockResolvedValueOnce(activePpl()),
      },
    });
    const first = current.controller.start();
    await vi.waitFor(() => expect(current.controller.getSnapshot()).toMatchObject({ phase: "loading", actorId: OWNER }));

    const replacement = current.controller.handlePageShow({ persisted: true });
    await vi.waitFor(() => expect(current.auth.getSession).toHaveBeenCalledTimes(2));
    await replacement;
    expect(current.controller.getSnapshot()).toMatchObject({ phase: "ready", actorId: OWNER });

    oldCapabilities.resolve(activePpl());
    await first;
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
