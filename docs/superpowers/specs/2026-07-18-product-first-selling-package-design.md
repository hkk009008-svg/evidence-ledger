# Product-First Selling Package Design

**Status:** owner-approved product outcome and reviewed design contract;
behavior-changing local implementation requires a separate route and GO.

**Product surface:** one Korean-first Windows laptop PWA.

## 1. Outcome

The product starts with what the owner is selling. It must answer, in order:

1. Which real offered home-shopping slot should be booked for this product?
2. For that slot, which real PPL placement should be booked, or is no PPL
   better?
3. What exact price, terms, conditions, evidence, and calculation support the
   answer?

The backend evaluates complete candidates of the form

```text
(product, home-shopping offer, PPL offer | no-PPL)
```

and persists one winner plus ranked alternatives. The presentation remains
product-first even though evaluation is joint. The client never chooses the HS
slot first and then optimize PPL against an already-fixed answer.

## 2. Windows workflow

The PWA has four dedicated workspaces:

1. **Product** — choose the canonical product and confirm its selling
   configuration, including sale price, unit/set cost, inventory, promotion,
   and any owner-required constraint.
2. **Home-shopping offers** — enter only real offered channel slots with exact
   broadcast date/time, commission/fixed fee, settlement, returns,
   cancellation, inventory, make-good, and other material conditions.
3. **PPL options for each HS offer** — enter real program/channel/date/time,
   timing relative to the HS slot, all-in price, deliverables, usage rights,
   cancellation/make-good terms, and constraints. No-PPL is always generated
   by the server and is not a fake vendor offer.
4. **Recommendation** — show BUY, NEGOTIATE, TEST, SKIP, or NEEDS_INFO; the
   exact HS and PPL/no-PPL choice; booking ceilings and required conditions;
   downside/base/upside arithmetic; evidence; missing facts; evidence grade;
   and ranked alternatives.

The UI renders a sealed backend result exactly. Client-side formulas,
re-ranking, substituted assumptions, and automatic purchase are forbidden.

## 3. Reuse instead of rebuild

The amendment preserves the existing:

- active-member/owner boundary, RLS and grant posture;
- actor-scoped command receipts and replay semantics;
- immutable identity/revision pattern and expected-head conflict handling;
- canonical products, channels, broadcast slots, programs, and PPL terms;
- owner-approved formula/risk version pattern and existing Gates B/C;
- monotonic cutoff, sealed snapshots, hashes, and evidence chain; and
- frozen `ppl-offer-api-v1` as a PPL sub-contract.

The current PPL engine may still evaluate the economics and constraints of a
PPL option. It is not the complete product package optimizer because it does
not rank HS offers, assign a PPL/no-PPL alternative to each HS candidate, or
persist one joint winner.

## 4. Minimal additive domain

### 4.1 Selling case

One `selling_case` binds one canonical product to one immutable revision of
the owner-confirmed selling configuration. It carries no guessed value.
Corrections create a new revision.

### 4.2 Home-shopping offer

One `hs_offer` is a real vendor/channel offer, not a historical broadcast row.
Its immutable revision records:

- channel and exact proposed start/end;
- source quote and expiry;
- commission model/rate, fixed fee, and any per-unit fee;
- settlement, returns, cancellation, refund/make-good, inventory, exclusivity,
  and other material conditions;
- source reference/hash and owner confirmation reason; and
- lifecycle state `draft | confirmed | withdrawn | expired`.

An existing `biz.broadcast_slots` row may be referenced as evidence or as a
later booked/actual slot. It is not silently treated as a current offer.

### 4.3 PPL assignment

Each joint candidate binds exactly one HS offer revision to either:

- one current PPL offer revision and the deliverable(s) relevant to that HS
  offer; or
- the first-class `no_ppl` alternative with zero PPL quote cost.

No-PPL still carries HS economics and constraints. Absence of a historical PPL
allocation is `unknown`, not evidence that no PPL aired.

### 4.4 Package evaluation

The server enumerates only compatible current tuples, applies hard constraints,
calculates all candidates at one cutoff, and persists:

- the exact selling-case, HS, PPL/no-PPL, formula, risk-policy, scenario,
  budget, and evidence bindings;
- downside/base/upside contribution and profit;
- break-even and scenario-based ceiling values defined by the active owner
  formula;
- action, reason codes, missing fields, evidence grade, rank, and tie-break
  fields; and
- one winner, or no winner when every candidate is NEEDS_INFO or infeasible.

The deterministic order is the fixed calculated-action precedence `BUY`,
`NEGOTIATE`, `TEST`, `NEEDS_INFO`, `SKIP`; then higher base profit; higher
downside profit; lower total committed cost; earlier HS start; lower HS offer
revision ID; and lower PPL offer revision ID with no-PPL represented by zero.
This ranks server-calculated outcomes and does not change the active formula,
risk thresholds, or owner authority. `BUY` is a calculated posture, never a
booking or spend instruction.

## 5. Calculation and truthfulness

Milestone 1 remains a deterministic owner-scenario calculator. For each joint
candidate and each `downside | base | upside` scenario, the backend applies the
active versioned formula to explicit product, HS, PPL/no-PPL, and other cost
inputs. Probability and quantile fields remain null.

Until Gates B/C are approved and activated, evaluation fails closed with a
policy-inactive state. This amendment does not infer commission treatment,
returns, allocation, rounding, risk tolerance, budgets, or BUY permission.

## 6. Evidence and historical resources

Existing workbook/DB history is valuable but not yet causal evidence of PPL
lift. Initial results may show it only as descriptive or
`empirical_shadow_context`; it cannot upgrade an action or manufacture a
probability.

A later accuracy slice must first record:

- `confirmed_ppl | confirmed_no_ppl | unknown` exposure per actual slot;
- verified PPL delivery time, duration, integration, deliverables, and final
  cost;
- owner-confirmed settled result revisions rather than promoting every
  provisional import;
- stable source-version reconciliation; and
- settled-only comparable features for product, channel, weekday/daypart,
  price, commission model, promotion, inventory/stockout, prior exposure, and
  outcome window.

Causal lift requires prospective treatment/no-treatment logging and a reviewed
randomized or credible quasi-experimental design. More historical rows alone
do not satisfy that requirement.

Every displayed fact identifies its included source rows, excluded rows and
reason, as-of cutoff, formula/risk version, and evidence grade. Real workbook
values and owner policy values remain outside git.

## 7. API boundary

`ppl-offer-api-v1` remains immutable and namespaced. A compact additive
`selling-package-api-v1` owns stable HS offer, selling-case, joint evaluation,
recommendation, and package-evidence DTOs. The Windows application may call
both closed adapters; executable source checks enforce each adapter's literal
inventory locally rather than pretending the PPL inventory is the entire app.

The Windows client must not bind its contract to the mutable shape of
`biz.slot_pnl` or `biz.ppl_monthly`. Any historical context used by this client
comes through a stable projection/RPC with an explicit version.

## 8. Authority boundaries

This design alone authorizes no production code, owner ruling, policy activation,
real-data import, booking, package/network effect, deployment, push, or merge.
Task 3B still waits for Gates B/C. Optional signed file import still follows
Gate D. Every behavior-changing implementation range requires a distinct
non-author Operator review before publication.

Seats may transfer or exchange implementation ownership through a durable
accepted handoff without coordinator approval. The coordinator records
convergence and does not select implementation methods.
