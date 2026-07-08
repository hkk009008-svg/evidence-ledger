# Codex Runway — Phase 2 → Completion Implementation Plan

> **For the executing agent (Codex CLI):** this plan is written for `codex exec`
> sessions driven by the owner. It replaces the Claude-specific sub-skill header:
> follow the **Codex Operating Protocol** below for every task. Steps use
> checkbox (`- [ ]`) syntax for tracking — check them off in this file as you
> complete them, in the same commit as the work when the step produces a commit.

**Goal:** Take evidence-ledger from its current state (Phase 1 closed end-to-end,
main @ 1f1b7c2 published) through spec §13 Phases 2–6 to completion: entry
forms/revisions/audit (2), evidence ledger + query catalog + dashboards (3),
grounded chat (4), prediction/learning loop (5), hardening + distribution (6).

**Architecture:** Phase 2 (fully detailed here) opens the first client write
path as RPC-only mutations with auth-identity stamping, on top of the already
built revision model and tiered-validation RPCs; iOS gains Korean entry forms
mirroring both validation layers. Phases 3–6 are gated campaign stages: at each
boundary the executor authors the next detailed plan from the spec sections
listed, and the owner approves it before execution.

**Tech Stack:** Postgres/Supabase (local stack, migrations in
`supabase/migrations/`), Python 3.14 venv (`.venv/bin/python`, psycopg, pytest),
SwiftUI iOS 17+ (XcodeGen `project.yml`, supabase-swift >= 2.0.0), codex-cli
(`~/.local/bin/codex`).

## Global Constraints (verbatim from spec + standing rules — every task inherits these)

- **R-DATA:** real business data NEVER enters git. `data/`, `*.xlsx`,
  `ios/EvidenceLedger/Sources/Config.plist` are gitignored; tests and docs use
  synthetic fixtures only; no real revenue/cost/rate figures in committed files.
- **Spec §1:** UI language Korean-first. Two-user system; no self-signup
  (`[auth] enable_signup = false` posture pinned by `db/tests/test_auth_posture.py`).
- **Spec §9:** "Writes only through RPCs stamping entered_by/entered_at/source."
  Entry forms expose ONLY human-keyed fields; derived figures are read-only live
  previews from Postgres views. Validation partitioned: universal CHECKs/FKs
  (all rows) vs go-forward RPC validations (hard-fail `source='form'`, warn
  `source='excel_import'`).
- **Spec §4.1:** corrections are new revisions superseding the current head;
  nothing overwritten; "latest" = head of the `supersedes_id` chain; NO
  unique(channel, datetime) constraint — near-duplicates warn, never block.
- **Spec §10:** entry paths have zero AI dependency; server-side
  single-transaction writes; result entry never blocked by downstream machinery.
- **Trust fences (spec §5):** append-only `trust.*`; derived metrics only as
  tested views; a green banner is not proof — cite executed test runs
  (`scripts/check_no_ceremony.py` enforces detectable cases).
- **Truth docs:** if a change makes ARCHITECTURE.md / OPERATIONS.md /
  docs/MANUAL.md stale, fix them in the same change. DECISIONS.md is
  append-only (new ADR entries only). MANUAL is Korean, plain-text status
  markers (`[사용 가능]`, `[개발 중]`, `[예정]`, `[소유자 확정 전]`), no emoji.
- **Commits:** one commit per task, staged by explicit path (never `git add -A`),
  conventional-commit messages.

---

## Codex Operating Protocol (read once per session, follow always)

**Session bootstrap (R-START):**
- [ ] `cd /Users/hyungkoookkim/evidence-ledger`
- [ ] `.venv/bin/python scripts/ci_smoke.py` → must print `OK`. If it fails, a
      truth doc or the tree is broken — fix that first.
- [ ] `env -u GIT_INDEX_FILE git log --oneline -10` and read
      `.superpowers/sdd/progress.md` tail — reconcile with this plan's checkboxes.
- [ ] Check `coordination/presence/*.md` (non-tombstone entries = active writer;
      coordinate via `.superpowers/sdd/progress.md` before touching shared files)
      and `coordination/locks/` (claim via `coordination/bin/claim-lock` when
      editing files another lane owns).

**Git discipline:**
- Prefix ALL git commands with `env -u GIT_INDEX_FILE ` (a leaked
  GIT_INDEX_FILE from the 4-seat era mimics index corruption — it is not; see
  docs/protocol/claude/core.md "Git-tooling sharp edges").
- Topic branch per stage off `main` (convention: `p2-entry-forms`, `p3-catalog`,
  …); PR to main; owner merges. **No push before GO** — push only after the
  task-stage verification verdict (below) is recorded in `.superpowers/sdd/`.
- NEVER run `codex exec review --base main --ephemeral` or any cloud review —
  blocked twice as private-repo exfiltration. Local `--sandbox read-only`
  sessions only.

**Implementation tier (R-OPUS-IMPL equivalent):** implementation/fix sessions
run on Codex's top model + effort tier (repo precedent: gpt-5.5, xhigh).
Lighter tiers only for reader/review passes.

**Independent verification (R-CODEX-VERIFY, inverted for Codex-as-implementer):**
the implementing session's own report is never the verdict. For every task-stage
GO (and any trust-fence / money-math / auth-posture change):
1. Run the full relevant suites yourself and paste outputs into the sdd note
   (R-EVIDENCE: cite command + output, or don't claim).
2. Launch a FRESH `codex exec --sandbox read-only < /dev/null` session that
   re-derives the verdict from the actual diff + its own test run (fresh
   context = the independence). Record both verdicts in
   `.superpowers/sdd/<topic>-<date>.md`. After any backgrounded run:
   `pgrep -fl "codex exec"` → must be empty (zombie discipline; the
   Codex-for-Chrome daemon is unrelated).
3. When a Claude seat is available, a Claude-side review is a welcome third
   lane, not a substitute for (2).

**Owner gates:** tasks marked **[OWNER GATE]** are STOP points. Print the
question set (batched — don't drip), wait for the owner's terminal answer,
record the ruling verbatim in `.superpowers/sdd/progress.md` (and as an ADR in
DECISIONS.md when it sets business/architecture policy) before proceeding.

**Verification commands** (what "suites green" means):
- `scripts/db_test.sh` (db/tests; needs live stack: `supabase start`, Docker up
  via `open -a Docker`) — baseline 56 passed.
- `scripts/import_test.sh` (import/tests) — baseline 109 passed.
- `.venv/bin/python -m pytest tests/unit -q` — baseline 49 passed.
- `SIM_DEVICE="iPhone 17 Pro" scripts/ci_local.sh` — full local harness incl.
  iOS XCTest (baseline 7 passed).
- Baselines are as of 1f1b7c2 and will grow; never shrink without an ADR.

---

## Stage 0 — loose ends (do these before Phase 2 work)

### Task 0.1: Publish the acceptance-record docs commit **[OWNER GATE]**

Local `main` carries `987ce61` ("docs(handoff): T14 closed end-to-end …"),
1 commit ahead of `origin/main` (1f1b7c2). It records the owner's T16
acceptance. Direct main pushes are permission-gated.

- [ ] **Step 1:** `env -u GIT_INDEX_FILE git log origin/main..main --oneline` —
      expect exactly `987ce61`. If more commits appear, stop and reconcile first.
- [ ] **Step 2:** Ask the owner to run `git push origin main` (or to explicitly
      authorize the session to push). Record the outcome in progress.md.

### Task 0.2: Land PR #9 (docs-only) **[OWNER GATE]**

PR #9 (`claude/quizzical-babbage-1f2f51`): redirects three dangling
`docs/REMEDIATION-INVENTORY.md` pointers in `.claude/agents/lane-v-verifier.md`
and `.claude/skills/create-regression-pin/SKILL.md` to the session handoff.

- [ ] **Step 1:** `gh pr view 9 --json state,mergeable,files` — confirm still
      OPEN and docs-only (2 files).
- [ ] **Step 2:** `gh pr checks 9` — if CI green, present to owner for merge;
      if stale/conflicting, rebase on a fresh branch, re-verify with
      `.venv/bin/python scripts/ci_smoke.py`, push after GO.
- [ ] **Step 3:** Owner merges. Do not edit those two `.claude/` files while it
      is open.

### Task 0.3: Land PR #10 (checklist-coverage guard) — adoption protocol

PR #10 (`claude/eloquent-swartz-4fd8c6`, worktree
`.claude/worktrees/eloquent-swartz-4fd8c6`) is OPEN + CONFLICTING: origin/main
advanced 8 commits under it (ADR-004/005/006). Its own ledger
(`.superpowers/sdd/checklist-coverage-guard-2026-07-07.md`) records a GO for
the pre-conflict content and identifies the SEMANTIC merge hazard: ADR-006
seam 1 whitelist-gates `company_raw` (`_is_channel_spelling`,
import/load_agency.py), while the guard's `agency_entity_pairs` yields
`company_raw` unconditionally — a naive merge false-aborts on memo strings the
loader never writes.

- [ ] **Step 1:** Check whether the originating session already resolved it:
      `gh pr view 10 --json mergeable,commits` + `git -C
      .claude/worktrees/eloquent-swartz-4fd8c6 log --oneline -5` (read-only).
      If mergeable/CI-green → present to owner for merge and skip to Step 5.
- [ ] **Step 2 (adopt only if the session is dead — no worktree commits newer
      than 2026-07-08 and owner confirms):** in the worktree branch, merge
      origin/main and resolve with the recorded requirement: the guard's
      entity-pair generator must adopt the seam-1 whitelist rule
      (company_raw only when `_is_channel_spelling(...)`) and the seam-4
      placeholder rule (skip `_is_product_placeholder(...)` products), and
      `_ensure_entities` must still consume the same generator (no-drift
      property). Keep the guard BEFORE `psycopg.connect` in both lanes.
- [ ] **Step 3:** Add a seam-1 unit pin in
      `import/tests/test_checklist_coverage_unit.py`: a synthetic row with a
      memo `company_raw` (e.g. `"NS 불가"`) must NOT appear in the guard's
      uncovered set even when absent from the checklist.
- [ ] **Step 4:** Run `scripts/import_test.sh` (expect prior 105-guard-suite +
      seams suites all green) + `.venv/bin/python scripts/ci_smoke.py`; fresh
      read-only Codex verification of the merge resolution (trust-fence code);
      record verdict; push after GO.
- [ ] **Step 5:** Owner merges PR #10. Phase 2 doc tasks touch MANUAL.md /
      ARCHITECTURE.md / OPERATIONS.md — landing this first avoids conflicts.

### Task 0.4: Batched owner adjudications **[OWNER GATE — one sitting]**

Present ALL of these together (T14-agenda style; record each ruling as an ADR
if it sets policy, and update MANUAL's `[소유자 확정 전]` markers in the same
change):

- [ ] **(a) 정액 수수료 P&L 처리** (MANUAL.md:213): how fixed_fee enters
      수수료 수익/영업이익. Blocks: Phase 2 live-preview display for 정액 slots
      and per-model rate bounds for 정액; Phase 3 P&L views.
- [ ] **(b) B.E.P 기준** — 순주문 vs 총주문 (MANUAL.md:217). Blocks: Phase 3
      B.E.P view semantics; Phase 2 preview may keep showing it only as
      unconfirmed hypothesis until ruled.
- [ ] **(c) 비용 월 (방영월 vs 지급월)** for cross-month PPL (MANUAL.md:221).
      Inputs already evidence-bound: 400 operating_profit diffs (evidence id 12)
      + cross-source readout (committed instrument
      `import/measure_cross_source_reconciliation.py`;
      `.superpowers/sdd/cross-source-reconciliation-instrument-output-2026-07-07.md`).
      Blocks: Phase 3 monthly P&L attribution + the readout's final adjudication.
- [ ] **(d) Rate bounds per commission model** (spec §9:302; deferred from the
      T14 agenda): give numeric bounds per model (정률/반특/완특/직매입/반반특/정액)
      or rule "generic `rate <= 1` suffices for Phase 2" — feeds Task 2.2.
- [ ] **(e) Reconciliation-diff adjudication** of the 400 internal
      operating_profit diffs (checkpoint 2; may force a formula migration +
      re-import — if so, that becomes a Stage-0 follow-up task using the
      documented delete-and-reload recovery, OPERATIONS.md §8).
- [ ] **(f) Known-limitation acknowledgment**: ppl_placements granularity
      (show, producer, air-month first-mention-wins — money-inert, recorded
      2026-07-07) and the deferred agency↔internal product-vocabulary mapping —
      accept as-is for Phase 2 or schedule.
- [ ] **(g) Phase 2 scope — PPL entry forms**: §13 row 2 acceptance names only
      "a real week's broadcasts"; §4.1 defines PPL entry surfaces
      (ppl_placements / ppl_payments / ppl_allocations with explicit versioned
      method, manual ⇒ 사유 필수). Rule: PPL entry ships in Phase 2 (add a
      Task 2.5b mirroring Task 2.5's TDD shape for the three PPL tables, method
      picker `equal_split | revenue_proportional | manual`+reason) or is
      deferred to Phase 3 alongside the dashboards that consume it.

Rulings (a)–(d) unblock specific steps below; none blocks *starting* Task 2.1.

---

## Phase 2 — System of record: entry forms, revisions, audit

**Spec acceptance (verbatim §13 row 2):** "A real week's broadcasts entered
in-app only; constraints exercised; audit trail visible." Value: "Excel retired
for new data."

**Verified current state (delta map, 2026-07-08):**
- BUILT: revision model (immutability triggers, supersedes chain,
  `correction_requires_reason`, one-root index, same-slot trigger,
  `biz.latest_results` head-of-chain view) — 20260702000300_biz_broadcasts.sql:24-87.
- BUILT: `biz.record_slot(p jsonb)` / `biz.record_result(p jsonb)` with tiered
  validation (hard-fail `source='form'`, warn `excel_import`) and
  `biz.resolve_channel/resolve_product` — 20260702000700_biz_rpcs.sql.
- MISSING: any client-callable write path — no SECURITY DEFINER, zero EXECUTE
  grants (pinned by db/tests/test_rls_grants.py:37-43), `entered_by` taken from
  client payload rather than auth identity.
- PARTIAL: go-forward validations — only `rate > 1`, `target_amount <= 0`,
  `net > gross` exist; missing per-model rate bounds, target_qty positivity,
  near-duplicate warning.
- MISSING: audit-trail view (revision chain who/when/why), all iOS entry UI
  (8 source files, zero `.rpc(` calls), RPC-path revision tests.

**File structure for Phase 2:**
- `supabase/migrations/20260708000100_entry_write_path.sql` — grants +
  SECURITY DEFINER + auth stamping (Task 2.1)
- `supabase/migrations/20260708000200_entry_validations.sql` — validation
  completion + near-duplicate warning (Task 2.2)
- `supabase/migrations/20260708000300_result_history_view.sql` — audit view
  (Task 2.3)
- `db/tests/test_entry_write_path.py`, extensions to `db/tests/test_rpcs.py`
- `ios/EvidenceLedger/Sources/Features/Entry/SlotEntryView.swift`,
  `ResultEntryView.swift`, `EntryValidation.swift`,
  `Sources/Services/EntryAPI.swift`; history section in the existing
  `Features/Broadcasts/BroadcastDetailView.swift`
- `ios/EvidenceLedger/Tests/EntryValidationTests.swift`, `EntryAPITests.swift`
- MANUAL/ARCHITECTURE/OPERATIONS updates ride the task that stales them.

### Task 2.1: Client write path — grants, SECURITY DEFINER, auth stamping

This deliberately flips a pinned fence (client cannot execute write RPCs →
client may execute exactly these two RPCs). That is the Phase 2 design intent
(spec §9), but it changes MANUAL promise 4 — update the docs and pins in the
same commit, and append **ADR-007** recording the posture change.

**Interfaces — Produces:** `biz.record_slot(p jsonb)` and
`biz.record_result(p jsonb)` callable by role `authenticated` via PostgREST
`POST /rest/v1/rpc/record_slot` (schema `biz`); both stamp
`entered_by := coalesce(auth.jwt()->>'email', auth.uid()::text)` server-side,
ignoring any client-supplied `entered_by`; `source` forced to `'form'` for
authenticated callers (import lane keeps passing `excel_import` via the
service-role DSN which bypasses PostgREST).

- [x] **Step 1: Write the failing db tests** in
      `db/tests/test_entry_write_path.py` (mirror the conftest/auth helpers
      used by `db/tests/test_rls_grants.py` for an authenticated PostgREST
      client):

```python
def test_authenticated_can_execute_entry_rpcs(authed_client):
    r = authed_client.post("/rest/v1/rpc/record_slot", json={"p": {
        "broadcast_date": "2026-08-03", "channel": "NS", "product": "테스트상품A",
        "commission_model": "정률", "sale_price": 10000, "commission_rate": 0.3,
        "target_amount": 1000000, "target_qty": 10, "source": "form",
    }}, headers={"Content-Profile": "biz"})
    assert r.status_code == 200, r.text

def test_entered_by_is_auth_identity_not_payload(authed_client, db_conn):
    authed_client.post("/rest/v1/rpc/record_slot", json={"p": {
        "broadcast_date": "2026-08-04", "channel": "NS", "product": "테스트상품A",
        "source": "form", "entered_by": "위조된입력자",
    }}, headers={"Content-Profile": "biz"})
    row = db_conn.execute(
        "SELECT entered_by FROM biz.broadcast_slots WHERE broadcast_date='2026-08-04'"
    ).fetchone()
    assert row[0] != "위조된입력자" and row[0]  # stamped from JWT, not payload

def test_authenticated_cannot_execute_resolvers_or_tables_still(authed_client):
    r = authed_client.post("/rest/v1/rpc/resolve_channel",
                           json={"p_code": "NS"},
                           headers={"Content-Profile": "biz"})
    assert r.status_code in (401, 403, 404)   # resolvers stay unexposed
```

- [x] **Step 2:** `scripts/db_test.sh` → the three new tests FAIL (403 on rpc;
      capture output).
- [x] **Step 3: Migration** `supabase/migrations/20260708000100_entry_write_path.sql`:

```sql
-- ADR-007: Phase 2 client write path — exactly two RPCs, auth-stamped.
create or replace function biz._entry_identity() returns text
language sql stable as $$
  select coalesce(nullif(auth.jwt()->>'email',''), auth.uid()::text)
$$;

-- Recreate record_slot/record_result as SECURITY DEFINER with:
--   set search_path = biz, trust, pg_temp
--   perform-side changes ONLY:
--     v_entered_by := coalesce(biz._entry_identity(), p->>'entered_by');
--     if auth.uid() is not null then p_source := 'form'; end if;
-- (body otherwise verbatim from 20260702000700_biz_rpcs.sql — copy, don't drift)
grant execute on function biz.record_slot(jsonb)   to authenticated;
grant execute on function biz.record_result(jsonb) to authenticated;
-- resolvers deliberately NOT granted; tables stay SELECT-only.
```

  Write the full function bodies in the migration (copy from
  `20260702000700_biz_rpcs.sql:26-94`, apply only the two changes above). Do
  NOT edit the old migration file — recreate the functions in the new one.
- [x] **Step 4:** Update the flipped pins in `db/tests/test_rls_grants.py`:
      `test_authenticated_cannot_execute_write_rpcs` becomes
      `test_authenticated_can_execute_only_entry_rpcs` — asserts record_slot /
      record_result succeed AND any other function (resolve_channel,
      resolve_product) still fails; direct table INSERT still fails.
- [x] **Step 5:** `supabase migration up` then `scripts/db_test.sh` → all green
      (baseline 56 + 3 new, minus/plus renames). Paste output.
- [x] **Step 6:** Same-commit docs: MANUAL.md promise 4 ("앱은 … 읽기만" →
      "쓰기는 서명 RPC 두 개만, 입력자는 서버가 로그인 계정으로 기록"),
      ARCHITECTURE.md write-surface section, DECISIONS.md **ADR-007** (append).
- [x] **Step 7:** `.venv/bin/python scripts/ci_smoke.py` → OK. Commit:
      `feat(db): ADR-007 Phase-2 client write path — entry RPC grants + auth stamping`
- [ ] **Step 8:** Fresh read-only Codex verification (auth-posture change =
      important verification): re-derive grants/stamping/fence-pins from the
      diff; record verdict in `.superpowers/sdd/`; only then push the branch.

### Task 2.2: Complete the go-forward validation layer + near-duplicate warning

**Consumes:** Task 0.4(d) ruling (per-model rate bounds).
**Produces:** `biz.record_slot` returns `warnings` including
`"근접 중복: 같은 채널·같은 날짜에 기존 편성 N건"`; hard-fails (source='form')
on target_qty <= 0, per-model rate-bound violations (per the (d) ruling).

- [x] **Step 1: Failing tests** appended to `db/tests/test_rpcs.py`:

```python
def test_form_rejects_nonpositive_target_qty(db_conn):
    with pytest.raises(Exception, match="입력 검증 실패"):
        call_record_slot(db_conn, {**VALID_FORM_SLOT, "target_qty": 0})

def test_near_duplicate_slot_warns_never_blocks(db_conn):
    call_record_slot(db_conn, VALID_FORM_SLOT)
    out = call_record_slot(db_conn, VALID_FORM_SLOT)  # same channel+date
    assert any("근접 중복" in w for w in out["warnings"])
    assert out["id"]  # inserted anyway (spec §4.1 C-15: warn, never block)

def test_excel_import_source_only_warns_on_target_qty(db_conn):
    out = call_record_slot(db_conn, {**VALID_FORM_SLOT,
                                     "target_qty": 0, "source": "excel_import"})
    assert out["id"] and any("target_qty" in w for w in out["warnings"])
```

  (`call_record_slot` / `VALID_FORM_SLOT` = the file's existing helpers; keep
  synthetic values.)
- [x] **Step 2:** Run → FAIL. **Step 3:** Migration
      `20260708000200_entry_validations.sql` recreating `record_slot` with the
      added checks in the existing warning-accumulator pattern
      (biz_rpcs.sql:42-51): `target_qty <= 0` → warning; near-duplicate
      `select count(*) from biz.broadcast_slots where channel_id = v_channel
      and broadcast_date = (p->>'broadcast_date')::date` > 0 → warning that is
      **excluded from the hard-fail set** (a warn-only class; implement as a
      second array `v_notices` returned in `warnings` but not raising);
      per-model rate bounds exactly as ruled in 0.4(d) (if ruling = "generic
      suffices", record that in the migration comment and skip bounds).
- [x] **Step 4:** `scripts/db_test.sh` green; `ci_smoke.py` OK; import suite
      `scripts/import_test.sh` green (the import lane calls the same RPCs —
      Rule #13: confirm excel_import rows still warn-not-fail). Commit:
      `feat(db): complete Phase-2 go-forward validations + near-duplicate notice`
- [ ] **Step 5:** Read-only Codex verification (money-path validation change);
      record; push after GO.

### Task 2.3: Audit-trail view `biz.result_history`

**Produces:** `biz.result_history` — one row per revision per slot:
`slot_id, revision_id, revision_no (1=root ascending), stage, gross_orders,
net_orders, gross_amount, net_amount, entered_by, entered_at, source, reason,
superseded_by_id, is_head boolean`. SELECT granted to `authenticated`.

- [ ] **Step 1: Failing test** `db/tests/test_result_history.py`:

```python
def test_result_history_orders_revisions_and_marks_head(db_conn):
    slot = insert_slot(db_conn)                       # existing helper
    r1 = insert_result(db_conn, slot, stage="provisional")
    r2 = insert_result(db_conn, slot, stage="settled",
                       supersedes=r1, reason="정산 반영")
    rows = db_conn.execute(
        "SELECT revision_no, is_head, reason FROM biz.result_history "
        "WHERE slot_id=%s ORDER BY revision_no", (slot,)).fetchall()
    assert [r[0] for r in rows] == [1, 2]
    assert rows[0][1] is False and rows[1][1] is True
    assert rows[1][2] == "정산 반영"

def test_result_history_readable_by_authenticated(authed_client):
    r = authed_client.get("/rest/v1/result_history?limit=1",
                          headers={"Accept-Profile": "biz"})
    assert r.status_code == 200
```

- [ ] **Step 2:** FAIL. **Step 3:** Migration
      `20260708000300_result_history_view.sql` (R-SCOPE: mirror the view
      grants in 20260702000800_rls_grants.sql — read-only posture, no new
      write surface):

```sql
create or replace view biz.result_history as
with recursive chain as (
  select r.*, 1 as revision_no
  from biz.broadcast_results r
  where r.supersedes_id is null
  union all
  select r.*, c.revision_no + 1
  from biz.broadcast_results r
  join chain c on r.supersedes_id = c.id
)
select
  c.slot_id,
  c.id                       as revision_id,
  c.revision_no,
  c.stage,
  c.gross_orders, c.net_orders, c.gross_amount, c.net_amount,
  c.entered_by, c.entered_at, c.source, c.reason,
  nxt.id                     as superseded_by_id,
  (nxt.id is null)           as is_head
from chain c
left join biz.broadcast_results nxt on nxt.supersedes_id = c.id;

grant select on biz.result_history to authenticated;
```
- [ ] **Step 4:** db suite green; ci_smoke OK. Commit:
      `feat(db): result_history audit view — per-slot revision chain (Phase 2)`

### Task 2.4: iOS slot entry form (계획)

**Consumes:** Task 2.1 RPC surface. **Produces:**
`EntryAPI.recordSlot(_:) async throws -> RecordOutcome` where
`struct RecordOutcome: Decodable { let id: Int64; let warnings: [String] }`;
`SlotEntryView` reachable from `BroadcastListView` toolbar `+` button.

- [ ] **Step 1: Failing unit tests** `ios/EvidenceLedger/Tests/EntryAPITests.swift`
      + `EntryValidationTests.swift`:

```swift
func testRecordOutcomeDecodesRpcJson() throws {
    let json = #"{"id": 7, "warnings": ["근접 중복: 같은 채널·같은 날짜에 기존 편성 1건"]}"#
    let out = try JSONDecoder.postgrest.decode(RecordOutcome.self,
                                               from: Data(json.utf8))
    XCTAssertEqual(out.id, 7); XCTAssertEqual(out.warnings.count, 1)
}
func testClientMirrorRejectsRateAboveOne() {
    XCTAssertFalse(EntryValidation.slotFieldsValid(commissionRate: 1.2,
                                                   targetQty: 10))
}
func testClientMirrorRejectsNonpositiveTargetQty() {
    XCTAssertFalse(EntryValidation.slotFieldsValid(commissionRate: 0.3,
                                                   targetQty: 0))
}
```

- [ ] **Step 2:** `SIM_DEVICE="iPhone 17 Pro" scripts/ci_local.sh` → new tests
      FAIL (types missing). **Step 3:** Implement:
      `Sources/Services/EntryAPI.swift` —
      `try await Supa.client.schema("biz").rpc("record_slot", params: ["p": payload]).execute().data`
      decoded via the existing `JSONDecoder.postgrest`;
      `Sources/Features/Entry/EntryValidation.swift` — pure functions mirroring
      the two server layers (spec §9 "Swift mirrors both layers", UX-only);
      `Sources/Features/Entry/SlotEntryView.swift` — `Form` with Korean
      sections mirroring LoginView conventions (busy state, inline red error
      text, Korean error prefix "저장 실패: "), fields = human-keyed columns
      only (날짜/채널/상품 pickers fed by SELECTs on biz.channels/biz.products,
      수수료 모델 Picker of the 6-value enum + `미정` for NULL, 판매가/수수료율/
      벤더수수료율/세트비/정액비/목표금액/목표수량/담당자), server `warnings`
      rendered as a yellow notice list (never blocking), derived-figure
      preview = read-only refetch of `biz.slot_pnl` for the new id after save.
      정액-model preview: show `[소유자 확정 전]` per 0.4(a) until ruled.
- [ ] **Step 4:** ci_local green (7 baseline + new). **Step 5:** Commit
      `feat(ios): slot entry form (계획) — RPC write, mirrored validation, live preview`.

### Task 2.5: iOS result entry, settle, and correction flows

**Produces:** from `BroadcastDetailView`: "결과 입력" (root revision,
provisional), "정산 입력" (settled), "수정" (supersede current head — reason
field REQUIRED, matching `correction_requires_reason`); all through
`EntryAPI.recordResult(_:)` with `supersedes_id` = head id read from the
already-fetched `latest_results`-backed row.

- [ ] **Step 1: Failing tests:** decoding/validation as in 2.4 plus:

```swift
func testCorrectionPayloadRequiresReason() {
    XCTAssertFalse(EntryValidation.correctionValid(reason: ""))
    XCTAssertTrue(EntryValidation.correctionValid(reason: "전산 오류 정정"))
}
```

      and a db-side RPC-path revision test (closes the delta-map gap) in
      `db/tests/test_rpcs.py`:

```python
def test_record_result_supersede_via_rpc_moves_head(db_conn):
    slot = insert_slot(db_conn)
    r1 = call_record_result(db_conn, {"slot_id": slot, "stage": "provisional",
                                      "gross_amount": 1000, "source": "form"})
    r2 = call_record_result(db_conn, {"slot_id": slot, "stage": "settled",
                                      "gross_amount": 900, "source": "form",
                                      "supersedes_id": r1["id"],
                                      "reason": "정산 확정"})
    head = db_conn.execute("SELECT id FROM biz.latest_results WHERE slot_id=%s",
                           (slot,)).fetchone()[0]
    assert head == r2["id"]
```

- [ ] **Step 2:** FAIL → **Step 3:** implement `ResultEntryView` (one view,
      three modes: root/settle/correct; correct mode pre-fills current head
      values and requires 사유). **Step 4:** all suites green. **Step 5:**
      Commit `feat(ios+db): result entry / settle / correction flows (Phase 2)`.

### Task 2.6: Audit trail visible in-app

- [ ] **Step 1:** Failing decode test for `ResultHistoryRow` (mirror
      `SlotPnl` decoding test style; fields of `biz.result_history`).
- [ ] **Step 2:** Implement history section at the bottom of
      `BroadcastDetailView`: fetch
      `.from("result_history").select().eq("slot_id", …).order("revision_no")`,
      render 순번/단계/입력자/입력시각/사유 rows, head marked "현재".
- [ ] **Step 3:** ci_local green. Commit
      `feat(ios): revision audit trail on detail screen (Phase 2 acceptance #3)`.
- [ ] **Step 4:** MANUAL.md: flip `데이터 입력 화면` `[예정]` → `[사용 가능]`
      with a §-section documenting the three flows + the audit trail (same
      commit or a `docs:` commit immediately after).

### Task 2.7: Phase 2 acceptance run **[OWNER GATE]**

- [ ] **Step 1:** Full harness green: `scripts/db_test.sh`,
      `scripts/import_test.sh`, `pytest tests/unit -q`,
      `SIM_DEVICE="iPhone 17 Pro" scripts/ci_local.sh` — paste all outputs into
      `.superpowers/sdd/p2-acceptance-<date>.md`.
- [ ] **Step 2:** Fresh read-only Codex whole-branch review of `p2-entry-forms`
      (diff vs main) — verdict recorded; push; PR; owner merges after GO.
- [ ] **Step 3 (owner, on device/simulator):** enter one real week's broadcasts
      in-app only; exercise constraints (a deliberate rate>1 rejection, a
      near-duplicate warning, a correction with 사유); view the audit trail.
      Owner declares "Excel retired for new data" → record in progress.md +
      HANDOFF; MANUAL status markers updated. **Phase 2 complete.**

---

## Phases 3–6 — campaign map (plan-per-phase, owner-gated)

At each boundary: **first task = author
`docs/superpowers/plans/<date>-phase<N>-<name>.md`** at the same granularity as
the Phase 2 section above (exact files, failing tests first, code in steps,
verification + Codex gates), from the spec sections listed; owner approves the
plan before execution. Do not start a phase while the prior phase's acceptance
is unrecorded.

### Phase 3 — Evidence ledger + query catalog + deterministic dashboards
- **Spec:** §4.2 (query_catalog, evidence-per-execution, executor-role
  mechanics `catalog_executor` + `SET LOCAL ROLE ai_readonly`, external
  anchoring via nightly Edge Function → private GitHub), §9 dashboards, §11
  items 1/2/4 (role write-probe, hash-chain check, catalog golden tests).
- **Acceptance (verbatim §13):** "~15–25 core queries with golden tests; every
  tile drills to evidence; chain + anchor live."
- **Consumes:** 0.4(b)(c)(e) rulings (B.E.P, 비용 월, diff adjudication) — the
  dashboard formulas must encode them.
- **Known constraints:** PostgREST `max_rows=1000` (pagination), `ai_readonly`
  role posture pinned in rls tests, evidence kind CHECK must gain catalog kinds
  by migration (trust_evidence.sql:4-5).

### Phase 4 — Grounded chat
- **Spec:** §6 (chat flow, buffering until verified, 해석/사실 tagging), §5.3,
  §10 degraded modes, §11 items 3/5 (golden Q&A, verifier corpus). Claude API
  key handling: server-side only (Edge Function), never in the iOS bundle
  (R-DATA discipline extends to keys).
- **Acceptance:** "Verifier corpus green; golden Q&A green; refusal+gap logging
  working."

### Phase 5 — Prediction ledger + learning loop + 지능 리포트
- **Spec:** §4.3, §7 (prediction gate), §8 (lessons pipeline), §11 item 7
  (prediction-gate test), C-8/C-9/C-10 responses (queued grading, adherence
  segmentation, minimum-n).
- **Acceptance:** "Prediction-gate test green; resolution card at entry;
  settled re-scoring demonstrated; one lessons draft→ratify→inject cycle
  completed; 지능 리포트 renders calibration with n."

### Phase 6 — Hardening + distribution
- **Spec:** §11 all seven non-negotiables enforced in CI, §12 (ops, quarterly
  TestFlight rebuild ritual or App Store unlisted per §15, cost/PITR posture),
  proof-bundle export.
- **Acceptance:** "CI non-negotiables enforced; proof-bundle export; TestFlight
  installed on both phones."
- **Definition of DONE for the whole runway:** Phase 6 acceptance recorded by
  the owner + MANUAL carries no `[예정]`/`[개발 중]` markers for shipped scope +
  `scripts/check_placeholders.py` allowlist still empty (only the test fixture)
  + all §15 deferred items either shipped or re-affirmed as deferred by the
  owner in a dated DECISIONS.md entry.

---

## Standing risk register (carry into every phase plan)

1. `cmap.get(key, raw)` silent-fallback class: closed for both import lanes by
   PR #10's guard once merged — keep the guard green in CI; never bypass it.
2. `data/merges.csv` embedded-LF field: never edit checklists with
   line-ending-normalizing tools; python csv/byte edits + coverage re-scan only.
3. Backgrounded `codex exec` needs `< /dev/null`; verify process exit.
4. Re-run guard keys on exact workbook sha — re-saving a workbook in Excel
   changes the sha; scope-overlap agency re-runs are blocked (delete-and-reload
   recovery is documented in OPERATIONS.md §8 and is owner-gated).
5. Two sessions in one tree: presence files + claim-lock before shared-file
   edits; prefer worktrees.
