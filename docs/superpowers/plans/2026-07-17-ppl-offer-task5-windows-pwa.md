# Product Selling Decision Task 5 — Windows PWA Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> `superpowers:subagent-driven-development`, `superpowers:test-driven-development`,
> `superpowers:requesting-code-review`, and
> `superpowers:verification-before-completion`. Execute 5A, 5B, 5C, and 5D
> sequentially with a fresh implementer and fresh spec/code-quality review for
> each slice. Steps use checkbox (`- [ ]`) syntax for tracking.

**Contracts:** immutable PPL sub-contract `ppl-offer-api-v1`, SHA-256
`1c0f4f58632e14243f373c36abb3a78b08807cdd9dccd54eeb3cc8a16d5503a6`,
plus additive `selling-package-api-v1`, SHA-256
`cc4d6d552ae75afca04fd2a5e2bb2e92b26812192b0668408908af60a1cf086d`.
Backend activation remains separately gated.

**Design:**
`docs/superpowers/specs/2026-07-17-ppl-offer-windows-pwa-design.md` and
`docs/superpowers/specs/2026-07-18-product-first-selling-package-design.md`.

**Status:** The exact dependency lock/local modules and both contract gates are
complete. **Slice 5A may resume only as the narrowed two-adapter synthetic
foundation.** Slices 5B–5D additionally wait for the required backend and
Gate-D dispositions. No slice may claim an active
decision engine before those gates. Task 5 creates a local implementation only.
Hosting, deployment, managed Supabase Auth/project changes, physical Windows
installation, push, and merge require later explicit owner authority.

**Goal:** Build an installable, Korean-first Windows PWA that starts from the
selected product, collects real HS and PPL offers, and renders the backend's
sealed joint HS-plus-PPL/no-PPL recommendation. It recovers ambiguous commands
without persisting their bodies and exposes no business data offline.

**Architecture:** A static React/TypeScript/Vite application uses one
`@supabase/supabase-js` client, a closed namespaced PPL adapter, and a separate
closed selling-package adapter. React owns ephemeral presentation state; the
backend remains authoritative for every calculation, rank, policy action,
budget, break-even, risk, evidence, and owner decision. A manual service worker
caches only a generated static-asset manifest and never handles Supabase traffic
or business responses.

**Tech Stack:** Node.js `>=22.12.0`, React `19.2.7`, TypeScript `7.0.2`, Vite
`8.1.5`, Supabase JS `2.110.7`, Vitest `4.1.10`, Testing Library, and Playwright
`1.61.1` with Chromium.

## Global constraints

- Use synthetic fixtures only. Never load, copy, log, screenshot, or commit real
  owner data, credentials, workbooks, API responses, or amounts.
- Do not modify any path under `ios/`. The existing iOS client stays present,
  unchanged, and frozen for new PPL work.
- Do not add Electron, Tauri, WinUI, a Node application server, SSR, React
  Router, Zod, MSW, Workbox, `vite-plugin-pwa`, ESLint, a coverage provider, an
  analytics SDK, a remote font, or any dependency not pinned below.
- Do not implement a business formula or derive an action, budget, ceiling,
  break-even, scenario result, probability, or risk in JavaScript.
- Do not call `.from(...)` for decision data. Ordinary access is only through
  the literal inventories of the two frozen RPC adapters. The client never
  binds to mutable `slot_pnl` or `ppl_monthly` view shape.
- Store Supabase auth state only through a `sessionStorage` adapter. Never put a
  JWT, business DTO, form draft, command body, evidence item, comparison, or
  history item in Local Storage, IndexedDB, Cache Storage, a URL, or a service
  worker message.
- Local Storage may hold only one actor-scoped unresolved-command metadata
  object with exactly `operation`, `request_id`, and `created_at`.
- An unresolved or malformed journal blocks every decision mutation for that
  actor.
  Reads and recovery remain available.
- Keep all business state memory-only. Logout, signed-out/refresh-failure,
  actor change, `pageshow` restoration, browser offline, or Supabase
  transport-unavailable state clears it synchronously before another route is
  rendered.
- The production service worker caches only same-origin static assets named by
  the Vite-generated asset manifest. It never intercepts a cross-origin request
  or a path containing `/rest/`, `/auth/`, or `/rpc/`.
- Use React text nodes only. `dangerouslySetInnerHTML` is forbidden.
- No deployment, host selection, managed project mutation, user provisioning,
  provider work, push, or merge belongs to Task 5.
- Each slice ends in one reviewed local commit. A finding returns to the same
  slice and amends that commit; do not append a repair commit.

## Frozen PPL sub-contract

The production adapter exports these exact read names and no others:

```text
get_ppl_decision_capabilities
get_ppl_command_result
list_ppl_reference_data
get_ppl_scenario_requirements
list_ppl_choice_set_cards
get_ppl_offer_comparison
get_ppl_offer_evidence
get_ppl_revision_history
```

It exports these exact ordinary command names and no others:

```text
create_ppl_vendor
revise_ppl_vendor
create_ppl_choice_set
revise_ppl_choice_set
record_ppl_offer_revision
record_ppl_manual_scenarios
seal_ppl_offer_evaluation
record_ppl_owner_decision
```

The PWA must not call the seven operations-only commands
`create_ppl_formula_version`, `approve_ppl_formula_version`,
`create_ppl_risk_policy`, `approve_ppl_risk_policy`,
`activate_ppl_policy_pair`, `record_ppl_initial_format_ruling`, or
`approve_ppl_offer_import`. Recovery accepts only the same eight ordinary
command operation strings.

The product-first feature receives a narrower facade. It may issue only
`create_ppl_vendor`, `revise_ppl_vendor`, `create_ppl_choice_set`,
`revise_ppl_choice_set`, and `record_ppl_offer_revision` through the PPL
adapter; package scenarios, sealing, and owner intent use the selling-package
adapter. The booking-capable frozen `record_ppl_owner_decision` command has no
product-workflow caller, cannot enter its recovery journal, and requires a
separate explicitly authorized booking surface if ever exposed.

`get_ppl_decision_capabilities` is invoked with no argument object. Each other
read is invoked with exactly `{ p_request: request }`; each command is invoked
with exactly `{ p_command: command }`.

## Additive selling-package contract

`docs/domain/selling-package-api-v1.md` owns the separate nine-read and
seven-command literal inventory for product, real HS offers, package scenarios,
joint sealing, recommendation, evidence, history, and owner decision. It is not
folded into or allowed to mutate the PPL contract. Its adapter is
`web/src/api/selling-package-api.ts`; source checks enforce both adapters
locally and reject every dynamic or third call site.

## Exact dependency and script manifest

Slice 5A creates `web/package.json` with this complete content, then generates
and commits `web/package-lock.json`. Versions have no `^` or `~` ranges.

```json
{
  "name": "evidence-ledger-selling-package-web",
  "version": "0.1.0",
  "private": true,
  "type": "module",
  "engines": {
    "node": ">=22.12.0"
  },
  "scripts": {
    "dev": "vite --host localhost",
    "typecheck": "tsc -b --pretty false",
    "test": "vitest run",
    "test:watch": "vitest",
    "check:dist": "node scripts/check-pwa-dist.mjs",
    "build": "npm run typecheck && vite build && npm run check:dist",
    "build:ci": "npm run typecheck && vite build --mode test && npm run check:dist",
    "preview": "vite preview --host localhost --port 4173 --strictPort",
    "test:e2e": "npm run build:ci && playwright test",
    "test:all": "npm run test && npm run test:e2e"
  },
  "dependencies": {
    "@supabase/supabase-js": "2.110.7",
    "react": "19.2.7",
    "react-dom": "19.2.7"
  },
  "devDependencies": {
    "@playwright/test": "1.61.1",
    "@testing-library/dom": "10.4.1",
    "@testing-library/jest-dom": "6.9.1",
    "@testing-library/react": "16.3.2",
    "@testing-library/user-event": "14.6.1",
    "@types/node": "26.1.1",
    "@types/react": "19.2.17",
    "@types/react-dom": "19.2.3",
    "@vitejs/plugin-react": "6.0.3",
    "jsdom": "29.1.1",
    "typescript": "7.0.2",
    "vite": "8.1.5",
    "vitest": "4.1.10"
  }
}
```

The only tracked test environment is `web/.env.test`:

```dotenv
VITE_SUPABASE_URL=https://synthetic.supabase.co
VITE_SUPABASE_PUBLISHABLE_KEY=sb_publishable_synthetic_selling_package_tests
```

Normal development uses ignored `web/.env.local`. Do not create or inspect it
in a test or commit. Production environment selection is part of the later
activation task.

## File structure and interfaces

| Path | Responsibility |
|---|---|
| `web/src/domain/primitives.ts` | Branded positive safe IDs, UUIDs, UTC timestamps, dates, SHA-256, canonical decimals, KRW strings |
| `web/src/domain/ppl-wire.ts` | Exact DTOs for the 8 reads and 8 ordinary commands only; API §§5.5/5.7 operations are excluded |
| `web/src/domain/selling-package-wire.ts` | Exact DTOs for the 9 selling-package reads and 7 commands |
| `web/src/api/strict.ts` | Recursive own-key, scalar, array, and cross-field validators; throws only redacted `WireContractError` |
| `web/src/api/decoders.ts` | One strict decoder per read and command response, including operation-indexed recovery |
| `web/src/api/ppl-api.ts` | Literal eight-read/eight-command RPC adapter; no table access |
| `web/src/api/selling-package-api.ts` | Literal nine-read/seven-command selling-package adapter; no table access |
| `web/src/config/env.ts` | HTTPS/local-dev URL validation and publishable-key-only validation |
| `web/src/app/` | Session transition, capability, online, mutation-lock, and route shell |
| `web/src/features/auth/` | Email/password login and explicit logout; no signup/anonymous UI |
| `web/src/features/recovery/` | Actor-scoped metadata journal, in-memory envelope, recovery state machine |
| `web/src/features/selling-decision/` | Product-first drafts, HS/PPL offers, recommendation, evidence, and owner-decision UI |
| `web/src/components/` | Accessible controls without domain authority |
| `web/src/pwa/` | Registration, update gate, online/offline transition |
| `web/src/test/` | Synthetic factories and test-only fake RPC boundary |
| `web/build/pwa-assets.ts` | Vite `generateBundle` plugin producing deterministic static asset manifest |
| `web/public/sw.js` | Hand-written static-only service worker |
| `web/scripts/check-pwa-dist.mjs` | Built-artifact, CSP, manifest, cache-list, secret, and source-map checks |

The transport boundary is fixed as:

```ts
export type PplReadRpcName =
  | "get_ppl_decision_capabilities"
  | "get_ppl_command_result"
  | "list_ppl_reference_data"
  | "get_ppl_scenario_requirements"
  | "list_ppl_choice_set_cards"
  | "get_ppl_offer_comparison"
  | "get_ppl_offer_evidence"
  | "get_ppl_revision_history";

export type PplCommandOperation =
  | "create_ppl_vendor"
  | "revise_ppl_vendor"
  | "create_ppl_choice_set"
  | "revise_ppl_choice_set"
  | "record_ppl_offer_revision"
  | "record_ppl_manual_scenarios"
  | "seal_ppl_offer_evaluation"
  | "record_ppl_owner_decision";

export type SellingWorkflowPplCommandOperation =
  | "create_ppl_vendor"
  | "revise_ppl_vendor"
  | "create_ppl_choice_set"
  | "revise_ppl_choice_set"
  | "record_ppl_offer_revision";

export type SellingPackageReadRpcName =
  | "get_selling_package_capabilities"
  | "get_selling_package_command_result"
  | "list_selling_products"
  | "list_selling_case_cards"
  | "list_hs_offer_cards"
  | "get_selling_package_scenario_requirements"
  | "get_selling_package_recommendation"
  | "get_selling_package_evidence"
  | "get_selling_package_revision_history";

export type SellingPackageCommandOperation =
  | "create_selling_case"
  | "revise_selling_case"
  | "record_hs_offer_revision"
  | "record_selling_package_candidate_links"
  | "record_selling_package_manual_scenarios"
  | "seal_selling_package_evaluation"
  | "record_selling_package_owner_decision";

export type SellingWorkflowCommandOperation =
  | SellingWorkflowPplCommandOperation
  | SellingPackageCommandOperation;

export interface RpcInvoker {
  rpc(
    name: string,
    args?: Record<string, unknown>,
  ): Promise<{ data: unknown; error: unknown }>;
}

export interface PplApi {
  capabilities(): Promise<PplReadEnvelope<PplDecisionCapabilities>>;
  commandResult(request: PplCommandResultRequest): Promise<PplReadEnvelope<PplCommandResult>>;
  referenceData(request: PplReferenceRequest): Promise<PplReadEnvelope<PplReferencePage>>;
  scenarioRequirements(request: PplScenarioRequirementsRequest): Promise<PplReadEnvelope<PplScenarioRequirementsPage>>;
  choiceSetCards(request: PplChoiceSetCardsRequest): Promise<PplReadEnvelope<PplChoiceSetCardPage>>;
  comparison(request: PplComparisonRequest): Promise<PplReadEnvelope<PplComparisonPage>>;
  evidence(request: PplEvidenceRequest): Promise<PplReadEnvelope<PplEvidencePage>>;
  revisionHistory(request: PplRevisionHistoryRequest): Promise<PplReadEnvelope<PplRevisionHistoryPage>>;
  command<O extends PplCommandOperation>(
    operation: O,
    command: PplCommand<CommandBodyByOperation[O]>,
  ): Promise<PplCommandEnvelope<CommandResultByOperation[O]>>;
}

export function decodeReadResponse(
  name: PplReadRpcName,
  value: unknown,
): PplReadEnvelope<unknown>;

export function decodeCommandRequest(
  operation: PplCommandOperation,
  value: unknown,
): PplCommand<unknown>;

export function decodeCommandResponse(
  operation: PplCommandOperation,
  value: unknown,
): PplCommandEnvelope<unknown>;

export function decodePostgrestError(value: unknown): PplExpectedError;
```

`SellingPackageApi` mirrors the same invoker/envelope/error discipline for the
exact `SellingPackageReadRpcName` and `SellingPackageCommandOperation` unions.
Its complete DTO keys and nullability come only from
`docs/domain/selling-package-api-v1.md`.

Feature modules receive `SellingWorkflowPplApi`, not the full `PplApi`. Its
command method accepts only `SellingWorkflowPplCommandOperation`. Source tests
reject a direct `PplApi` import in `src/features/` and reject
`record_ppl_manual_scenarios`, `seal_ppl_offer_evaluation`, or
`record_ppl_owner_decision` outside the frozen wire/adapter and their tests.

Every DTO object is exact-key decoded. Every API field typed `positive_id` and
every numeric entity/revision ID is accepted only when
`Number.isSafeInteger(value) && value > 0`; UUID actor/request IDs remain
canonical strings. The client fails closed on an int64 that JavaScript cannot
represent safely. A canonical decimal
is a JSON string matching `^-?(0|[1-9][0-9]*)(\.[0-9]+)?$` and not any
negative-zero form. The client never converts a decision decimal to `number`.

---

### Task 5A: Foundation, strict wire, and literal RPC adapter

**Review boundary:** This slice is independently useful when a clean install,
typecheck, unit suite, and synthetic production build prove a closed transport
with no session, recovery, workflow, PWA cache, or iOS change. Stop for spec
review and code-quality review before 5B.

**Files:**

- Create: `web/.env.test`
- Create: `web/.gitignore`
- Create: `web/.nvmrc`
- Create: `web/package.json`
- Create: `web/package-lock.json`
- Create: `web/tsconfig.json`
- Create: `web/tsconfig.app.json`
- Create: `web/tsconfig.node.json`
- Create: `web/vite.config.ts`
- Create: `web/index.html`
- Create: `web/scripts/check-pwa-dist.mjs`
- Create: `web/src/main.tsx`
- Create: `web/src/app/App.tsx`
- Create: `web/src/config/env.ts`
- Create: `web/src/domain/primitives.ts`
- Create: `web/src/domain/ppl-wire.ts`
- Create: `web/src/domain/selling-package-wire.ts`
- Create: `web/src/api/strict.ts`
- Create: `web/src/api/errors.ts`
- Create: `web/src/api/decoders.ts`
- Create: `web/src/api/ppl-api.ts`
- Create: `web/src/api/selling-package-api.ts`
- Create: `web/src/test/setup.ts`
- Create: `web/src/test/synthetic-wire.ts`
- Create: `web/src/domain/primitives.test.ts`
- Create: `web/src/api/decoders.test.ts`
- Create: `web/src/api/ppl-api.test.ts`
- Create: `web/src/api/selling-package-api.test.ts`
- Create: `web/src/config/env.test.ts`

**Interfaces:** Produces the `PplApi`, `SellingPackageApi`, namespaced DTOs,
shared primitive/strict helpers, and environment interfaces shown above. Slices
5B–5D consume them without broadening any frozen RPC union.

- [ ] **Step 1: Create the test harness, record the baseline, and write red tests.**

  Store the pre-Task-5 commit in ignored scratch. Create `web/package.json`
  exactly as pinned above, `.nvmrc`, `.env.test`, the three strict TypeScript
  configs, `vite.config.ts` with `jsdom` and `src/test/setup.ts`, and the
  lockfile before writing application code. The dependency-lock and one-shot
  local install effects are already complete and must not be repeated by this
  slice. Update only the root package name in both package manifests without
  changing the resolved graph. Then write tests that require:
  positive safe IDs; canonical decimal/date/UTC/SHA/UUID rules; exact object
  keys at every nesting level; unknown/missing/mistyped-field rejection; all
  M1 probability/quantile fields exactly null; operation-indexed recovery
  decoding; fixed Korean expected-error mapping; redacted unknown errors; zero
  arguments for capabilities; exact `p_request`/`p_command` wrappers; and no
  adapter call for an operations-only RPC.

  ```bash
  mkdir -p .superpowers/sdd/ppl-offer-decision-m1
  env -u GIT_INDEX_FILE git rev-parse HEAD \
    > .superpowers/sdd/ppl-offer-decision-m1/task5-base.txt
  cd web
  npm test -- src/domain/primitives.test.ts \
    src/api/decoders.test.ts src/api/ppl-api.test.ts \
    src/api/selling-package-api.test.ts src/config/env.test.ts
  ```

  Expected red: Vitest reports missing production modules. A syntax error,
  malformed fixture, or test that reaches a network is a test-authoring defect,
  not acceptable red.

- [ ] **Step 2: Verify the exact toolchain and lockfile.**

  Confirm `.nvmrc` is `22.12.0` and the project-reference TypeScript configs
  enable `strict`, `noUncheckedIndexedAccess`, `exactOptionalPropertyTypes`,
  `useUnknownInCatchVariables`, and `noEmit`. Prove every direct dependency is
  exact and the lock reproduces without dependency lifecycle scripts.

  ```bash
  cd web
  node --version
  npm ls --depth=0
  ```

  The separately authorized one-shot `npm ci --ignore-scripts` already
  completed successfully and is not repeated by this slice. Expected: Node is
  at least `v22.12.0`; `npm ls` reports exactly the 16 named direct packages at
  the pinned versions, with no extraneous direct package.

- [ ] **Step 3: Implement primitive and closed wire validation.**

  Transcribe common envelopes/scalars from API §§1/3, all eight read requests
  and responses from §§4.1–4.9, and only the eight ordinary command requests
  from §§5.1–5.4 and §5.6 plus their matching success rows in §5.8. Explicitly
  exclude §5.5 formula/risk operations, §5.7 import approval, and their §5.8
  success rows. The operation-indexed recovery decoder therefore accepts only
  the same eight ordinary command results. Transcribe all nine selling-package
  reads and seven commands from `selling-package-api-v1` into its separate wire
  and decoder namespace. Include every nested object, enum,
  nullable condition, and cross-field invariant in that closed surface. Use
  `unknown` at the untrusted boundary.
  `strict.ts` must compare sorted own-key sets before inspecting values and must
  never include a raw response or token in an error. Do not use `any`, type
  assertions to DTOs, numeric decimal parsing, or permissive passthrough maps.

  ```bash
  cd web
  npm test -- src/domain/primitives.test.ts src/api/decoders.test.ts
  npm run typecheck
  ```

  Expected: all primitive and decoder tests pass, including rejection of extra
  nested keys, unsafe integer `9007199254740992`, numeric money, exponent
  notation, whitespace, leading zero, `-0`, non-UTC offsets, unsorted/duplicate
  reason codes, and non-null manual probability fields.

- [ ] **Step 4: Implement the literal adapter and environment boundary.**

  `createPplApi(invoker)` is the only production PPL transport. It throws a
  fixed `PplExpectedError` for the API's enumerated PostgREST codes and a
  redacted `PplInternalError` otherwise. `readEnv` accepts only an HTTPS
  Supabase URL, except literal `http://localhost` or `http://127.0.0.1` during
  development; requires an `sb_publishable_` key; rejects JWT-shaped values,
  `sb_secret_`, missing values, credentials in URLs, and every present
  `VITE_*` variable whose name contains `SERVICE`, `SECRET`, `PRIVATE`, or
  `ROLE_KEY`.

  The two adapter tests recursively scan production `src/**/*.ts(x)` files and
  fail unless every `.rpc(` call is in `src/api/ppl-api.ts` or
  `src/api/selling-package-api.ts`, each call's first argument belongs to that
  adapter's exact literal inventory, each complete inventory is present exactly
  once, and no production `.from(` call exists. A direct, dynamic, cross-adapter,
  or third RPC call site fails the test.

  ```bash
  cd web
  npm test -- src/api/ppl-api.test.ts \
    src/api/selling-package-api.test.ts src/config/env.test.ts
  rg -n '\.from\(' src
  rg -n 'create_ppl_formula_version|approve_ppl_formula_version|create_ppl_risk_policy|approve_ppl_risk_policy|activate_ppl_policy_pair|record_ppl_initial_format_ruling|approve_ppl_offer_import' src --glob '!**/*.test.*'
  ```

  Expected: tests pass and both searches return no matches. The source-boundary
  tests prove the two adapters are the sole RPC call sites; adapter-spy tests
  assert exactly one literal RPC call and exact argument keys for every
  operation in both frozen inventories.

- [ ] **Step 5: Build the fail-closed static shell.**

  `App.tsx` renders only `설정을 확인할 수 없습니다` until valid environment
  and later session state exist. The initial `check-pwa-dist.mjs` verifies
  `dist/index.html` exists, no source map exists, no built file contains a
  JWT-shaped token, credential-shaped `sb_secret_` value (prefix plus at least
  16 token characters), private-key block, real-data path, or
  `dangerouslySetInnerHTML`. Bare guard literals such as `sb_secret_` are allowed
  because production environment validation must reject them. The checker also
  scans both adapter files and requires their exact literal inventories while
  rejecting the seven operations-only PPL names and every dynamic RPC call. The
  built JavaScript must contain none of the operations-only names; ordinary
  exports may be tree-shaken until later slices wire the adapters into the
  session shell.

  ```bash
  cd web
  npm run test
  npm run build:ci
  npm run check:dist
  ```

  Expected: zero test failures; typecheck, Vite build, and built-artifact check
  exit zero using only `.env.test` synthetic values.

- [ ] **Step 6: Review and make the single 5A commit.**

  Fresh spec review checks the API hash, all normative schemas, and exact RPC
  wrappers. Fresh code-quality review checks no formula, unsafe numeric DTO,
  permissive decoder, secret log, direct table access, or dependency creep.
  Fix findings and rerun Step 5 before committing.

  ```bash
  test -z "$(env -u GIT_INDEX_FILE git diff --name-only -- ios)"
  env -u GIT_INDEX_FILE git diff --check
  env -u GIT_INDEX_FILE git add web
  env -u GIT_INDEX_FILE git commit -m "feat(web): add strict selling decision adapters"
  ```

  Expected: one reviewed local commit; no `ios/` path in its diff. Do not push.

---

### Task 5B: Session, capability gate, and actor-scoped recovery

**Review boundary:** This slice is independently useful when synthetic auth
events and command ambiguity prove synchronous clearing and fail-closed
recovery. It adds no decision workflow or PWA cache. Stop for both reviews
before 5C.

**Files:**

- Create: `web/src/api/supabase.ts`
- Create: `web/src/app/AppController.ts`
- Create: `web/src/app/AppContext.tsx`
- Create: `web/src/app/sensitive-state.ts`
- Create: `web/src/features/auth/LoginView.tsx`
- Create: `web/src/features/auth/session.ts`
- Create: `web/src/features/recovery/pending-journal.ts`
- Create: `web/src/features/recovery/command-runner.ts`
- Create: `web/src/features/recovery/RecoveryPanel.tsx`
- Create: `web/src/features/auth/session.test.ts`
- Create: `web/src/features/recovery/pending-journal.test.ts`
- Create: `web/src/features/recovery/command-runner.test.ts`
- Create: `web/src/app/AppController.test.ts`
- Modify: `web/src/app/App.tsx`
- Modify: `web/src/main.tsx`
- Modify: `web/src/test/synthetic-wire.ts`

**Interfaces:**

```ts
export interface PendingMetadata {
  readonly operation: SellingWorkflowCommandOperation;
  readonly request_id: CanonicalUuid;
  readonly created_at: UtcTimestamp;
}

export interface PendingJournal {
  read(actorId: CanonicalUuid): PendingMetadata | null;
  begin(actorId: CanonicalUuid, value: PendingMetadata): void;
  clearApplied(actorId: CanonicalUuid, requestId: CanonicalUuid): void;
  retireConfirmedAbsent(actorId: CanonicalUuid, requestId: CanonicalUuid): void;
}

export type RecoveryState =
  | { kind: "clear" }
  | { kind: "checking"; pending: PendingMetadata }
  | { kind: "applied"; pending: PendingMetadata }
  | { kind: "retryable"; pending: PendingMetadata }
  | { kind: "body_lost"; pending: PendingMetadata }
  | { kind: "unresolved"; pending: PendingMetadata }
  | { kind: "invalid_journal" };
```

The Local Storage key is exactly
`evidence-ledger:decision-pending:v1:<actor-lowercase-uuid>`. Production code never
enumerates Local Storage and never accepts an actor ID from route/form input.
The authenticated session supplies it.

- [ ] **Step 1: Write failing session and recovery tests.**

  Cover login, no-signup UI, capability-before-write-controls, nonmember,
  viewer, inactive policy, unresolved format, owner-active, logout,
  `SIGNED_OUT`, token refresh failure, actor switch, offline, transport loss,
  `pageshow` with `event.persisted=true`, and ordinary `pageshow`. Spy on
  sensitive-state clearing and require it to occur before a route/actor change.

  Recovery tests cover: metadata-only persisted shape; one pending command per
  actor; no actor enumeration; all-new-mutation blocking; expected server error
  cleanup; ambiguous transport retention; malformed success retention; applied
  receipt validation; same-UUID retry only with the exact in-memory object;
  locked `confirmed_absent` plus body-lost owner retirement; recovery timeout;
  reload/close simulation; logout persistence; actor isolation; and malformed
  journal fail-closed behavior.

  ```bash
  cd web
  npm test -- src/features/auth/session.test.ts \
    src/features/recovery/pending-journal.test.ts \
    src/features/recovery/command-runner.test.ts src/app/AppController.test.ts
  ```

  Expected red: missing session, journal, runner, and controller modules only.

- [ ] **Step 2: Configure Supabase session storage and transition clearing.**

  Create the client with `persistSession: true`, `autoRefreshToken: true`,
  `detectSessionInUrl: false`, and a custom Web Storage adapter backed only by
  `window.sessionStorage`. There is no signup, magic-link, OAuth, anonymous, or
  password-reset UI. Every auth callback first calls
  `sensitiveState.clearAll()` and clears the in-memory command map, then updates
  the actor/route. Logout calls `auth.signOut({ scope: "local" })`, clears
  session storage and business state, but does not remove unresolved metadata.

  ```bash
  cd web
  npm test -- src/features/auth/session.test.ts src/app/AppController.test.ts
  ```

  Expected: all transition-order assertions pass; after each transition the
  rendered shell contains no synthetic vendor, amount, evidence, or draft text.

- [ ] **Step 3: Implement capability-first rendering.**

  After authentication, call the PPL and selling-package capability RPCs before
  rendering the write controls that depend on them. Missing required RPC,
  malformed envelope, `nonmember`, `revoked`,
  `policy_inactive`, `infrastructure_only`, or
  `initial_format_status=owner_ruling_required` produces fixed Korean
  read-only/unavailable copy. A viewer may read when `can_read=true` but never
  sees an enabled mutation control. Client hiding is not described as
  authorization.

  ```bash
  cd web
  npm test -- src/app/AppController.test.ts
  ```

  Expected: the owner-active case alone enables the mutation boundary, and an
  unresolved journal still overrides that capability.

- [ ] **Step 4: Implement metadata-only ambiguity recovery.**

  Before transport, create one UUID with `crypto.randomUUID()`, make an
  immutable deep copy of the explicitly mapped canonical command (never retain
  a live form/draft reference), retain that exact object only in a per-actor
  in-memory map, persist the three metadata keys, then invoke the command. If
  metadata persistence fails, do not send. A validated success or definitive
  PostgREST application rejection clears the matching journal. Network errors,
  aborts, timeouts, malformed success, or malformed error remain ambiguous.

  Recovery routes by the closed operation union: PPL commands invoke
  `get_ppl_command_result`; selling-package commands invoke
  `get_selling_package_command_result`, always with the original
  operation/UUID.
  `applied` is decoded through that operation's command-result decoder before
  clearing. `confirmed_absent` retries with the old UUID only when the exact
  object is still in memory. If it is gone, display the operation and timestamp
  only; require a Korean confirmation dialog before retirement; only after that
  retirement may re-entry create a new UUID. A failed/unknown recovery call
  remains blocked.

  ```bash
  cd web
  npm test -- src/features/recovery/pending-journal.test.ts \
    src/features/recovery/command-runner.test.ts
  ```

  Expected: all actor, lifecycle, retry, and persistence tests pass; mutating
  the original draft after `begin` cannot change the retained retry body; Local
  Storage serialization is byte-for-byte limited to the three allowed keys.

- [ ] **Step 5: Run slice verification and inspect browser storage calls.**

  ```bash
  cd web
  npm run test
  npm run build:ci
  rg -n 'localStorage|indexedDB|caches\.|sessionStorage' src --glob '!**/*.test.*'
  rg -n 'JSON\.stringify\(' src/features/recovery src/features/auth
  ```

  Expected: tests/build pass. Every production `localStorage` reference is in
  `pending-journal.ts`; `sessionStorage` is only the auth adapter; no IndexedDB
  or Cache Storage call exists; the only recovery serialization is the exact
  metadata object.

- [ ] **Step 6: Review and make the single 5B commit.**

  Spec review focuses on auth-transition order and the recovery state machine.
  Code-quality review focuses on actor derivation, storage isolation, error
  classification, stale closures, and raw-value logging. Fix and rerun Step 5.

  ```bash
  test -z "$(env -u GIT_INDEX_FILE git diff HEAD --name-only -- ios)"
  env -u GIT_INDEX_FILE git diff --check
  env -u GIT_INDEX_FILE git add web/src
  env -u GIT_INDEX_FILE git commit -m "feat(web): add fail-closed decision recovery"
  ```

  Expected: one reviewed local commit; no `ios/` change. Do not push.

---

### Task 5C: Product-first Korean decision workflow and accessibility

**Review boundary:** This slice is independently useful when the owner can
select one product, enter real HS offers, enter PPL options for each HS offer,
seal the joint evaluation, and inspect one backend-ranked recommendation with
evidence. It adds no service-worker or deployment behavior.

**Files:**

- Create: `web/src/components/AsyncState.tsx`
- Create: `web/src/components/ConfirmDialog.tsx`
- Create: `web/src/components/FieldError.tsx`
- Create: `web/src/components/LoadMoreButton.tsx`
- Create: `web/src/components/StatusBadge.tsx`
- Create: `web/src/components/format.ts`
- Create: `web/src/features/selling-decision/drafts.ts`
- Create: `web/src/features/selling-decision/pagination.ts`
- Create: `web/src/features/selling-decision/SellingDecisionWorkspace.tsx`
- Create: `web/src/features/selling-decision/ProductPage.tsx`
- Create: `web/src/features/selling-decision/HsOffersPage.tsx`
- Create: `web/src/features/selling-decision/PplOptionsPage.tsx`
- Create: `web/src/features/selling-decision/RecommendationPage.tsx`
- Create: `web/src/features/selling-decision/EvidencePanel.tsx`
- Create: `web/src/features/selling-decision/RevisionHistory.tsx`
- Create: `web/src/features/selling-decision/OwnerDecisionPanel.tsx`
- Create: `web/src/styles/app.css`
- Create: `web/src/components/format.test.ts`
- Create: `web/src/features/selling-decision/drafts.test.ts`
- Create: `web/src/features/selling-decision/pagination.test.ts`
- Create: `web/src/features/selling-decision/SellingDecisionWorkspace.test.tsx`
- Create: `web/src/features/selling-decision/accessibility.test.tsx`
- Modify: `web/src/app/App.tsx`
- Modify: `web/src/app/AppController.ts`

**Interfaces:** All pages consume only `SellingWorkflowPplApi` and
`SellingPackageApi`. Paged state retains the first server snapshot, exact filters, items, next cursor,
loading and terminal state. A whole page validates before append; duplicate
IDs, header/snapshot/filter drift, concurrent load, or malformed data appends
nothing. Server order is preserved.

- [ ] **Step 1: Write failing draft, workflow, pagination, and a11y tests**

  Cover all four pages; loading/empty/unavailable/permission/offline/recovery
  states; exact HS and PPL term entry; server-generated no-PPL; scenario
  requirements; sealed winner and alternatives; separate calculation,
  evidence, uncertainty, and owner-decision regions; keyboard-only flows;
  focus restoration; table headers; `aria-live`; and status text/icon
  independent of color. Draft tests validate structure only and never compute a
  business value.

  ```bash
  cd web
  npm test -- src/components/format.test.ts \
    src/features/selling-decision/drafts.test.ts \
    src/features/selling-decision/pagination.test.ts \
    src/features/selling-decision/SellingDecisionWorkspace.test.tsx \
    src/features/selling-decision/accessibility.test.tsx
  ```

  Expected red: only the named production components/modules are missing.

- [ ] **Step 2: Implement string-only formatting and exact command mapping**

  `formatKrw` groups a canonical decimal by string operations and supports
  negative or larger-than-safe-integer server values. Form mappers enumerate
  every body key from the selling-package contract and the five permitted PPL
  drafting commands, and explicitly emit required nulls. No uncontrolled object
  spread reaches an adapter. The three PPL decision/booking commands have no
  mapper or product-workflow control.

  ```bash
  cd web
  npm test -- src/components/format.test.ts \
    src/features/selling-decision/drafts.test.ts
  rg -n 'parseFloat|parseInt|Number\(|Math\.|BigInt\(' \
    src/features src/components
  ```

  Expected: tests pass and the search finds no business-value conversion.

- [ ] **Step 3: Implement the four product-first pages**

  `ProductPage` chooses the canonical product and confirms selling
  configuration. `HsOffersPage` records real channel/date/time/price/terms.
  `PplOptionsPage` records PPL vendor/program/channel/date/time/price/terms for
  each HS offer while showing server-owned no-PPL. `RecommendationPage` seals
  and renders the exact backend winner, ranked alternatives, thresholds,
  arithmetic, reasons, missing facts, evidence grade, and history. Every
  mutation uses the 5B command runner. No optimistic recommendation appears.

  ```bash
  cd web
  npm test -- \
    src/features/selling-decision/SellingDecisionWorkspace.test.tsx \
    src/features/selling-decision/pagination.test.ts
  ```

  Expected: tests observe only literal calls through the two adapters and the
  displayed ordering exactly matches the sealed response.

- [ ] **Step 4: Implement responsive and accessible Windows presentation**

  At laptop width show navigation, active workspace, and evidence panel. At the
  narrow breakpoint put evidence after the recommendation in DOM order. Use
  native controls, labelled regions, visible `:focus-visible`, confirmation
  dialogs, and non-color status cues.

  ```bash
  cd web
  npm test -- src/features/selling-decision/accessibility.test.tsx
  npm run test
  npm run build:ci
  rg -n 'dangerouslySetInnerHTML|innerHTML|document\.write' src
  ```

  Expected: tests/build pass and the unsafe-rendering search returns no match.

- [ ] **Step 5: Review and make the single 5C commit**

  Spec review traces each owner action to one frozen RPC and each displayed
  number/rank to the sealed result. Code-quality review checks stale state,
  races, focus, Korean copy, form mapping, and absence of client economics.

  ```bash
  test -z "$(env -u GIT_INDEX_FILE git diff HEAD --name-only -- ios)"
  env -u GIT_INDEX_FILE git diff --check
  env -u GIT_INDEX_FILE git add web/src
  env -u GIT_INDEX_FILE git commit -m "feat(web): add product-first selling workflow"
  ```

  Expected: one reviewed local commit; no `ios/` change. Do not push.

---

### Task 5D: Installability, offline fail-closed behavior, security, and CI

**Review boundary:** This slice closes local PWA implementation only. It proves
the production preview and Chromium-compatible install criteria with synthetic
mocked traffic. It does not select a host, deploy, modify Supabase, or prove a
physical Edge installation.

**Files:**

- Create: `web/build/pwa-assets.ts`
- Create: `web/public/manifest.webmanifest`
- Create: `web/public/offline.html`
- Create: `web/public/sw.js`
- Create: `web/public/icons/icon-192.png`
- Create: `web/public/icons/icon-512.png`
- Create: `web/scripts/generate-icons.mjs`
- Create: `web/src/pwa/register.ts`
- Create: `web/src/pwa/register.test.ts`
- Create: `web/playwright.config.ts`
- Create: `web/e2e/pwa.spec.ts`
- Create: `web/e2e/security.spec.ts`
- Create: `web/e2e/workflow.spec.ts`
- Modify: `web/index.html`
- Modify: `web/vite.config.ts`
- Modify: `web/scripts/check-pwa-dist.mjs`
- Modify: `web/src/main.tsx`
- Modify: `web/src/app/AppController.ts`
- Modify: `web/src/app/App.tsx`
- Modify: `.github/workflows/ci.yml`
- Modify: `scripts/ci_local.sh`

**Interfaces:** `pwa-assets.ts` emits `/pwa-assets.json` with exactly
`{"schema_version":1,"cache_name":"ppl-static-<sha256-prefix>","assets":[...]}`.
`assets` is a sorted, deduplicated list of root-relative same-origin paths
containing built hashed JS/CSS plus `/offline.html`, `/manifest.webmanifest`,
and both icons. It contains no URL with a query, fragment, external origin,
`/rest/`, `/auth/`, or `/rpc/`.

- [ ] **Step 1: Write failing PWA, offline, update, storage, and browser tests.**

  Unit tests require registration only in production, waiting-worker notice,
  update refusal while a command is in flight, sensitive-state clearing before
  `SKIP_WAITING`, and controller-change reload. Playwright uses `page.route`
  (not MSW) to mock Supabase Auth/PostgREST. Cover login, capability gate,
  pagination, comparison, ambiguous recovery, logout, offline, `pageshow`, and
  actor switch.

  Browser security tests inspect Cache Storage, Local/Session Storage,
  IndexedDB, service-worker registrations/messages, CSP, manifest, icon sizes,
  and requests. They prove no business fixture or command body survives reload,
  logout, actor switch, offline, or browser-context recreation; only auth keys
  may appear in Session Storage and only pending metadata may appear in Local
  Storage.

  ```bash
  cd web
  npm test -- src/pwa/register.test.ts
  npx playwright install chromium
  npm run test:e2e
  ```

  Expected red: missing PWA files/config and installability assertions, not a
  real network connection.

- [ ] **Step 2: Generate deterministic local icons without another package.**

  `generate-icons.mjs` uses only `node:zlib`, `node:fs`, and a local CRC32
  implementation to write opaque PNGs with exact `192x192` and `512x512` IHDR
  dimensions, the same Korean-free abstract ledger mark, and no metadata chunk.
  Run it once and commit the generated PNGs. The checker parses IHDR and rejects
  any other dimensions or format.

  ```bash
  cd web
  node scripts/generate-icons.mjs
  node scripts/generate-icons.mjs
  env -u GIT_INDEX_FILE git diff --exit-code -- public/icons
  ```

  Expected: the second generation is byte-identical.

- [ ] **Step 3: Implement generated asset manifest and manual service worker.**

  The Vite `generateBundle` plugin derives asset names from the final bundle,
  computes the cache-name digest with `node:crypto`, and emits the exact manifest
  shape above. `sw.js` fetches and validates that manifest during install,
  pre-caches only its list, deletes older `ppl-static-*` caches on activate, and
  waits for an explicit `SKIP_WAITING` message.

  Fetch behavior is closed:

  - cross-origin, non-GET, `/rest/`, `/auth/`, and `/rpc/` requests are not
    passed to `respondWith`;
  - navigation is network-first with `/offline.html` fallback and is never
    written to a runtime cache;
  - a same-origin static request may use `cache.match`; a miss goes to network
    without being cached;
  - there is no Background Sync, push, periodic sync, IndexedDB, runtime JSON
    cache, or message containing business state.

  ```bash
  cd web
  npm run build:ci
  node -e 'const fs=require("node:fs");const x=JSON.parse(fs.readFileSync("dist/pwa-assets.json","utf8"));if(x.schema_version!==1||!x.assets.length)process.exit(1)'
  ```

  Expected: build/check pass and the generated list contains only the specified
  static files and hashed bundle assets.

- [ ] **Step 4: Bind exact CSP, manifest, update, and offline clearing.**

  Vite injects a meta CSP whose production value is exactly:

  ```text
  default-src 'self'; base-uri 'none'; object-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'self'; manifest-src 'self'; worker-src 'self'; connect-src 'self' https://<project>.supabase.co wss://<project>.supabase.co
  ```

  The test build substitutes `synthetic.supabase.co`. The manifest uses Korean
  `name`/`short_name`, `start_url:"/"`, `scope:"/"`,
  `display:"standalone"`, a fixed background/theme color, and 192/512 `any
  maskable` PNG entries. A later host must also send the reviewed HTTP security
  headers, including `frame-ancestors`; a meta CSP cannot provide that activation
  evidence.

  On offline or transport-unavailable transition, clear drafts and business
  DTOs synchronously and render only the static shell, nonbusiness pending
  metadata status, and `인터넷 연결이 필요합니다`. On `pageshow`, revalidate
  auth/capability/recovery before rendering business state so BFCache cannot
  restore stale content. An update is activated only after no command is in
  flight and sensitive state has been cleared.

  ```bash
  cd web
  npm test -- src/pwa/register.test.ts src/app/AppController.test.ts
  npm run test:e2e
  ```

  Expected: Chromium tests pass without an unmocked request and prove service
  worker control, manifest criteria, offline shell, update gate, and empty
  business storage/cache.

- [ ] **Step 5: Extend deterministic Linux/local CI.**

  Add a `web-tests` GitHub job using `actions/setup-node@v6` with
  `node-version: 22.12.0`, `npm ci --ignore-scripts`, `npm run test`, and
  `npm run build:ci`. Add a separate `web-browser` job that performs the same
  install, runs `npx playwright install --with-deps chromium`, then
  `npm run test:e2e`. Neither job receives repository secrets. Append the same
  web commands to `scripts/ci_local.sh`; retain the existing iOS lane unchanged.

  ```bash
  cd web
  npm ci --ignore-scripts
  npm run test:all
  npm run build:ci
  cd ..
  /Users/hyungkoookkim/evidence-ledger/.venv/bin/python scripts/ci_smoke.py
  ```

  Expected: all web and repository smoke checks pass. Browser binaries are
  installed explicitly and are not downloaded by `npm ci`.

- [ ] **Step 6: Run the Task-5 security and frozen-iOS gates.**

  ```bash
  BASE="$(cat .superpowers/sdd/ppl-offer-decision-m1/task5-base.txt)"
  test -n "$BASE"
  test -z "$(env -u GIT_INDEX_FILE git diff --name-only "$BASE" -- ios)"
  npm --prefix web run test -- src/api/ppl-api.test.ts \
    src/api/selling-package-api.test.ts
  rg -n '\.from\(' web/src
  rg -n '\.rpc\(' web/src --glob '!**/*.test.*'
  rg -n 'dangerouslySetInnerHTML|sb_secret_[A-Za-z0-9_-]{16,}|eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+|BEGIN [A-Z ]*PRIVATE KEY' \
    web/src web/public --glob '!**/*.test.*'
  rg -n -i 'labangba|naver.*datalab|cookie|captcha|scrap|provider.*(url|key)' web
  env -u GIT_INDEX_FILE git ls-files 'data/**' '*.xlsx' 'web/.env.local'
  env -u GIT_INDEX_FILE git diff --check
  ```

  Expected: the executable boundary tests pass; the `.rpc(` search shows only
  the two complete reviewed literal inventories in `src/api/ppl-api.ts` and
  `src/api/selling-package-api.ts`, with no feature call site; all searches that
  look for forbidden production behavior, direct table access, secrets,
  providers, tracked real data, or iOS changes are empty after contextual
  review. Package-lock integrity text is reviewed separately, not treated as
  executable source.

- [ ] **Step 7: Review and make the single 5D commit.**

  Spec review checks every design §7–§10 requirement and the local-vs-activation
  boundary. Code-quality review checks service-worker fetch coverage, manifest
  determinism, CSP injection, update races, BFCache, storage/cache scans, CI
  reproducibility, and absence of unmocked browser traffic. Fix and rerun Steps
  5–6.

  ```bash
  env -u GIT_INDEX_FILE git add web .github/workflows/ci.yml scripts/ci_local.sh
  env -u GIT_INDEX_FILE git commit -m "feat(web): make selling workflow installable"
  ```

  Expected: one reviewed local 5D commit, yielding exactly four reviewed Task-5
  commits (5A–5D). Do not push, merge, deploy, change managed Auth, select a
  host, or claim physical Windows/Edge activation.

## Task 5 completion gate

Task 5 is locally complete only after all four slice reviews return GO and this
exact aggregate gate is fresh:

```bash
cd web
npm ci --ignore-scripts
npm run test:all
npm run build:ci
cd ..
/Users/hyungkoookkim/evidence-ledger/.venv/bin/python scripts/ci_smoke.py
BASE="$(cat .superpowers/sdd/ppl-offer-decision-m1/task5-base.txt)"
test -z "$(env -u GIT_INDEX_FILE git diff --name-only "$BASE" -- ios)"
env -u GIT_INDEX_FILE git diff --check "$BASE"..HEAD
env -u GIT_INDEX_FILE git log --oneline "$BASE"..HEAD
```

Expected: web unit/build/Chromium tests and repository smoke pass; the iOS diff
is empty; the range contains the four reviewed commits only. Record command
output and both review verdicts per slice in ignored `.superpowers/sdd/`.

Stop. Task 6 owns whole-milestone acceptance and truth synchronization.
Production host/deployment, managed Supabase configuration, approved-user
provisioning, and installation on the Windows laptop remain a separate
owner-authorized activation task.
