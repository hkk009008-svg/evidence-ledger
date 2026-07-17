# PPL Offer Decision Engine Windows PWA Design

**Date:** 2026-07-17
**Status:** Owner-approved design; implementation-plan reconciliation required
**Supersedes:** The Milestone-1 client choice in
`2026-07-17-ppl-offer-decision-engine-design.md` and the SwiftUI-specific
requirements in the current Task 5 and Task 6 plans
**Does not supersede:** The frozen server-side financial, authorization,
revision, evidence, import, or command-receipt contracts

## 1. Decision

Milestone 1 will use an installable, Korean-first Windows Progressive Web App
as its only new PPL offer-decision client. The PWA uses the managed Supabase
backend. Internet access is required for authentication, reads, commands, and
recovery.

The existing iOS application remains in the repository unchanged. It may keep
serving its current read-only broadcast and monthly-PPL screens, but no new PPL
offer-decision functionality will be added to it in this milestone. Existing
iOS code is not deleted and is not part of the PPL Milestone-1 acceptance gate.

The owner approved this direction in this Codex task by selecting option 1 and
then explicitly approving the detailed design: managed Supabase, an
internet-required PWA, no offline business-data cache, and the existing iOS app
retained but frozen.

## 2. Why the pivot is inexpensive

The committed client is small compared with the reusable backend. The
following repository measurements were run from the isolated milestone
worktree on 2026-07-17:

```text
$ git ls-files 'ios/**/*.swift' -z | xargs -0 wc -l | tail -1
489 total

$ git ls-files 'supabase/migrations/*.sql' 'db/tests/*.py' 'import/*.py' \
    'scripts/*.py' -z | xargs -0 wc -l | tail -1
12563 total

$ git diff --name-only 2b6f3c6..HEAD -- ios
(no output)
```

The current milestone commits therefore contain no PPL iOS implementation.
The durable investment is the server-side domain, formulas, policy, RLS,
evidence, import, and tests. Those surfaces remain client-independent.

## 3. Scope

### 3.1 Included

- A new `web/` React and TypeScript application built with Vite.
- An installable PWA manifest, static asset service worker, icons, and Windows
  standalone display behavior.
- Supabase email/password authentication for the existing two-member model.
- Exact typed mirrors of the reviewed `ppl-offer-api-v1` envelopes.
- Capability-gated offer entry, scenario entry, sealed comparison, evidence,
  history, pagination, and owner-decision screens.
- Fail-closed ambiguous-command recovery using the server's actor-scoped
  command receipt.
- Korean copy, KRW presentation, keyboard navigation, visible focus, and
  status communication that does not rely on color alone.
- Unit, component, contract, build, and Chromium/Edge-compatible end-to-end
  tests.

### 3.2 Excluded

- A general chatbot, recommendation-learning loop, or client-side prediction.
- Any business formula, break-even, risk, budget, action, scenario, ceiling,
  or rounding calculation in JavaScript.
- Offline reads or writes of business rows.
- Caching Supabase API responses, JWTs, offer payloads, comparison payloads,
  evidence, or history in the service worker.
- A second client write path, Electron, Tauri, WinUI, .NET MAUI, or a native
  Windows executable.
- Deleting or porting the existing iOS screens.
- Selecting a production static host, deploying the PWA, pushing the branch,
  or merging it.
- Provider acquisition, scraping, authenticated sales extraction, seed data,
  private owner formulas, or real business data.

## 4. Architecture

```text
Windows 11 + Microsoft Edge
  installed PWA
    React presentation and state
      typed PPL API adapter
        @supabase/supabase-js
          HTTPS
            managed Supabase Auth + PostgREST
              closed PPL SECURITY DEFINER RPC allowlist
                Postgres RLS, grants, append-only revisions, receipts
```

The frontend is a static single-page application. It has no Node server,
server-side rendering layer, or duplicate application backend. Vite is only the
development/build tool. Production artifacts are static files suitable for an
HTTPS static host.

The implementation baseline is Node.js 22.12 or newer. Task 5 pins the reviewed
stable package set exactly: React 19.2.7, React DOM 19.2.7,
`@supabase/supabase-js` 2.110.7, Vite 8.1.5, `@vitejs/plugin-react` 6.0.3,
TypeScript 7.0.2, Vitest 4.1.10, jsdom 29.1.1, Testing Library React 16.3.2,
Testing Library DOM 10.4.1, Testing Library jest-dom 6.9.1, Testing Library
user-event 14.6.1, Playwright 1.61.1, `@types/node` 26.1.1,
`@types/react` 19.2.17, and `@types/react-dom` 19.2.3. Exact dependency versions
and the generated integrity graph are
committed in `web/package-lock.json`; version ranges and pre-release versions
are forbidden. Node 22.12 is the combined floor of this Vite release and the
current Supabase JavaScript client.

## 5. Component boundaries

The planned `web/src/` units have one responsibility each:

| Unit | Responsibility |
|---|---|
| `app/` | Route shell, auth transition, capability gate, online state |
| `api/` | Exact RPC names, argument envelopes, wire validation, error decoding |
| `domain/` | Branded IDs, canonical decimal strings, closed DTOs; no calculations |
| `features/auth/` | Login, logout, session-expired handling |
| `features/ppl-decision/` | Draft forms, list/detail state, comparison presentation |
| `features/recovery/` | Pending command metadata and receipt reconciliation |
| `components/` | Reusable accessible visual controls with no domain authority |
| `pwa/` | Registration, update prompt, offline shell, installability metadata |
| `test/` | Synthetic factories, strict response fixtures, browser harness |

Feature modules may format server-returned values for display. They must not
derive or reinterpret a decision. The server response remains the only source
of calculation, action, risk, evidence, and owner-decision truth.

## 6. Data flow

### 6.1 Session and capabilities

1. The app creates one `SupabaseClient` from `VITE_SUPABASE_URL` and the current
   client-safe `VITE_SUPABASE_PUBLISHABLE_KEY`. Legacy anon JWT configuration
   is not accepted by the PWA build.
2. A service-role/secret key is never accepted by build configuration, tests,
   or runtime code. Validation rejects secret-key prefixes and every JWT-shaped
   client key.
3. Supabase Auth uses a custom `sessionStorage` adapter. The app does not treat
   ordinary window close as a security guarantee because browser session
   restoration may preserve a browsing context. Explicit logout, signed-out
   events, refresh failure, and actor change synchronously clear the Supabase
   session, in-memory command envelope, drafts, and every business DTO from
   React state before rendering another route.
4. After login the client fetches the capability RPC before rendering any PPL
   write control.
5. A missing RPC, malformed envelope, nonmember state, inactive feature, or
   unresolved input-format gate renders a read-only Korean explanation.
6. There is no signup or anonymous-login UI. Activation requires managed
   Supabase self-signup and anonymous auth to be disabled and the redirect
   allowlist to contain only the selected HTTPS application origin plus the
   exact localhost development origins recorded in operations documentation.

### 6.2 Reads

The PWA performs no direct PPL view or table read. Its read allowlist is exactly:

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

Every paginated surface retains the server-issued snapshot and next cursor. The
UI exposes an explicit `더 보기` action, prevents concurrent duplicate page
requests, appends only after validating the whole next page, and rejects
cursor/filter drift.

The following surfaces must be fully pageable rather than first-page-only:

- reference selectors;
- scenario requirements;
- choice-set cards;
- offer comparisons;
- comparison evidence;
- revision history.

### 6.3 Commands

1. The owner completes a client-side structural draft check. This check only
   prevents obviously incomplete transport; the server remains authoritative.
2. The client creates one UUID request ID and an exact `p_command` envelope.
3. The in-flight canonical envelope stays only in memory. It is never written
   to Web Storage, IndexedDB, Cache Storage, or a service worker message queue.
4. The ordinary app command allowlist is exactly
   `create_ppl_vendor`, `revise_ppl_vendor`, `create_ppl_choice_set`,
   `revise_ppl_choice_set`, `record_ppl_offer_revision`,
   `record_ppl_manual_scenarios`, `seal_ppl_offer_evaluation`, and
   `record_ppl_owner_decision`. Arbitrary operation strings are impossible
   outside that closed union.
5. A validated success replaces local state with the server envelope.
6. A validated contract error maps to fixed Korean copy. Unknown or malformed
   errors render a redacted internal-failure state.

The PWA cannot call `create_ppl_formula_version`,
`approve_ppl_formula_version`, `create_ppl_risk_policy`,
`approve_ppl_risk_policy`, `activate_ppl_policy_pair`,
`record_ppl_initial_format_ruling`, or `approve_ppl_offer_import`. Those seven
operations remain outside the ordinary app. Recovery accepts only the same
eight ordinary app operation strings.

### 6.4 Ambiguous command recovery

Before sending a mutation, the client persists only the following value under
a storage namespace derived from the authenticated actor UUID:

```text
operation
request_id
created_at
```

This metadata contains no offer fields, amounts, evidence, JWT, or response.
The command body is retained only for the current browser session.

After a timeout, disconnect, or page crash:

1. the UI blocks every new PPL mutation for that actor while the journal entry
   remains unresolved; reads and recovery remain available;
2. it calls the actor-scoped recovery RPC with the original operation and UUID;
3. an applied receipt restores the server result and clears pending metadata;
4. when the exact envelope is still in memory, `confirmed_absent` permits an
   exact-envelope retry with the original UUID;
5. when reload, close, or process loss destroyed the envelope,
   `confirmed_absent` retires that attempt after explicit owner confirmation;
   the owner must re-enter the action as a new command with a new UUID;
6. logout preserves unresolved nonbusiness journal metadata; after the same
   actor reauthenticates, recovery resumes before any mutation is enabled;
7. another actor cannot read, clear, retire, or recover the first actor's
   namespace.

`confirmed_absent` is safe for retirement because the recovery RPC takes the
same actor/operation/request advisory lock as the command before observing that
no receipt exists. The client never guesses whether an ambiguous command
committed, never reuses a UUID with a body it cannot prove identical, and never
creates a replacement command merely because transport failed.

This is the PWA transport profile. It does not change the frozen server wire or
the existing Swift exact-envelope journal profile.

## 7. PWA and offline posture

The web manifest uses standalone display, a Korean name, a root start URL, and
maskable/standard icons. The production service worker has these exact limits:

- cache hashed JavaScript, CSS, fonts packaged in the repository, icons, and a
  non-sensitive offline shell; a Vite build plugin emits the exact generated
  static-asset manifest consumed by the hand-authored worker, so no hashed
  filename is guessed or hard-coded;
- use network-first navigation so a newly deployed shell is preferred;
- never intercept or cache the Supabase origin, `/rest/`, `/auth/`, `/rpc/`, or
  any cross-origin request;
- never put authenticated JSON, form drafts, command bodies, or business text
  in Cache Storage;
- on a browser offline event or Supabase transport-unavailable transition,
  synchronously clear drafts and business DTOs from React state, disable all
  data actions, and show only the static shell plus nonbusiness recovery status
  and `인터넷 연결이 필요합니다`;
- present an update action when a new worker is waiting; do not activate it in
  the middle of an in-flight command.
- on `pageshow`, revalidate session, actor, capabilities, and connectivity before
  revealing business state, so browser back/forward cache cannot restore a
  stale authorized screen.

The PWA is not an offline application. Installability is a Windows delivery
mechanism, not permission to maintain a second local business database.

## 8. Browser security

- The build emits a meta Content Security Policy with `default-src 'self'`,
  `base-uri 'none'`, `object-src 'none'`, self-only script/style/image/font/
  manifest/worker sources, and `connect-src 'self'` plus only the configured
  Supabase HTTPS/WSS origin. The later selected host must also set equivalent
  response headers, including `frame-ancestors`; local build success is not
  evidence of those host controls.
- No third-party analytics, tag manager, remote font, or runtime script is
  loaded.
- React text rendering is used; `dangerouslySetInnerHTML` is forbidden.
- Environment validation rejects missing URLs, non-HTTPS production URLs,
  non-publishable or JWT-shaped keys, and any variable whose name suggests a
  service-role secret.
- Logs and browser-test artifacts redact authorization headers, JWTs, request
  bodies, and Supabase credentials.
- Unresolved recovery metadata survives logout, is partitioned by authenticated
  actor, and is cleared only by applied recovery or explicit retirement after
  locked `confirmed_absent`. Logout clears tokens and all business state.
- RLS and RPC authorization remain the security boundary. Client hiding is
  usability, never authorization.

## 9. Windows interaction design

The PWA is optimized for a laptop viewport and remains usable on narrower
screens. The main layout contains:

- a left navigation rail for 판단 목록, 새 비교, and 보류 명령;
- a central workspace for targets, offers, scenarios, and comparison cards;
- a right evidence panel on wide screens, collapsing below the comparison on
  narrow screens;
- fixed separation between `계산 결과` and `소유자 결정`;
- explicit loading, empty, unavailable, offline, permission, and recovery
  states.

Every action is reachable by keyboard. Focus returns to the triggering control
after dialogs close. Tables expose headers to assistive technology. Risk and
action states include text labels and icons in addition to color.

## 10. Testing contract

### 10.1 Unit and contract tests

- branded IDs reject zero, negatives, floats, and unsafe JavaScript integers;
- canonical decimal strings reject exponent notation, whitespace, `-0`, NaN,
  and numeric JSON tokens where the wire requires strings;
- strict decoders reject missing, extra, and mistyped keys;
- the capability method proves zero RPC arguments, the other seven read methods
  prove the exact `p_request` key, the eight command methods prove the exact
  `p_command` key, and direct PPL table/view access is absent;
- canonical expected errors and redacted internal errors render fixed Korean
  states;
- no source file contains a business-formula implementation or a `Double`-like
  floating decision field;
- pagination proves immutable snapshots, cursor retention, checked append,
  terminal pages, and filter-reset behavior;
- pending-command tests prove same-UUID exact-envelope recovery, global mutation
  blocking per actor, payload-free persistence, body-lost retirement, and
  actor isolation across reload, close/reopen, logout, user switch, and recovery
  timeout.

### 10.2 Component tests

- capability states hide or disable write controls without bypassing reads;
- comparison and owner decision remain distinct in labels and interaction;
- loading, empty, error, offline, and recovery states are keyboard accessible;
- `더 보기` exists for every paginated surface and cannot issue duplicate
  concurrent requests;
- signed-out, refresh-failure, actor-change, offline, and transport-unavailable
  transitions clear every business DTO and draft before rendering the shell.

### 10.3 Browser and build tests

- production build succeeds from a clean install;
- the manifest is valid and the service worker controls the production preview;
- Edge-compatible Chromium proves the manifest, service-worker control,
  start URL, icons, and standalone display criteria required for installation;
- the service worker cache contains static assets only;
- reload tests prove that Web Storage, IndexedDB, Cache Storage, and service
  worker messages cannot restore a business DTO, draft, or command body;
- a mocked Supabase boundary covers login, capability gating, comparison,
  ambiguous recovery, pagination, logout, and offline fail-closed behavior;
- source and built-artifact scans find no service-role secret, JWT, real data,
  or provider credential.

Backend suites remain binding. Web tests do not replace database RLS, grant,
formula, import, concurrency, or evidence tests.

## 11. Documentation and operations

The implementation task updates:

- `README.md` to describe the Windows PWA as the active milestone client;
- `ARCHITECTURE.md` topology, entry points, module map, counts, and invariants;
- `OPERATIONS.md` with Node, install, development, test, build, preview, and
  Edge-install instructions;
- `docs/MANUAL.md` with Korean Windows login and decision-workflow guidance;
- CI to run deterministic web unit/build checks on Linux; Playwright browser
  acceptance may use a dedicated job with downloaded browser binaries.

Production hosting and Supabase project configuration are separate external
effects. They require a later explicit owner decision and are not implied by a
green local implementation build.

## 12. Migration and plan impact

The reconciled plan set must preserve all of the following; the companion
Task-5/Task-6 and master-plan commit fulfills this design boundary before
production dispatch:

1. amend the main PPL design from `iOS`/`SwiftUI` to the closed Windows PWA
   where client-specific, while leaving the frozen API bytes and its legacy
   Swift transport profile unchanged;
2. append an ADR recording the approved pivot and the no-offline-data posture;
3. replace `2026-07-17-ppl-offer-task5-ios.md` with a complete Windows-PWA plan;
4. replace Swift/Xcode acceptance in Task 6 with Node, web-contract, production
   build, service-worker, and Playwright acceptance;
5. reconcile the master plan, README, manual, operations, and architecture
   scopes without changing Task 1's reviewed implementation commit;
6. bind the PWA transport profile from this amendment in Task 5 without a
   normative wire change or pivot-induced API hash change;
7. preserve the existing Task 2 and Task 3A server contracts and their owner
   gates;
8. independently review the reconciled plan before dispatching backend or web
   implementation.

## 13. Local implementation GO and activation gate

### 13.1 Local implementation GO

The reviewed implementation commit may be called locally complete only when:

- the reviewed backend exposes the exact frozen API and remains authoritative;
- automated tests prove the production preview's installability criteria;
- synthetic mocked sessions prove viewer, owner, nonmember, logout,
  refresh-failure, and actor-change behavior;
- every list surface supports bounded continuation;
- sealed comparison, evidence, and owner decision render exact server values;
- ambiguous commands follow the PWA transport profile without persisting a
  command body or reusing a UUID with an unproven body;
- offline mode exposes no stale business data and permits no business action;
- the service worker cache contains no authenticated or business response;
- existing iOS code remains untouched by the PWA implementation task;
- web, database, import, unit, smoke, privacy, and independent review gates pass;
- no real business data, provider credential, service-role key, push, merge,
  deployment, managed-project mutation, or physical-device claim occurs.

### 13.2 Owner-authorized activation gate

Activation is a later external-effect task and requires explicit owner
authority for all of the following in one reviewed packet:

- choose the HTTPS static host and exact production origin;
- deploy the reviewed static build without embedding a secret;
- disable managed Supabase self-signup and anonymous auth;
- set the exact production and local redirect allowlist;
- provision or verify exactly two approved managed users;
- verify owner/viewer/nonmember boundaries against the managed project using
  synthetic or owner-approved data;
- install and open the deployed PWA in physical Microsoft Edge on the Windows
  laptop and record the manifest, update, logout, and relaunch results;
- approve rollback, backup, monitoring, and support instructions.

Local implementation GO does not imply activation GO.

## 14. External references

- React TypeScript guidance:
  https://react.dev/learn/typescript
- React build-tool guidance:
  https://react.dev/learn/build-a-react-app-from-scratch
- Vite supported runtime and browser posture:
  https://vite.dev/guide/
- Supabase JavaScript auth storage behavior:
  https://supabase.com/docs/reference/javascript/auth
- Microsoft Edge PWA installation example:
  https://learn.microsoft.com/en-us/microsoft-edge/progressive-web-apps/samples/temperature-converter
