# ARCHITECTURE.md — evidence-ledger (증거원장)

> **Architecture truth lives here; operating process lives in OPERATIONS.md.**
> All load-bearing facts about this codebase — file:line references, module
> responsibilities, invariants — are recorded in this file. Executable gates
> enforce the repository's binding checks. Fix staleness in the same commit
> that exposes it.

*Last verified: 2026-12-14 @ b340924ea23e443ad9d9ba2dee66e046e2fd7b7e + import review fixes: def line anchors re-derived with check_doc_claims --fix only; other prose line citations not re-verified (body otherwise as verified 2026-07-23 @ 40c84bb3308a178a08af2a04d74ba711a955262b)*

---

## §1 Purpose

evidence-ledger (증거원장) is a private home-shopping decision system with an
archived, unsupported iOS reference tree and a local Windows web client for a
product-first selling-package workflow. The selected future deployment has one
operational owner account, one persistent authenticated owner session, one
laptop, and one installed Windows PWA. The private owner-settings API and the
one-user Korean web shell now exist locally with three primary destinations
(`필요 정보`, `판매 판단`, and `근거·이력`), all ten server-ordered owner
fields on one page, an answer-first product-first recommendation workspace, and
an installable static-only PWA with synthetic browser coverage. Managed
deployment and physical installation do not.
Owner-settings status and history keep active-policy, draft, and activation IDs
out of primary and accessible action copy. Those identifiers remain available
only inside closed `기술 정보` disclosures, while history restore still passes
the exact selected activation ID internally.
Legacy local-development setup and historical fixtures retain two-owner
compatibility. Owners record broadcast slots and results, PPL contracts,
payments, and allocations; the database derives every P&L metric in exactly
one place (two SQL views). The design is trust-first: business truth lives in an
append-only Postgres store behind RLS/grant fences, every import run is bound
into a server-side hash-chained evidence ledger (`trust.evidence`), only active
`app.members` can SELECT, only active owners may mutate through explicit
auth-stamped RPCs, and the
Excel-history import pipeline turns every silently-dropped or ambiguous source
row into a loud, evidence-bound anomaly. This tree carries the Phase-1 product
(GO at `1b6d096`, see `DECISIONS.md:38`) plus the retained governance kit —
fail-closed gates and CI (commits `fee5207`..`dd23c2b`, ADR-001 and ADR-013).

### Additive PPL-offer slice — authorization, revisioned domain, sealed decisions

ADR-008 through ADR-010 and
`docs/superpowers/specs/2026-07-17-ppl-offer-decision-engine-design.md` plus
`docs/superpowers/specs/2026-07-17-ppl-offer-windows-pwa-design.md`
approve a planned `direct_sales` PPL offer comparison vertical slice. Its frozen
wire is `docs/domain/ppl-offer-api-v1.md`; six child plans split authorization,
revisioned domain, gated deterministic engine, optional signed file import,
four sequential Windows-PWA slices, and acceptance. Task 1 adds the private active-membership boundary,
view/RLS closure, owner-only entry wrappers, and ungranted trusted-import helpers
(`supabase/migrations/20260717000100_app_membership.sql`). Task 2 adds ten
append-only PPL-offer identity/revision tables, three security-invoker head
views, private actor-scoped command receipts, five owner-only mutation RPCs,
and two active-member recovery/reference RPCs
(`supabase/migrations/20260717000200_ppl_offer_domain.sql:192-768`,
`supabase/migrations/20260717000300_ppl_offer_write_path.sql:822-1728`). The
Task-2 domain-table count is command-backed: `$ rg -n '^create table biz\.'
supabase/migrations/20260717000200_ppl_offer_domain.sql` → 10 matching lines.
Task 3A adds a private `decision` schema with 14 append-only policy, scenario,
evaluation, and evidence tables; two append-only `biz` decision/booking tables;
nine active-owner commands; one authenticated capability probe; and five
active-member paged read RPCs
(`supabase/migrations/20260717000500_decision_policy.sql`,
`supabase/migrations/20260717000600_offer_evaluation.sql`). The counts are
command-backed: `$ rg -c '^create table decision\.'
supabase/migrations/20260717000500_decision_policy.sql
supabase/migrations/20260717000600_offer_evaluation.sql` → 11 + 3, `$ rg -c
'^create table biz\.(ppl_owner_decisions|ppl_bookings)'
supabase/migrations/20260717000600_offer_evaluation.sql` → 2, and `$ rg -c
'^create function biz\.(create|approve|activate|record|get|list|seal)'
supabase/migrations/20260717000500_decision_policy.sql
supabase/migrations/20260717000600_offer_evaluation.sql` → 7 + 8.
Foundation Tasks 1-3 add `approval_quorum` to policy activation and initial-
format ruling history, with closed values `two_owner_v1` and
`single_owner_v1`; add the private `_ppl_required_owner_count`,
`_ppl_activation_is_approved`, and `_ppl_effective_format_status` consumers;
and correct the two server evaluators (`supabase/migrations/20260717000500_decision_policy.sql:205-248`,
`:895-966`, `:1025-1083`; `supabase/migrations/20260717000600_offer_evaluation.sql:472-891`).
The existing public v1 activation and initial-format commands still create
`two_owner_v1` history. Private consumers recognize `single_owner_v1` only
when exactly one current active owner exists and the required digest-bound
formula/risk approvals or matching format ruling exist. The separate
`owner-settings-api-v1` surface in
`supabase/migrations/20260720000100_owner_settings_api.sql` can materialize a
reviewed complete `single_owner_v1` / `manual_only` draft through its explicit
activation command; it does not rewrite the legacy public v1 operations or
history. All private rates and amounts start unanswered, and no real values,
policy row, ruling, activation, deployment, or installation has been performed.
Provider/network/scraping work is absent from this milestone. Broad chat and
learning phases are deferred, not removed.

### Product-first selling-package backend layer

ADR-011 and
`docs/superpowers/specs/2026-07-18-product-first-selling-package-design.md`
retain the frozen PPL slice as an additive sub-contract and place it inside the
actual owner outcome: select a product, compare real home-shopping offers, pair
each with a real PPL option or server-created no-PPL alternative, and receive
one sealed backend-ranked package plus alternatives and evidence. The separate
frozen wire is `docs/domain/selling-package-api-v1.md`; its implementation plan is
`docs/superpowers/plans/2026-07-18-product-first-selling-package-backend.md`.
Task 3P Tasks 1-3 add six immutable/revisioned `biz` domain tables, six private
scenario/evaluation/evidence tables, one intent-only owner-decision table, seven
owner commands, and exactly nine authenticated read RPCs: one closed capability
probe plus eight active-member data reads
(`supabase/migrations/20260718000100_selling_package_domain.sql`,
`supabase/migrations/20260718000200_selling_package_evaluation.sql:1216-2013`).
The server creates every no-PPL alternative, deterministically seals one winner
or a null abstention, and projects recommendation/evidence/history only from
package-owned immutable sources. These reads never consult `biz.slot_pnl` or
`biz.ppl_monthly`; `historical_shadow` is empty/descriptive and cannot affect
calculation, action, rank, or winner. Foundation Task 3 resets candidate-local
choice and spend state, reads `experimental_allowed` from the linked choice-set
revision for PPL candidates, fixes it to false for no-PPL candidates, and builds
the same server-owned composite eligibility facts as the PPL evaluator before
policy selection (`supabase/migrations/20260718000200_selling_package_evaluation.sql:821-923`).
The existing server ranking and tie-break code consumes those corrected actions
unchanged (`:962-978`). Task-5C/5D provide the local decision workspace and
installability/security shell. Deployment, package-owner booking/spend effects,
real policy activation, and accuracy follow-on activation remain outside this
implementation.

### Task 6 local acceptance boundary

Task 6 adds one hash-pinned extractor, ten canonical synthetic JSON fixtures,
two public-RPC scratch-DB tests, a `manual_only` parity/absence suite, and two
web acceptance files. The database artifact is written only under ignored
`.superpowers/sdd/ppl-offer-decision-m1/acceptance-<uuid>/`; the dedicated
Vitest config passes its exact public read envelope to the existing Task-5
decoder and introduces no runtime mapper or DTO. Counts are command-backed:
`$ find tests/fixtures/ppl_offer_api_v1 -type f -name '*.json' | wc -l` → 10,
`$ rg -n '^def test_' db/tests/test_ppl_offer_m1_e2e.py | wc -l` → 2, and
`$ rg -n '\b(it|test)\(' web/acceptance/*.test.ts | wc -l` → 5. The complete
local candidate reports DB `508 passed`, import `157 passed, 1 skipped`, unit
`120 passed`, web unit `304 passed`, dynamic acceptance `5 passed`, Playwright
`17 passed`, and smoke `OK`. These are local synthetic gates, not managed
deployment, activation, or physical Windows evidence.

---

## §2 Topology

```
Excel sources (gitignored; NEVER committed)
  홈쇼핑분석.xlsx ──▶ import/parse_workbook.py ─┐        agency 편성공유 ──▶ import/parse_agency_schedule.py
                                                │            (propose-only lane: merges/placements/anomalies CSVs)
                     owner-signed merge checklist (import/propose_merges.py)
                                                │
                     import/run_import.py — ONE transaction:
                       reference lock ▸ lane/root lock ▸ re-run guard ▸ evidence ▸ load ▸ reconcile ▸ commit
                                                │ slot/result writes via ungranted biz._record_*_trusted helpers
                                                ▼
             Supabase local stack (Docker): Postgres 54322 / PostgREST+GoTrue 54321
               ├─ app.members / app.command_receipts / app.ppl_reference_clock
               │                    private membership, receipts, reference watermark
               ├─ decision.*       22 private policy/scenario/evaluation/evidence/settings tables
               ├─ biz.*            29 tables + metric/revision-head views
               └─ trust.evidence   append-only, server-side hash chain
                                                │ active-member reads + active-owner command RPCs
                                                ▼
                     ios/EvidenceLedger — archived, unsupported historical SwiftUI source
                     web/ — local one-user product-first Windows PWA (not installed or deployed)

  scripts/ + tests/unit/ + .github/workflows/ci.yml = governance harness
```

**Entry point(s):**
- `import/run_import.py` — `main` (`import/run_import.py:376`) — one-time Excel-history import CLI (parse → checklist gate → one-transaction load).
- `import/parse_agency_schedule.py` — `main` (`import/parse_agency_schedule.py:861`) — propose-only agency-workbook CLI (no DB access).
- `scripts/configure_ppl_decision_policy.py` — `main` (`scripts/configure_ppl_decision_policy.py:270`) — guarded owner-side policy operation client; Task 3A does not invoke it.
- `scripts/measure_ppl_offer_decision.py` — `main` (`scripts/measure_ppl_offer_decision.py:79`) — privileged persisted batch/result measurement over immutable sealed batch/evaluation sources; performs no formula or action selection.
- `web/src/main.tsx` — local one-user owner-settings and product-first decision React entry point; builds and tests against synthetic/test configuration but is not an installed or deployed product.
- Historical archived entry point: `ios/EvidenceLedger/Sources/EvidenceLedgerApp.swift:3-4` — `@main` SwiftUI app source; unsupported and not executed.
- `scripts/ci_smoke.py` — `main` (`scripts/ci_smoke.py:190`) — the single smoke/gate entry (project smoke + all governance gates).

The `web/` PWA is locally runnable and buildable. It contains strict wire
adapters, one-session auth/capability fencing, actor-scoped recovery, one
coherent Korean shell, all ten owner fields on one `필요 정보` page, the three
primary destinations, product-first package comparison and owner-intent flow,
an answer-first recommendation (including a neutral information-needed state),
explicit review/activation confirmation, history/restore, static-only offline
handling, and a loopback-only synthetic Playwright contract. Fresh cumulative
verification at `40c84bb3308a178a08af2a04d74ba711a955262b` reports 28 Vitest
files / 304 tests, TypeScript PASS, `build:ci` with 106 transformed modules and
a 9-file distribution check, 17 Playwright tests on temporary loopback 4174,
the synthetic-public production build with the same 106-module / 9-file
summary, and project smoke `OK`. Local verification does not imply managed
deployment or physical Edge activation.

**Key directories:**
| Path | Role |
|------|------|
| `import/` | Python import pipeline: 2 pure parsers, 2 loaders (internal + agency), shared alias-integrity contract, merge-checklist, reconciler, orchestrator, profiler, measurement instrument; the accepted `manual_only` run reports 157 passed and one exact Task-4 not-applicable skip |
| `supabase/` | Schema source of truth: 25 migrations in `supabase/migrations/` + `supabase/config.toml` (local-stack posture pins; verified via `$ rg --files supabase/migrations | sort` → 25 paths) |
| `db/` | `db/tests/` — 508 passing pytest tests against a live local stack via per-test scratch databases (`.venv/bin/python -m pytest db/tests -q` → `508 passed`) |
| `ios/` | `ios/EvidenceLedger/` — archived, unsupported historical project/source/test inventory; not a current compatibility or acceptance surface |
| `web/` | Local one-user React/Vite PWA: strict RPC adapters, auth/session fencing, actor-scoped recovery, unified Korean shell, all-ten-fields owner page, three primary destinations, answer-first product decision UI, 304 Vitest tests, 5 dynamic/static contract acceptance tests, and 17 synthetic Playwright tests; no managed deployment or physical installation |
| `scripts/` | Governance gates + shell harnesses, plus guarded Task-3 policy operations and persisted-snapshot measurement clients |
| `tests/` | `tests/unit/` — 120 passing tests (gate scripts, golden extraction, cross-source reconciliation, and policy/package measurement clients; `.venv/bin/python -m pytest tests/unit -q` → `120 passed`) |
| `docs/` | Owner manual (`docs/MANUAL.md`), approved design spec, handoff, data-source analyses |
| `coordination/` | Tree-collision primitives: `coordination/bin/` claim/release-lock + `coordination/presence/` active-writer signal |
| `.github/` | `.github/workflows/ci.yml` — 4 parallel Python CI jobs; archived iOS source is outside current CI, beta, and release scope |
| `data/` | Gitignored runtime output (report CSVs, agency CSVs); real workbooks never enter git |

---

## §3 Module Map

| Symbol | File:line | Role |
|--------|-----------|------|
| `parse` | `import/parse_workbook.py:102` | Pure parser, 홈쇼핑분석.xlsx → workbook SHA-256 + hash-bound `BroadcastRow` list + drop accounting; no DB |
| `parse` | `import/parse_agency_schedule.py:735` | Pure parser, agency 편성공유 workbook family → snapshots/collapsed/anomalies; no DB |
| `_collapse` | `import/parse_agency_schedule.py:696` | Latest mention per complete placement identity; distinct same-slot placements survive and later same-identity evidence supersedes |
| `entity_streams` | `import/parse_agency_schedule.py:821` | Raw compatibility stream over agency vocab; it is not owner-signable and must not produce the ADR-006 checklist |
| `load` | `import/load_staging.py:94` | Drives the two ungranted trusted validation helpers; entity ensure + aliases; 2-pass PPL |
| `entity_pairs` | `import/load_staging.py:24` | Generator of `(entity_type, raw)` pairs — the single source `_ensure_entities` (DB-write) AND the pre-write coverage guard both consume |
| `uncovered_variants` | `import/load_staging.py:37` | Sorted `(entity_type, raw)` pairs the signed checklist does not byte-exactly cover — the coverage guard's core |
| `validate_alias_plan` / `insert_alias_checked` | `import/alias_integrity.py:82`, `:120` | Fixed-query alias preflight and post-insert authoritative target recheck shared by both loaders |
| `agency_entity_pairs` | `import/load_agency.py:365` | Agency-lane twin of `entity_pairs`; encodes ADR-006 seam 1 (whitelisted `company_raw` only) + seam 4 (no placeholder products), so its yield-set is EXACTLY the agency write-set |
| `propose_agency` | `import/load_agency.py:303` | Canonical ADR-006 owner-signable proposal-policy interface for the agency lane |
| `propose` | `import/propose_merges.py:41` | Entity-merge proposals from parsed rows |
| `write_checklist` / `read_checklist` | `import/propose_merges.py:57`, `:65` | Exclusive proposal creation (existing owner bytes are never overwritten) and signed checklist reader; raises on any undecided row |
| `reconcile` | `import/reconcile.py:18` | Recompute-and-diff `biz.slot_pnl` vs workbook derived cells (0.5% rel. tolerance) |
| `main` | `import/run_import.py:376` | Import orchestrator: one transaction, reject → rollback |
| `_evidence` | `import/run_import.py:41` | trust.evidence writer (kind, payload, content sha) |
| `_lock_ppl_reference_snapshot` | `import/run_import.py:67` | Fixed repository-wide transaction lock taken before either import lane's other stateful work |
| `_lock_import_root` | `import/run_import.py:72` | Advisory-lock serialization of the internal re-run guard, after the reference lock |
| `agency_blocking_anomalies` | `import/run_import.py:179` | Closed pre-connect blocker selector; currently `negative_cost` only |
| `_record_slot_trusted` | `supabase/migrations/20260717000200_ppl_offer_domain.sql:78` | Ungranted terminal slot validation/insert helper; Task 2 replaces it so the reference lock is its first stateful action |
| `_record_result_trusted` | `supabase/migrations/20260717000100_app_membership.sql:235` | Ungranted terminal result validation/insert helper used by the trusted importer and owner wrapper |
| `record_slot` / `record_result` | `supabase/migrations/20260717000100_app_membership.sql:268-288` | Active-owner wrappers; authorization is the first executable statement and server stamps source/actor |
| `_record_ppl_vendor_revision` | `supabase/migrations/20260717000300_ppl_offer_write_path.sql:776` | Ungranted terminal vendor identity/revision writer |
| `_record_ppl_choice_set_revision` | `supabase/migrations/20260717000300_ppl_offer_write_path.sql:889` | Ungranted terminal choice-set revision/target/event writer |
| `_record_ppl_offer_revision` | `supabase/migrations/20260717000300_ppl_offer_write_path.sql:1065` | Ungranted terminal option/offer/deliverable/constraint writer |
| `create_ppl_vendor` / `revise_ppl_vendor` | `supabase/migrations/20260717000300_ppl_offer_write_path.sql:822`, `:861` | Idempotent active-owner vendor commands |
| `create_ppl_choice_set` / `revise_ppl_choice_set` | `supabase/migrations/20260717000300_ppl_offer_write_path.sql:966`, `:1017` | Idempotent active-owner choice-set commands |
| `record_ppl_offer_revision` | `supabase/migrations/20260717000300_ppl_offer_write_path.sql:1264` | Idempotent active-owner offer command |
| `get_ppl_command_result` | `supabase/migrations/20260717000300_ppl_offer_write_path.sql:1338` | Actor-scoped active-member receipt recovery using the mutation lock identity |
| `list_ppl_reference_data` | `supabase/migrations/20260717000300_ppl_offer_write_path.sql:1394` | Active-member snapshot/keyset reference pagination over five closed projections |
| `_ppl_required_owner_count` / `_ppl_activation_is_approved` / `_ppl_effective_format_status` | `supabase/migrations/20260717000500_decision_policy.sql:1025-1077` | Private versioned-quorum helpers; `single_owner_v1` additionally requires exactly one current active owner and matching digest-bound evidence |
| `_active_ppl_policy` | `supabase/migrations/20260717000500_decision_policy.sql:1085` | Private selector requiring the exact active formula/risk pair and its versioned quorum predicate |
| `_record_ppl_manual_scenarios` | `supabase/migrations/20260717000500_decision_policy.sql:1098` | Ungranted scenario writer bound to the active formula mode, counterfactual method, scale, offer, and choice revision |
| `_ppl_calculate_offer` | `supabase/migrations/20260717000600_offer_evaluation.sql:472` | Private campaign evaluator: approved allocation-mode check, non-blocking denominator evidence, server-owned eligibility facts, and post-selection guards |
| `_seal_ppl_offer_evaluation_at` | `supabase/migrations/20260717000600_offer_evaluation.sql:961` | Ungranted fixed-cutoff snapshot builder, deterministic interpreter, and evidence sealer |
| `_seal_selling_package_evaluation` | `supabase/migrations/20260718000200_selling_package_evaluation.sql:487` | Private product-first evaluator with candidate-local PPL/no-PPL eligibility and unchanged deterministic rank/tie-break consumption |
| `seal_ppl_offer_evaluation` / `record_ppl_owner_decision` | `supabase/migrations/20260717000600_offer_evaluation.sql:1299`, `:1474` | Idempotent active-owner seal and compatible-action/booking commands |
| `_assert_ppl_booking_budget` | `supabase/migrations/20260717000600_offer_evaluation.sql:1394` | Private global→choice→policy/month lock path that re-reads spend at its server stamp |
| Task-3 decision reads | `supabase/migrations/20260717000600_offer_evaluation.sql:1724-2323` | One authenticated capability probe plus five volatile snapshot/keyset paged reads requiring active membership |
| Task-3P selling-package reads | `supabase/migrations/20260718000200_selling_package_evaluation.sql:1216-2013` | One closed authenticated capability probe plus eight active-member recovery/product/case/offer/scenario/recommendation/evidence/history RPCs with fixed projections and filter-bound snapshot cursors |
| `evidence_chain` | `supabase/migrations/20260717000600_offer_evaluation.sql:19-32` | Currently executed server-side hash-chain trigger function body; the trigger was originally installed at `supabase/migrations/20260702000600_trust_evidence.sql:27-29` |
| `Supa` | `ios/EvidenceLedger/Sources/Services/Supa.swift:3-8` | Archived historical SupabaseClient source; unsupported |
| `BroadcastListModel` | `ios/EvidenceLedger/Sources/Features/Broadcasts/BroadcastListModel.swift:4-15` | Archived historical slot_pnl fetch/grouping source; unsupported |
| `SlotPnl` | `ios/EvidenceLedger/Sources/Models/SlotPnl.swift:3-60` | Archived historical 24-field view mirror; current decode compatibility is not asserted |
| `KRW` | `ios/EvidenceLedger/Sources/Models/SlotPnl.swift:62-94` | Archived historical formatter source; unsupported |
| `db` | `db/tests/conftest.py:39` | Per-test scratch-database fixture (create → migrate → drop WITH (FORCE)) |
| `_project_smoke` | `scripts/ci_smoke.py:71` | Hermetic project-runtime smoke (§N contract) |
| `arch_freshness_violation` | `scripts/check_arch_freshness.py:45` | Pure gate fn: body change without a Last-verified bump |
| `check_line_anchors` | `scripts/check_doc_claims.py:968` | file:line anchor verifier used by the doc-claims gate |
| `run` | `scripts/check_placeholders.py:103` | Fail-closed placeholder-token scan (allowlist-driven) |

---

## §4 Subsystems — product runtime plus archived reference (DB/trust layer, import pipeline, archived iOS source)

### §4.1 DB / trust layer (Supabase Postgres)

**Invariant:** business truth is append-only and derives its metrics in exactly
one place; the evidence chain is computed server-side and can never fork; the
client role has no direct table-write grants, active members alone may read, and
active owners alone may mutate through the two legacy entry RPCs, five Task-2
command RPCs, or nine Task-3 command RPCs.

Schema source of truth = the 24 timestamp-prefixed migrations in
`supabase/migrations/` (applied in sorted order by every test harness). Fences,
each with its ground truth:

- **Server-side hash chain** — the currently executed `create or replace trust.evidence_chain` body (`supabase/migrations/20260717000600_offer_evaluation.sql:19-32`) fully qualifies `public.digest`: `content_sha256 = sha256(payload::text)` (:26-27), `prev_hash` is the previous row's `chain_hash` (:24-25, :28), and `chain_hash = sha256(coalesce(prev,'') || content_sha256)` (:29-30). The trigger itself was originally installed at `supabase/migrations/20260702000600_trust_evidence.sql:27-29`; its superseded unqualified function body is not runtime truth. ALL client-supplied hash values are ignored/overwritten. Allowed kinds are import_root / merge_checklist / import_report / reconciliation_report plus sealed `ppl_offer_evaluation` evidence (`supabase/migrations/20260717000600_offer_evaluation.sql:10-14`).
- **Chain never forks** — statement trigger `evidence_serialize` takes `pg_advisory_xact_lock(hashtextextended('trust.evidence', 0))` BEFORE INSERT (`supabase/migrations/20260702000600_trust_evidence.sql:51-60`). Advisory lock, not LOCK TABLE: the INSERT already holds RowExclusive, so LOCK TABLE is a lock upgrade → deadlock under concurrency (rationale :46-50; race test `test_concurrent_inserts_never_fork_the_chain`, `db/tests/test_trust_evidence.py:87`).
- **Ledger append-only** — UPDATE/DELETE row trigger (`supabase/migrations/20260702000600_trust_evidence.sql:37-39`) plus a separate TRUNCATE statement trigger (:42-44) — TRUNCATE bypasses row triggers (comment :41).
- **Results are an immutable revision chain** — corrections are new rows with `supersedes_id` (unique, `supabase/migrations/20260702000300_biz_broadcasts.sql:30`) and a mandatory reason (constraint :37); UPDATE/DELETE blocked (:52-54), TRUNCATE blocked (:56-58) via `biz.block_mutation` (:46-50).
- **One root per slot** — partial unique index `one_root_result_per_slot` on (slot_id) WHERE supersedes_id IS NULL (`supabase/migrations/20260702000300_biz_broadcasts.sql:42-43`); a second root would give latest_results two heads and double-count P&L (comment :40-41). Violations surface as a unique-violation error, not a Korean RPC message.
- **Same-slot supersede only** — BEFORE INSERT trigger raises on cross-slot supersedes (`supabase/migrations/20260702000300_biz_broadcasts.sql:62-79`; rationale :60-61). Head-of-chain view `biz.latest_results` (:82-87).
- **Alias targets must exist** — BEFORE INSERT OR UPDATE trigger `entity_aliases_validate_target` validates `entity_id` against the table named by `entity_type`; a dangling alias fails loud with a Korean raise_exception; the separate unknown-entity_type fence uses errcode check_violation to match the column CHECK's error class (`supabase/migrations/20260704000100_alias_validation_trigger.sql:7-34`; T14 item-2 owner decision; pinned by `db/tests/test_alias_validation.py`, 14 tests incl. UPDATE-path coverage for all 4 entity_types).
- **Active-member table/view fence** — migration 17 replaces every permissive `read_authenticated` policy with `read_active_member` over the 11 business/evidence tables (`supabase/migrations/20260717000100_app_membership.sql:120-137`) and marks every exposed `biz` view security-invoker (:139-141), so nested views cannot bypass base-table RLS. `app.members` has RLS but no client policy or table grant (:5-20). Authenticated membership predicates alone are executable; require/error/trigger helpers are ungranted (:113-118). Pinned by `db/tests/test_membership_boundary.py` and `db/tests/test_rls_grants.py`.
- **At-most-two membership + owner write fence** — `app.members` accepts only owner/viewer roles and uses a transaction advisory lock before counting active rows (`supabase/migrations/20260717000100_app_membership.sql:5-45`). The public wrappers authorize with `app.require_active_owner()` before payload processing and server-stamp `source='form'` plus `_entry_identity()` (:268-288). Terminal validation/insert behavior lives in `_record_slot_trusted` / `_record_result_trusted` (:143-266); both are revoked from public/anon/authenticated while only the public wrappers are granted to authenticated (:290-295). The importer calls the trusted signatures over its Postgres connection (`import/load_staging.py:124`, :131); authenticated null-JWT calls are never treated as import authority. Validation behavior remains pinned by `db/tests/test_rpcs.py`; client authorization/stamping by `db/tests/test_membership_boundary.py` and `db/tests/test_entry_write_path.py`.
- **Revisioned PPL-offer domain is immutable and scoped** — ten Task-2 business tables carry vendor, choice-set, target, lifecycle-event, option, offer, deliverable, and constraint-fact state (`supabase/migrations/20260717000200_ppl_offer_domain.sql:192-544`). Vendor roots persist their confirmation reason as the first revision reason, while later revisions retain the distinct owner-supplied revision reason (`supabase/migrations/20260717000300_ppl_offer_write_path.sql:808-817`). Root/parent/contiguous-chain and cross-aggregate triggers reject forked or mismatched identities (`supabase/migrations/20260717000200_ppl_offer_domain.sql:582-712`); all ten tables receive active-member SELECT policies plus UPDATE/DELETE/TRUNCATE blockers (:723-743). The three current-head views are security-invoker (:713-721), so their nested reads retain base-table RLS.
- **Reference snapshot barrier is global and persistent** — `app.ppl_reference_snapshot_lock()` and the private singleton watermark serialize participating default-stamped writes with first-page reference snapshots (`supabase/migrations/20260717000200_ppl_offer_domain.sql:1-77`). The migration locks all four legacy tables before seeding their maximum timestamp, replaces `_record_slot_trusted`, and changes legacy defaults while holding the same transaction lock (:15-25, :78-190). Receipt replay precedes the global lock on non-replay commands (`supabase/migrations/20260717000300_ppl_offer_write_path.sql:316-353`); both import lanes take it before their lane/root lock (`import/run_import.py:151-153`, `:327-329`). Explicit timestamps remain a trusted direct-SQL fixture/break-glass bypass, not a public, loader, or supported online-repair capability; any future production procedure must quiesce readers, discard outstanding cursors, and preserve the watermark.
- **Private receipts + closed public error boundary** — `app.command_receipts` is actor/operation/request keyed, RLS-enabled, table-ungranted, and immutable (`supabase/migrations/20260717000200_ppl_offer_domain.sql:541-569`, `:756-759`). Mutation retries share one advisory-lock identity and persist only successful envelopes (`supabase/migrations/20260717000300_ppl_offer_write_path.sql:316-398`); recovery takes that same identity before deciding `applied` versus `confirmed_absent` (:1338-1393). Public wrappers preserve only structurally validated contract errors and redact arbitrary/internal failures (`:1-95`).
- **Task-2 command/read ACL is explicit** — the three terminal `_record_ppl_*` helpers are ungranted, five mutation wrappers are authenticated-executable only after active-owner authorization, and the two read RPCs require active membership (`supabase/migrations/20260717000300_ppl_offer_write_path.sql:1328-1337`, `:1392-1393`, `:1727-1728`). `app` functions are default-closed; after the Task-2 domain migration's schema-wide revoke, only `app.is_active_member()` and `app.is_active_owner()` are immediately regranted (`supabase/migrations/20260717000200_ppl_offer_domain.sql:761-768`).
- **Task-3 policy/scenario state is private and inert without an approved pair** — all 14 `decision` tables are RLS-enabled, policy-free, append-only, and ungranted to public/anon/authenticated (`supabase/migrations/20260717000500_decision_policy.sql:316-340`; `supabase/migrations/20260717000600_offer_evaluation.sql:250-399`). Activation and initial-format history records carry `approval_quorum` with only `two_owner_v1` and `single_owner_v1` accepted (`supabase/migrations/20260717000500_decision_policy.sql:205-248`). `_active_ppl_policy` delegates to the private versioned predicate: legacy rows retain two distinct current-owner, digest-bound approvals, while `single_owner_v1` additionally requires exactly one current active owner and the one matching formula and risk approval (`:1025-1092`). No owner values, single-owner policy, ruling, approval, or activation row is seeded by Foundation Tasks 1-4.
- **Campaign action eligibility is server-owned and allocation-aware** — `_ppl_calculate_offer` accepts only `campaign_level_action_no_target_break_even`; any other allocation mode fails closed as missing critical information (`supabase/migrations/20260717000600_offer_evaluation.sql:537-544`, `:791-806`). Mixed participating denominators retain campaign contribution, cost, ceiling, required contribution, and action while only sales/unit break-even stays null with `mixed_denominators` evidence (`:702-758`). The private fact vocabulary is `needs_info_required`, `hard_skip_required`, `buy_eligible`, `test_eligible`, `negotiate_eligible`, `experimental_allowed`, and `always`; the server derives or binds each fact, then rejects a selected BUY, TEST, or NEGOTIATE that violates its matching eligibility predicate (`:791-867`).
- **Product-first eligibility mirrors the PPL evaluator per candidate** — every package candidate resets its choice-derived state; a linked PPL candidate reads the immutable choice revision's `experimental_allowed`, while no-PPL remains false (`supabase/migrations/20260718000200_selling_package_evaluation.sql:821-842`). The package sealer builds the same composite eligibility booleans and hard guards before the unchanged rank/tie-break block consumes the corrected action (`:843-923`, `:962-978`).
- **Sealing is fixed-cutoff, deterministic, and evidence-bound** — the private sealer reselects revision/policy/scenario/booked-spend inputs as of one server cutoff, persists the input snapshot plus SHA-256, appends closed evaluation rows and ledger evidence, and writes a `ppl_offer_evaluation` trust-chain row before returning (`supabase/migrations/20260717000600_offer_evaluation.sql:961-1297`). The public wrapper authorizes first, enters the receipt/global barrier, obtains the monotonic server stamp, and exposes no caller-supplied cutoff (:1299-1358).
- **Owner actions cannot bypass calculated disposition or live budgets** — `_owner_action_disposition` enumerates the closed calculated-action matrix; booking rechecks choice, monthly, downside, and experimental limits after global→choice→policy/month serialization; the owner decision, booking, lifecycle event, and success receipt are one transaction (`supabase/migrations/20260717000600_offer_evaluation.sql:1360-1656`).
- **Task-3 reads freeze first-page state** — Task 3 uses a canonical, SHA-256-digest-bound cursor (not an authenticated signature): encode/decode bind the surface and canonical filter digest and validate canonical base64url, JSON, and timestamps; `_ppl_page_context` creates the first-page stamp and later pages reuse it (`supabase/migrations/20260717000600_offer_evaluation.sql:1658-1722`, `:1770-1801`). The five paged wrappers are VOLATILE and require active membership. `get_ppl_decision_capabilities` is a separate authenticated capability probe that intentionally reports closed `nonmember`/`revoked` state without calling `require_active_member` (:1724-1768); the role grant covers all six read signatures (:2316-2323), while every private helper remains ungranted.
- **Effective PPL sources are positively classified** — both metric views count internal allocations only when `source in ('form','excel_import')`; agency reconciliation uses exactly `source='agency_excel_import'` (`supabase/migrations/20260717000400_internal_ppl_source_guard.sql:1-86`). An unknown future source therefore enters neither lane until explicitly classified.
- **Explicit resolution precedence** — `resolve_channel` / `resolve_product` order canonical (prec 0) before approved alias (prec 1) via ORDER BY prec LIMIT 1 (`supabase/migrations/20260702000700_biz_rpcs.sql:8-24`); UNION ALL without ORDER BY has no cross-branch guarantee — a planner flip could let an alias shadow the canonical row (comment :5-7).
- **AI roles pre-staged, powerless** — nologin roles `ai_readonly` and `catalog_executor` created with existence guards (CREATE ROLE is cluster-level, not idempotent across scratch DBs; `supabase/migrations/20260702000100_schemas_roles.sql:10-17`), ZERO grants in Phase 1 (verified via `$ grep -rniE 'grant|revoke' supabase/migrations/*.sql | grep -iE 'ai_readonly|catalog_executor'` → exit 1, no matches). Phase-3 wiring is "a GRANT, not a migration ordering problem" (comment :7-9); intended shape at `docs/superpowers/specs/2026-07-02-evidence-ledger-design.md:133-137`.

**Public interface:** SELECTs over `biz.*` / `trust.evidence` only when the JWT
maps to an active `app.members` row. Active owners may call the legacy
`biz.record_slot(jsonb)` / `biz.record_result(jsonb)` entry RPCs and the five
Task-2 commands `biz.create_ppl_vendor(jsonb)`, `biz.revise_ppl_vendor(jsonb)`,
`biz.create_ppl_choice_set(jsonb)`, `biz.revise_ppl_choice_set(jsonb)`, and
`biz.record_ppl_offer_revision(jsonb)`. Active members may call
`biz.get_ppl_command_result(jsonb)` and `biz.list_ppl_reference_data(jsonb)`.
Task 3 adds owner commands to create/approve formula and risk versions, activate
an approved pair, record the initial format ruling and manual scenarios, seal
an evaluation, and record a compatible owner decision. Authenticated clients
may call `get_ppl_decision_capabilities` to obtain a closed capability state;
active members may call the five paged reads `get_ppl_scenario_requirements`,
`list_ppl_choice_set_cards`, `get_ppl_offer_comparison`,
`get_ppl_offer_evidence`, and `get_ppl_revision_history`. The private `app` and
`decision` schemas are not PostgREST-exposed (`supabase/config.toml:13`). The
product-first surface adds seven active-owner commands—create/revise a case,
record an HS offer revision, record candidate links, record manual scenarios,
seal an evaluation, and record intent-only owner decision—and exactly nine
reads: `get_selling_package_capabilities`, `get_selling_package_command_result`,
`list_selling_products`, `list_selling_case_cards`, `list_hs_offer_cards`,
`get_selling_package_scenario_requirements`,
`get_selling_package_recommendation`, `get_selling_package_evidence`, and
`get_selling_package_revision_history`. The public v1 activation and ruling
commands remain explicit `two_owner_v1` compatibility paths. Separately,
`owner-settings-api-v1` exposes exactly four reads—`get_owner_settings_status`,
`get_owner_settings_draft`, `list_owner_policy_versions`, and
`get_owner_settings_command_result`—and exactly four commands—
`save_owner_settings_field`, `review_owner_settings_draft`,
`activate_owner_settings_draft`, and `restore_owner_settings_version`. The
activation command alone can materialize a complete reviewed
`single_owner_v1` / `manual_only` draft; every call remains membership-bound,
receipt-bound where applicable, and server-owned.

**Sharp edges / known traps:**
- pgcrypto is created in migration 1 (`supabase/migrations/20260702000100_schemas_roles.sql:2`) — the chain trigger's digest() calls depend on it.
- `biz.broadcast_slots` deliberately has NO unique(channel, datetime): same-day rebroadcasts are legitimate (`supabase/migrations/20260702000300_biz_broadcasts.sql:21`).
- Dropping the role existence guards in migration 1 breaks the scratch-DB harness on second run (roles are cluster-level; `supabase/migrations/20260702000100_schemas_roles.sql:10-17`).

Test inventory: db suite = 508 passing tests (verified via `$ /Users/hyungkoookkim/evidence-ledger/.venv/bin/python -m pytest db/tests -q` → `508 passed`). The `db` fixture starts at `db/tests/conftest.py:39`, installs scratch Supabase auth helpers, creates `test_` + uuid12 per test, applies all migrations, and DROPs WITH (FORCE) in finally — hermetic w.r.t. the default database.

### §4.2 Import pipeline (Python, `import/`)

**Invariant:** parsers are pure (no DB); the DB is touched in exactly ONE
transaction per run; any reject rolls back everything; every drop, anomaly, and
report is loud and hash-chained into `trust.evidence`.

- **Purity** — `import/parse_workbook.py:1` ("No DB access here") and `import/parse_agency_schedule.py:14` ("No DB connection imports anywhere in this module").
- **One transaction + global-first lock order** — the internal lane opens its transaction at `import/run_import.py:327`, takes `_lock_ppl_reference_snapshot` before `_lock_import_root` (:328-329), then performs the re-run guard, evidence, load, reconciliation, and commit. The agency lane mirrors that global-before-lane order (:151-153). Any loader reject inside the connection context rolls back; nothing calls `conn.rollback()` explicitly.
- **Re-run guard** — `_lock_import_root` (`import/run_import.py:71-84`) takes a transaction-scoped advisory lock keyed on (workbook_sha256, year) BEFORE the pre-check SELECT against existing import_root evidence (`import/run_import.py:329-340`); an existing row aborts with a Korean block message. Under READ COMMITTED two concurrent runs could both pass the pre-check without the lock (docstring :74-81). Concurrency is pinned by `test_concurrent_rerun_blocks_on_advisory_lock`; the global-before-lane source order is pinned by `test_both_import_lanes_take_reference_lock_before_other_stateful_work` (`import/tests/test_import_end_to_end.py`). The guard keys on exact file bytes — a re-saved workbook gets a new sha and is not blocked; `--propose-only` never reaches the guard.
- **Workbook-bound new source identity** — the internal parser computes one full workbook SHA-256 before opening the workbook, returns it on `ParseOutput`, and emits each new row/anomaly as `sha256:<64hex>:방송스케줄!rN` (`import/parse_workbook.py:63-102`, `:176-212`). `run_import` reuses that digest instead of reading the file a second time (`import/run_import.py:327`); reconciliation passes the complete emitted reference unchanged as its query parameter (`import/reconcile.py:18-31`). Historical rows are not rewritten or backfilled.
- **Checklist-coverage guard** — BOTH lanes reject a signed import when any `(entity_type, raw)` variant the loader would materialize is absent from the owner-signed checklist (defect confirmed on real data 2026-07-07: an uncovered variant silently became its own canonical entity at signed import). `uncovered_variants` (`import/load_staging.py:35-46`) diffs the loader's pairs against the checklist; the pairs come from the SAME generators each lane's `_ensure_entities` consumes — `entity_pairs` (`import/load_staging.py:22-32`) for the internal lane, `agency_entity_pairs` (`import/load_agency.py:360-385`) for the agency lane — so the guard can never drift from the variants actually written. The agency generator additionally encodes ADR-006 seam 1 (only whitelisted `company_raw` spellings enter the channel stream) and seam 4 (placeholder product tokens are dropped), so memo strings and placeholders the loader deliberately never writes are absent from the pair-set and never trigger a false abort. It runs AFTER `read_checklist` and BEFORE `psycopg.connect` (internal lane `import/run_import.py:304-318`; agency lane `:126-143`), so it needs no DB and cannot write. Coverage is byte-exact: a CRLF-corrupted checklist field no longer byte-matches the parser's LF-clean value and is correctly treated as uncovered (the 2026-07-07 incident). On any miss it prints the Korean `반영 차단(체크리스트 미포함)` abort listing every uncovered pair plus the `--propose-only` fix path, then `raise SystemExit(1)`. Pinned by `import/tests/test_checklist_coverage_unit.py` (13 unit tests) plus one live e2e per lane (`import/tests/test_import_end_to_end.py:208`, `import/tests/test_agency_load.py:677`).
- **Alias integrity before materialization** — both loaders build every non-identity owner alias binding and call the shared fixed-query `validate_alias_plan` before their first canonical INSERT (`import/load_staging.py:51-68`; `import/load_agency.py:393-423`). Absent aliases and mappings to the same canonical identity pass; every contradictory mapping is accumulated in one `AliasConflictError`. After `ON CONFLICT DO NOTHING`, `insert_alias_checked` immediately re-reads the authoritative canonical target and raises on a conflicting race (`import/alias_integrity.py:37-128`), preserving the surrounding one-transaction rollback boundary.
- **Evidence per run** — 4 rows: import_root with full scan/drop accounting + parse anomalies (`import/run_import.py:339-345`), merge_checklist (:346-347), import_report with UNCAPPED warnings + report-CSV sha256 (:373-377), reconciliation_report with all diffs + CSV sha (:378-382). `_write_report_csv` hashes the same utf-8-sig bytes it writes (:49-63); CSVs land under relative `data/reports/` inside the txn (:364-371, design comment :354-363).
- **Loud drops (internal parser)** — `WorkbookAnomaly` kinds `missing_required_field` and `unparseable_date` (taxonomy `import/parse_workbook.py:42-59`; emits :114 and :121); a genuinely empty row is quiet by design (:106-107). `ParseOutput` carries rows_scanned/emitted/dropped + dropped_by_reason (:61-69, populated :161-166); run_import prints a per-reason Korean warning when anything dropped (`import/run_import.py:387-392`).
- **Agency lane** — 13 anomaly kinds are documented in `Anomaly` (`import/parse_agency_schedule.py:87-114`): year/date ambiguity, missing date, evidence-bearing `missing_slot_coordinates`, invalid HHMM tokens, column shifts, noise channels, nonnumeric/nonfinite/sub-KRW/negative costs, unparseable sheets, and same-snapshot ties. Coordinate-blank rows emit only when item/PPL/company/issue/cost/agency evidence exists (`import/parse_agency_schedule.py:436-447`); invalid time tokens cannot become fabricated times (`:328-371`); costs parse as finite `Decimal` 만원 values representable in whole KRW or emit their typed anomaly (`:386-408`, emitted at :481-485), and the loader converts nonnegative values without truncation (`import/load_agency.py:82-87`). A negative Decimal remains on the parsed row as evidence but `agency_blocking_anomalies` stops the non-proposal import before checklist reading, DSN construction, or database connection (`import/run_import.py:179-224`). Collapse identity is exactly family, air date, upper-cased channel, start time, per-row product, PPL show, PPL qualifier, and agency (`import/parse_agency_schedule.py:546-557`); cost and issue/note text are updateable evidence, so later same-identity mentions supersede while distinct same-slot placements survive under deterministic snapshot/sheet ordering (`:565-597`).
- **Loader** — slot/result writes go through the ungranted trusted validation helpers (`import/load_staging.py:137`, `:144-148`; stage='provisional', source='excel_import'), never the owner-facing wrappers. Loud per-row rejects: weekday mismatch (`:115-116`), blank 홈사 channel cell (`:121-123`), orphan PPL allocation (`:192-197`). Two-pass PPL keeps existing transaction behavior; entity aliases use shared preflight plus race recheck rather than trusting `ON CONFLICT DO NOTHING` (`import/load_staging.py:51-94`; agency twin `import/load_agency.py:393-467`).
- **Checklist gate** — `write_checklist` opens proposals in exclusive `x` mode, so an existing owner file raises `FileExistsError` without changing a byte (`import/propose_merges.py:57-63`). `read_checklist` raises `ValueError` listing undecided rows (`:66-78`); grouping joins variants on space-stripped equality/prefix or SequenceMatcher ratio >= 0.66 (`:24-38`).
- **Agency lane (T14 item 6 build)** — second evidence source: the 루템 (our vendor) placement agency's 편성 공유 workbook. Flow mirrors the internal lane: T17 propose-only CSVs → owner-signed checklist → `import/load_agency.py` (691 LOC) one-transaction load via `run_import.py --agency-workbook` (year inferred from snapshots, no `--year`; `import/run_import.py:277-289`). Owner decisions encoded: 비용 만원×10,000 → KRW (Q1); source='agency_excel_import' + workbook sha256 in import_root evidence (Q2; CHECK extension `supabase/migrations/20260704000900_agency_source_label.sql:17-23`); PS ≠ PS MAX — distinct products via the owner alias flow, never auto-merged (Q3); package deals → ONE placement at FIRST air month, package noted (Q4). Forward-schedule semantics: a costed agency row with no matching internal slot loads its placement but SKIPS the allocation with a loud warning + evidence counter (reviewer-adjudicated design — agency data is a forward schedule, missing internal slots are expected); scope-overlap re-runs are blocked (review round 2). Cross-lane double-count guard: P&L arithmetic counts internal-lane allocations ONLY; agency sums surface as separate reconciliation columns (ADR-002, `supabase/migrations/20260704001000_source_aware_ppl_views.sql:27-94`).
- **Reconciliation** — recomputes achievement_rate/conversion_rate/operating_profit from `biz.slot_pnl` joined on the exact complete emitted source_ref vs the workbook's derived cells, relative tolerance 0.005 (`import/reconcile.py:18-40`; query parameter `(r.source_ref,)` at :28; skips planned rows :21-22 and rejected rows :30-31).

**Public interface:** the `run_import.py` CLI (`--workbook --year --checklist --entered-by [--db-name] [--propose-only]`, `import/run_import.py:277-283`; DSN hardcoded to 127.0.0.1:54322 at :320) and the `parse_agency_schedule.py` CLI (arguments `import/parse_agency_schedule.py:698-702`; canonical proposal/output behavior :715-733).

**Sharp edges / known traps:**
- Report CSVs go to CWD-relative `data/reports/` (`import/run_import.py:364`) — run from the repo root or the files scatter; after a failed run the CSVs exist with no matching evidence row (rewritten next run, comment :354-363).
- Sheet names are hardcoded: 방송스케줄 (`import/parse_workbook.py:78`) and PPL 지급 요약 (:156); a wholesale format change fails hard, not gracefully.
- Agency years are era-hardcoded (Dec → 2025, else 2026): `import/parse_agency_schedule.py:137` and :277; the correction path only ever tries +1 year (:289-292). A 2027-era workbook mis-years every string date.
- `seen["product"][r.product_raw]` at `import/load_staging.py:115` is unguarded — safe only because the parser drops product-less rows (`import/parse_workbook.py:108-116`); channel has an explicit guard (`import/load_staging.py:108-110`), product/tv_show/producer do not.
- `import/profile_agency_workbook.py` is an earlier, LOOSER profiler (read-only JSON; its numbers back `docs/data-sources/2026-07-03-agency-schedule-analysis.md`) — do not treat its counts as the parser's collapsed counts.
- `import/measure_manual_example.py` is the committed measurement instrument behind the `docs/MANUAL.md` §3.5 worked example (scratch DB, create → import → query slot_pnl → DROP WITH (FORCE); `import/measure_manual_example.py:51-102`).

Test inventory: 158 tests — 121 hermetic, 35 established live-DB tests
(end-to-end 7 + load-staging 9 + agency-load 19), and two Task-6 Gate-D tests.
The accepted `manual_only` execution reports `157 passed, 1 skipped`; the sole
skip is the exact Task-4 not-applicable branch.

### §4.3 Archived iOS reference (`ios/EvidenceLedger/`, unsupported)

> **Archive boundary (2026-07-21):** This source tree is retained for historical
> reference only. It is not built, tested, supported, shipped, or included in
> beta/release acceptance. Current database decode, build, and runtime
> compatibility are not asserted; for example, `commission_model` may be NULL
> in the database while the archived `SlotPnl` model expects a non-optional
> `String`.

**Historical inventory:** at its archived state, the source contained auth and
SELECT call sites with zero mutation call sites (verified historically via
`$ grep -rnE '\.(insert|update|delete|upsert|rpc)\(' ios/` → exit 1, no matches).
This records retained source shape only; it is not a current behavior,
compatibility, or write-path guarantee.

- **Historical Supabase call-site inventory:** auth state stream (`ios/EvidenceLedger/Sources/EvidenceLedgerApp.swift:18`), `auth.signIn` (`ios/EvidenceLedger/Sources/Features/Auth/LoginView.swift:35`), SELECT biz.slot_pnl (`ios/EvidenceLedger/Sources/Features/Broadcasts/BroadcastListModel.swift:21-27`), SELECT biz.ppl_monthly (`ios/EvidenceLedger/Sources/Features/PPL/PplMonthlyView.swift:34-35`).
- **Historical session-driven auth source** — isAuthenticated is set only by the authStateChanges for-await loop (`ios/EvidenceLedger/Sources/EvidenceLedgerApp.swift:16-21`); LoginView discards the signIn result (`ios/EvidenceLedger/Sources/Features/Auth/LoginView.swift:34-35`).
- **Historical configuration source** — AppConfig reads a bundled property list and fatalErrors if values are missing (`ios/EvidenceLedger/Sources/AppConfig.swift:4-15`); the populated file is not committed, while the retained sample is excluded from archived build sources (`ios/EvidenceLedger/project.yml:17-18`). This is inventory, not setup guidance.
- **Historical networking source** — the retained property list allows local plain-HTTP networking (`ios/EvidenceLedger/Sources/Info.plist:5-9`; archived project wiring at `ios/EvidenceLedger/project.yml:28-34`). No current network compatibility is asserted.
- **Historical model source** — at archive time, `SlotPnl` mirrored columns 1-24 of a then-25-column biz.slot_pnl view (`supabase/migrations/20260704001000_source_aware_ppl_views.sql:27-94`; model fields `ios/EvidenceLedger/Sources/Models/SlotPnl.swift:4-29`). The archived model deliberately omitted `agency_ppl_allocated`, while `PplMonthly` omitted `agency_alloc_total`; these descriptions do not assert compatibility with the current database.
- **Historical provenance source** — the retained detail screen renders 편성/결과 출처·입력 lines from four provenance fields (`ios/EvidenceLedger/Sources/Models/SlotPnl.swift:38-49`; `ios/EvidenceLedger/Sources/Features/Broadcasts/BroadcastDetailView.swift:31-33`).
- **Historical cancellation source** — the two retained fetch sites handle CancellationError and URLError.cancelled (`ios/EvidenceLedger/Sources/Features/Broadcasts/BroadcastListModel.swift:30-33`, `ios/EvidenceLedger/Sources/Features/PPL/PplMonthlyView.swift:38-41`).
- **Historical KRW source** — the retained formatter keeps directional signs, suppresses a sign below the displayed rounding threshold, and uses the 억 boundary at 100,000,000 (`ios/EvidenceLedger/Sources/Models/SlotPnl.swift:74-93`; historical tests at `ios/EvidenceLedger/Tests/ModelDecodingTests.swift:67-92`).

**Historical source notes (unsupported):**
- Removing GENERATE_INFOPLIST_FILE from the test target breaks test-bundle code-signing (`ios/EvidenceLedger/project.yml:41-47`).
- `AppConfig.dict` is nonisolated(unsafe) (`ios/EvidenceLedger/Sources/AppConfig.swift:4`) — acceptable for an immutable let; copying the pattern to mutable state is a data race.
- Sorting/grouping relies on ISO-8601 lexicographic date strings (`ios/EvidenceLedger/Sources/Features/Broadcasts/BroadcastListModel.swift:11-15`); introducing Date decoding or locale formatting breaks byMonth.

Historical evidence: seven XCTest functions passed in the 2026-07-18 T14
session. That result is retained as dated history only; iOS is no longer a
current local/CI lane or an acceptance signal, and it is not rerun by this
repository.

---

## §5 Subsystem — Governance harness (gates and CI)

**Invariant:** a relied-on green is backed by execution (never a status string),
skeleton placeholders cannot survive silently, and this file cannot change
without a Last-verified bump.

**Public interface:** `scripts/ci_smoke.py` is the single entry (exit 0 pass / 1 gate broke; `scripts/ci_smoke.py:45-48`). HALF A = hermetic project smoke `_project_smoke` (`scripts/ci_smoke.py:71`; contract in §N). HALF B = portable gates, individually invocable:

- `scripts/check_doc_claims.py` — verifies file:line anchors (`check_line_anchors`, `scripts/check_doc_claims.py:968`) and commit-SHA refs; default gated doc is ARCHITECTURE.md (`scripts/check_doc_claims.py:1856`); `--fix` auto-repairs fixable drifts. In-smoke behavior: anchor drift hard-fails locally, WARN-only when CI env var is set (`scripts/ci_smoke.py:198-222`); SHA drift is always WARN (:224-237). Coverage gap: this file is the ONLY doc any automatic gate anchors-checks — the smoke call is hardcoded to it (`scripts/ci_smoke.py:203`), and OPERATIONS.md (with its own dense anchor set) is in no gate at all; re-verify it manually with `check_doc_claims.py OPERATIONS.md` after edits (see OPERATIONS.md §5).
- `scripts/check_placeholders.py` — fail-closed scan for adoption-placeholder tokens; allowlist = `scripts/placeholder_allowlist.txt` (one path per line; filling a skeleton doc means REMOVING its path from the list — file header).
- `scripts/check_arch_freshness.py` — fails if the ARCHITECTURE.md body changed vs merge-base without a NEW valid stamp; valid = `YYYY-MM-DD @ 7-40-hex-sha` (`_VALID_STAMP_RE`, `scripts/check_arch_freshness.py:38`; pure fn `arch_freshness_violation` :45-76). Inert when the file is absent at base — the first binding commit must self-police the stamp. Packet 4 updates verification prose and stamps but does not change this mechanism.
- `scripts/check_no_ceremony.py` — anti-ceremony rules R1-R6 (strict xfail pins, no invisible green, fixed executable regression-pin runner, reviewer-result rules). R4 accepts only the exact non-comment workflow line `run: python scripts/run_regression_pins.py` plus the runner's exact exported `tests/unit --runxfail` argv; comments, step names, folded commands, alternate scripts, and unrelated strings are rejected. R1, R2, R3, R5, R6, reviewer authority, and verdict semantics are unchanged.
- `scripts/consume_reviewer_result.py` — reviewer-result schema validation; ci_smoke runs only its schema half, never re-running historical pytest pins (`scripts/ci_smoke.py:248-259`).

**Local startup:** Run `.venv/bin/python scripts/ci_smoke.py` explicitly and
require the final `OK` before relying on repository state. No runtime-specific
local hook invokes it automatically; ADR-013 records that tradeoff. CI remains
the binding remote enforcement path.

**CI** (`.github/workflows/ci.yml`) — 4 parallel jobs, all required; maiden run green as historical GitHub Actions run 28669957605 (verified via `$ gh run view 28669957605` → all 4 jobs pass). Packet 4 counts below are local committed-target evidence and do not claim a new remote Actions run:
- smoke (`.github/workflows/ci.yml:43`) — fetch-depth 0 (arch-freshness needs a merge-base), then `python scripts/ci_smoke.py` (:67).
- pytest-unit (:69) — `tests/unit` (120 tests in the Task-6 local candidate), then `python scripts/run_regression_pins.py` (:95), whose standard-library runner uses the active interpreter, no shell, and fixed `tests/unit --runxfail -q` argv before returning the child code unchanged; the exact workflow line and exported argv jointly satisfy R4. `check_no_ceremony.py` follows (:98).
- import-hermetic (:101) — nine hermetic suite files, 121 tests (`.github/workflows/ci.yml:118-135`), including all 13 checklist-coverage tests; the three live-DSN files remain excluded.
- db-tests (:136, timeout 25m) — supabase/setup-cli pinned 2.109.0 with GITHUB_TOKEN (:155-163; unauthenticated "latest" was rate-limited on the maiden run), `supabase start` (:171), `pytest db/tests` (:182) — needs no seeded users.
- Archived iOS source is outside every current CI, beta, and release acceptance lane.

**Sharp edges / known traps:**
- Bare `pytest` runs ONLY `tests/` (governance suite) — testpaths pin at `pyproject.toml:15`; db/import suites must be invoked explicitly. `filterwarnings = error` (`pyproject.toml:20-29`) promotes any new warning to a failure (one openpyxl ResourceWarning pinned as the sole exception).
- Git worktrees have no `.venv`: `scripts/db_test.sh:3-4` and `scripts/import_test.sh:3-4` resolve `.venv/bin/python` at the repo root and fail in a worktree (reproduced this session: `scripts/db_test.sh` → `.venv/bin/python: No such file or directory`); run pytest with an explicit interpreter instead. `scripts/ci_local.sh` now contains only those active DB/import harness calls.
- `scripts/seed_users.sh` mutates the default database's `auth.users` through the
  local GoTrue Admin API and upserts the corresponding two active owner rows in
  `app.members` (`scripts/seed_users.sh:94-211`) — never run it casually against
  shared infrastructure and never adapt it for a remote project.

---

## §6 Data Model

The runtime creates four schemas: exposed `biz` and `trust` (`supabase/migrations/20260702000100_schemas_roles.sql:4-5`) plus private, unexposed `app` (`supabase/migrations/20260717000100_app_membership.sql:1`) and `decision` (`supabase/migrations/20260717000500_decision_policy.sql:33-34`). The `learn` schema (predictions/outcomes/reflections/lessons) is SPEC-ONLY — `docs/superpowers/specs/2026-07-02-evidence-ledger-design.md:155` — and does not exist in the DB (verified via `$ rg -n 'create schema.*learn' supabase/migrations` → exit 1, no matches). Do not document it as existing.

**Tables (29 biz + 1 trust + 3 private app + 22 private decision) with canonical runtime write sites (type declarations are not write evidence):** `$ rg -n '^create table biz\.' supabase/migrations | wc -l` → 29; the product-first migration adds six `decision` tables to the prior 14, and the owner-settings migration adds two.

| Table | Created at | Runtime write path |
|-------|-----------|--------------------|
| `app.members` | `supabase/migrations/20260717000100_app_membership.sql:5-20` | local provisioning or owner-controlled out-of-band SQL only; no authenticated table write (`scripts/seed_users.sh:182-210`) |
| `app.ppl_reference_clock` | `supabase/migrations/20260717000200_ppl_offer_domain.sql:10-27` | private singleton seeded during migration and advanced only by `app.ppl_reference_created_at()`; no client policy/grant |
| `app.command_receipts` | `supabase/migrations/20260717000200_ppl_offer_domain.sql:541-568` | success-only INSERT in `app.ppl_finish_command`, `supabase/migrations/20260717000300_ppl_offer_write_path.sql:396`; actor-scoped recovery has no table SELECT grant |
| `decision.owner_settings_draft_revisions`, `owner_settings_reviews` | `supabase/migrations/20260720000100_owner_settings_api.sql:211-238` | private append-only settings draft/review chain; active-owner reads and commands are exposed only through `owner-settings-api-v1` |
| `decision.formula_versions`, `formula_commission_rules`, `formula_approvals` | `supabase/migrations/20260717000500_decision_policy.sql:36-121` | closed INSERTs in `create_ppl_formula_version` / `approve_ppl_formula_version`, :503-624 |
| `decision.risk_policies`, `risk_action_rules`, `risk_policy_approvals` | `supabase/migrations/20260717000500_decision_policy.sql:123-191` | closed INSERTs in `create_ppl_risk_policy` / `approve_ppl_risk_policy`, :715-826 |
| `decision.policy_pair_activation_events` | `supabase/migrations/20260717000500_decision_policy.sql:205-225` | `two_owner_v1` compatibility INSERT in `activate_ppl_policy_pair`, :845-928 |
| `decision.initial_format_rulings` | `supabase/migrations/20260717000500_decision_policy.sql:232-249` | `two_owner_v1` compatibility INSERT in `record_ppl_initial_format_ruling`, :930-1017 |
| `decision.manual_scenario_sets`, `manual_scenario_baselines`, `manual_scenario_values` | `supabase/migrations/20260717000500_decision_policy.sql:251-314` | private closed INSERTs in `_record_ppl_manual_scenarios`, :1098-1368 |
| `decision.evaluation_batches`, `offer_evaluations`, `evaluation_evidence_items` | `supabase/migrations/20260717000600_offer_evaluation.sql:36-181` | fixed-cutoff sealer INSERTs, :1158-1272 |
| `decision.selling_package_scenario_sets`, `selling_package_scenario_baselines`, `selling_package_scenario_values`, `selling_package_evaluation_batches`, `selling_package_evaluations`, `selling_package_evaluation_evidence` | `supabase/migrations/20260718000200_selling_package_evaluation.sql:6-199` | package scenario/evaluation sealer INSERTs, :562-1034; read RPCs project only persisted rows |
| `biz.channels` | `supabase/migrations/20260702000200_biz_entities.sql:2-7` | loader entity-ensure INSERT, `import/load_staging.py:55` |
| `biz.products` | `supabase/migrations/20260702000200_biz_entities.sql:9-13` | `import/load_staging.py:56` |
| `biz.tv_shows` | `supabase/migrations/20260702000200_biz_entities.sql:15-20` | `import/load_staging.py:57` |
| `biz.producers` | `supabase/migrations/20260702000200_biz_entities.sql:22-26` | `import/load_staging.py:58` |
| `biz.entity_aliases` | `supabase/migrations/20260702000200_biz_entities.sql:29-38` (unique(entity_type, alias) :37; approved_by required :35) | `import/load_staging.py:75-80` |
| `biz.broadcast_slots` | `supabase/migrations/20260702000300_biz_broadcasts.sql:2-22` | terminal INSERT in `_record_slot_trusted`, `supabase/migrations/20260717000100_app_membership.sql:219-233`; called by trusted importer or active-owner wrapper |
| `biz.broadcast_results` | `supabase/migrations/20260702000300_biz_broadcasts.sql:24-38` | terminal INSERT in `_record_result_trusted`, `supabase/migrations/20260717000100_app_membership.sql:255-266`; called by trusted importer or active-owner wrapper |
| `biz.ppl_placements` | `supabase/migrations/20260702000400_biz_ppl.sql:2-13` | `import/load_staging.py:155-161` |
| `biz.ppl_payments` | `supabase/migrations/20260702000400_biz_ppl.sql:16-24` (unique pay_month :18) | `import/load_staging.py:88-93` |
| `biz.ppl_allocations` | `supabase/migrations/20260702000400_biz_ppl.sql:27-40` (manual_requires_reason :38; unique(placement_id, slot_id) :39) | `import/load_staging.py:185-190` |
| `biz.vendors` | `supabase/migrations/20260717000200_ppl_offer_domain.sql:192-200` | INSERT in `_record_ppl_vendor_revision`, `supabase/migrations/20260717000300_ppl_offer_write_path.sql:787` |
| `biz.vendor_revisions` | `supabase/migrations/20260717000200_ppl_offer_domain.sql:202-233` | `supabase/migrations/20260717000300_ppl_offer_write_path.sql:808` |
| `biz.ppl_choice_sets` | `supabase/migrations/20260717000200_ppl_offer_domain.sql:235-246` | INSERT in `_record_ppl_choice_set_revision`, `supabase/migrations/20260717000300_ppl_offer_write_path.sql:902` |
| `biz.ppl_choice_set_revisions` | `supabase/migrations/20260717000200_ppl_offer_domain.sql:248-292` | `supabase/migrations/20260717000300_ppl_offer_write_path.sql:930` |
| `biz.ppl_choice_set_targets` | `supabase/migrations/20260717000200_ppl_offer_domain.sql:294-329` | `supabase/migrations/20260717000300_ppl_offer_write_path.sql:947` |
| `biz.ppl_choice_set_events` | `supabase/migrations/20260717000200_ppl_offer_domain.sql:331-348` | lifecycle INSERTs in `_record_ppl_choice_set_revision`, `supabase/migrations/20260717000300_ppl_offer_write_path.sql:955`, and `record_ppl_owner_decision`, `supabase/migrations/20260717000600_offer_evaluation.sql:1593` |
| `biz.ppl_offer_options` | `supabase/migrations/20260717000200_ppl_offer_domain.sql:350-362` | INSERT in `_record_ppl_offer_revision`, `supabase/migrations/20260717000300_ppl_offer_write_path.sql:1117` |
| `biz.ppl_offer_revisions` | `supabase/migrations/20260717000200_ppl_offer_domain.sql:364-427` | `supabase/migrations/20260717000300_ppl_offer_write_path.sql:1142` |
| `biz.ppl_offer_deliverables` | `supabase/migrations/20260717000200_ppl_offer_domain.sql:429-498` | `supabase/migrations/20260717000300_ppl_offer_write_path.sql:1166` |
| `biz.ppl_offer_constraint_facts` | `supabase/migrations/20260717000200_ppl_offer_domain.sql:500-539` | `supabase/migrations/20260717000300_ppl_offer_write_path.sql:1232` |
| `biz.ppl_owner_decisions` | `supabase/migrations/20260717000600_offer_evaluation.sql:183-205` | compatible owner-action INSERT in `record_ppl_owner_decision`, :1576-1580 |
| `biz.ppl_bookings` | `supabase/migrations/20260717000600_offer_evaluation.sql:207-238` | budget-locked optional booking INSERT in `record_ppl_owner_decision`, :1582-1588 |
| `biz.selling_cases`, `selling_case_revisions`, `hs_offers`, `hs_offer_revisions`, `selling_package_link_sets`, `selling_package_candidate_links` | `supabase/migrations/20260718000100_selling_package_domain.sql:66-253` | immutable package command INSERTs, :480-842 |
| `biz.selling_package_owner_decisions` | `supabase/migrations/20260718000200_selling_package_evaluation.sql:202-224` | intent-only INSERT in `_record_selling_package_owner_decision`, :1000-1034; no booking/spend write path |
| `trust.evidence` | `supabase/migrations/20260702000600_trust_evidence.sql:2-11` | import evidence at `import/run_import.py:40-45`; sealed evaluation evidence at `supabase/migrations/20260717000600_offer_evaluation.sql:1260`; hash columns are written only by the currently executed trigger body (`supabase/migrations/20260717000600_offer_evaluation.sql:19-32`), whose trigger was originally installed at `supabase/migrations/20260702000600_trust_evidence.sql:27-29` |

**The two metric views** (`supabase/migrations/20260702000500_biz_metric_views.sql` — VIEWS ONLY, the single formula source):

| View | Column | Formula | Caveat |
|------|--------|---------|--------|
| `biz.slot_pnl` (:10-61) | achievement_rate | gross / nullif(target_amount, 0) (:33) | — |
| | conversion_rate | net / nullif(gross, 0) (:35) | — |
| | commission_revenue | net × commission_rate (:37) | 정액 slots: commission_rate NULL → NULL (:5-6) |
| | operating_profit | commission_revenue − fixed_fee − ppl_allocated − (net/sale_price)·set_cost − net·vendor_fee_rate (:39-43) | NULL-collapses with commission_rate; hypothesis pending parity (:2-3) |
| | bep_ratio | ((fixed_fee + ppl_allocated) / (rate − vendor_rate − set_cost/price)) / target_amount; NULL when rate null/0 (:46-56) | NET-basis numerator vs GROSS-basis target — mixed bases, parity-gated (:44-45) |
| `biz.ppl_monthly` (:64-77) | diff | paid_total − alloc_total, FULL OUTER JOIN pay-month vs air-month (:66-75) | nonzero diff can be payment-timing lag, not a data error — owner adjudicates (:7-8) |

FORMULA STATUS is pinned in the migration header (`supabase/migrations/20260702000500_biz_metric_views.sql:2-8`): "initial hypothesis pending import parity adjudication"; any post-parity change is a NEW migration + test update, never an edit.

Task 2 separately exposes security-invoker current-head views
`biz.vendor_heads`, `biz.ppl_choice_set_heads`, and `biz.ppl_offer_heads`
(`supabase/migrations/20260717000200_ppl_offer_domain.sql:709-717`). They choose
the revision with no child; they do not calculate policy, risk, or evaluation.

Evidence payload shapes per import run (import_root / merge_checklist / import_report / reconciliation_report) are documented at their write sites, `import/run_import.py:339-382`.

---

## §7 Configuration

Current config files: `supabase/config.toml` (local stack) and `pyproject.toml`
(pytest posture). The archived, unsupported iOS tree retains a historical sample
property list, but it is not a current configuration surface.

| Key | Value | Effect if wrong |
|-----|-------|-----------------|
| `[api]` `schemas` | includes biz + trust, excludes app (`supabase/config.toml:13`) | removing biz/trust breaks supported PostgREST reads; adding app breaks the private-membership boundary |
| `max_rows` | 1000 (`supabase/config.toml:18`) | silently truncates every PostgREST response above 1000 rows — larger result sets need pagination |
| API port | 54321 (`supabase/config.toml:10`) | — |
| DB port | 54322 (`supabase/config.toml:35`); shadow 54320 (:37); pooler 54329 (:47) | every DSN in tests/pipeline hardcodes 54322 |
| `major_version` | 17 (`supabase/config.toml:42`) | must match any remote target |
| Studio / Mail / Analytics | 54323 (:97) / 54324 (:108) / 54327 (:394) | — |
| `[auth]` `enable_signup` | **false** (`supabase/config.toml:176`) | blocks self-signup; DB access still independently requires active `app.members` membership |
| `enable_anonymous_sign_ins` | false (`supabase/config.toml:178`) | — |
| `jwt_expiry` / `enable_refresh_token_rotation` | 3600 (:165) / true (:171) | — |
| `[auth.email]` `enable_signup` | **true** (`supabase/config.toml:225`) — LOAD-BEARING ASYMMETRY | the CLI maps this to GOTRUE_EXTERNAL_EMAIL_ENABLED: false disables the whole email provider INCLUDING password login (422 email_provider_disabled), not just signup. Self-signup is blocked separately by [auth] enable_signup=false (comment :219-225). "Fixing" this pin locks out both users — the `2a78ec4` regression, twice burned |
| `[auth.sms]` `enable_signup` | false (`supabase/config.toml:263`) | — |
| Archived iOS sample keys | SUPABASE_URL, SUPABASE_ANON_KEY (`ios/EvidenceLedger/Sources/Config.sample.plist:5-6`) | historical source inventory only; unsupported and not a current setup or compatibility contract |

Auth posture is triple-pinned: `db/tests/test_auth_posture.py:53` (password login reachable), :81 (self-signup disabled), and the ci_smoke HALF A auth-posture assertion — §N row 7 (`scripts/ci_smoke.py:161-179`; the script's internal comment at :158 labels it `# 5.` in its own numbering, which does NOT match the §N row numbers). config.toml edits take effect only after a stack restart (assertion message at `db/tests/test_auth_posture.py:72`) — restarting is owner-gated on shared infra.

---

## §8 External Dependencies

| Dependency | Version | Required for | Verified |
|------------|---------|--------------|----------|
| supabase CLI | 2.109.0 | local stack + CI db-tests lane (pinned in `.github/workflows/ci.yml:153`) | `$ supabase --version` → 2.109.0 (this session) |
| Docker | 29.6.1 | `supabase start` | `$ docker --version` → 29.6.1 (this session) |
| Postgres | 17 | the database | `supabase/config.toml:42` |
| GoTrue (bundled) | v2.192.0 | auth | `$ curl -s http://127.0.0.1:54321/auth/v1/health` (this session) |
| supabase-swift | from: 2.0.0 | archived, unsupported historical iOS source | `ios/EvidenceLedger/project.yml:6-9` |
| psycopg[binary], openpyxl, pytest | unpinned | pipeline + db tests | `import/requirements.txt:1-3` |
| pytest | >= 8.0 | governance suite | requirements-dev.txt |
| Python | >= 3.11 | tomllib floor | `pyproject.toml:9` |
| xcodegen / Xcode | 2.45.4 / 26.6 | archived historical project metadata only; not required or supported | `ios/EvidenceLedger/project.yml:30` comment |
| gh CLI | any recent | CI verification (`gh run view`) | used this session |

---

## §9 Error Handling & Failure Modes

| Failure mode | Trigger | Symptom | Mitigation |
|--------------|---------|---------|------------|
| Auth-posture regression | setting `[auth.email]` enable_signup=false ("closing the hole") | 422 email_provider_disabled — BOTH users locked out of password login | comment `supabase/config.toml:219-225`; pins `db/tests/test_auth_posture.py:53` + the `_project_smoke()` config-posture invariant (§N item e) |
| db-reset auth/membership wipe | `supabase db reset` | seeded auth users are wiped and the re-created `app.members` table is empty; login or business-row access fails | re-seed both layers via `scripts/seed_users.sh`; posture tests are seeding-independent (`docs/HANDOFF-phase1-2026-07-02.md:106-107`). Forbidden entirely while the stack is shared infra |
| Parser silent-drop (historical) | plausible workbook row with a blank required field | row vanished with no trace (pre-fix behavior) | now LOUD: kinded anomalies + scan/drop counters into import_root evidence + Korean per-reason warning (`import/parse_workbook.py:42-59`, `import/run_import.py:339-345`, :387-392) |
| Phantom PPL diffs | reading `biz.ppl_monthly` diff as a consistency invariant | nonzero diff looks like corruption | it compares AIR-month allocations to PAY-month payments — can be timing lag; owner adjudicates (`supabase/migrations/20260702000500_biz_metric_views.sql:7-8`) |
| 정액 NULL collapse | summing operating_profit across slots | 정액 slots contribute NULL (dropped, not zeroed) — commission lives in fixed_fee | migration header `supabase/migrations/20260702000500_biz_metric_views.sql:5-6`; UI renders "—" |
| Two error channels | fence violations | partial-unique-index violations raise raw unique-violation errors; RPC validations raise Korean messages | distinguish when debugging: index `supabase/migrations/20260702000300_biz_broadcasts.sql:42-43` vs RPC `supabase/migrations/20260702000700_biz_rpcs.sql:35-40` |
| Rollback leaves CSVs | import run rejects after writing reports | `data/reports/*.csv` exist with no matching evidence row | by design; rewritten next run (`import/run_import.py:354-363`) |
| Semantic duplicate import | same data re-saved in Excel (new bytes) | re-run guard does NOT block (sha differs, `import/run_import.py:302`) | owner discipline; guard is byte-exact by design |
| Worktree harness break | running `scripts/db_test.sh` etc. from a worktree | `.venv/bin/python: No such file or directory` | run pytest with an explicit interpreter (§5 sharp edges) |
| False "all tests pass" | bare `pytest` | only `tests/` ran (49 unit tests) | `pyproject.toml:15` testpaths pin; invoke db/import suites explicitly |
| max_rows truncation | result set > 1000 rows | silently capped response | `supabase/config.toml:18`; paginate |
| Agency mis-year | 2027-era agency workbook | every string date silently mis-yeared | era hardcode `import/parse_agency_schedule.py:137`, :277 — must be revisited for a new era |
| Archived ATS behavior | historical source points at a non-local http:// host | retained code would reject the request | historical inventory only (`ios/EvidenceLedger/Sources/Info.plist:5-9`); no supported mitigation workflow |

---

## §10 Performance & Scaling Notes

- No measured throughput, memory, or latency limits are recorded yet — nothing
  in this repo backs a GO/NO-GO on a performance number. Per R-MEASURE, any
  future number recorded here must come from a committed instrument plus a
  persisted artifact.
- The two committed measurement instruments are
  `import/measure_manual_example.py` (reproduces the `docs/MANUAL.md` §3.5
  worked example on a scratch DB) and
  `scripts/measure_ppl_offer_decision.py` (privileged persisted measurement of
  immutable sealed Task-3 batch/evaluation sources).
- Structural note (not a measurement): PostgREST responses are capped at
  max_rows = 1000 (`supabase/config.toml:18`), so every current consumer must
  paginate beyond that limit.
- No current full-suite wall-time claim is recorded; test inventory is derived by
  collection and pass/fail evidence is recorded separately from performance.

---

## §11 Decision Log (ADR index)

Full ADR log: [DECISIONS.md](DECISIONS.md)

Load-bearing ADRs for this codebase:
- **ADR-001** — Adopt governance bundle, Option B partial bind (`DECISIONS.md:33`): historical adoption record. ADR-013 supersedes its Claude-specific process surfaces; the retained scope is gates, CI, collision primitives, and truth documentation. Its other constraints remain: fresh ADR log starting here; no macOS CI job; PROGRAM-MANUAL not copied.
- **ADR-008** — Build the direct-sales PPL offer engine as an additive vertical slice; this remains the first product ADR in the 008–012 lineage.
- **ADR-013** — Retire Claude-specific process surfaces; retain executable governance: local startup is the explicit smoke command, CI remains binding remote enforcement, and the single-controller collision primitives remain live.
- **ADR-002** — Agency-lane allocations never enter P&L arithmetic (`DECISIONS.md:92`): P&L views count internal-lane allocations only; agency-lane sums ride as reconciliation columns (agency_ppl_allocated / agency_alloc_total) — dual-loading both evidence sources can never double-subtract PPL cost (migration `20260704001000_source_aware_ppl_views.sql`).
- **Origin-repo provenance** — ADR-numbered comments inside the copied gate scripts (ADR-002 in check_placeholders.py, ADR-003 in check_arch_freshness.py, ADR-027 in ci.yml) refer to the ORIGIN repo's log — `hkk009008-svg/governance-os` — not to this file (`DECISIONS.md:61-66`).

---

## §N Smoke Invariants

This section is the contract for `_project_smoke` (`scripts/ci_smoke.py:71`) —
HALF A of the smoke entry. It is referenced as "ARCHITECTURE.md §15" by
`.github/workflows/ci.yml:5` and :66 (origin-repo numbering; this file's smoke
section is §N). All checks are hermetic: pure imports + file reads, no stack,
and no platform-specific toolchain (`scripts/ci_smoke.py:72-76`). One row per assertion, one-to-one with
the code:

| # | Assertion (gate code) | Ground truth |
|---|----------------------|--------------|
| 1 | every `import/*.py` pipeline module imports cleanly, by stem with `import/` on sys.path (`scripts/ci_smoke.py:82-99`) | the 9 production modules in §4.2 (`import/run_import.py`, both parsers, both loaders, merges, reconcile, profiler, measurement instrument) |
| 2 | fixture generators `make_fixture` and `make_agency_fixture` exist and import (`scripts/ci_smoke.py:100-107`) | `import/tests/make_fixture.py`, `import/tests/make_agency_fixture.py` |
| 3 | `supabase/migrations/*.sql` inventory is non-empty AND every basename is timestamp-prefixed, `_MIGRATION_NAME_RE` (`scripts/ci_smoke.py:68`, checked :112-122) | the 25 migrations, all named 20260702000100-20260720000100 (verified via `$ rg --files supabase/migrations | sort` → 25 paths) |
| 4 | DDL pins in the single `*_trust_evidence.sql`: tokens content_sha256, prev_hash, chain_hash, pg_advisory_xact_lock (`scripts/ci_smoke.py:138-141`; helper :126-136) | columns at `supabase/migrations/20260702000600_trust_evidence.sql:7-9`; lock call :54 |
| 5 | DDL pins in the single `*_biz_metric_views.sql`: tokens commission_revenue, operating_profit, bep_ratio (`scripts/ci_smoke.py:142-145`) | `supabase/migrations/20260702000500_biz_metric_views.sql:37`, :43, :56 |
| 6 | `docs/MANUAL.md` exists and carries a real Last-verified stamp, `_MANUAL_STAMP_RE` (`scripts/ci_smoke.py:65`, checked :147-157) | stamp at `docs/MANUAL.md:643` |
| 7 | auth posture in `supabase/config.toml`: `[auth]` enable_signup is false AND `[auth.email]` enable_signup is true (`scripts/ci_smoke.py:161-179`) | `supabase/config.toml:176` + :225 (the twice-burned regression, §7) |

**Co-evolution contract:** a new smoke invariant lands as ONE commit that adds
BOTH the assertion in `_project_smoke` AND its row here. Never let this table
drift from the script — the doc-claims gate verifies the anchors, and the
explicit session-start rule runs the smoke script before repository state is
relied upon.

---

*Last verified: 2026-12-14 @ b340924ea23e443ad9d9ba2dee66e046e2fd7b7e + import review fixes: def line anchors re-derived with check_doc_claims --fix only; other prose line citations not re-verified (body otherwise as verified 2026-07-23 @ 40c84bb3308a178a08af2a04d74ba711a955262b)*
