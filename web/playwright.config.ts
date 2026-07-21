import fs from "node:fs";
import os from "node:os";
import path from "node:path";

import { defineConfig, type Page, type Route } from "@playwright/test";

export const LOOPBACK_ORIGIN = "http://127.0.0.1:4173";
export const SYNTHETIC_BACKEND_ORIGIN = "https://synthetic.supabase.co";
export const SYNTHETIC_ACTOR_ID = "11111111-1111-4111-8111-111111111111";
export const SECOND_SYNTHETIC_ACTOR_ID = "22222222-2222-4222-8222-222222222222";
export const SYNTHETIC_OWNER_VALUE = "0.424242";

const AUTH_STORAGE_KEY = "sb-synthetic-auth-token";
const FIELD_CODES = [
  "linear_rate_regular",
  "linear_rate_half_special",
  "linear_rate_full_special",
  "linear_rate_direct_purchase",
  "linear_rate_half_split",
  "choice_set_budget_krw",
  "monthly_budget_krw",
  "downside_limit_krw",
  "experimental_budget_krw",
  "risk_reserve_krw",
] as const;

type FieldCode = typeof FIELD_CODES[number];
type Field = {
  code: FieldCode;
  state: "unanswered" | "unknown" | "value";
  value: string | null;
  required_for_activation: true;
};

interface HeldCommand {
  readonly started: () => void;
  readonly released: Promise<void>;
}

function base64url(value: object): string {
  return Buffer.from(JSON.stringify(value)).toString("base64url");
}

function syntheticAccessToken(actorId: string): string {
  return [
    base64url({ alg: "none", typ: "JWT" }),
    base64url({
      aud: "authenticated",
      email: actorId.slice(0, 8) + "@synthetic.invalid",
      exp: 4_102_444_800,
      role: "authenticated",
      sub: actorId,
    }),
    "synthetic-signature",
  ].join(".");
}

function syntheticSession(actorId: string) {
  return {
    access_token: syntheticAccessToken(actorId),
    expires_at: 4_102_444_800,
    expires_in: 3_600,
    refresh_token: "synthetic-refresh-" + actorId,
    token_type: "bearer",
    user: {
      app_metadata: { provider: "email", providers: ["email"] },
      aud: "authenticated",
      created_at: "2026-07-20T00:00:00Z",
      email: actorId.slice(0, 8) + "@synthetic.invalid",
      id: actorId,
      role: "authenticated",
      updated_at: "2026-07-20T00:00:00Z",
      user_metadata: {},
    },
  };
}

function responseHeaders(): Record<string, string> {
  return {
    "access-control-allow-headers": "authorization,apikey,content-type,x-client-info,x-supabase-api-version",
    "access-control-allow-methods": "GET,POST,DELETE,OPTIONS",
    "access-control-allow-origin": LOOPBACK_ORIGIN,
    "content-type": "application/json",
  };
}

async function fulfillJson(route: Route, body: unknown, status = 200): Promise<void> {
  await route.fulfill({
    body: JSON.stringify(body),
    headers: responseHeaders(),
    status,
  });
}

function readBody(route: Route): Record<string, unknown> {
  const raw = route.request().postData();
  if (raw === null || raw === "") return {};
  const parsed: unknown = JSON.parse(raw);
  if (typeof parsed !== "object" || parsed === null || Array.isArray(parsed)) {
    throw new Error("synthetic request body must be an object");
  }
  return parsed as Record<string, unknown>;
}

function envelope(data: unknown) {
  return { schema_version: 1, data, warnings: [] };
}

function installedChromiumExecutable(): string | undefined {
  if (process.platform !== "darwin") return undefined;
  const cache = path.join(os.homedir(), "Library", "Caches", "ms-playwright");
  let revisions: string[];
  try {
    revisions = fs.readdirSync(cache)
      .filter((name) => /^chromium_headless_shell-\d+$/.test(name))
      .sort((left, right) => Number(right.split("-").at(-1)) - Number(left.split("-").at(-1)));
  } catch {
    return undefined;
  }
  const architecture = process.arch === "arm64" ? "arm64" : "x64";
  for (const revision of revisions) {
    const candidate = path.join(
      cache,
      revision,
      "chrome-headless-shell-mac-" + architecture,
      "chrome-headless-shell",
    );
    if (fs.existsSync(candidate)) return candidate;
  }
  return undefined;
}

export class SyntheticOwnerBackend {
  actorId = SYNTHETIC_ACTOR_ID;
  readonly calls: Array<{ readonly name: string; readonly body: Record<string, unknown> }> = [];
  readonly unexpectedTraffic: string[] = [];
  decisionCanMutate = true;
  failNextOwnerCommandAsStale = false;
  unavailableRpc: string | null = null;

  private fields: Field[] = FIELD_CODES.map((code, index) => ({
    code,
    required_for_activation: true,
    state: index < 2 ? "unanswered" : "value",
    value: index < 2 ? null : index < 5 ? "0.1" : "1000",
  }));
  private draftRevisionId = 7;
  private draftRevision = 1;
  private supersedesDraftRevisionId: number | null = null;
  private baseActivationId: number | null = 103;
  private draftState: "incomplete" | "complete" | "reviewed" = "incomplete";
  private fieldsSha256 = "1".repeat(64);
  private reviewId: number | null = null;
  private reviewDigest: string | null = null;
  private activeFormulaVersionId = 101;
  private activeRiskPolicyId = 102;
  private activePolicyActivationId = 103;
  private heldCommand: HeldCommand | null = null;
  private releaseHeldCommand: (() => void) | null = null;
  private history = [{
    policy_activation_id: 103,
    formula_version_id: 101,
    risk_policy_id: 102,
    activated_by: SYNTHETIC_ACTOR_ID,
    activated_at: "2026-07-20T01:00:00Z",
    approval_quorum: "single_owner_v1",
    format_status: "manual_only",
    changed_field_codes: [...FIELD_CODES],
  }];

  async install(page: Page, options: { readonly authenticated?: boolean } = {}): Promise<void> {
    if (options.authenticated !== false) {
      await page.addInitScript(
        ({ key, value }) => window.sessionStorage.setItem(key, value),
        { key: AUTH_STORAGE_KEY, value: JSON.stringify(syntheticSession(this.actorId)) },
      );
    }
    await page.route("**/*", (route) => this.handle(route));
  }

  holdNextCommand(): { readonly started: Promise<void>; readonly release: () => void } {
    let markStarted: (() => void) | null = null;
    let release: (() => void) | null = null;
    const started = new Promise<void>((resolve) => { markStarted = resolve; });
    const released = new Promise<void>((resolve) => { release = resolve; });
    this.heldCommand = {
      started: () => markStarted?.(),
      released,
    };
    this.releaseHeldCommand = () => release?.();
    return {
      started,
      release: () => this.releaseHeldCommand?.(),
    };
  }

  private status() {
    return envelope({
      contract_id: "owner-settings-api-v1",
      member_state: "owner",
      can_read: true,
      can_mutate: true,
      active_formula_version_id: this.activeFormulaVersionId,
      active_risk_policy_id: this.activeRiskPolicyId,
      active_policy_activation_id: this.activePolicyActivationId,
      active_format_status: "manual_only",
      draft_revision_id: this.draftRevisionId,
      draft_revision: this.draftRevision,
      draft_state: this.draftState,
      review_digest: this.reviewDigest,
      activation_ready: this.draftState === "reviewed",
      fields: structuredClone(this.fields),
    });
  }

  private draft() {
    return envelope({
      draft_revision_id: this.draftRevisionId,
      supersedes_draft_revision_id: this.supersedesDraftRevisionId,
      base_activation_id: this.baseActivationId,
      draft_revision: this.draftRevision,
      draft_state: this.draftState,
      fields_sha256: this.fieldsSha256,
      fields: structuredClone(this.fields),
      created_at: "2026-07-20T02:00:00Z",
      review_id: this.reviewId,
      review_digest: this.reviewDigest,
      reviewed_at: this.reviewId === null ? null : "2026-07-21T08:00:00Z",
    });
  }

  private policyVersions() {
    return envelope({
      snapshot_at: "2026-07-21T09:00:00Z",
      items: structuredClone(this.history),
      next_cursor: null,
    });
  }

  private pplCapabilities() {
    return envelope({
      contract_version: "ppl-offer-api-v1",
      feature_status: "active",
      member_state: "owner",
      can_read: true,
      can_mutate: this.decisionCanMutate,
      can_approve_policy: false,
      active_formula_version_id: this.activeFormulaVersionId,
      active_risk_policy_id: this.activeRiskPolicyId,
      active_policy_activation_id: this.activePolicyActivationId,
      initial_format_status: "manual_only",
    });
  }

  private packageCapabilities() {
    return envelope({
      contract_id: "selling-package-api-v1",
      feature_status: "active",
      member_state: "owner",
      can_read: true,
      can_mutate: this.decisionCanMutate,
      ppl_contract_id: "ppl-offer-api-v1",
      active_formula_version_id: this.activeFormulaVersionId,
      active_risk_policy_id: this.activeRiskPolicyId,
      active_policy_activation_id: this.activePolicyActivationId,
      owner_ruling_required: false,
    });
  }

  private async waitForHeldCommand(): Promise<void> {
    const held = this.heldCommand;
    if (held === null) return;
    held.started();
    await held.released;
    this.heldCommand = null;
    this.releaseHeldCommand = null;
  }

  private staleError() {
    return {
      code: "P0001",
      details: JSON.stringify({
        code: "PPL_STALE_HEAD",
        detail: null,
        message_ko: "설정이 변경되었습니다. 다시 읽어 주세요.",
        path: "/expected_head_id",
      }),
      hint: "owner-settings-api-v1",
      message: "PPL_STALE_HEAD",
    };
  }

  private command(body: Record<string, unknown>): Record<string, unknown> {
    const command = body.p_command;
    if (typeof command !== "object" || command === null || Array.isArray(command)) {
      throw new Error("missing synthetic command");
    }
    return command as Record<string, unknown>;
  }

  private async handleRpc(route: Route, name: string, body: Record<string, unknown>): Promise<void> {
    this.calls.push({ name, body: structuredClone(body) });
    if (this.unavailableRpc === name) {
      await fulfillJson(route, { message: "synthetic unavailable" }, 503);
      return;
    }
    if (name === "get_ppl_decision_capabilities") {
      await fulfillJson(route, this.pplCapabilities());
      return;
    }
    if (name === "get_selling_package_capabilities") {
      await fulfillJson(route, this.packageCapabilities());
      return;
    }
    if (name === "get_owner_settings_status") {
      await fulfillJson(route, this.status());
      return;
    }
    if (name === "get_owner_settings_draft") {
      await fulfillJson(route, this.draft());
      return;
    }
    if (name === "list_owner_policy_versions") {
      await fulfillJson(route, this.policyVersions());
      return;
    }
    if (name === "get_owner_settings_command_result") {
      await fulfillJson(route, envelope({ state: "confirmed_absent", response: null }));
      return;
    }

    if (![
      "save_owner_settings_field",
      "review_owner_settings_draft",
      "activate_owner_settings_draft",
      "restore_owner_settings_version",
    ].includes(name)) {
      this.unexpectedTraffic.push(route.request().url());
      await route.abort("blockedbyclient");
      return;
    }

    await this.waitForHeldCommand();
    if (this.failNextOwnerCommandAsStale) {
      this.failNextOwnerCommandAsStale = false;
      await fulfillJson(route, this.staleError(), 400);
      return;
    }

    const command = this.command(body);
    const requestId = command.request_id as string;
    const expectedHeadId = command.expected_head_id as number | null;
    const commandBody = command.body as Record<string, unknown>;

    if (name === "save_owner_settings_field") {
      const priorDraftId = this.draftRevisionId;
      const code = commandBody.field_code as FieldCode;
      const index = this.fields.findIndex((field) => field.code === code);
      if (index < 0) throw new Error("unknown synthetic owner field");
      const state = commandBody.state as "unknown" | "value";
      this.fields[index] = {
        code,
        required_for_activation: true,
        state,
        value: state === "value" ? commandBody.value as string : null,
      };
      this.draftRevisionId += 1;
      this.draftRevision += 1;
      this.supersedesDraftRevisionId = priorDraftId;
      this.draftState = this.fields.every((field) => field.state === "value") ? "complete" : "incomplete";
      this.fieldsSha256 = (this.draftRevision % 16).toString(16).repeat(64);
      this.reviewId = null;
      this.reviewDigest = null;
      await fulfillJson(route, {
        schema_version: 1,
        request_id: requestId,
        replayed: false,
        data: {
          draft_revision_id: this.draftRevisionId,
          supersedes_draft_revision_id: priorDraftId,
          draft_revision: this.draftRevision,
          fields_sha256: this.fieldsSha256,
          draft_state: this.draftState,
        },
        warnings: [],
      });
      return;
    }

    if (name === "review_owner_settings_draft") {
      this.draftState = "reviewed";
      this.reviewId = 108;
      this.reviewDigest = this.fieldsSha256;
      await fulfillJson(route, {
        schema_version: 1,
        request_id: requestId,
        replayed: false,
        data: {
          review_id: this.reviewId,
          draft_revision_id: this.draftRevisionId,
          review_digest: this.reviewDigest,
          reviewed_at: "2026-07-21T08:00:00Z",
        },
        warnings: [],
      });
      return;
    }

    if (name === "activate_owner_settings_draft") {
      const supersedesActivationId = this.activePolicyActivationId;
      this.activeFormulaVersionId = 201;
      this.activeRiskPolicyId = 202;
      this.activePolicyActivationId = 203;
      this.history = [{
        policy_activation_id: 203,
        formula_version_id: 201,
        risk_policy_id: 202,
        activated_by: this.actorId,
        activated_at: "2026-07-21T08:30:00Z",
        approval_quorum: "single_owner_v1",
        format_status: "manual_only",
        changed_field_codes: [...FIELD_CODES],
      }, ...this.history];
      await fulfillJson(route, {
        schema_version: 1,
        request_id: requestId,
        replayed: false,
        data: {
          formula_version_id: 201,
          risk_policy_id: 202,
          formula_approval_id: 204,
          risk_policy_approval_id: 205,
          initial_format_ruling_id: 206,
          policy_activation_id: 203,
          supersedes_activation_id: supersedesActivationId,
          approval_quorum: "single_owner_v1",
          format_status: "manual_only",
          activated_at: "2026-07-21T08:30:00Z",
        },
        warnings: [],
      });
      return;
    }

    const priorDraftId = this.draftRevisionId;
    const restoredActivationId = commandBody.policy_activation_id as number;
    this.draftRevisionId += 1;
    this.draftRevision += 1;
    this.supersedesDraftRevisionId = priorDraftId;
    this.baseActivationId = restoredActivationId;
    this.draftState = "complete";
    this.fieldsSha256 = (this.draftRevision % 16).toString(16).repeat(64);
    this.reviewId = null;
    this.reviewDigest = null;
    await fulfillJson(route, {
      schema_version: 1,
      request_id: requestId,
      replayed: false,
      data: {
        draft_revision_id: this.draftRevisionId,
        supersedes_draft_revision_id: priorDraftId,
        base_activation_id: restoredActivationId,
        draft_revision: this.draftRevision,
        fields_sha256: this.fieldsSha256,
        draft_state: "complete",
      },
      warnings: [],
    });
    if (expectedHeadId !== priorDraftId) throw new Error("restore head did not bind the current draft");
  }

  private async handle(route: Route): Promise<void> {
    const request = route.request();
    const url = new URL(request.url());
    if (url.origin === LOOPBACK_ORIGIN) {
      await route.continue();
      return;
    }
    if (url.origin !== SYNTHETIC_BACKEND_ORIGIN) {
      this.unexpectedTraffic.push(request.url());
      await route.abort("blockedbyclient");
      return;
    }
    if (request.method() === "OPTIONS") {
      await route.fulfill({ headers: responseHeaders(), status: 204 });
      return;
    }
    if (url.pathname === "/auth/v1/token") {
      await fulfillJson(route, syntheticSession(this.actorId));
      return;
    }
    if (url.pathname === "/auth/v1/logout") {
      await fulfillJson(route, {});
      return;
    }
    if (url.pathname === "/auth/v1/user") {
      await fulfillJson(route, syntheticSession(this.actorId).user);
      return;
    }
    const rpcPrefix = "/rest/v1/rpc/";
    if (url.pathname.startsWith(rpcPrefix)) {
      await this.handleRpc(route, decodeURIComponent(url.pathname.slice(rpcPrefix.length)), readBody(route));
      return;
    }
    this.unexpectedTraffic.push(request.url());
    await route.abort("blockedbyclient");
  }
}

export default defineConfig({
  expect: { timeout: 5_000 },
  forbidOnly: true,
  fullyParallel: false,
  outputDir: path.join(os.tmpdir(), "evidence-ledger-owner-settings-playwright"),
  reporter: [["line"]],
  retries: 0,
  testDir: "./e2e",
  testMatch: "**/*.spec.ts",
  timeout: 20_000,
  use: {
    actionTimeout: 5_000,
    baseURL: LOOPBACK_ORIGIN,
    browserName: "chromium",
    headless: true,
    launchOptions: { executablePath: installedChromiumExecutable() },
    navigationTimeout: 10_000,
    screenshot: "off",
    serviceWorkers: "block",
    trace: "off",
    video: "off",
    viewport: { height: 900, width: 1_440 },
  },
  webServer: {
    command: "node_modules/.bin/vite preview --host 127.0.0.1 --port 4173 --strictPort",
    reuseExistingServer: false,
    stderr: "pipe",
    stdout: "pipe",
    timeout: 15_000,
    url: LOOPBACK_ORIGIN + "/",
  },
  workers: 1,
});
