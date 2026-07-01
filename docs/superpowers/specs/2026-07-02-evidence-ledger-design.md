# 증거원장 (Evidence Ledger) — Design

**Date:** 2026-07-02
**Status:** Approved by owner (section-by-section, 2026-07-02)
**Approach:** "Evidence Fortress" (trust-maximal), selected by owner from a 3-way
architecture panel (trust-first / simplicity-first / learning-first) with adversarial
critique; all critique findings folded in as design fixes (§14).

---

## 1. Purpose & hard requirements

A private iOS app for exactly **2 users** (Korean home-shopping vendor executives)
that supports business decisions with maximum trustworthiness.

Owner's hard requirements, distilled:

1. **Trustworthiness above all** — highest possible correctness; outputs true-to-data.
2. **Chat answers ONLY from the app's database** — never general knowledge for
   figures. Data climbs the DIKW ladder: data → information → insight →
   knowledge/wisdom.
3. **Self-learning** — log everything; record an explicit **prediction BEFORE any
   final recommendation**; when actuals arrive, show prediction-vs-actual and ask
   reflection questions (what did you decide, why/why not, what change did it
   produce); learn from the comparison, continuously and across many predictions
   in parallel.
4. **Every output provable** — reasoning + evidence (queries, rows, computations)
   attached to every answer in the chain.

Owner decisions locked during brainstorming:

| Decision | Choice |
|---|---|
| Scope | Full P&L assistant (slot booking + PPL investment + forecasting/targets) |
| Data flow | **App becomes system of record**; one-time Excel history import |
| AI | Cloud Claude API; numbers computed only in the database, AI narrates/plans |
| Data home | Managed backend (Supabase) |
| Learning loop | Closes **at result entry** (immediate card + reflections) |
| Distribution | Apple Developer enrollment pending; Simulator/direct install until then |
| Code home | This new dedicated repo, built by Claude Code sessions |
| UI language | Korean-first |

## 2. Source data profile (verified 2026-07-02 against 홈쇼핑분석.xlsx)

- Sheet **방송스케줄**: 1,253 physical rows → **438 real broadcast rows**
  (2026-01-01 → 07-31), of which **411 have results, 27 planned**. 32 meaningful
  columns; header at row 13; rows 9–10 mark each column 키인(human-keyed) vs
  자동계산(formula) and name the responsible person (노부장, 수환이사, 경진 대리).
- Entities are dirty: 14 "channel" variants (`GS`/`GS입고`/`GS_D`, `SSG`/`SSG_C`,
  `직_KT`…), 59 PPL show spellings that are far fewer real shows
  (잘살면좋자나 ≡ 잘살면 좋자나 ≡ 잘살면 좋잖아 ≡ 잘사면 좋잖아), producer variants
  (`488` ≡ `488스튜디오` ≡ `488 스튜디오`).
- 5 products, 6 commission structures (정률/반특/완특/직매입/반반특/정액),
  7 broadcasters.
- Sheet **PPL 지급 요약** (monthly PPL totals, 836M KRW May–June) does **not**
  reconcile with the schedule sheet — cross-sheet consistency is a real problem the
  import must adjudicate, not assume.

Implications: canonical entity tables + alias mapping with human-approved merges;
import is an entity-resolution and reconciliation task, not a load.

## 3. Architecture overview

Four components, one repo:

1. **iOS app** — native SwiftUI, iOS 17+, Korean-first (KRW, 억/만 formatting,
   domain enums as typed pickers). Jobs: data entry, evidence-cited dashboards,
   chat, learning-loop cards. Holds **no AI key** and **no direct write grants** —
   all writes go through server-side RPCs; reads via approved views (Supabase Swift
   SDK + RLS for the 2 accounts).
2. **Supabase backend** — managed Postgres (current Supabase default; Postgres
   17 at time of writing — confirm at provisioning) + Auth + Edge Functions +
   Storage. Three schemas: `biz` (business records), `trust` (evidence ledger +
   AI call audit), `learn` (predictions/outcomes/reflections/lessons).
   **"Exactly 2 users" is enforced, not assumed**: public signups disabled in
   Supabase Auth; the two accounts provisioned manually; RLS policies keyed to
   those two user IDs. All schema changes ship as migration files in this repo
   (`supabase` CLI); never dashboard edits.
3. **AI layer** — one `chat` Edge Function runs the Claude agent loop
   (`claude-opus-4-8`, adaptive thinking) with a **closed, strict tool set**;
   data reachable only through a **versioned catalog of pre-approved, tested
   queries** executed as a SELECT-only role. A deterministic verifier gates every
   answer before display.
4. **Import & proof tooling** — committed Excel importer (staging + owner
   adjudication), and a CI suite that *proves* the fences hold (§11).

## 4. Data model

### 4.1 `biz` — business records, revisioned

- **Canonical entities as lookup rows, not enums** — `channels`, `products`,
  `tv_shows`, `producers`, each with an alias table (`entity_aliases`) populated
  during import with owner-approved merges. Onboarding 현대홈쇼핑/CJ온스타일 later
  is a data insert, not a migration.
- **`broadcast_slots`** — the booking: datetime, channel_id, product_id,
  commission_model, sale_price, commission_rate, vendor_fee_rate, set_cost,
  target_amount, target_qty, responsible person. **No unique(channel, datetime)
  constraint** — same-day rebroadcasts and multi-product slots are legitimate;
  near-duplicates raise a *warning* in the entry form, never a block.
- **`broadcast_results`** — immutable **revisions**: gross_orders, net_orders,
  amounts, `stage` (`provisional` → `settled`), supersedes_id, reason, entered_by,
  source. Corrections are new revisions; nothing is ever overwritten.
  **One central `latest_results` view** implements latest-revision selection once;
  every metric view and catalog query builds on it, so no query can forget the
  revision filter and double-count (critique fix C-1). **"Latest" is defined as:
  the revision that no other revision supersedes** (head of the `supersedes_id`
  chain); every correction — including a provisional correction landing after
  settlement — must explicitly supersede the current head, so the definition
  never depends on timestamps or stage precedence.
- **PPL**: `ppl_placements` (show, broadcaster, producer, amount, period),
  `ppl_payments` (monthly, status), `ppl_allocations` (placement→slot).
  **Allocation method is explicit, versioned data** (critique fix C-7):
  each allocation row records its method (`equal_split` | `revenue_proportional` |
  `manual`+reason). Derived profit cites the allocation method version — the
  subjective judgment inside 영업이익 is visible, never laundered into a "proven"
  number.
- **Derived metrics exist only as views** (달성률, 전환율, 영업이익, B.E.P,
  monthly PPL totals) — cross-row math means views, not generated columns
  (critique fix C-6). Formulas are single-source, unit-tested, and proven against
  the workbook at import.

### 4.2 `trust` — the evidence ledger (append-only)

- **`query_catalog`** — versioned SQL templates + parameter JSON-schemas + Korean
  labels + golden tests. Catalog changes are new versions; old evidence keeps
  pointing at the version that produced it.
- **`evidence`** — one row per catalog execution: query_id+version, params,
  returned **row revision-ids**, canonical result JSON (sorted keys), SHA-256,
  prev_hash, chain_hash, executed_at. Written **in the same transaction that
  returns rows to the model** — the model can never see a number that is not
  already in the ledger.
  **Execution mechanism (resolves the read-only-vs-INSERT tension):** the
  executor transaction is owned by a dedicated `catalog_executor` service role;
  it runs `SET LOCAL ROLE ai_readonly` for the catalog template's SELECT, then
  `RESET ROLE` to write the evidence row. The AI-influenced SQL therefore always
  executes under `ai_readonly`; only the fixed, non-AI-authored evidence INSERT
  runs as `catalog_executor` (which has INSERT-only on `trust.evidence`).
  **Aggregate templates must surface contributing revision-ids** — an
  `array_agg(revision_id)` column (or a companion detail template registered
  alongside the aggregate) — so aggregated evidence still pins the exact rows
  it summarizes.
- **`ai_calls`** — every request/response, model id, tokens, latency.
- **`answers`** — structured answer JSON, claim→evidence map, verifier report.
- **Append-only enforcement**: REVOKE UPDATE/DELETE from every role + BEFORE
  UPDATE/DELETE trigger RAISE EXCEPTION + per-table hash chain.
- **External anchoring** (critique fix C-3): a nightly **scheduled Edge Function
  (Supabase cron)** commits the chain-head hash to a **private GitHub repository**
  via the GitHub API — history a database intruder (or a future dev session
  running migrations) cannot silently rewrite. No SMTP dependency.
- **Replay semantics, stated honestly** (critique fix C-6): replay = stored rows +
  hashes (tamper-evidence) + revision-pinned result rows. Because results are
  revisioned, result-based queries can be re-executed as-of a revision set;
  full as-of re-execution for arbitrary queries is deferred (§15).

### 4.3 `learn` — predictions, outcomes, reflections, lessons

- **`predictions`** (append-only): answer_id, subject slot_id, metric enum,
  predicted_value, interval_low/high (80%), resolution_criterion,
  calibration_evidence_id (mechanically forces consulting past accuracy),
  rationale_evidence_ids[], prompt_version, lessons_version, model_id, status.
- **`prediction_resolutions`** — staged: scored at provisional result entry,
  **automatically re-scored at settlement** (not app-invoked; critique fix C-2).
  Mechanism: the trigger on result revisions only **enqueues** a grading job
  (INSERT into a `learn.grading_queue` table); a post-commit worker (scheduled
  Edge Function) grades and retries. Grading is therefore **transactionally
  decoupled** from result entry: a grading bug can never block entering today's
  numbers (critique fix C-8).
- **`reflections`** — fixed-schema answers captured at the prediction-vs-actual
  card: 권고를 따랐나요? (예/부분/아니오) · 왜 그렇게 결정했나요? ·
  그 결정이 어떤 변화를 만들었나요? Adherence is recorded to keep calibration
  honest about selection bias (critique fix C-9).
- **`lessons`** — user-ratified only: a monthly **scheduled Edge Function**
  drafts candidate lessons from resolved predictions + reflections, each citing
  prediction_ids and evidence and carrying a **validation SQL** that must keep
  holding as data grows; the owner approves/edits/rejects in-app; approved sets
  are versioned and injected into future recommendation prompts. **Approved
  lesson text must be figure-free** (directional/relational statements only —
  figures live in the cited validation SQL and evidence), and lesson-derived
  numbers can never satisfy claim binding — so the "no business figures in the
  prompt" guarantee survives lessons injection. Learning is never silent drift.
- **`calibration`** — SQL views over resolutions with **hierarchical fallback**
  (cell → channel → global) and **n displayed everywhere**; minimum-n gates so
  noise is never presented as trend (critique fix C-10).

## 5. Trust model — four structural fences (none is a prompt)

1. **Capability fence.** The model's only data channel is the tool executor,
   and every AI-influenced SQL statement executes under the `ai_readonly`
   Postgres role (via the `catalog_executor` mechanism in §4.2): SELECT on
   approved views only, no base tables, **no ad-hoc SQL in v1** (catalog
   templates only), EXECUTE revoked on all functions by default
   (`REVOKE ... FROM PUBLIC` discipline; critique fix C-4). If the catalog can't
   answer, the model has nothing to cite and must return `answer_type=refusal`
   — logged as a catalog gap.
2. **Evidence-before-sight fence.** Hash + commit evidence in the same
   transaction that returns rows to the model.
3. **Contract fence.** Final `propose_answer` is schema-forced:
   `{answer_type, narrative_ko, claims[], recommendation?, prediction?}` where
   every claim = `{span, value, unit, evidence_id, row_selector, entity, period}`.
   A deterministic server-side verifier (plain TypeScript, no AI) then checks:
   - every numeral in narrative_ko (normalizing 억/만/천, %, commas) matches a
     bound claim — **no model arithmetic**: derived figures must round-trip
     through a compute-in-SQL catalog query (critique fix C-5);
   - **semantic binding**: the narrative's entity/period mentions are
     cross-checked against each claim's entity/period metadata — a 롯데 number
     narrated as GS, or May narrated as June, fails verification (critique fix
     C-5, the deepest finding);
   - qualitative comparative statements must be backed by a ranking/comparison
     claim, or the UI renders them tagged **해석 (interpretation)**, visually
     distinct from **사실 (fact)**;
   - a recommendation without a prior `record_prediction` in the same loop is
     rejected — requirement #3 is unbypassable.
   One regeneration retry, defined as: the loop **continues** with the verifier
   errors returned as a tool_result — the model may run additional catalog
   queries (new evidence allowed, bounded to a small fixed number of extra tool
   calls) before emitting one final `propose_answer`. A second verification
   failure ends the loop; the answer is stored and surfaced as **검증 실패** with
   partial evidence. **Nothing renders until verified** (검증 중 → 검증됨 badge);
   no streaming of unverified numbers (critique fix C-11).
4. **Immutability + derivation fence.** Trust/learn tables append-only with hash
   chains; business corrections are revisions with reasons; derived metrics exist
   only as tested views.

**Fence-integrity proofs run in CI** (§11) because the cheapest silent break is a
future dev session "temporarily" pointing the executor at a privileged connection
string (critique fix C-4).

## 6. Grounded chat flow (질문)

1. iOS POSTs `{conversation_id, text}` with the Supabase JWT to `chat`.
2. Server persists the message, opens an `ai_calls` record, loads the frozen
   system prompt (contract rules + approved-lessons version + tool defs — **no
   business figures ever appear in the prompt**; lessons are figure-free by
   rule, §4.3).
3. Manual agent loop: `list_catalog` → `run_catalog_query(name, params)`
   (server validates params against the stored JSON-schema, executes the
   template as `ai_readonly` via the `catalog_executor` mechanism (§4.2),
   canonicalizes + hashes + INSERTs evidence, returns
   `{rows, evidence_id, row_count}`). Aggregations arrive already computed by
   Postgres, with contributing revision-ids attached (§4.2).
4. The loop runs with `tool_choice: auto`; a `propose_answer` call terminates
   it. Forcing (`tool_choice: {type:"tool"}`) is applied only if the model
   stalls past the loop's tool-call budget — never on turns where catalog
   queries are still expected.
5. Verifier gates (§5.3); pass → persist answer + stream to client.
6. iOS renders narrative with inline citation chips [①②③]; tapping shows the
   query's Korean label, params, rows, executed_at, hash — plus "이 답변의 증거
   내보내기" (proof bundle export: PDF/JSON of narrative + claims + queries +
   rows + hashes + chain position).
7. Out-of-catalog questions → honest refusal + suggested catalog gap, logged.
   Early weeks: catalog versions ship weekly from real gap logs.

**Latency expectation set honestly** (critique fix C-12): a verified answer takes
tens of seconds (multi-step tool loop + verification; no unverified streaming).
The UI shows live progress ("실행 중: 채널별 월간 달성률…") so waiting is
transparent, and dashboards (§9) cover instant lookups so chat is reserved for
questions worth verifying. The whole loop (including the one retry) must fit the
Supabase Edge Function wall-clock cap (verify the current limit at
implementation; budget the tool-call count accordingly); on timeout, the partial
`ai_calls` record is persisted and the client receives an honest failure, never
a truncated answer.

## 7. Recommendations & the prediction gate (추천 받기)

A distinct flow, not ordinary chat. The server rejects any recommendation unless
the loop contains, as an **ordered subsequence** (other tool calls — notably
`run_catalog_query` — may interleave freely): `get_calibration` (a
calibration_evidence_id is a required field of the prediction) → `get_lessons`
→ `record_prediction` (point + 80% interval + resolution criterion +
assumptions, bound to a concrete slot/metric) → `propose_answer`. Interval **sharpness is scored** alongside hit
rate so vacuous wide intervals can't game calibration (critique fix C-13).
Every prediction stores prompt_version + lessons_version + model_id so
improvement (or regression) across versions is provable (§8).

## 8. Learning loop

- **At provisional result entry**: the entry RPC's response returns the matched
  `prediction_ids` + a card-pending status; the client then fetches the graded
  prediction-vs-actual card (예측 vs 실제, error, interval hit/miss — actuals
  graded via a catalog query, so even grading is cited), showing 채점 중 briefly
  if the queued grading (§4.3) hasn't landed yet, then the 3 reflection
  questions. The card cannot block the entry itself.
- **At settlement**: trigger-driven re-scoring; if the story changed materially
  (provisional "miss" → settled "hit"), a follow-up card explains the change.
- **지능 리포트 dashboard**: calibration (bias, MAPE, interval coverage) with
  hierarchical fallback and n everywhere; skill-vs-baseline comparison; adherence
  segmentation. Expectation set in-app: segment-level calibration needs months of
  data to mean anything (small-n honesty).
- **Lessons pipeline**: monthly draft → owner ratification → versioned injection
  (§4.3). The DIKW ladder made concrete: rows (data) → catalog views (information)
  → verified answers (insight) → ratified, validation-SQL-guarded lessons
  (knowledge) → calibrated recommendations (wisdom).

## 9. Data entry & Excel import

**Entry forms (Korean)** expose ONLY human-keyed fields (the workbook's own
키인 law, upgraded to enforcement); every derived figure is a read-only live
preview from the same Postgres formulas. Validation is **explicitly
partitioned** (critique fix C-14, made implementable): (a) **universal
invariants as table CHECKs/FKs** that all rows — history included — must satisfy
(valid entity references, non-negative quantities, valid enums); (b)
**go-forward business validations in the RPC layer** (net ≤ gross, rate bounds
per commission model, positive targets), which hard-fail form entry but only
*warn* on `source='excel_import'` rows. Swift mirrors both layers for instant
UX. Writes only through RPCs stamping entered_by/entered_at/source. Slot lifecycle: 계획 → 결과입력
(provisional) → 정산 (settled).

**Deterministic dashboards** (pre-AI value): monthly P&L, channel achievement,
PPL cost vs profit, break-even watchlist — every tile cites an evidence record
and drills to proof.

**One-time Excel import** (committed script, staging schema):

1. Archive the original .xlsx to Storage; record its SHA-256 in `trust.evidence`
   as the **import root**.
2. Parse rows + PPL summary; normalize entities; propose alias merges — the
   approval surface is a **committed checklist artifact** (a markdown/CSV file
   the owner edits and signs off; no in-app adjudication UI in Phase 1); the
   signed-off checklist becomes evidence.
3. Load staging via the same validation RPCs — with **tiered validation for
   history** (per the §9 partition): universal CHECKs must pass; go-forward
   RPC validations run as warnings on `source='excel_import'` rows (returns
   accounting, promo rates), producing an accepted/warned/rejected report the
   owner adjudicates, instead of rejecting legitimate history.
4. Recompute every derived column and **diff against the workbook's own formula
   cells**; reconciliation report proves formula parity or surfaces the
   workbook's own drift, adjudicated row-by-row.
5. Commit in one transaction with `source='excel_import'`,
   `source_ref='sheet!row'` on every record. Import + reconciliation reports are
   committed artifacts — the app's first provable claim is that it faithfully
   carries the Excel history.

## 10. Error handling & degraded modes

- **Claude API down/slow** → chat and recommendations unavailable with an honest
  message; entry and dashboards unaffected (no AI in those paths).
- **Verification failure** → 검증 실패 with partial evidence; never a cleaned-up
  guess.
- **Offline** → online-only app; clear retry; server-side single-transaction
  writes mean nothing half-commits.
- **Grading failure** → queued retry; result entry never blocked.
- **Catalog gap** → refusal + logged gap feeding weekly catalog versions.

## 11. Testing & CI discipline

Non-negotiables, run on every change:

1. **Role write-probe** — asserts catalog templates execute under `ai_readonly`
   (`SELECT current_user` evaluated *inside* a template's execution context, i.e.
   after `SET LOCAL ROLE ai_readonly` — see §4.2), and probes that
   INSERT/UPDATE/DELETE and function EXECUTE all fail **as that role**; also
   asserts `catalog_executor` has no grants beyond INSERT on `trust.evidence`.
2. **Hash-chain integrity check** — recompute chains, compare to stored heads and
   to the external anchor.
3. **Golden Q&A evaluation** — fixed Korean questions → expected figures against
   a seeded database; runs on any prompt/model/catalog change. Grounding
   regressions fail CI, not the owner's trust.
4. **Catalog golden tests** — every query version has expected-output tests
   (including revision-filter correctness against corrected rows).
5. **Verifier golden corpus** — Korean numeral/unit normalization cases
   (1,234원 / 45% / 약 3.2억 / 5천만…), entity/period mislabeling cases, and
   number-free qualitative cases; both directions (must-pass and must-fail).
6. **Import parity suite** — recompute-vs-workbook diffs on a fixture copy.
7. **Prediction-gate test** — a recommendation emitted without a prior
   `record_prediction` in the loop (and without the calibration/lessons
   subsequence of §7) must be rejected server-side; asserted against a stubbed
   loop transcript.

## 12. Ops, distribution, cost

- **Supabase Pro $25/mo** (daily backups). PITR ($100/mo add-on) skipped at this
  scale; instead **nightly pg_dump + periodic verified restore, run by a GitHub
  Actions scheduled workflow** (pg_dump cannot run inside Supabase itself; the
  dump credential is a dedicated read-only role stored in GitHub Actions
  secrets; dumps upload to Supabase Storage or the private anchor repo's
  releases).
- **Claude API ~$5–30/mo** at 2-user volume (no warm-cache assumption; usage is
  sporadic).
- **Apple Developer $99/yr**; TestFlight internal for 2 users. **TestFlight
  builds expire every 90 days** — a scripted, documented quarterly rebuild ritual
  (single command), acknowledged as standing ops, not a surprise.
- **External anchor**: private GitHub repo (free).
- **Total: ~$30–60/month + $99/year.** Standing human ops target: <1 hr/month +
  the quarterly rebuild.

## 13. Build phases (each independently valuable)

| # | Phase | Value shipped | Acceptance |
|---|---|---|---|
| 1 | Foundation: schema+migrations, Excel import with merge approvals (committed checklist, §9), read-only browse | The workbook, verified and on the phone | Import report clean or fully adjudicated; formula-parity diff signed off; both users browse — pre-enrollment via Simulator + direct install (7-day re-sign applies until the Apple Developer account lands) |
| 2 | System of record: entry forms, revisions, audit | Excel retired for new data | A real week's broadcasts entered in-app only; constraints exercised; audit trail visible |
| 3 | Evidence ledger + query catalog + deterministic dashboards | Trustworthy reporting before any AI | ~15–25 core queries with golden tests; every tile drills to evidence; chain + anchor live |
| 4 | Grounded chat | Ask anything the catalog covers; only provable answers | Verifier corpus green; golden Q&A green; refusal+gap logging working |
| 5 | Prediction ledger + learning loop + lessons pipeline + 지능 리포트 | Every recommendation a graded forecast; the app visibly learns | Prediction-gate test (§11.7) green; resolution card at entry; settled re-scoring demonstrated; one lessons draft→ratify→inject cycle completed; 지능 리포트 renders calibration with n |
| 6 | Hardening + distribution | Safe to depend on | CI non-negotiables enforced; proof-bundle export; TestFlight installed on both phones |

## 14. Critique-fix traceability

| ID | Adversarial finding | Design response |
|---|---|---|
| C-1 | Per-query revision filtering is a landmine | Central `latest_results` view (§4.1) |
| C-2 | Outcomes not final at entry (반품/settlement) | provisional→settled stages; trigger-driven re-scoring (§4.1, §4.3) |
| C-3 | Self-referential tamper anchor | Nightly chain-head → private GitHub (§4.2) |
| C-4 | Executor role drift; default EXECUTE grants | CI write-probe; REVOKE discipline (§5.1, §11.1) |
| C-5 | Numeric grounding ≠ semantic; computation laundering | Entity/period claim binding; no model arithmetic; 해석/사실 tagging (§5.3) |
| C-6 | Generated columns can't cross rows; replay overclaim | Views; replay semantics stated honestly (§4.1, §4.2) |
| C-7 | PPL allocation subjectivity laundered into "proven" profit | Explicit versioned allocation method, cited by derived profit (§4.1) |
| C-8 | Result entry hostage to grading transaction | Decoupled, queued grading (§4.3) |
| C-9 | Calibration selection bias | Adherence recorded and segmented (§4.3) |
| C-10 | Small-n cells presented as signal | Hierarchical fallback; n shown; minimum-n gates (§4.3, §8) |
| C-11 | Streamed-before-validated exposure | Buffer until verified; state badges (§5.3) |
| C-12 | 60–180s latency risk on flagship UX | Progress transparency; dashboards for instant lookups (§6) |
| C-13 | Vacuous wide-interval predictions | Sharpness scoring (§7) |
| C-14 | Go-forward constraints reject legitimate history | Tiered import validation (§9) |
| C-15 | unique(channel,datetime) rejects rebroadcasts | Warning, not constraint (§4.1) |
| C-16 | TestFlight 90-day expiry; PITR/cost reality | Scripted quarterly rebuild; dump strategy; honest budget (§12) |

## 15. Deferred / open items

- **As-of re-execution** of arbitrary catalog queries (full time-travel) — the
  revisioned results make it possible later; v1 replay = pinned rows + hashes.
- **Ad-hoc read lane** (AST-validated SELECT under `ai_readonly`) — only if
  catalog-gap pressure proves it necessary; recognized as the main erosion vector.
- **Model routing** (cheaper model for simple lookups) — after latency data.
- **App Store unlisted distribution** as an alternative to the quarterly
  TestFlight ritual.
- **Second-user workflows** (approval splits, per-user entry ownership) — v1
  treats both users as equal editors in one shared workspace.
