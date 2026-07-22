import fs from "node:fs";
import os from "node:os";
import path from "node:path";

import { defineConfig, type Page, type Route } from "@playwright/test";

export function parsePlaywrightLoopbackPort(raw: string | undefined): number {
  if (raw === undefined) return 4173;
  if (!/^[1-9][0-9]{3,4}$/.test(raw)) {
    throw new Error("invalid Playwright loopback port");
  }
  const port = Number(raw);
  if (!Number.isSafeInteger(port) || port < 1024 || port > 65_535) {
    throw new Error("invalid Playwright loopback port");
  }
  return port;
}

const loopbackPort = parsePlaywrightLoopbackPort(
  process.env.EVIDENCE_LEDGER_PLAYWRIGHT_PORT,
);
export const LOOPBACK_ORIGIN = `http://127.0.0.1:${loopbackPort}`;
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

const LOOPBACK_FIXED_PATHS = new Set([
  "/",
  "/index.html",
  "/pwa-assets.json",
]);
let loopbackAssetPaths: ReadonlySet<string> | null = null;
const SYNTHETIC_RPC_OPERATIONS = new Set([
  "get_ppl_decision_capabilities",
  "get_ppl_command_result",
  "get_selling_package_capabilities",
  "get_selling_package_command_result",
  "get_owner_settings_status",
  "get_owner_settings_draft",
  "list_owner_policy_versions",
  "get_owner_settings_command_result",
  "list_selling_products",
  "list_ppl_reference_data",
  "list_ppl_choice_set_cards",
  "list_selling_case_cards",
  "list_hs_offer_cards",
  "get_selling_package_scenario_requirements",
  "get_selling_package_recommendation",
  "get_selling_package_evidence",
  "get_selling_package_revision_history",
  "save_owner_settings_field",
  "review_owner_settings_draft",
  "activate_owner_settings_draft",
  "restore_owner_settings_version",
]);

function allowedLoopbackRequest(method: string, url: URL): boolean {
  if (method !== "GET") return false;
  if (url.pathname === "/sw.js") return /^\?v=[0-9a-f]{64}$/.test(url.search);
  if (url.search !== "") return false;
  if (LOOPBACK_FIXED_PATHS.has(url.pathname)) return true;
  if (loopbackAssetPaths === null) {
    const parsed = JSON.parse(fs.readFileSync(path.resolve(process.cwd(), "dist/pwa-assets.json"), "utf8")) as unknown;
    if (
      typeof parsed !== "object"
      || parsed === null
      || Array.isArray(parsed)
      || !Array.isArray((parsed as { assets?: unknown }).assets)
    ) throw new Error("invalid built PWA asset manifest");
    const assets = (parsed as { assets: unknown[] }).assets;
    if (
      assets.length === 0
      || assets.some((asset) => typeof asset !== "string" || !asset.startsWith("/") || asset.includes("?") || asset.includes("#"))
      || new Set(assets).size !== assets.length
    ) throw new Error("invalid built PWA asset manifest");
    loopbackAssetPaths = new Set(assets as string[]);
  }
  return loopbackAssetPaths.has(url.pathname);
}

function allowedSyntheticPath(url: URL): boolean {
  if (url.pathname === "/auth/v1/token") return url.search === "?grant_type=password";
  if (url.pathname === "/auth/v1/logout") return url.search === "" || url.search === "?scope=local";
  if (url.pathname === "/auth/v1/user") return url.search === "";
  const rpcPrefix = "/rest/v1/rpc/";
  if (!url.pathname.startsWith(rpcPrefix) || url.search !== "") return false;
  try {
    return SYNTHETIC_RPC_OPERATIONS.has(decodeURIComponent(url.pathname.slice(rpcPrefix.length)));
  } catch {
    return false;
  }
}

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

const SYNTHETIC_DECISION_TIME = "2030-01-01T00:00:00Z";
const SYNTHETIC_CASE = {
  selling_case_id: 21,
  selling_case_revision_id: 22,
  case_key: "synthetic-case",
  product_id: 11,
  product_name_ko: "합성 상품 11",
  title: "합성 판매 판단",
  sale_price: "100000",
  unit_or_set_cost: "50000",
  available_units: 10,
  promotion_description: "합성 프로모션",
  other_constraints: "합성 제약",
  decision_deadline: SYNTHETIC_DECISION_TIME,
  source_ref: "합성 출처",
  confirmation_reason: "합성 확인",
  revision_reason: "합성 최초 기록",
  latest_link_set_id: 71,
  latest_scenario_set_id: 72,
  latest_evaluation_batch_id: 81,
  created_at: SYNTHETIC_DECISION_TIME,
};
const SYNTHETIC_HS_OFFER = {
  hs_offer_id: 31,
  hs_offer_revision_id: 32,
  selling_case_id: 21,
  offer_key: "synthetic-hs",
  channel_id: 33,
  proposed_start: "2030-01-02T10:00:00Z",
  proposed_end: "2030-01-02T11:00:00Z",
  quote_expiry: "2030-01-01",
  commission_model: "정률",
  commission_rate: "20",
  fixed_fee: "1000",
  per_settled_unit_fee: null,
  settlement_days: 30,
  returns_terms: "합성 반품",
  cancellation_terms: "합성 취소",
  make_good_terms: "합성 보상",
  inventory_terms: "합성 재고",
  exclusivity_terms: null,
  other_terms: null,
  state: "confirmed",
  source_document_sha256: null,
  source_ref: "합성 홈쇼핑 출처",
  confirmation_reason: "합성 홈쇼핑 확인",
  revision_reason: "합성 최초 기록",
  created_at: SYNTHETIC_DECISION_TIME,
};
const SYNTHETIC_PACKAGE_ITEMS = [{
  package_evaluation_id: 101,
  rank: 1,
  hs_offer_revision_id: 32,
  ppl_offer_revision_id: null,
  ppl_mode: "no_ppl",
  hs_channel_id: 33,
  hs_start: "2030-01-02T10:00:00Z",
  hs_end: "2030-01-02T11:00:00Z",
  ppl_channel_id: null,
  ppl_program_id: null,
  ppl_start: null,
  ppl_end: null,
  ppl_timing_hours: null,
  hs_commission_amount: "200",
  hs_fixed_fee: "1000",
  ppl_all_in_cost: "0",
  total_committed_cost: "1000",
  downside_contribution: "2200",
  base_contribution: "2500",
  upside_contribution: "2800",
  downside_profit: "1200",
  base_profit: "1500",
  upside_profit: "1800",
  required_contribution_to_break_even: "1000",
  scenario_based_quote_ceiling: "2000",
  manual_policy_action: "BUY",
  reason_codes: ["no_ppl_baseline"],
  missing_fields: [],
  evidence_grade: "owner_confirmed",
  tie_break: { action_precedence: 1, base_profit: "1500", downside_profit: "1200", total_committed_cost: "1000", hs_start: "2030-01-02T10:00:00Z", hs_offer_revision_id: 32, ppl_offer_revision_id_or_zero: 0 },
}, {
  package_evaluation_id: 102,
  rank: 2,
  hs_offer_revision_id: 32,
  ppl_offer_revision_id: 42,
  ppl_mode: "ppl",
  hs_channel_id: 33,
  hs_start: "2030-01-02T10:00:00Z",
  hs_end: "2030-01-02T11:00:00Z",
  ppl_channel_id: 51,
  ppl_program_id: 61,
  ppl_start: "2030-01-01T10:00:00Z",
  ppl_end: "2030-01-01T10:01:00Z",
  ppl_timing_hours: "24",
  hs_commission_amount: "200",
  hs_fixed_fee: "1000",
  ppl_all_in_cost: "5000",
  total_committed_cost: "6000",
  downside_contribution: "6900",
  base_contribution: "7400",
  upside_contribution: "8000",
  downside_profit: "900",
  base_profit: "1400",
  upside_profit: "2000",
  required_contribution_to_break_even: "1100",
  scenario_based_quote_ceiling: "1900",
  manual_policy_action: "TEST",
  reason_codes: [],
  missing_fields: [],
  evidence_grade: "verified_source",
  tie_break: { action_precedence: 3, base_profit: "1400", downside_profit: "900", total_committed_cost: "6000", hs_start: "2030-01-02T10:00:00Z", hs_offer_revision_id: 32, ppl_offer_revision_id_or_zero: 42 },
}];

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
  malformedNextOwnerCommand = false;
  transportFailureRpc: string | null = null;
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

  private async blockUnexpected(route: Route): Promise<void> {
    const request = route.request();
    this.unexpectedTraffic.push(`${request.method()} ${request.url()}`);
    await route.abort("blockedbyclient");
  }

  private async handleRpc(route: Route, name: string, body: Record<string, unknown>): Promise<void> {
    this.calls.push({ name, body: structuredClone(body) });
    if (this.transportFailureRpc === name) {
      this.transportFailureRpc = null;
      await route.abort("failed");
      return;
    }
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
    const request = typeof body.p_request === "object" && body.p_request !== null && !Array.isArray(body.p_request)
      ? body.p_request as Record<string, unknown>
      : {};
    if (name === "list_selling_products") {
      const after = request.after;
      const items = after === null
        ? Array.from({ length: 20 }, (_value, index) => ({ product_id: index + 1, name_ko: `합성 상품 ${index + 1}`, created_at: SYNTHETIC_DECISION_TIME }))
        : [{ product_id: 21, name_ko: "합성 상품 21", created_at: SYNTHETIC_DECISION_TIME }];
      await fulfillJson(route, envelope({ snapshot_at: SYNTHETIC_DECISION_TIME, items, next_cursor: after === null ? "synthetic-products-page-2" : null }));
      return;
    }
    if (name === "list_ppl_reference_data") {
      const kind = request.kind;
      const items = kind === "channel" ? [
        { id: 33, revision_id: null, key: "synthetic-hs", label_ko: "합성 홈쇼핑 채널", channel_id: null, product_id: null, slot_at: null, commission_model: null },
        { id: 51, revision_id: null, key: "synthetic-ppl", label_ko: "합성 PPL 채널", channel_id: null, product_id: null, slot_at: null, commission_model: null },
      ] : kind === "vendor" ? [
        { id: 41, revision_id: 43, key: "synthetic-vendor", label_ko: "합성 공급사", channel_id: null, product_id: null, slot_at: null, commission_model: null },
      ] : kind === "tv_show" ? [
        { id: 61, revision_id: null, key: null, label_ko: "합성 프로그램", channel_id: 51, product_id: null, slot_at: null, commission_model: null },
      ] : [];
      await fulfillJson(route, envelope({ kind, snapshot_at: SYNTHETIC_DECISION_TIME, items, next_cursor: null }));
      return;
    }
    if (name === "list_ppl_choice_set_cards") {
      await fulfillJson(route, envelope({
        snapshot_at: SYNTHETIC_DECISION_TIME,
        items: [{ choice_set_id: 41, choice_set_revision_id: 43, choice_set_key: "synthetic-choice", title: "합성 PPL 선택", vendor_id: 41, vendor_revision_id: 43, vendor_name_ko: "합성 공급사", product_id: 11, product_name_ko: "합성 상품 11", objective: "direct_sales", lifecycle_status: "opened", option_count: 1, latest_batch_id: 81, latest_manual_policy_action: "TEST", latest_owner_action: null, decision_deadline: SYNTHETIC_DECISION_TIME, created_at: SYNTHETIC_DECISION_TIME }],
        next_cursor: null,
      }));
      return;
    }
    if (name === "list_selling_case_cards") {
      await fulfillJson(route, envelope({ snapshot_at: SYNTHETIC_DECISION_TIME, items: [SYNTHETIC_CASE], next_cursor: null }));
      return;
    }
    if (name === "list_hs_offer_cards") {
      await fulfillJson(route, envelope({ selling_case_id: 21, selling_case_revision_id: 22, snapshot_at: SYNTHETIC_DECISION_TIME, items: [SYNTHETIC_HS_OFFER], next_cursor: null }));
      return;
    }
    if (name === "get_selling_package_scenario_requirements") {
      await fulfillJson(route, envelope({
        feature_status: "active",
        formula_version_id: 91,
        risk_policy_id: 92,
        policy_activation_id: 93,
        snapshot_at: SYNTHETIC_DECISION_TIME,
        items: [
          { candidate_ref: "synthetic-no-ppl", hs_offer_revision_id: 32, ppl_offer_revision_id: null, ppl_mode: "no_ppl", rules: [{ formula_rule_id: 91, metric_code: "sales", unit_code: "krw", input_allowed: true, blocked_reason_code: null }] },
          { candidate_ref: "synthetic-ppl", hs_offer_revision_id: 32, ppl_offer_revision_id: 42, ppl_mode: "ppl", rules: [{ formula_rule_id: 91, metric_code: "sales", unit_code: "krw", input_allowed: true, blocked_reason_code: null }] },
        ],
        next_cursor: null,
      }));
      return;
    }
    if (name === "get_selling_package_recommendation") {
      await fulfillJson(route, envelope({
        evaluation_batch_id: 81,
        selling_case_id: 21,
        selling_case_revision_id: 22,
        formula_version_id: 91,
        risk_policy_id: 92,
        policy_activation_id: 93,
        decision_cutoff_at: SYNTHETIC_DECISION_TIME,
        snapshot_at: "2030-01-01T00:00:01Z",
        snapshot_sha256: "a".repeat(64),
        snapshot_hash_contract: "pg-jsonb-text-v1",
        stale: false,
        winner: { package_evaluation_id: 101, rank: 1, hs_offer_revision_id: 32, ppl_offer_revision_id: null, ppl_mode: "no_ppl", manual_policy_action: "BUY" },
        items: SYNTHETIC_PACKAGE_ITEMS,
        next_cursor: null,
      }));
      return;
    }
    if (name === "get_selling_package_evidence") {
      const section = request.section;
      const items = section === "ranking" ? [{ evidence_item_id: 111, fact_key: "synthetic_fact", display_value: "합성 근거", entity_kind: "selling_case", entity_id: 21, revision_id: 22, source_ref: "합성 출처", evidence_id: 211, disposition: "included", reason_code: null, cutoff_at: SYNTHETIC_DECISION_TIME, evidence_grade: "owner_confirmed" }] : [];
      await fulfillJson(route, envelope({ evaluation_batch_id: 81, package_evaluation_id: null, section, snapshot_at: "2030-01-01T00:00:01Z", items, next_cursor: null }));
      return;
    }
    if (name === "get_selling_package_revision_history") {
      await fulfillJson(route, envelope({ selling_case_id: 21, kind: request.kind, snapshot_at: SYNTHETIC_DECISION_TIME, items: [], next_cursor: null }));
      return;
    }
    if (name === "get_selling_package_command_result" || name === "get_ppl_command_result") {
      await fulfillJson(route, envelope({ state: "confirmed_absent", response: null }));
      return;
    }

    if (![
      "save_owner_settings_field",
      "review_owner_settings_draft",
      "activate_owner_settings_draft",
      "restore_owner_settings_version",
    ].includes(name)) {
      await this.blockUnexpected(route);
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

    if (this.malformedNextOwnerCommand) {
      this.malformedNextOwnerCommand = false;
      await fulfillJson(route, {
        schema_version: 1,
        request_id: SECOND_SYNTHETIC_ACTOR_ID,
        replayed: false,
        data: { draft_revision_id: this.draftRevisionId, supersedes_draft_revision_id: null, draft_revision: this.draftRevision, fields_sha256: this.fieldsSha256, draft_state: this.draftState },
        warnings: [],
      });
      return;
    }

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
      if (allowedLoopbackRequest(request.method(), url)) {
        await route.continue();
      } else {
        await this.blockUnexpected(route);
      }
      return;
    }
    if (url.origin !== SYNTHETIC_BACKEND_ORIGIN) {
      await this.blockUnexpected(route);
      return;
    }
    if (!allowedSyntheticPath(url)) {
      await this.blockUnexpected(route);
      return;
    }
    if (request.method() === "OPTIONS") {
      await route.fulfill({ headers: responseHeaders(), status: 204 });
      return;
    }
    if (url.pathname === "/auth/v1/token") {
      if (request.method() !== "POST") return this.blockUnexpected(route);
      await fulfillJson(route, syntheticSession(this.actorId));
      return;
    }
    if (url.pathname === "/auth/v1/logout") {
      if (request.method() !== "POST") return this.blockUnexpected(route);
      await fulfillJson(route, {});
      return;
    }
    if (url.pathname === "/auth/v1/user") {
      if (request.method() !== "GET") return this.blockUnexpected(route);
      await fulfillJson(route, syntheticSession(this.actorId).user);
      return;
    }
    const rpcPrefix = "/rest/v1/rpc/";
    if (url.pathname.startsWith(rpcPrefix)) {
      if (request.method() !== "POST") return this.blockUnexpected(route);
      await this.handleRpc(route, decodeURIComponent(url.pathname.slice(rpcPrefix.length)), readBody(route));
      return;
    }
    await this.blockUnexpected(route);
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
    serviceWorkers: "allow",
    trace: "off",
    video: "off",
    viewport: { height: 900, width: 1_440 },
  },
  webServer: {
    command: `node_modules/.bin/vite preview --mode test --host 127.0.0.1 --port ${loopbackPort} --strictPort`,
    reuseExistingServer: false,
    stderr: "pipe",
    stdout: "pipe",
    timeout: 15_000,
    url: LOOPBACK_ORIGIN + "/",
  },
  workers: 1,
});
