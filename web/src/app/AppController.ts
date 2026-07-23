import { canonicalUuid } from "../domain/primitives";
import { decodeCommandRequest, decodeCommandResponse, decodeSellingPackageCommandRequest, decodeSellingPackageCommandResponse } from "../api/decoders";
import { PplInternalError } from "../api/errors";
import type {
  OwnerPolicyVersionsPage,
  OwnerSettingFieldCode,
  OwnerSettingsCommandOperation,
  OwnerSettingsDraft,
  OwnerSettingsReadEnvelope,
  OwnerSettingsStatus,
} from "../domain/owner-settings-wire";
import { AmbiguousCommandError, type RecoveryState, type RetryOutcome } from "../features/recovery/command-runner";
import type { PendingMetadata } from "../features/recovery/pending-journal";
import { SELLING_WORKFLOW_PPL_OPERATIONS, type SellingWorkflowPplCommandOperation } from "../domain/ppl-wire";
import type { SellingPackageCommandOperation } from "../domain/selling-package-wire";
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
  referenceData?(request: unknown): Promise<unknown>;
  products?(request: unknown): Promise<unknown>;
  choiceSetCards?(request: unknown): Promise<unknown>;
  caseCards?(request: unknown): Promise<unknown>;
  hsOfferCards?(request: unknown): Promise<unknown>;
  commissionRateEstimate?(request: unknown): Promise<unknown>;
  scenarioRequirements?(request: unknown): Promise<unknown>;
  recommendation?(request: unknown): Promise<unknown>;
  evidence?(request: unknown): Promise<unknown>;
  revisionHistory?(request: unknown): Promise<unknown>;
}

interface OwnerSettingsApiPort {
  status(): Promise<OwnerSettingsReadEnvelope<OwnerSettingsStatus>>;
  draft?(request: unknown): Promise<OwnerSettingsReadEnvelope<OwnerSettingsDraft>>;
  policyVersions?(request: unknown): Promise<OwnerSettingsReadEnvelope<OwnerPolicyVersionsPage>>;
}

interface CommandMemoryPort {
  clearMemory(): void;
  pending(actorId: string): PendingMetadata | { readonly invalid: true } | null;
  recover(actorId: string): Promise<RecoveryState>;
  retryConfirmedAbsent(actorId: string): Promise<RetryOutcome>;
  retireConfirmedAbsent(actorId: string, confirmation: string): Promise<void>;
  execute?(
    actorId: string,
    namespace: "owner_settings" | "selling_workflow",
    operation: OwnerSettingsCommandOperation | SellingWorkflowPplCommandOperation | SellingPackageCommandOperation,
    mapCommand: (requestId: string) => unknown,
  ): Promise<unknown>;
}

export interface AppControllerDependencies {
  auth: AuthPort;
  sensitiveState: SensitiveStatePort;
  commandRunner: CommandMemoryPort;
  ppl: CapabilityApi;
  selling: CapabilityApi;
  owner: OwnerSettingsApiPort;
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
  readonly pwaUpdateAvailable: boolean;
}

export interface OwnerSettingsView {
  readonly status: OwnerSettingsStatus;
  readonly draft: OwnerSettingsDraft;
  readonly history: OwnerPolicyVersionsPage;
}

export type OwnerSettingInput =
  | { readonly field_code: OwnerSettingFieldCode; readonly state: "unknown"; readonly value: null }
  | { readonly field_code: OwnerSettingFieldCode; readonly state: "value"; readonly value: string };

interface OwnerActionContext {
  readonly actorId: string;
  readonly generation: number;
}

export interface SellingWorkspaceSources {
  readonly products: unknown;
  readonly channels: unknown;
  readonly vendors: unknown;
  readonly programs: unknown;
  readonly choiceSets: unknown;
  readonly cases: unknown;
  readonly hsOffers: unknown | null;
  readonly scenarioRequirements: unknown | null;
  readonly recommendation: unknown | null;
  readonly evidence: readonly unknown[];
  readonly history: readonly unknown[];
  readonly selectedSellingCaseId?: number;
  readonly selectedSellingCaseRevisionId?: number;
}

export type SellingWorkspacePageSurface = "products" | "channels" | "vendors" | "programs" | "choice_sets" | "cases" | "hs_offers" | "scenario_requirements" | "recommendation" |
  "evidence_input_bindings" | "evidence_hs_terms" | "evidence_ppl_terms" | "evidence_constraints" | "evidence_scenarios" | "evidence_historical_shadow" | "evidence_calculation" | "evidence_ranking" |
  "history_selling_case" | "history_hs_offer" | "history_candidate_links" | "history_scenario" | "history_evaluation" | "history_owner_decision";
type EvidencePageSurface = Extract<SellingWorkspacePageSurface, `evidence_${string}`>;
type HistoryPageSurface = Extract<SellingWorkspacePageSurface, `history_${string}`>;
function isEvidencePageSurface(surface: SellingWorkspacePageSurface): surface is EvidencePageSurface { return surface.startsWith("evidence_"); }

const SIGNED_OUT: AppSnapshot = {
  phase: "signed_out",
  actorId: null,
  canMutateDecision: false,
  canMutateOwnerSettings: false,
  message: null,
  pending: null,
  recovery: null,
  loginBusy: false,
  pwaUpdateAvailable: false,
};

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isTransportUnavailableCommandError(error: unknown): boolean {
  return error instanceof AmbiguousCommandError
    && (error as AmbiguousCommandError & { readonly transportUnavailable?: unknown }).transportUnavailable === true;
}

function envelopeData(value: unknown): Record<string, unknown> {
  if (!isRecord(value) || value.schema_version !== 1 || !isRecord(value.data) || !Array.isArray(value.warnings)) throw new Error("invalid capability");
  return value.data;
}

function actorFrom(session: AuthSession): string {
  return canonicalUuid(session.user.id);
}

function assertSellingPageBinding(surface: SellingWorkspacePageSurface, value: unknown, binding: { readonly sellingCaseId: number | null; readonly sellingCaseRevisionId: number | null; readonly evaluationBatchId: number | null }): void {
  const data = envelopeData(value);
  if (surface === "channels" || surface === "vendors" || surface === "programs") {
    const expected = surface === "channels" ? "channel" : surface === "vendors" ? "vendor" : "tv_show";
    if (data.kind !== expected) throw new Error("판매 판단 응답을 표시할 수 없습니다");
  } else if (surface === "hs_offers") {
    if (data.selling_case_id !== binding.sellingCaseId || data.selling_case_revision_id !== binding.sellingCaseRevisionId) throw new Error("판매 판단 응답을 표시할 수 없습니다");
  } else if (surface === "recommendation") {
    if (data.evaluation_batch_id !== binding.evaluationBatchId || data.selling_case_id !== binding.sellingCaseId || data.selling_case_revision_id !== binding.sellingCaseRevisionId) throw new Error("판매 판단 응답을 표시할 수 없습니다");
  } else if (isEvidencePageSurface(surface)) {
    const sections = { evidence_input_bindings: "input_bindings", evidence_hs_terms: "hs_terms", evidence_ppl_terms: "ppl_terms", evidence_constraints: "constraints", evidence_scenarios: "scenarios", evidence_historical_shadow: "historical_shadow", evidence_calculation: "calculation", evidence_ranking: "ranking" } as const;
    if (data.evaluation_batch_id !== binding.evaluationBatchId || data.package_evaluation_id !== null || data.section !== sections[surface]) throw new Error("판매 판단 응답을 표시할 수 없습니다");
  } else if (surface.startsWith("history_")) {
    const kinds: Record<HistoryPageSurface, "selling_case" | "hs_offer" | "candidate_links" | "scenario" | "evaluation" | "owner_decision"> = { history_selling_case: "selling_case", history_hs_offer: "hs_offer", history_candidate_links: "candidate_links", history_scenario: "scenario", history_evaluation: "evaluation", history_owner_decision: "owner_decision" };
    if (data.selling_case_id !== binding.sellingCaseId || data.kind !== kinds[surface as HistoryPageSurface]) throw new Error("판매 판단 응답을 표시할 수 없습니다");
  }
}

function mergeCaseInventory(current: unknown, next: unknown, after: string): unknown {
  const currentData = envelopeData(current);
  const nextData = envelopeData(next);
  if (!Array.isArray(currentData.items) || !Array.isArray(nextData.items) || currentData.snapshot_at !== nextData.snapshot_at || currentData.next_cursor !== after) throw new Error("판매 판단 응답을 표시할 수 없습니다");
  const identity = (item: unknown): string => {
    if (!isRecord(item) || typeof item.selling_case_id !== "number" || typeof item.selling_case_revision_id !== "number") throw new Error("판매 판단 응답을 표시할 수 없습니다");
    return `${item.selling_case_id}:${item.selling_case_revision_id}`;
  };
  const seen = new Set<string>();
  for (const item of currentData.items) {
    const key = identity(item);
    if (seen.has(key)) throw new Error("판매 판단 응답을 표시할 수 없습니다");
    seen.add(key);
  }
  const additions: unknown[] = [];
  for (const item of nextData.items) {
    const key = identity(item);
    if (seen.has(key)) throw new Error("판매 판단 응답을 표시할 수 없습니다");
    seen.add(key);
    additions.push(item);
  }
  const currentRecord = current as { readonly schema_version: 1; readonly warnings: readonly unknown[] };
  const nextRecord = next as { readonly warnings: readonly unknown[] };
  return { schema_version: 1, data: { ...currentData, items: [...currentData.items, ...additions], next_cursor: nextData.next_cursor }, warnings: [...currentRecord.warnings, ...nextRecord.warnings] };
}

export class AppController {
  private snapshot: AppSnapshot = SIGNED_OUT;
  private readonly listeners = new Set<() => void>();
  private subscription: { unsubscribe(): void } | null = null;
  private generation = 0;
  private authEpoch = 0;
  private logoutFence = false;
  private bootstrap: { readonly epoch: number; readonly promise: Promise<void> } | null = null;
  private sellingBinding: { readonly actorId: string; readonly generation: number; readonly sellingCaseId: number | null; readonly sellingCaseRevisionId: number | null; readonly evaluationBatchId: number | null } | null = null;
  private sellingBaseSources: SellingWorkspaceSources | null = null;
  private sellingSelectionEpoch = 0;
  private inFlightCommands = 0;
  private pwaUpdateAvailable = false;

  constructor(private readonly dependencies: AppControllerDependencies) {}

  getSnapshot = (): AppSnapshot => this.snapshot;

  subscribe = (listener: () => void): (() => void) => {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  };

  isCommandInFlight = (): boolean => this.inFlightCommands > 0;

  offerPwaUpdate = (): void => {
    this.pwaUpdateAvailable = true;
    this.publish({ ...this.snapshot, pwaUpdateAvailable: true });
  };

  private publish(snapshot: AppSnapshot) {
    this.snapshot = this.pwaUpdateAvailable
      ? { ...snapshot, pwaUpdateAvailable: true }
      : snapshot;
    for (const listener of this.listeners) listener();
  }

  private async readWithTransportBoundary<T>(context: OwnerActionContext, read: () => Promise<T>): Promise<T> {
    try {
      return await read();
    } catch (error: unknown) {
      if (error instanceof PplInternalError &&
          context.generation === this.generation &&
          context.actorId === this.snapshot.actorId) {
        this.handleTransportLoss();
      }
      throw error;
    }
  }

  private async trackCommand<T>(command: () => Promise<T>): Promise<T> {
    this.inFlightCommands += 1;
    try {
      return await command();
    } finally {
      this.inFlightCommands -= 1;
    }
  }

  private beginTransition(clearCommandMemory: boolean) {
    this.generation += 1;
    this.sellingSelectionEpoch += 1;
    this.sellingBinding = null;
    this.sellingBaseSources = null;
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
      const [pplEnvelope, sellingEnvelope, ownerEnvelope] = await this.readWithTransportBoundary(
        { actorId, generation },
        () => Promise.all([
          this.dependencies.ppl.capabilities(),
          this.dependencies.selling.capabilities(),
          this.dependencies.owner.status(),
        ]),
      );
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
          this.publish({ phase: "recovery", actorId, canMutateDecision: false, canMutateOwnerSettings: false, message: "보류 명령을 먼저 확인해 주세요", pending, recovery: { kind: "invalid_journal" }, loginBusy: false, pwaUpdateAvailable: false });
          return;
        }
        this.publish({ phase: "recovery", actorId, canMutateDecision: false, canMutateOwnerSettings: false, message: "보류 명령을 먼저 확인해 주세요", pending, recovery: { kind: "checking", pending }, loginBusy: false, pwaUpdateAvailable: false });
        let recovery: RecoveryState;
        try {
          recovery = await this.dependencies.commandRunner.recover(actorId);
        } catch (error: unknown) {
          if (error instanceof PplInternalError) {
            this.handleTransportLoss();
            return;
          }
          recovery = { kind: "unresolved", pending };
        }
        if (authEpoch !== this.authEpoch || generation !== this.generation) return;
        if (recovery.kind === "clear") {
          const readOnly = !canMutateDecision && !canMutateOwnerSettings;
          this.publish({ phase: "ready", actorId, canMutateDecision, canMutateOwnerSettings, message: readOnly ? "현재 상태에서는 읽기만 가능합니다" : null, pending: null, recovery: null, loginBusy: false, pwaUpdateAvailable: false });
          return;
        }
        this.publish({ phase: "recovery", actorId, canMutateDecision: false, canMutateOwnerSettings: false, message: "보류 명령을 먼저 확인해 주세요", pending, recovery, loginBusy: false, pwaUpdateAvailable: false });
        return;
      }
      const readOnly = !canMutateDecision && !canMutateOwnerSettings;
      this.publish({ phase: "ready", actorId, canMutateDecision, canMutateOwnerSettings, message: readOnly ? "현재 상태에서는 읽기만 가능합니다" : null, pending: null, recovery: null, loginBusy: false, pwaUpdateAvailable: false });
    } catch {
      if (authEpoch !== this.authEpoch || generation !== this.generation) return;
      this.publish({ phase: "unavailable", actorId, canMutateDecision: false, canMutateOwnerSettings: false, message: "현재 기능을 사용할 수 없습니다", pending, recovery: null, loginBusy: false, pwaUpdateAvailable: false });
    }
  }

  private ownerContext(mutation: boolean): OwnerActionContext {
    const current = this.snapshot;
    if (current.phase !== "ready" || current.actorId === null) {
      throw new Error("소유자 설정을 사용할 수 없습니다");
    }
    if (mutation && !current.canMutateOwnerSettings) {
      throw new Error("소유자 설정을 변경할 수 없습니다");
    }
    return { actorId: current.actorId, generation: this.generation };
  }

  private assertOwnerContext(context: OwnerActionContext): void {
    const current = this.snapshot;
    if (current.phase !== "ready" || current.actorId !== context.actorId || this.generation !== context.generation) {
      throw new Error("소유자 설정을 사용할 수 없습니다");
    }
  }

  private async readOwnerSettings(context: OwnerActionContext): Promise<OwnerSettingsView> {
    const draft = this.dependencies.owner.draft;
    const policyVersions = this.dependencies.owner.policyVersions;
    if (draft === undefined || policyVersions === undefined) {
      throw new Error("소유자 설정을 사용할 수 없습니다");
    }
    const statusEnvelope = await this.readWithTransportBoundary(
      context,
      () => this.dependencies.owner.status(),
    );
    this.assertOwnerContext(context);
    const status = statusEnvelope.data;
    if (status.member_state !== "owner" || !status.can_read) {
      throw new Error("소유자 설정을 사용할 수 없습니다");
    }
    const [draftEnvelope, historyEnvelope] = await this.readWithTransportBoundary(
      context,
      () => Promise.all([
        draft.call(this.dependencies.owner, { schema_version: 1, draft_revision_id: status.draft_revision_id }),
        policyVersions.call(this.dependencies.owner, { schema_version: 1, limit: 20, after: null }),
      ]),
    );
    this.assertOwnerContext(context);
    return {
      status,
      draft: draftEnvelope.data,
      history: historyEnvelope.data,
    };
  }

  async loadOwnerSettings(): Promise<OwnerSettingsView> {
    return this.readOwnerSettings(this.ownerContext(false));
  }

  private decisionContext(mutation: boolean): OwnerActionContext {
    const current = this.snapshot;
    if (current.phase !== "ready" || current.actorId === null) throw new Error("판매 판단을 사용할 수 없습니다");
    if (mutation && !current.canMutateDecision) throw new Error("판매 판단을 변경할 수 없습니다");
    return { actorId: current.actorId, generation: this.generation };
  }

  async loadSellingWorkspaceSources(): Promise<SellingWorkspaceSources> {
    const context = this.decisionContext(false);
    const products = this.dependencies.selling.products;
    const referenceData = this.dependencies.ppl.referenceData;
    const choiceSetCards = this.dependencies.ppl.choiceSetCards;
    const caseCards = this.dependencies.selling.caseCards;
    if (products === undefined || referenceData === undefined || choiceSetCards === undefined || caseCards === undefined) throw new Error("판매 판단을 사용할 수 없습니다");
    const [productEnvelope, channelEnvelope, vendorEnvelope, programEnvelope, choiceSetEnvelope, caseEnvelope] = await this.readWithTransportBoundary(
      context,
      () => Promise.all([
        products.call(this.dependencies.selling, { schema_version: 1, query: null, limit: 20, after: null }),
        referenceData.call(this.dependencies.ppl, { schema_version: 1, kind: "channel", filters: { query: null, channel_id: null }, limit: 20, after: null }),
        referenceData.call(this.dependencies.ppl, { schema_version: 1, kind: "vendor", filters: { query: null, channel_id: null }, limit: 20, after: null }),
        referenceData.call(this.dependencies.ppl, { schema_version: 1, kind: "tv_show", filters: { query: null, channel_id: null }, limit: 20, after: null }),
        choiceSetCards.call(this.dependencies.ppl, { schema_version: 1, statuses: null, limit: 20, after: null }),
        caseCards.call(this.dependencies.selling, { schema_version: 1, product_id: null, query: null, limit: 20, after: null }),
      ]),
    );
    this.assertDecisionContext(context);
    const sources = { products: productEnvelope, channels: channelEnvelope, vendors: vendorEnvelope, programs: programEnvelope, choiceSets: choiceSetEnvelope, cases: caseEnvelope, hsOffers: null, scenarioRequirements: null, recommendation: null, evidence: [], history: [] } satisfies SellingWorkspaceSources;
    this.sellingBinding = { ...context, sellingCaseId: null, sellingCaseRevisionId: null, evaluationBatchId: null };
    this.sellingBaseSources = sources;
    return sources;
  }

  async selectSellingCase(sellingCaseId: number, sellingCaseRevisionId: number): Promise<SellingWorkspaceSources> {
    const context = this.decisionContext(false);
    const selectionEpoch = ++this.sellingSelectionEpoch;
    const base = this.sellingBaseSources;
    if (base === null) throw new Error("판매 판단을 사용할 수 없습니다");
    const casesData = envelopeData(base.cases);
    if (!Array.isArray(casesData.items)) throw new Error("판매 판단 응답을 표시할 수 없습니다");
    const currentCase = casesData.items.find((item) => isRecord(item) && item.selling_case_id === sellingCaseId && item.selling_case_revision_id === sellingCaseRevisionId);
    if (!isRecord(currentCase)) throw new Error("판매 판단을 선택할 수 없습니다");
    const latestEvaluationBatchId = currentCase.latest_evaluation_batch_id;
    if (latestEvaluationBatchId !== null && typeof latestEvaluationBatchId !== "number") throw new Error("판매 판단 응답을 표시할 수 없습니다");
    const nextBinding = { ...context, sellingCaseId, sellingCaseRevisionId, evaluationBatchId: latestEvaluationBatchId };
    const hsOfferCards = this.dependencies.selling.hsOfferCards;
    const scenarioRequirements = this.dependencies.selling.scenarioRequirements;
    const revisionHistory = this.dependencies.selling.revisionHistory;
    if (hsOfferCards === undefined || scenarioRequirements === undefined || revisionHistory === undefined) throw new Error("판매 판단을 사용할 수 없습니다");
    const historyKinds = ["selling_case", "hs_offer", "candidate_links", "scenario", "evaluation", "owner_decision"] as const;
    const [hsOfferEnvelope, confirmedHsOfferEnvelope, scenarioEnvelope, ...historyEnvelopes] = await this.readWithTransportBoundary(
      context,
      () => Promise.all([
        hsOfferCards.call(this.dependencies.selling, { schema_version: 1, selling_case_revision_id: sellingCaseRevisionId, state: null, limit: 20, after: null }),
        hsOfferCards.call(this.dependencies.selling, { schema_version: 1, selling_case_revision_id: sellingCaseRevisionId, state: "confirmed", limit: 20, after: null }),
        scenarioRequirements.call(this.dependencies.selling, { schema_version: 1, selling_case_revision_id: sellingCaseRevisionId, limit: 20, after: null }),
        ...historyKinds.map((kind) => revisionHistory.call(this.dependencies.selling, { schema_version: 1, selling_case_id: sellingCaseId, kind, limit: 20, after: null })),
      ]),
    );
    this.assertDecisionContext(context);
    if (selectionEpoch !== this.sellingSelectionEpoch) throw new Error("판매 판단을 선택할 수 없습니다");
    assertSellingPageBinding("hs_offers", hsOfferEnvelope, nextBinding);
    assertSellingPageBinding("hs_offers", confirmedHsOfferEnvelope, nextBinding);
    const confirmedHsData = envelopeData(confirmedHsOfferEnvelope);
    if (!Array.isArray(confirmedHsData.items)) throw new Error("판매 판단 응답을 표시할 수 없습니다");
    const hsRevisionIds = new Set(confirmedHsData.items.map((item) => isRecord(item) && item.state === "confirmed" && typeof item.hs_offer_revision_id === "number" ? item.hs_offer_revision_id : (() => { throw new Error("판매 판단 응답을 표시할 수 없습니다"); })()));
    const scenarioData = envelopeData(scenarioEnvelope);
    if (!Array.isArray(scenarioData.items) || scenarioData.items.some((item) => !isRecord(item) || typeof item.hs_offer_revision_id !== "number" || !hsRevisionIds.has(item.hs_offer_revision_id))) throw new Error("판매 판단 응답을 표시할 수 없습니다");
    historyEnvelopes.forEach((entry, index) => assertSellingPageBinding(`history_${historyKinds[index]}` as HistoryPageSurface, entry, nextBinding));
    if (latestEvaluationBatchId === null) {
      this.sellingBinding = nextBinding;
      return { ...base, selectedSellingCaseId: sellingCaseId, selectedSellingCaseRevisionId: sellingCaseRevisionId, hsOffers: hsOfferEnvelope, scenarioRequirements: scenarioEnvelope, recommendation: null, evidence: [], history: historyEnvelopes };
    }
    const recommendation = this.dependencies.selling.recommendation;
    const evidence = this.dependencies.selling.evidence;
    if (recommendation === undefined || evidence === undefined) throw new Error("판매 판단을 사용할 수 없습니다");
    const evidenceSections = ["input_bindings", "hs_terms", "ppl_terms", "constraints", "scenarios", "historical_shadow", "calculation", "ranking"] as const;
    const [recommendationEnvelope, ...evidenceEnvelopes] = await this.readWithTransportBoundary(
      context,
      () => Promise.all([
        recommendation.call(this.dependencies.selling, { schema_version: 1, evaluation_batch_id: latestEvaluationBatchId, limit: 20, after: null }),
        ...evidenceSections.map((section) => evidence.call(this.dependencies.selling, { schema_version: 1, evaluation_batch_id: latestEvaluationBatchId, package_evaluation_id: null, section, limit: 20, after: null })),
      ]),
    );
    this.assertDecisionContext(context);
    if (selectionEpoch !== this.sellingSelectionEpoch) throw new Error("판매 판단을 선택할 수 없습니다");
    assertSellingPageBinding("recommendation", recommendationEnvelope, nextBinding);
    evidenceEnvelopes.forEach((entry, index) => assertSellingPageBinding(`evidence_${evidenceSections[index]}` as EvidencePageSurface, entry, nextBinding));
    this.sellingBinding = nextBinding;
    return { ...base, selectedSellingCaseId: sellingCaseId, selectedSellingCaseRevisionId: sellingCaseRevisionId, hsOffers: hsOfferEnvelope, scenarioRequirements: scenarioEnvelope, recommendation: recommendationEnvelope, evidence: evidenceEnvelopes, history: historyEnvelopes };
  }

  async loadHsCommissionRateEstimate(productId: number, channelId: number, commissionModel: string): Promise<unknown> {
    const context = this.decisionContext(false);
    const binding = this.sellingBinding;
    const selectionEpoch = this.sellingSelectionEpoch;
    if (binding === null || binding.actorId !== context.actorId || binding.generation !== context.generation || binding.sellingCaseId === null || binding.sellingCaseRevisionId === null) throw new Error("수수료 추정치를 사용할 수 없습니다");
    const base = this.sellingBaseSources;
    const casesData = base === null ? null : envelopeData(base.cases);
    if (casesData === null || !Array.isArray(casesData.items)) throw new Error("수수료 추정치를 사용할 수 없습니다");
    const selected = casesData.items.find((item) => isRecord(item) && item.selling_case_id === binding.sellingCaseId && item.selling_case_revision_id === binding.sellingCaseRevisionId);
    if (!isRecord(selected) || selected.product_id !== productId) throw new Error("수수료 추정치를 사용할 수 없습니다");
    const method = this.dependencies.selling.commissionRateEstimate;
    if (method === undefined) throw new Error("수수료 추정치를 사용할 수 없습니다");
    const result = await this.readWithTransportBoundary(context, () => method.call(this.dependencies.selling, {
      schema_version: 1,
      selling_case_revision_id: binding.sellingCaseRevisionId,
      product_id: productId,
      channel_id: channelId,
      commission_model: commissionModel,
    }));
    this.assertDecisionContext(context);
    if (selectionEpoch !== this.sellingSelectionEpoch || this.sellingBinding !== binding) throw new Error("수수료 추정치를 사용할 수 없습니다");
    return result;
  }

  async loadSellingWorkspacePage(surface: SellingWorkspacePageSurface, after: string): Promise<unknown> {
    const context = this.decisionContext(false);
    const binding = this.sellingBinding;
    const selectionEpoch = this.sellingSelectionEpoch;
    if (binding === null || binding.actorId !== context.actorId || binding.generation !== context.generation) throw new Error("판매 판단을 사용할 수 없습니다");
    let page: Promise<unknown>;
    if (surface === "products") {
      const method = this.dependencies.selling.products;
      if (method === undefined) throw new Error("판매 판단을 사용할 수 없습니다");
      page = method.call(this.dependencies.selling, { schema_version: 1, query: null, limit: 20, after });
    } else if (surface === "channels" || surface === "vendors" || surface === "programs") {
      const method = this.dependencies.ppl.referenceData;
      if (method === undefined) throw new Error("판매 판단을 사용할 수 없습니다");
      const kind = surface === "channels" ? "channel" : surface === "vendors" ? "vendor" : "tv_show";
      page = method.call(this.dependencies.ppl, { schema_version: 1, kind, filters: { query: null, channel_id: null }, limit: 20, after });
    } else if (surface === "choice_sets") {
      const method = this.dependencies.ppl.choiceSetCards;
      if (method === undefined) throw new Error("판매 판단을 사용할 수 없습니다");
      page = method.call(this.dependencies.ppl, { schema_version: 1, statuses: null, limit: 20, after });
    } else if (surface === "cases") {
      const method = this.dependencies.selling.caseCards;
      if (method === undefined) throw new Error("판매 판단을 사용할 수 없습니다");
      page = method.call(this.dependencies.selling, { schema_version: 1, product_id: null, query: null, limit: 20, after });
    } else if (surface === "hs_offers") {
      const method = this.dependencies.selling.hsOfferCards;
      if (method === undefined || binding.sellingCaseRevisionId === null) throw new Error("판매 판단을 사용할 수 없습니다");
      page = method.call(this.dependencies.selling, { schema_version: 1, selling_case_revision_id: binding.sellingCaseRevisionId, state: null, limit: 20, after });
    } else if (surface === "scenario_requirements") {
      const method = this.dependencies.selling.scenarioRequirements;
      if (method === undefined || binding.sellingCaseRevisionId === null) throw new Error("판매 판단을 사용할 수 없습니다");
      page = method.call(this.dependencies.selling, { schema_version: 1, selling_case_revision_id: binding.sellingCaseRevisionId, limit: 20, after });
    } else if (surface === "recommendation") {
      const method = this.dependencies.selling.recommendation;
      if (method === undefined || binding.evaluationBatchId === null) throw new Error("판매 판단을 사용할 수 없습니다");
      page = method.call(this.dependencies.selling, { schema_version: 1, evaluation_batch_id: binding.evaluationBatchId, limit: 20, after });
    } else if (isEvidencePageSurface(surface)) {
      const method = this.dependencies.selling.evidence;
      if (method === undefined || binding.evaluationBatchId === null) throw new Error("판매 판단을 사용할 수 없습니다");
      const sections = { evidence_input_bindings: "input_bindings", evidence_hs_terms: "hs_terms", evidence_ppl_terms: "ppl_terms", evidence_constraints: "constraints", evidence_scenarios: "scenarios", evidence_historical_shadow: "historical_shadow", evidence_calculation: "calculation", evidence_ranking: "ranking" } as const;
      page = method.call(this.dependencies.selling, { schema_version: 1, evaluation_batch_id: binding.evaluationBatchId, package_evaluation_id: null, section: sections[surface], limit: 20, after });
    } else {
      const method = this.dependencies.selling.revisionHistory;
      if (method === undefined || binding.sellingCaseId === null) throw new Error("판매 판단을 사용할 수 없습니다");
      const kinds: Record<HistoryPageSurface, "selling_case" | "hs_offer" | "candidate_links" | "scenario" | "evaluation" | "owner_decision"> = { history_selling_case: "selling_case", history_hs_offer: "hs_offer", history_candidate_links: "candidate_links", history_scenario: "scenario", history_evaluation: "evaluation", history_owner_decision: "owner_decision" };
      page = method.call(this.dependencies.selling, { schema_version: 1, selling_case_id: binding.sellingCaseId, kind: kinds[surface], limit: 20, after });
    }
    const result = await this.readWithTransportBoundary(context, () => page);
    this.assertDecisionContext(context);
    if (selectionEpoch !== this.sellingSelectionEpoch) throw new Error("판매 판단을 사용할 수 없습니다");
    if (this.sellingBinding !== binding) throw new Error("판매 판단을 사용할 수 없습니다");
    assertSellingPageBinding(surface, result, binding);
    if (surface === "cases") {
      const base = this.sellingBaseSources;
      if (base === null) throw new Error("판매 판단을 사용할 수 없습니다");
      this.sellingBaseSources = { ...base, cases: mergeCaseInventory(base.cases, result, after) };
    }
    return result;
  }

  private assertDecisionContext(context: OwnerActionContext): void {
    const current = this.snapshot;
    if (current.phase !== "ready" || current.actorId !== context.actorId || this.generation !== context.generation) throw new Error("판매 판단을 사용할 수 없습니다");
  }

  async executeSellingCommand(operation: SellingWorkflowPplCommandOperation | SellingPackageCommandOperation, mapCommand: (requestId: string) => unknown): Promise<unknown> {
    const context = this.decisionContext(true);
    const execute = this.dependencies.commandRunner.execute;
    if (execute === undefined) throw new Error("판매 판단을 변경할 수 없습니다");
    const validate = (command: unknown) => {
      if ((SELLING_WORKFLOW_PPL_OPERATIONS as readonly string[]).includes(operation)) decodeCommandRequest(operation as SellingWorkflowPplCommandOperation, command);
      else decodeSellingPackageCommandRequest(operation as SellingPackageCommandOperation, command);
    };
    validate(mapCommand("00000000-0000-4000-8000-000000000001"));
    let actualRequestId: string | null = null;
    const validatedMapper = (requestId: string) => {
      if (actualRequestId !== null && actualRequestId !== requestId) throw new Error("판매 판단 명령을 처리할 수 없습니다");
      actualRequestId = requestId;
      const command = mapCommand(requestId);
      validate(command);
      return command;
    };
    let result: unknown;
    try {
      result = await this.trackCommand(() => execute.call(
        this.dependencies.commandRunner,
        context.actorId,
        "selling_workflow",
        operation,
        validatedMapper,
      ));
    } catch (error: unknown) {
      if (isTransportUnavailableCommandError(error)) {
        this.handleTransportLoss();
        throw new Error("판매 판단 명령을 처리할 수 없습니다");
      }
      if (!(error instanceof AmbiguousCommandError)) throw new Error("판매 판단 명령을 처리할 수 없습니다");
      let pending: PendingMetadata | { readonly invalid: true } | null;
      try { pending = this.dependencies.commandRunner.pending(context.actorId); } catch { pending = { invalid: true }; }
      try { this.assertDecisionContext(context); } catch { throw new Error("명령 결과를 확인해 주세요"); }
      if (pending === null || "invalid" in pending) {
        this.publish({ ...this.snapshot, phase: "recovery", canMutateDecision: false, canMutateOwnerSettings: false, message: "보류 명령을 먼저 확인해 주세요", pending: pending ?? { invalid: true }, recovery: { kind: "invalid_journal" } });
      } else {
        this.publish({ ...this.snapshot, phase: "recovery", canMutateDecision: false, canMutateOwnerSettings: false, message: "보류 명령을 먼저 확인해 주세요", pending, recovery: { kind: "checking", pending } });
        let recovery: RecoveryState;
        try { recovery = await this.dependencies.commandRunner.recover(context.actorId); } catch { recovery = { kind: "unresolved", pending }; }
        const current = this.snapshot;
        if (this.generation !== context.generation || current.phase !== "recovery" || current.actorId !== context.actorId || current.pending !== pending) throw new Error("명령 결과를 확인해 주세요");
        if (recovery.kind === "clear") {
          await this.revalidateAfterRecovery(context.actorId);
          throw new Error("명령 결과를 확인해 주세요");
        }
        this.publish({ ...this.snapshot, phase: "recovery", canMutateDecision: false, canMutateOwnerSettings: false, message: "보류 명령을 먼저 확인해 주세요", pending, recovery });
      }
      throw new Error("명령 결과를 확인해 주세요");
    }
    this.assertDecisionContext(context);
    if (actualRequestId === null) throw new Error("판매 판단 명령을 처리할 수 없습니다");
    const decoded = (SELLING_WORKFLOW_PPL_OPERATIONS as readonly string[]).includes(operation)
      ? decodeCommandResponse(operation as SellingWorkflowPplCommandOperation, result)
      : decodeSellingPackageCommandResponse(operation as SellingPackageCommandOperation, result);
    if (decoded.request_id !== actualRequestId) throw new Error("판매 판단 명령을 처리할 수 없습니다");
    return decoded;
  }

  private async executeOwnerCommand(
    context: OwnerActionContext,
    operation: OwnerSettingsCommandOperation,
    mapCommand: (requestId: string, view: OwnerSettingsView) => unknown,
  ): Promise<OwnerSettingsView> {
    const execute = this.dependencies.commandRunner.execute;
    if (execute === undefined) throw new Error("소유자 설정을 변경할 수 없습니다");
    const current = await this.readOwnerSettings(context);
    if (!current.status.can_mutate) throw new Error("소유자 설정을 변경할 수 없습니다");
    try {
      await this.trackCommand(() => execute.call(
        this.dependencies.commandRunner,
        context.actorId,
        "owner_settings",
        operation,
        (requestId) => mapCommand(requestId, current),
      ));
    } catch (error: unknown) {
      if (isTransportUnavailableCommandError(error)) this.handleTransportLoss();
      throw error;
    }
    this.assertOwnerContext(context);
    return this.readOwnerSettings(context);
  }

  async saveOwnerSetting(input: OwnerSettingInput): Promise<OwnerSettingsView> {
    const context = this.ownerContext(true);
    return this.executeOwnerCommand(context, "save_owner_settings_field", (requestId, view) => ({
      schema_version: 1,
      request_id: requestId,
      expected_head_id: view.status.draft_revision_id,
      body: input,
    }));
  }

  async reviewOwnerSettings(reviewReason: string): Promise<OwnerSettingsView> {
    const context = this.ownerContext(true);
    return this.executeOwnerCommand(context, "review_owner_settings_draft", (requestId, view) => {
      const draftRevisionId = view.draft.draft_revision_id;
      const fieldsSha256 = view.draft.fields_sha256;
      if (draftRevisionId === null || fieldsSha256 === null) {
        throw new Error("검토할 설정이 준비되지 않았습니다");
      }
      return {
        schema_version: 1,
        request_id: requestId,
        expected_head_id: draftRevisionId,
        body: {
          draft_revision_id: draftRevisionId,
          fields_sha256: fieldsSha256,
          review_reason: reviewReason,
        },
      };
    });
  }

  async activateOwnerSettings(activationReason: string): Promise<OwnerSettingsView> {
    const context = this.ownerContext(true);
    return this.executeOwnerCommand(context, "activate_owner_settings_draft", (requestId, view) => {
      const draftRevisionId = view.draft.draft_revision_id;
      const reviewId = view.draft.review_id;
      const reviewDigest = view.draft.review_digest;
      if (!view.status.activation_ready || draftRevisionId === null || reviewId === null || reviewDigest === null) {
        throw new Error("활성화할 설정이 준비되지 않았습니다");
      }
      return {
        schema_version: 1,
        request_id: requestId,
        expected_head_id: view.status.active_policy_activation_id,
        body: {
          draft_revision_id: draftRevisionId,
          review_id: reviewId,
          review_digest: reviewDigest,
          activation_reason: activationReason,
        },
      };
    });
  }

  async restoreOwnerSettings(policyActivationId: number, restoreReason: string): Promise<OwnerSettingsView> {
    const context = this.ownerContext(true);
    return this.executeOwnerCommand(context, "restore_owner_settings_version", (requestId, view) => {
      if (!view.history.items.some((item) => item.policy_activation_id === policyActivationId)) {
        throw new Error("복원할 정책을 찾을 수 없습니다");
      }
      return {
        schema_version: 1,
        request_id: requestId,
        expected_head_id: view.status.draft_revision_id,
        body: { policy_activation_id: policyActivationId, restore_reason: restoreReason },
      };
    });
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
    const actorId = current.actorId;
    const actionEpoch = ++this.authEpoch;
    this.publish({ ...current, recovery: { kind: "checking", pending: current.recovery.pending } });
    try {
      await this.trackCommand(() => this.dependencies.commandRunner.retryConfirmedAbsent(actorId));
    } catch (error: unknown) {
      if (actionEpoch !== this.authEpoch) return;
      if (isTransportUnavailableCommandError(error)) {
        this.handleTransportLoss();
        return;
      }
      let stillPending: PendingMetadata | { readonly invalid: true } | null;
      try {
        stillPending = this.dependencies.commandRunner.pending(actorId);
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
    if (actionEpoch === this.authEpoch) await this.revalidateAfterRecovery(actorId);
  }

  async retireRecovery(confirmation: string): Promise<void> {
    const current = this.snapshot;
    if (current.phase !== "recovery" || current.actorId === null || current.recovery?.kind !== "body_lost") return;
    const actorId = current.actorId;
    const actionEpoch = ++this.authEpoch;
    this.publish({ ...current, recovery: { kind: "checking", pending: current.recovery.pending } });
    try {
      await this.trackCommand(() => this.dependencies.commandRunner.retireConfirmedAbsent(actorId, confirmation));
    } catch {
      if (actionEpoch === this.authEpoch) this.publish({ ...current, recovery: { kind: "unresolved", pending: current.recovery.pending } });
      return;
    }
    if (actionEpoch === this.authEpoch) await this.revalidateAfterRecovery(actorId);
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
    this.authEpoch += 1;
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
