# DECISIONS — Architecture Decision Record Log

This file is the append-only ADR log for evidence-ledger. Each entry records an
architectural or governance decision at the moment it was made, together with
the context that made it necessary and the consequences (positive and negative)
accepted at that time. **Append-only — never edit prior entries.** If a
decision is superseded, add a new entry that references the old one by number
and explains what changed and why; leave the original entry exactly as written.

---

## ADR Template

```
## ADR-NNN: <Short imperative title>

**Status:** Proposed | Accepted | Superseded by ADR-NNN

**Context:**
[1–3 sentences: what situation, constraint, or problem forced a decision?]

**Decision:**
[1–3 sentences: what was decided, stated unambiguously.]

**Consequences:**
- [Positive consequence]
- [Negative consequence / accepted tradeoff]
- [Follow-on work created, if any]
```

---

## ADR-001: Adopt governance bundle — Option B partial bind (2026-07-03)

**Status:** Accepted

**Context:**
Phase 1 reached GO at `1b6d096` with a substantial multi-suite codebase
(db 37 / import 64 / iOS 6 tests), but the repo had **zero CI**, no
session-start smoke check, a history of docs-staleness NO-GOs, and two
tree-collision near-misses from concurrent agent work. The governance-OS
transfer bundle (origin: `hkk009008-svg/governance-os`) offers exactly the
missing machinery, but was built for a four-seat concurrent fleet this
two-owner app does not run.

**Decision:**
Bind the bundle **partially** (Option B): adopt the fail-closed gate scripts
(`scripts/check_placeholders.py`, `check_no_ceremony.py`, `check_doc_claims.py`,
`check_arch_freshness.py`, `ci_smoke.py`, `consume_reviewer_result.py`), the
session hooks (`.claude/hooks/`, hookify guard rules), the tree-collision
primitives (`coordination/bin/claim-lock` + `release-lock`, and the
`coordination/presence/` active-writer signal — its README/template rebound
to single-repo collision-signal scope, stripped of the origin's multi-seat
mailbox/coordinator doctrine), and the truth-doc skeletons
(ARCHITECTURE.md, OPERATIONS.md) + doctrine docs (CLAUDE.md, AGENTS.md,
RUNBOOK-DAILY.md, docs/protocol/claude/, docs/PROTOCOL-RULES-LOG.md).
**Skip** the seat/mailbox/threeway machinery — this repo runs a single
controller session + ephemeral subagents + standing independent Codex
verification, not four concurrent seats. Baked defaults recorded with the bind:

- **Fresh DECISIONS log** — this file starts at ADR-001; the origin repo's ADR
  history is NOT inherited. ADR-numbered comments inside the copied scripts
  (e.g. "ADR-002" in check_placeholders.py, "ADR-003" in check_arch_freshness.py)
  refer to the ORIGIN repo's log — `hkk009008-svg/governance-os` ADR-002..005 —
  not to this file; they are groomed to carry that provenance pointer rather
  than renumbered.
- **PROGRAM-MANUAL.md not copied** — the doc-claims gate is scoped off it; the
  owners' intent doc here is the design spec + docs/MANUAL.md.
- **No macOS CI job** — CI is Python-only (gates + unit tests); iOS tests run
  locally via `scripts/ci_local.sh` (needs Xcode + the local supabase stack).
- **money-gate-reviewer not copied** — no AI-spend lane exists in Phase 1;
  revisit at the Phase-2 AI-spend lane (grounded chat / recommendations).

**Consequences:**
- The placeholder allowlist (`scripts/placeholder_allowlist.txt`) is the
  binding-debt meter: every file still carrying skeleton tokens is listed
  there; an empty allowlist = fully bound.
- ARCHITECTURE.md / OPERATIONS.md are bound as skeletons only (H1 retitled);
  filling them against the real tree is the next binding session, and only that
  fill may set a real `*Last verified:*` stamp (which arms the freshness gate).
- Every doctrine rule in CLAUDE.md / AGENTS.md starts SOFT except what the
  committed scripts enforce (placeholder scan, anti-ceremony, doc-anchor drift
  on ARCHITECTURE.md, arch-freshness, reviewer-result schema).
- Governance surface adopted exceeds current team size (locks for a
  single-controller repo) — accepted as cheap insurance against the recorded
  near-misses; unused atoms may be pruned by a future ADR.

---

<!-- Append new ADR entries below this line. Do not edit entries above. -->

## ADR-002: Agency-lane allocations never enter P&L arithmetic (source-aware views) (2026-07-04)

**Status:** Accepted

**Context:**
The T14 item 6 agency load lane made `source='agency_excel_import'` a second
writer into `biz.ppl_allocations`, deliberately linking to the same
internal-lane `broadcast_slots` — but the agency 편성 공유 workbook is a second,
independent EVIDENCE source for the same real-world PPL cost the internal
workbook already models (analysis doc §6: cross-source reconciliation).
Migration 5's views summed all allocations with no source discrimination, so
dual-loading both lanes into one DB would double-subtract PPL from
`operating_profit` on every doubly-allocated slot and make `ppl_monthly`'s
paid-vs-alloc `diff` meaningless (T14 build review round 1, confirmed by live
repro: one slot, 12M KRW from each lane → `ppl_allocated = 24M`).

**Decision:**
P&L arithmetic counts internal-lane allocations only
(`source <> 'agency_excel_import'` — the formulas' effective meaning before the
agency source existed); agency-lane sums surface as separate reconciliation
columns (`slot_pnl.agency_ppl_allocated`, `ppl_monthly.agency_alloc_total`)
appended to the same views (migration
`20260704001000_source_aware_ppl_views.sql`). No view arithmetic ever adds the
two sources together, so dual-loading is safe by construction.

**Consequences:**
- Dual-loading both lanes needs no operational "never load both" guard; the
  reconciliation comparison the analysis doc intends is a per-slot/per-month
  column pair, queryable without a separate report artifact.
- The §9.4 formula hypotheses are untouched (this pins their pre-agency
  semantics); any true formula change remains a new migration + test update.
- A future third source label must decide at introduction whether it is
  P&L-bearing (internal-style) or evidence-only (agency-style) — the views now
  discriminate on the specific agency label, not on a general source taxonomy.
- Regression pinned by `db/tests/test_metric_views.py::test_pnl_views_never_double_count_agency_lane`.

## ADR-003: Agency-lane scope-overlap re-loads are blocked — delete-and-reload, no incremental load (2026-07-04)

**Status:** Accepted

**Context:**
The agency 편성 공유 workbook is cumulative: the agency re-shares the SAME file
with new snapshot sheets appended, and every sheet is a full schedule snapshot
that repeats past broadcasts. The re-run guard keys on
(workbook_sha256, snapshot_scope); an appended sheet changes both, so the
natural steady-state action — re-loading the updated file — passed the guard
and re-inserted every previously collapsed row as a NEW placement
(`ppl_allocations`' `(placement_id, slot_id)` conflict key cannot dedup across
new placement ids), silently doubling the reconciliation columns
(`slot_pnl.agency_ppl_allocated`, `ppl_monthly.agency_alloc_total`) whose
entire purpose is cross-source reconciliation (T14 build review round 2,
confirmed by live repro: v1 11 placements → v2 23; recon 25M → 50M KRW).

**Decision:**
`run_import.py --agency-workbook` blocks any load whose snapshot-scope
FAMILIES overlap a previously loaded agency `import_root` while agency-lane
rows are live in `biz.ppl_placements` (`반영 차단(범위 겹침)`). The recovery
path is delete-and-reload: remove `source='agency_excel_import'` rows from
`biz.ppl_allocations`/`biz.ppl_placements`, then re-load the FULL updated
workbook (the guard then proceeds with a loud `주의(범위 겹침)` notice).
Incremental (new-sheets-only) loading was rejected for now: placements carry
no persistent natural key, and even a fresh-sheets-only workbook re-mentions
historical slot keys, so any partial re-load can duplicate. The advisory lock
became lane-wide (the overlap guard reads cross-workbook state, which
per-workbook lock keys cannot serialize).

**Consequences:**
- The owner's steady-state update flow is documented in MANUAL 절차 4
  (two-step: DELETE agency-source rows, re-run the full file); trust.evidence
  stays append-only, so the load history survives the delete.
- Re-loading is deliberately more friction than the internal lane; an
  incremental agency load lane remains future work ([예정] in MANUAL).
- Two agency workbooks with disjoint families still co-load freely.
- Regression pinned by
  `import/tests/test_agency_load.py::test_agency_updated_workbook_reload_blocked_on_scope_overlap`
  and `::test_agency_updated_workbook_loads_after_delete_and_reload`.

---

## ADR-004: net_amount may be negative — record returns-netting as reality (2026-07-07)

**Status:** Accepted

**Context:**
The first real internal import (2026 workbook, 437 parsed rows) was rejected
inside its single transaction by `broadcast_results_net_amount_check`
(`net_amount >= 0`): 16 rows (2026-02..2026-04) carry positive 총주문(gross)
with negative 순주문(net). The pattern — small gross with a much larger
negative net — is cancellations/returns from earlier broadcasts being netted
against a later date's row. The `>= 0` check was a schema-side assumption from
the Task-3 migration (`순주문(+)` comment), not an owner-adjudicated rule; the
design spec does not pin net non-negativity anywhere.

**Decision:**
Owner adjudicated 2026-07-07 (same Q&A lane as the T14 item-4/5 decisions):
record reality. Migration `20260707000100_allow_negative_net.sql` drops the
net_amount non-negativity check; `gross_amount >= 0` and NOT NULL are
unchanged. P&L views pass the negative net through arithmetic unchanged —
the loss is shown, not masked. Alternatives rejected: treating the 16 rows
as workbook data errors (they are systematic, not typos) and loud-skipping
them (a P&L system of record must not drop real money movements).

**Consequences:**
- All 437 workbook rows import as recorded; the trust surface stays
  fail-loud for negative gross.
- Downstream consumers (slot_pnl 손익/B.E.P math, iOS KRW display) already
  handle negative values; conversion-rate style metrics may exceed [0,1]
  bounds on netting rows — readers of ppl_monthly/slot_pnl must expect that.
- Regression pinned by
  `db/tests/test_broadcasts.py::test_negative_net_is_recorded_reality`;
  negative-gross rejection remains pinned by
  `::test_universal_checks_reject_negative_money`.

---

## ADR-005: commission_model may be NULL — 미정 for unsettled deals (2026-07-07)

**Status:** Accepted

**Context:**
The real internal import surfaced that the workbook is also a forward
schedule: 16 of 437 rows have a blank 수수료형태 — 15 upcoming broadcasts
(2026-07-09..07-30 at adjudication time) whose commission deal is not yet
settled, plus one past zero-order slot. `broadcast_slots.commission_model`
was NOT NULL with a six-value check, so the single-transaction import
rolled back. slot_pnl arithmetic already NULL-guards on commission_rate
(all 16 rows have none), and the iOS app does not decode commission_model,
so an unknown model cannot break any consumer.

**Decision:**
Owner adjudicated 2026-07-07: import as 미정. Migration
`20260707000200_allow_null_commission_model.sql` drops NOT NULL and adds
`commission_model IS NULL OR IN (…)`; the loader maps blank cells to NULL
(`import/load_staging.py`). Same NULL-loud doctrine as the 정액 P&L decision
(T14 item 4): record the unknown, never invent a value, never drop the row.
Deal terms get filled later via the Phase-2 entry lane. Alternatives
rejected: loud-dropping the 16 rows (the upcoming schedule is a product
feature — 계획 rows), owner pre-filling the workbook (forces invented data
for genuinely unsettled deals).

**Consequences:**
- All 437 rows import; future-schedule slots render with NULL economics
  until settled (P&L 계산 불가, consistent with NULL-loud).
- Known-model strings remain fail-loud (check keeps the six-value set).
- Regression pinned by
  `db/tests/test_rpcs.py::test_null_commission_model_accepted_unknown_string_rejected`.

---

## ADR-006: Agency-lane loud-keep — memo whitelist, channel-less costed rows, weekday mismatch, placeholder products (2026-07-07)

**Status:** Accepted

**Context:**
The first real agency workbook (0706 루템 편성 공유, collapsed ~1067 rows;
counts from a gitignored local run, R-DATA) cannot load through
`import/load_agency.py`. The 108-agent adversarial verification + a Codex
read-only cross-check (`.superpowers/sdd/agency-checklist-verification-2026-07-07.md`)
found: (1) 61 costed rows with an empty/noise 홈쇼핑 방송 cell (no channel) and
3 weekday_ok=false rows each hit a REJECT path, and ANY reject aborts the
one-transaction load — so nothing could ever load; (2) `company_raw` (홈쇼핑사
열) doubles as a free-text memo column ('NS 불가', 'GS, LT 가능', '편성비중 이슈',
'PPL 삭제 완료', '롯데->홈앤으로 이동', '정률', …) whose strings were swept into the
channel entity stream and would be INSERTed into `biz.channels`; (3) the
`AGENCY_CHANNEL_ALIASES` mappings 'GSD'→'GS_D' / 'LTD'→'LT_D' predate the
owner's session-2 override that merged GS_D/LT_D back into the base codes, so
they would insert channel codes that do not exist internally and break
`_find_slot`; (4) placeholder product tokens ('미정', 'PS 예정', …) had the same
entity-leak problem as the memos, and `read_checklist` has only MERGE|KEEP —
no way to express EXCLUDE.

**Decision:**
Owner adjudicated 2026-07-07 (same Q&A lane as ADR-004/005): the agency source
exists for its cost evidence, so *record reality loudly, never drop it*. Four
seams, all loader-side (`import/load_agency.py`), each surfacing a loud warning
that rides the sha-bound import evidence + the report CSV:

- **Seam 1 — memo text never becomes a channel entity.** `company_raw` is
  whitelisted against the (case-folded) `AGENCY_CHANNEL_ALIASES`; a value not
  in the table is excluded from the channel stream in BOTH the propose path and
  `_ensure_entities`, aggregated per distinct value into a warning. Token
  matching is insufficient ('정률' has no space/issue token, defeating the
  parser's `_looks_like_issue_text`), so the alias table is the whitelist.
  `channel_raw` (the real, regex-guarded channel column) is NOT whitelisted —
  unknown channel spellings still propose normally.
- **Seam 2 — channel-less costed rows load, no slot allocation.** A costed row
  with no channel is KEPT as a placement (cost evidence is the reconciliation
  value — the loader's own docstring principle) with no allocation, warned;
  formerly a reject. No schema change: `biz.ppl_placements` has no channel/slot
  column (verified `\d` on the live table), so a channel-less placement is
  structurally identical to the existing loud no-slot forward-schedule path.
- **Seam 3 — weekday-mismatch rows load with a warning.** Same loud-keep
  principle; formerly a reject. The alias table is also refreshed:
  'GSD'→'GS', 'LTD'→'LT', add '롯데'→'LT', and lookups are case-insensitive so
  'sk' resolves to SK. 'CJD'→'CJ' etc. unchanged.
- **Seam 4 — placeholder product tokens excluded.** An owner-ruled constant set
  `PRODUCT_PLACEHOLDER_TOKENS` = {'미정','아이템 미정','아이템미정','PS 예정',
  'PS? 마그네슘? 재방이 롯데임'} is excluded from the product stream in both the
  propose path and `_ensure_entities`; the row stays in the agency lane, and
  costed rows still load placements (agency placements carry no product_id).
  Each excluded value is warned. 'PS MAX 런칭' is deliberately NOT a placeholder
  (owner merged it into PS MAX via the checklist).

Rule #13 disposition: the ONLY remaining reject is a costed row with no PPL
name — it has no `tv_show` entity, so no placement is constructible; unlike the
weekday/channel-less cases it cannot be loud-kept, so it stays a reject that
aborts the one-transaction load. Alternatives rejected: manual pre-adjudication
of every channel-less row (defeats the one-shot import), and an EXCLUDE
decision in the checklist (a schema/format change for values the owner has
already ruled are never entities).

Final owner gate (2026-07-07): `PPL 취소완료` in the 홈쇼핑 방송 cell is also a
seam-2 noise/cancellation token, not a real `PPL` channel. Costed rows carrying
that token load as channel-less placements with no slot allocation.

**Consequences:**
- The real agency workbook can load: former hard blockers become loud-kept
  placements + accounted warnings, all in one committed transaction.
- New `AgencyLoadReport` accounting (`placements_without_channel`,
  `rows_weekday_mismatch`, `channel_memos_excluded`,
  `product_placeholders_excluded`) is bound into the `import_report` evidence
  and printed loudly in the run summary (parity with the internal lane's
  dropped-row breakdown).
- Memo/placeholder strings never reach `biz.channels`/`biz.products`; the
  channel/product vocab stays clean without owner hand-editing.
- Regressions pinned by `import/tests/test_load_agency_unit.py` (seam helpers,
  alias refresh) and `import/tests/test_agency_load.py` (four live-DB seam
  tests + the retained no-PPL-name rollback test). No migration — the seam
  needed none.

## ADR-007: Phase 2 client write path uses exactly two auth-stamped RPCs (2026-07-08)

**Status:** Accepted

**Context:**
Phase 1 deliberately kept authenticated clients SELECT-only: tables had RLS +
SELECT grants, direct INSERT/UPDATE/DELETE was revoked, and `record_slot` /
`record_result` EXECUTE was not granted. Phase 2's system-of-record acceptance
requires in-app entry of a real week's broadcasts, but the trust fence still
requires clients to avoid table writes and avoid client-supplied provenance.

**Decision:**
Expose exactly two mutation surfaces to role `authenticated`:
`biz.record_slot(jsonb)` and `biz.record_result(jsonb)`. Migration
`20260708000100_entry_write_path.sql` recreates both as SECURITY DEFINER with a
fixed `search_path`, stamps authenticated writes from Supabase auth identity
(`auth.jwt()->>'email'`, falling back to `auth.uid()`), and forces
`source='form'` when an auth identity is present. Resolver helpers and tables
remain ungranted; imports/service-role calls keep the existing payload-driven
`source='excel_import'` and `entered_by` behavior.

**Consequences:**
- The iOS app can gain entry forms without receiving table mutation grants.
- Spoofed `entered_by` and `source` fields from authenticated clients are ignored.
- The RLS/grant pin changed from "no write RPC execute" to "only these two
  entry RPCs execute"; direct table writes and resolver RPCs stay denied.
- Regression coverage lives in `db/tests/test_entry_write_path.py` and the
  flipped pin in `db/tests/test_rls_grants.py`.

---

## ADR-008: Build the direct-sales PPL offer engine as an additive vertical slice (2026-07-17)

**Status:** Accepted for planning; activation remains owner-gated

**Context:**
The existing product records and displays historical broadcast/PPL accounting,
but it has no bounded workflow for preserving vendor offer revisions, comparing
manual direct-sales scenarios, sealing the exact evidence used, and recording a
separate human decision. The approved 2026-07-02 design also contains broader
chat, learning, and recommendation phases whose trust fences remain valid but
whose breadth would delay a useful owner workflow.

**Decision:**
Add the direct-sales PPL offer decision workflow as a new vertical slice on the
existing Postgres/Supabase system of record and existing SwiftUI app. Stable
identities plus immutable revisions live in `biz`; authorization and private
actor-scoped command receipts live in non-exposed `app`; formula, risk, manual
scenario, and sealed evaluation records live in non-exposed `decision`; and
import/evaluation evidence extends `trust`. The calculated five-state posture is
never purchase authority; a separate authenticated owner action remains final.
Formula, risk/action, timezone, rounding, package-allocation, and initial-format
behavior stay fail-closed until the owners answer the batched activation packet.

Alternatives considered:

- **SwiftUI vertical slice (selected):** preserves one product, one system of
  record, and a thin client that renders server-sealed values.
- **New web/PWA:** rejected for this milestone because it creates a second
  product/write client before the owner workflow is proven.
- **Merge the dormant recommendation branch:** rejected because its retrospective
  assumptions and non-actionable output are not this prospective, owner-gated
  contract; reviewed components may be ported later by path.
- **Provider-first build:** rejected because provider permission and market
  context cannot substitute for the internal formula/risk/offer workflow.

**Consequences:**

- The app gains one planned client mutation area, still limited to reviewed
  owner-only RPCs with no direct table writes.
- `decision` is private and excluded from PostgREST schemas; cross-schema reads
  use fixed member-checking functions.
- Owner gates are explicit durable data, not inferred defaults. Until activated,
  the engine returns policy-inactive/abstention states and cannot produce a live
  action.
- Broad chat, learning, provider, market, comparable, outcome, probability, and
  model work is deferred rather than removed.
- Milestone 1 has no provider/network/scraping path and never writes an offer or
  booking into accounting PPL allocations.

---

## ADR-009: Serialize decision cutoffs with immutable writers (2026-07-17)

**Status:** Accepted for the Milestone-1 contract; activation remains owner-gated

**Context:**
The first PPL offer contract described the public seal cutoff as
`transaction_timestamp()` and listed a historical selector for legacy
`biz.broadcast_results`. Review of the literal implementation plan exposed two
contradictions. A transaction may begin while an earlier writer is waiting on
the shared serialization barrier, so its transaction timestamp can be earlier
than a writer that nevertheless commits before sealing. Also, the M1 calculator
does not consume settled broadcast results: its `results` snapshot member is the
deterministic per-offer calculation output. Keeping an unused broadcast-result
selector would create dead, non-commit-stable infrastructure and imply a model
input the product has not approved.

**Decision:**
The public seal first crosses the same transaction-scoped serialization barrier
as every participating immutable writer, then obtains its cutoff from the
private persistent wall-clock watermark helper. The helper returns and persists
only an observed server time strictly greater than the prior watermark and
fails closed if the clock cannot advance; it never synthesizes a logical future
timestamp. Migration cutover locks the four legacy reference tables while it
seeds the watermark from their greatest committed timestamp and installs the
new defaults/writer order.

Legacy settled `biz.broadcast_results` remain the authoritative outcome record,
but they are not an input or historical selector in the M1 offer calculator.
Adding settled outcomes to a later baseline, attribution, or learning model
requires a separate owner-approved design plus a commit-stable timestamp/writer
protocol and concurrency proof.

**Consequences:**

- A writer serialized before a first page or public seal cannot receive a
  participating timestamp later than that snapshot/cutoff.
- Clock rollback or a future-most pre-migration legacy timestamp causes a
  bounded fail-closed error instead of a silently incomplete snapshot.
- Cursor pages retain the frozen future check against their new transaction's
  `transaction_timestamp()`; they do not reacquire the writer barrier.
- Settled sales remain authoritative for outcome analysis without being
  silently treated as an approved prospective-offer formula input.
- The API contract hash changes and every dependent task plan must pin the new
  hash before implementation or acceptance work continues.

---

## ADR-010: Deliver the PPL workflow as an internet-required Windows PWA (2026-07-17)

**Status:** Accepted for local implementation; production activation remains a
separate owner-authorized external effect

**Context:**
ADR-008 selected the existing SwiftUI client before the owner clarified that
the complete program should be usable from one Windows laptop. The PPL workflow
needs laptop-sized comparison, evidence, revision, and recovery surfaces. Its
authoritative calculation, authorization, receipt, RLS, and evidence boundaries
already live in Postgres/Supabase and do not require a second application
backend. The existing iOS client remains useful for its current read-only
broadcast and monthly-PPL screens.

**Decision:**
Supersede only ADR-008's Milestone-1 client selection. The only new PPL product
client is a static React/TypeScript/Vite PWA installed through Microsoft Edge
on the Windows laptop. It uses the managed Supabase Auth/PostgREST service over
HTTPS and the closed eight-read/eight-command RPC allowlist. It has no Node
application server and no direct PPL table/view access. The existing iOS client
remains present and supported but receives no new PPL workflow in this
milestone.

The PWA requires internet. Its service worker caches only reviewed static
assets and a nonbusiness offline shell; authenticated responses, business DTOs,
drafts, command bodies, and evidence never enter Cache Storage, IndexedDB, or
persistent Web Storage. Supabase auth uses session storage. Only actor-scoped
`{operation, request_id, created_at}` recovery metadata may survive reload or
logout; the exact command envelope remains memory-only, and body loss requires
locked recovery plus explicit retirement before a new UUID is issued.

Local implementation GO covers source, tests, a production preview, and
installability prerequisites only. Host selection, deployment, managed Auth
changes, user provisioning, managed-project tests, and a physical Edge install
are a later activation task requiring explicit owner authority.

Alternatives considered:

- **Continue the SwiftUI PPL slice:** rejected because it would not meet the
  clarified single-Windows-laptop operating goal.
- **Native Windows desktop application:** rejected for this milestone because
  it adds platform-specific packaging and update machinery without improving
  the server authority boundary.
- **Run the full database locally on the laptop:** rejected because it creates
  backup, patching, secret, and multi-user synchronization duties and conflicts
  with the approved managed-Supabase choice.
- **Internet-required static PWA (selected):** meets the Windows installability
  goal while preserving one backend and one frozen wire contract.

**Consequences:**

- Task 5 is split into four sequential, independently reviewed local commits:
  foundation/wire, session/recovery, workflow/UI, and PWA/security/CI.
- Task 6 uses Vitest and Playwright against the production preview instead of a
  Swift fixture bridge, simulator, or Xcode acceptance lane.
- Existing iOS code must be unchanged by the PWA implementation task; its
  historical documentation remains valid outside the PPL client choice.
- Offline mode is an explicit unavailable state, not a local business-data
  mode.
- A green local build cannot change this manual to `[사용 가능]` and cannot be
  described as deployed or physically installed.
- Push and merge remain separately authorized actions.

---

## ADR-011: Make the product the root of the HS plus PPL decision (2026-07-18)

**Status:** Accepted design; eligible for separately routed local
implementation after independent GO. Booking, spend, deployment,
managed-service changes, merge, and push remain separately authorized

**Context:**
The bounded PPL-offer milestone can compare PPL proposals only after a
home-shopping target has already been chosen. That does not answer the owners'
actual question: for this product, which channel, exact date/time, price, terms,
and conditions should be booked, and which PPL placement—or no PPL—should be
paired with it? Existing spreadsheets and settled records are valuable evidence
for cost and historical outcomes, but absence of a PPL allocation is not proof
of a no-PPL control and observational history does not establish causal lift.

**Decision:**
The Windows workflow starts with a selling product and evaluates immutable
joint candidates `(product, HS offer, PPL offer | no PPL)`. Real HS quote
expense, commission, settlement and contractual conditions are first-class
inputs. The server creates the no-PPL alternative, evaluates every feasible
candidate under one active formula/risk pair, persists deterministic rank and
tie-break evidence, and seals one winner or abstains. The client renders sealed
backend truth and never calculates, sorts, or invents economics.

Keep `ppl-offer-api-v1` unchanged as the PPL sub-contract. Add the separate
`selling-package-api-v1` contract and adapter for product, HS-offer, joint
evaluation, recovery, evidence, history, and owner-decision operations. Existing
workbook/DB history may appear as provenance-bound descriptive evidence, but it
cannot affect action, score, rank, or winner until a separately approved
measurement design establishes eligible data and interpretation.

**Consequences:**

- Backend correctness and evidence binding precede the product-first Windows UI.
- The Task-5 foundation is narrowed to two closed adapters; it is not discarded.
- No-PPL is explicit server state, never inferred from missing allocation data.
- Missing or unsupported inputs produce `request_info`, `test`, `skip`, or an
  abstention rather than fabricated certainty.
- Recording an owner decision does not book a slot, contact a vendor, spend
  money, deploy, merge, or push.

---

## ADR-012: Add the single-owner policy foundation without activating it (2026-07-20)

**Status:** Accepted local foundation; runtime policy remains inactive and
owner-center, deployment, booking, spend, merge, and push remain separately
authorized

**Context:**
The selected private deployment has one operational user, one owner account,
one persistent authenticated owner session, one laptop, and—after separately
routed client work—one installed Windows PWA. The current public
`ppl-offer-api-v1` activation and initial-format commands and historical local
fixtures are two-owner paths. Rewriting append-only history would erase which
quorum authorized an older record, while treating every old row as single-owner
would silently weaken its original approval contract.

**Decision:**
Add `single_owner_v1` as an additive, versioned quorum beside
`two_owner_v1` on policy-activation and initial-format-ruling history. Existing
public v1 activation and ruling commands continue to write `two_owner_v1`.
Private quorum consumers accept `single_owner_v1` only when exactly one current
active owner exists and the required formula/risk approval or format ruling is
bound to the matching persisted digest. Historical rows are neither rewritten
nor reinterpreted.

The approved server action policy has exactly six rows in this order:
`needs_info_required → NEEDS_INFO`, `hard_skip_required → SKIP`,
`buy_eligible → BUY`, `test_eligible → TEST`,
`negotiate_eligible → NEGOTIATE`, and `always → SKIP`. Both the PPL-offer and
product-first package evaluators compute these composite eligibility facts on
the server and fail closed when policy selection produces an ineligible BUY,
TEST, or NEGOTIATE. The product-first evaluator reads
`experimental_allowed` from the linked choice-set revision for PPL candidates
and fixes it to false for no-PPL candidates.

The six-row table is materialized in this foundation only as a closed synthetic
test policy. A real server-materialized policy is deferred to separately routed
owner-center work.

**Consequences:**

- The selected one-user operating model can be represented without weakening
  or mutating `two_owner_v1` compatibility history.
- The supported allocation mode is
  `campaign_level_action_no_target_break_even`: mixed denominators affect only
  target-level sales/unit break-even evidence, not campaign-level economics or
  action eligibility, while unsupported allocation modes fail closed.
- Foundation Tasks 1-4 create no real single-owner policy row, private rate or
  amount, format ruling, formula/risk approval, activation, booking, spend, or
  deployment. Gate D remains `owner_ruling_required` until later owner-center
  work records the authorized `manual_only` ruling and rereads capability.

**Implementation note (2026-07-21):** Owner-center Tasks 1-4 now locally
implement the separate four-read/four-command `owner-settings-api-v1` contract,
append-only drafts and reviews, one-session controller, and Korean owner-settings
UI. This supersedes only the statements above that defer the server materializer
and owner-center implementation. Legacy `two_owner_v1` records and explicit v1
operations remain unchanged. Task 5 adds documentation and synthetic browser
verification only; no real value, policy row, Gate-D ruling, activation,
deployment, installation, booking, or spend is created.

---

## ADR-013: Retire Claude-specific process surfaces; retain executable governance (2026-07-18)

**Status:** Accepted

**Integration note:** This decision was branch-local ADR-008 at `cdd71c0`.
The 2026-07-20 integration preserved the product ADR-008 through ADR-012
lineage and renumbered only this governance identifier; its decision and
consequences are unchanged.

**Context:**
ADR-001 partially adopted a governance bundle when this repository was operated
through Claude-specific session hooks and doctrine files. The active workflow
is now Codex-based. `.claude/`, `CLAUDE.md`, `AGENTS.md`, and the Claude protocol
documents no longer execute in that workflow, while their retained prose
duplicates or contradicts the executable gate scripts and current operating
documentation. The fail-closed scripts, GitHub Actions jobs, and tree-collision
primitives remain runtime-relevant.

**Decision:**
Partially supersede ADR-001 for runtime-specific process surfaces. Retire
`.claude/`, `CLAUDE.md`, `AGENTS.md`, `docs/protocol/claude/`, and
`docs/PROTOCOL-RULES-LOG.md`. Retain the fail-closed scripts under `scripts/`,
`.github/workflows/ci.yml`, `RUNBOOK-DAILY.md`, `ARCHITECTURE.md`,
`OPERATIONS.md`, and the coordination collision primitives. Local session
startup is explicit: run `.venv/bin/python scripts/ci_smoke.py`; CI remains the
binding remote enforcement path. ADR-001 remains historical truth for the
original adoption, but its adoption of the retired files is no longer current.

**Consequences:**
- No Claude-specific hook runs automatically; local operators must invoke the
  smoke command explicitly before relying on repository state.
- Executable gates and all four CI jobs remain unchanged and binding.
- Live documentation must not route readers to deleted process files.
- Reintroducing automatic local hooks requires a new runtime-neutral mechanism
  and a new decision; this ADR does not silently replace them.

---

## ADR-014: Keep workbook-derived HS commission rates provisional (2026-07-23)

**Status:** Accepted local implementation

**Context:**
An owner may know the selected product, channel, and commission model without
having the exact non-fixed home-shopping commission rate. Guessing a confirmed
quote would contaminate package economics, while exposing workbook rows would
violate the private-data boundary.

**Decision:**
Expose one authenticated aggregate-only read that computes an arithmetic mean
from canonical `excel_import` broadcast-slot rates in `[0,1]`. Select the first
non-empty scope in this order: product+channel+model, product+model,
channel+model, model. Return only the decimal estimate, exact sample count,
scope, and closed provenance metadata. Fixed-fee (`정액`) economics and empty
samples return no estimate.

The owner UI renders the decimal as an explicit percentage and fills only an
untouched empty field. A workbook estimate is persisted with a constrained,
machine-readable `commission-estimate:v1` source reference and must remain a
draft. Confirmed package evaluation therefore cannot consume it. The owner may
override the provisional number, but it remains provisional until `실제 견적
반영` replaces the estimate provenance with an actual quote source.

**Consequences:**

- 25% crosses the API and calculation boundary as `0.25`.
- Estimate responses are bound to selling-case revision, product, channel, and
  model; malformed, cross-bound, invalid-unit, stale, and unauthorized reads
  fail closed.
- Source rows, cell values, identities, credentials, and workbook contents
  never enter the response or tracked evidence.
- Downstream recommendations remain neutral until an actual confirmed quote
  replaces the estimate-backed draft.
