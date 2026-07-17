# PPL Offer Decision Engine — Repo-Aligned Roadmap

> **For agentic workers:** REQUIRED SUB-SKILL: use
> `superpowers:subagent-driven-development` to execute each milestone task and
> `superpowers:verification-before-completion` before every GO claim. Start the
> implementation in an isolated worktree with `superpowers:using-git-worktrees`.

**Status:** Planning artifact only. This document does not authorize a commit,
push, external provider call, or real-data import.

**Goal:** Add a narrow, deterministic decision workflow that compares concrete
PPL offers and returns `BUY`, `NEGOTIATE`, `TEST`, `SKIP`, or `NEEDS_INFO`, while
leaving the final commercial decision with an authenticated owner.

**Architecture:** Keep the existing Postgres/Supabase ledger as the system of
record, add revisioned offer facts in `biz`, sealed calculations in a private
`decision` schema, and expose only authenticated RPCs plus read-only presentation
RPCs to an installable, internet-required Windows PWA. The existing SwiftUI
client remains supported but frozen for new PPL work. Build a useful manual-
scenario slice before external providers. Treat licensed market data as
context, never as internal outcome truth.

**Tech Stack:** Postgres/Supabase migrations and RLS, Python 3.14 import and
measurement tooling, pytest, and a static React/TypeScript/Vite PWA using the
Supabase JavaScript client, Vitest, Testing Library, and Playwright on Node
22.12+.

---

## 1. Product decision

Build a **PPL offer decision engine, not a general chatbot**.

The engine answers one bounded question:

> Given an owner-defined choice set, the latest confirmed offer revisions, an
> approved financial formula, an approved risk policy, and evidence available at
> the decision cutoff, what is the transparent posture for each offer and what
> should the owners do next?

The first release supports only the `direct_sales` objective. Brand-awareness
and hybrid objectives may be recorded, but the engine must abstain from ranking
them until the owners approve a separate non-financial policy. It must never
invent a monetary value for audience, buzz, or brand exposure.

The output is a comparison, not an autonomous purchase:

- quoted and all-in cost;
- downside, base, and upside contribution/profit scenarios;
- break-even incremental settled sales or units when the approved denominator
  exists;
- a scenario-based negotiation ceiling;
- missing terms, hard constraints, reason codes, and warnings;
- formula, risk-policy, offer-revision, scenario, and cutoff bindings;
- one deterministic action code; and
- a separate append-only owner decision.

## 2. Repo-derived starting point

The implementation must target `origin/main`, not the stale local checkout.
Verified on 2026-07-17:

```text
$ .venv/bin/python scripts/ci_smoke.py
OK

$ env -u GIT_INDEX_FILE git status --short --branch
## main...origin/main [behind 3]
?? .vscode/

$ env -u GIT_INDEX_FILE git rev-parse HEAD
e446218740b96561933da66c8808f2a1fd64d253

$ env -u GIT_INDEX_FILE git rev-parse origin/main
36f55063a2d87312810e82db624b837289a4a382
```

Do not alter the pre-existing untracked `.vscode/` directory. At execution
time, fetch and create the worktree from the then-current `origin/main`; the SHA
above is an analysis snapshot, not a forever-pinned base.

### Current surfaces and consequences

| Current repo fact | Evidence | Consequence |
|---|---|---|
| Existing PPL tables are accounting records: placements, payments, allocations. | `supabase/migrations/20260702000400_biz_ppl.sql` | Offers, quotes, and market observations need separate tables. |
| Internal P&L is protected from the agency reconciliation lane by a negative source filter. | `rg -n "source <> 'agency_excel_import'" supabase/migrations` found `20260704001000_source_aware_ppl_views.sql:30,99`. | Harden to an explicit positive internal-source allowlist before adding new PPL-adjacent sources. Never put market facts into `ppl_allocations`. |
| Any authenticated account can currently read business rows. | `20260702000800_rls_grants.sql:27` creates `USING (true)`. | Enforce active membership before adding commercial offers or decisions. |
| The iOS app has two read-only tabs and no mutation call. | `rg` found `TabView` with 방송/PPL and no `.rpc`, `.insert`, `.update`, `.delete`, or `.upsert` call under `ios/EvidenceLedger/Sources`. | Preserve that client unchanged for this milestone; add the owner-approved PPL workflow only in the Windows PWA. |
| Current P&L formulas still contain owner-unconfirmed hypotheses. | `docs/MANUAL.md` §3.5. | Do not reuse `biz.slot_pnl` as the new offer calculator. Formula approval is a hard activation gate. |
| A separate worktree contains a strong retrospective recommendation kernel, but its results are explicitly non-actionable. | `recommendation/contracts.py` and the evaluation plan at `8eaed44`; `env -u GIT_INDEX_FILE PYTHONDONTWRITEBYTECODE=1 /Users/hyungkoookkim/evidence-ledger/.venv/bin/python -m pytest recommendation/tests -q -p no:cacheprovider` in that worktree returned `396 passed in 3.02s`. | Selectively port its canonicalization/cohort ideas only in a later comparable/shadow milestone; do not merge that branch wholesale or feed its output to iOS now. |

## 3. Authority and trust contract

The authority order is fixed:

1. Settled internal home-shopping results are authoritative outcomes.
2. An owner-confirmed vendor document/revision is authoritative for quoted PPL
   terms.
3. Owner-verified delivery revisions are authoritative for what actually aired.
4. Licensed external data is contextual market evidence.
5. Naver trend ratios are contextual demand indicators, not sales or absolute
   demand.
6. AI-extracted fields are provisional until an owner confirms every financial
   and contractual field.

Every recommendation-like posture must be sealed before display. The server
must insert the exact input snapshot, cutoff, policy/formula versions, result,
reason codes, and hash in one transaction, then return the already-persisted
presentation. The app renders; it does not recalculate or upgrade an abstention.

The time-leakage rule is structural: an evaluation may use only revisions and
observations whose captured/created timestamp is at or before
`decision_cutoff_at`. A future-record database test must prove exclusion.

## 4. Approaches considered

| Approach | Assessment |
|---|---|
| A. Postgres engine + existing SwiftUI client | Superseded for the PPL milestone by ADR-010. The existing iOS client remains supported and unchanged, but laptop-wide use is the current owner priority. |
| **B. Static Windows PWA + existing Postgres engine** | **Selected.** It keeps one authoritative backend and closed RPC contract while making the complete PPL workflow installable on the single Windows laptop. It requires internet and deliberately caches no business data or authenticated response. |
| C. Merge the dormant recommendation branch and adapt it in place | Rejected. The branch is large, based on different authority and metric assumptions, retrospective, and non-actionable. Port reviewed components by path later. |
| D. Build providers and a broad market lake before the calculator | Rejected. It spends permission and integration effort before proving the core owner workflow. |

## 5. Selected system design

### 5.1 Schema boundaries

- `app`: non-exposed active-member registry and membership helper functions.
- `biz`: vendors, choice-set identities/revisions, option identities, immutable
  offer revisions/deliverables, append-only owner decisions/bookings, and
  authenticated RPC/presentation surfaces.
- `decision`: non-exposed formula/risk versions, approvals, manual scenarios,
  evaluation batches, per-offer evaluations, snapshot hashes, and comparables.
- `trust`: append-only import/evaluation evidence and hashes.
- `market`: added only in the licensed-provider milestone for source rights,
  permission events, fetch/import runs, snapshots, purge events, and normalized
  contextual observations.

Keep `decision`, `market`, and `app` out of the PostgREST exposed schema list.
The PWA performs no direct PPL table/view read: all ordinary workflow reads and
commands use the fixed, member-checking `SECURITY DEFINER` RPC allowlist.
The existing iOS client may continue its legacy security-invoker `biz` views but
gains no PPL surface. The PWA receives only a validated Supabase URL and current
publishable key; no service-role, provider, model, or AI secret belongs in
either client.

### 5.2 Revision shape

Use stable identities plus immutable revisions. One choice set is one proposal
batch from one vendor; it compares that vendor's candidate options. A future
comparison-group layer may compare separate vendor-bound choice sets without
rewriting their original choice environments.

```text
ppl_choice_sets  (bound to one vendor)
  └── ppl_choice_set_revisions
        └── ppl_choice_set_targets

ppl_offer_options  (inherits the choice set's vendor)
  └── ppl_offer_revisions
        └── ppl_offer_deliverables
```

A package can promise multiple programs or airings, so program/channel/time
fields belong on each deliverable, not as one ambiguous field on the offer
header.

Corrections always add a revision. Heads are defined by “no later row
supersedes this row,” matching the existing broadcast-result discipline. Client
roles receive no direct table mutation grants.

Every mutation carries `schema_version` and a client UUID `request_id`. The
server serializes `(actor, operation, request_id)`, stores the request hash and
response in an append-only receipt, returns the same response on an identical
retry, and rejects reuse with different canonical JSONB semantics. Whitespace
and object-key order are not distinct because the RPC receives `jsonb`. This
prevents a response-loss retry from duplicating a choice set, evaluation,
decision, or booking.

### 5.3 Financial representation

Do not use a `vat_included` boolean. Store the source-visible quote and an
explicit normalized VAT tuple:

- `source_quoted_amount`;
- `quoted_base_amount`;
- `quoted_vat_amount`;
- `nonrecoverable_vat_amount`;
- `agency_fee`;
- `production_cost`;
- `other_cost`.

`quoted_base_amount` is always VAT-exclusive. An included quote must satisfy
`source = base + quoted VAT`; an excluded quote satisfies `source = base`; a
not-applicable quote has zero VAT; and nonrecoverable VAT is between zero and
quoted VAT. An unknown/inconsistent tuple is `NEEDS_INFO`. The approved formula
computes all-in cost from explicit fields. `risk_reserve_amount` is an explicit
versioned risk-policy input, not an unexplained hidden constant.

Milestone 1 uses only owner-entered downside/base/upside scenarios. It must leave
probability and quantile fields `NULL` and label the ceiling `scenario_based`.
`BUY` in manual-scenario mode is impossible unless an active risk policy
explicitly sets `manual_buy_allowed=true`; the safe initial setting is false.

`TEST` requires an enabled experimental budget and a downside within that
budget. “Strategically useful” alone is never sufficient.

Hard constraints run before economics. Inventory, timing/operational fit,
regulatory readiness, target-audience fit, price/promotion compatibility,
competing-promotion/category-exclusivity conflict, required-deliverable and
make-good/refund adequacy, and outcome measurability are recorded as
`pass | fail | unknown` with target/deliverable scope and owner/source
provenance. `unknown` yields `NEEDS_INFO`; `fail` yields `SKIP`.

### 5.4 Lifecycle

```text
choice set revision
  → immutable vendor offer revisions + deliverables
  → confirmed manual scenarios
  → sealed evaluation batch
  → displayed comparison
  → append-only owner decision
  → booking
  → verified delivery revisions
  → settled internal outcome measurement
```

An accepted offer may be linked to existing `biz.ppl_placements` accounting
through a booking-to-placement join after owner confirmation. It must not create
an `external_market_import` allocation source. Quote revisions and external
market rows remain outside accounting arithmetic.

## 6. Required owner gates

Execution may create schema and fail-closed machinery before these rulings, but
it must not activate live action output until the relevant gate is recorded.

### Gate A — product/spec amendment

Record ADR-008 and a design amendment stating that the direct-sales PPL offer
engine is the next bounded product slice. Existing chat, broad `learn`, and
general recommendation phases are deferred, not silently deleted.

### Gate B — financial formula

Both active owners approve:

- target metric, recommended default: incremental settled contribution;
- marginal contribution treatment for each commission model;
- returns, cancellations, fixed fees, agency/production/vendor fees, set cost,
  stockouts, VAT, package allocation, and timing;
- break-even sales-versus-units semantics; and
- symbolic examples for every rule.

The committed formula document contains symbolic definitions and synthetic
examples only. Sensitive real rates/examples live in the database or gitignored
owner evidence.

### Gate C — risk/action policy

Both active owners approve downside tolerance, choice-set/monthly budgets,
experimental budget, risk reserve, scenario-only BUY permission, and the exact
action truth table. Sensitive amounts stay out of git.

### Gate D — initial offer formats

There is no roadmap default for the optional file lane. Gate D chooses either
the manual Windows-PWA form alone or that form plus the exact authorized
CSV/XLSX contract. PDF, email, image/KakaoTalk, and AI extraction are deferred.

### Gate E — 라방바 acquisition

Record one mode with evidence of rights:

1. licensed API/bulk feed;
2. authorized business-plan file export;
3. written authorization for a separately scoped public-schedule collector; or
4. disabled.

Download/export access alone is not approval. The Gate E record defaults every
dimension to denied and must explicitly cover internal storage after
subscription, automated processing, allowed fields, derived-data retention,
model/training use, attribution, redistribution, user count, retention/deletion,
and license interval before any file or API adapter runs.

No authenticated scraping, cookie replay, CAPTCHA bypass, paywall bypass, or
logged-in sales extraction is permitted.

## 7. Milestones

### Milestone 0 — align authority and membership

- bind ADR-008 and the design amendment;
- enforce at most two active members and owner-only mutation RPCs;
- protect existing base tables, views, and RPCs from authenticated non-members;
- keep trusted local import paths working; and
- replace negative PPL source classification with explicit internal/agency
  classifications without changing current arithmetic.

**Acceptance:** member/non-member/anonymous and view-bypass tests pass; direct
writes remain denied; existing import, DB, smoke, and iOS suites remain green.

### Milestone 1 — useful without external data

- revisioned vendor-bound choice sets, vendors, offers, deliverables, hard-
  constraint facts, scenarios, and owner
  decisions;
- approved formula/risk versions with two-owner approval events;
- deterministic manual-scenario calculator and server-sealed evaluations;
- manual Windows-PWA form, plus signed CSV/XLSX import only if Gate D selects
  `manual_csv_xlsx`;
- Korean Windows-PWA offer comparison and evidence screens; and
- no probability, provider, AI, or market claims.

**Acceptance:** two synthetic offers can be entered, sealed, compared, and
decided; a correction creates a new revision; future facts are excluded; every
displayed number maps to a sealed input and formula version.

The detailed execution plan is
`docs/superpowers/plans/2026-07-17-ppl-offer-decision-engine-milestone1.md`.

### Milestone 2 — delivery, outcomes, and internal comparables

- booking-to-accounting linkage without duplicate cost rows;
- promised-versus-actual delivery revisions for air time, duration, exposure,
  placement/integration, program/reach evidence, schedule changes, make-goods,
  and final charge;
- target-window linkage to settled internal results with explicit
  `days_before_slot`, `hours_before_slot`, day-of-week/daypart, same-day,
  previous-PPL lag, and outcome-window slot count;
- versioned baseline methods (matched non-PPL slots, pre/post windows, or an
  owner-approved alternative), confounders, negative observations, and outcome
  grades;
- exact matched internal comparable cohorts with product/channel/day/time,
  commission model, price band, season, and timing dimensions;
- hierarchical fallback that visibly weakens confidence and never calls a broad
  cohort an exact match; and
- retrospective/shadow evaluation only.

Selectively port canonicalization, snapshot/replay, cohort, abstention, and
uncertainty components path-by-path from `6289a71^..8eaed44` (equivalently the
recommendation paths in `14a0e53..8eaed44`). Do not merge the worktree
branch wholesale. Replace its hypothetical financial formula and candidate
universe with the approved database contract. Preserve `actionable=false` until
a later activation gate.

Do not port the dormant cohort/snapshot SQL unchanged: it repeats the negative
`source != 'agency_excel_import'` classifier and a hypothetical P&L formula.
Preserve the M1 Postgres JSONB hash as its own version; the dormant Python
canonical-JSON hash is a different contract and must not rewrite old hashes.

The M1 output field is `manual_policy_action`. M2 empirical material is a
separate `empirical_shadow_context` DTO: it is non-actionable and cannot alter,
upgrade, or disguise the M1 action.

### Milestone 3 — licensed market context

- append-only provider permission events and a current-permission view;
- license interval, allowed fields, automated-use, derived-data/model-use,
  redistribution, retention, user-cap, and deletion obligations;
- executor checks immediately before acquisition and again before persistence;
- licensed/manual 라방바 file adapter using canonical source code `labangba`;
- Naver Search Trend and Shopping Insight official API adapters with runtime
  configurable budgets; and
- market context shown separately from internal outcome evidence.

The planned tables are `market.sources`, `permission_events`,
`current_permissions`, `fetch_runs`, `raw_snapshots`, `purge_events`,
`home_shopping_market_slots`, `search_trends`, `shopping_trends`,
`program_metrics`, and `program_aliases`. Every normalized observation binds its
run, captured time, provider record ID, allowed-field contract, and raw hash.

Until provider methodology is documented, 라방바 sales fields carry
`sales_value_type='unknown'` and cannot be compared as settled GMV or attributed
revenue.

### Milestone 4 — closed decision loop

- evaluate booked offers against settled internal outcomes;
- show forecast/scenario versus actual without causal overclaiming;
- capture owner adherence and reflection; and
- report calibration/model-readiness with committed measurement tools.

### Milestone 5 — optional activation and automation

Only after sufficient prospective shadow evidence and a separate two-owner
approval:

- activate empirical probability/distribution fields;
- extend the existing `PPL 판단` tab with a separately labeled activated
  empirical card;
- consider versioned predictive models; and
- consider AI-assisted document extraction.

Portfolio optimization, autonomous purchasing, unrestricted research chat, and
scraping remain separate product decisions.

## 8. Provider policy

### 라방바

Use 라방바 only as competitor and market context: schedule, product/category,
channel/program/time, price, and licensed market metrics. Internal settled rows
remain the outcome authority.

The current official site describes 17-channel coverage beginning 2024-07-01
in its [launch notice](https://live.ecomm-data.com/comm/list?post_no=1015),
separates recent/free access from paid historical/export access, and reserves
data/business rights to CV3 under the contracted scope on its
[plan page](https://live.ecomm-data.com/plan). The
[service terms](https://live.ecomm-data.com/terms/service) are an additional
reason to require explicit licensed/authorized acquisition instead of deriving
permission from technical accessibility. These commercial facts are
time-sensitive and must be re-checked at implementation. No price, quota, or
endpoint is hardcoded into migrations or tests.

The production adapter order is:

1. authorized file import;
2. official licensed API/feed when CV3 supplies a contract and specification;
3. separately planned authorized public-schedule collection only after written
   permission.

### Naver DataLab

Use the official [Search Trend API](https://developers.naver.com/docs/serviceapi/datalab/search/search.md)
and [Shopping Insight API](https://developers.naver.com/docs/serviceapi/datalab/shopping/shopping.md).
Store relative ratios as ratios, not volume or sales. Configure call budgets at
runtime and confirm the current application quota in the Naver developer
console before activation; do not encode an old marketing-page quota as a
product invariant.

### Nielsen and RACOI

Start as licensed/manual imports. Automation requires a documented permitted
interface and a new adapter review.

## 9. Data protection and measurement

- Real workbooks, vendor quotes, screenshots, owner rates, budgets, loss
  tolerances, and results never enter git.
- Committed fixtures are unmistakably synthetic.
- Real imports and signed review artifacts live under gitignored `data/` or an
  approved private storage location.
- Every gate number and financial verdict is produced by a committed database
  function or measurement script.
- A local real-data result may be cited by instrument/hash, but the business
  values themselves are not copied into committed docs or tests.
- Raw provider bytes are immutable while retained. If a license requires
  deletion, delete the object and append a purge event containing its prior hash,
  reason, actor, and timestamp; never pretend retention is append-only when the
  contract says otherwise.

## 10. Execution discipline

This roadmap spans independent subsystems and triggers R-ORCH. Execute one task
at a time in a clean worktree, one commit per task, with:

1. failing tests first;
2. smallest implementation;
3. task-local spec review;
4. task-local code-quality review;
5. relevant suites plus `scripts/ci_smoke.py`;
6. independent read-only Codex verification for auth, money, trust, and task GO;
7. explicit owner stop at every gate; and
8. no push before recorded GO and separate owner push authorization.

Before every task, re-run impact analysis. In particular, grep all writers and
all sibling policies/views/RPCs whenever a business field, shared flag, source
classification, or security fence changes.

## 11. Roadmap completion criteria

The roadmap is complete only when:

- owners can compare real confirmed offers without external data;
- all business numbers are server-computed and sealed before display;
- revisions, evidence, cutoff, policy, and formula provenance are visible;
- non-members and anonymous users cannot read or mutate any business surface;
- external adapters cannot run outside their recorded license scope;
- market context is visibly separate from internal outcome evidence;
- outcomes close against settled internal records; and
- activated probability/model claims, if any, have prospective shadow evidence
  and a distinct owner activation record.
