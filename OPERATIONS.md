# OPERATIONS.md — evidence-ledger (증거원장)

> Run, configure, and troubleshoot the program.
> For *what* the program does and *why* it is shaped this way, see
> [ARCHITECTURE.md](ARCHITECTURE.md) and [DECISIONS.md](DECISIONS.md).

---

## §1 Prerequisites

- OS: macOS (the verified dev machine; Docker Desktop is macOS-hosted). CI runs the four Python lanes on ubuntu-latest (`.github/workflows/ci.yml:45`).
- Runtime: Python >= 3.11 (`pyproject.toml:9` — tomllib floor; no 3.12+ features in the tree).
- Docker Desktop — hard requirement for `supabase start` (`README.md:40`). Verified this session: `docker --version` → `Docker version 29.6.1`.
- supabase CLI **2.109.0** — the version the stack was verified against and the CI pin (`.github/workflows/ci.yml:159`). Verified this session: `supabase --version` → `2.109.0`. Keep local and CI on the same pin.
- codex CLI — repo verification convention: independent read-only cross-checks at verification decision points.

One-time macOS install (from the quickstart, `README.md:39-43`):

```bash
brew install supabase/tap/supabase && brew install --cask docker
```

### Retained iOS source (unsupported archive)

`ios/EvidenceLedger/` remains in the repository as historical reference code.
It has no supported setup, configuration, execution, troubleshooting, test,
CI, beta, release, or compatibility workflow. Do not use this runbook to build
or operate it.

### Windows owner center — local implementation

The approved PPL client pivot is an internet-required Windows PWA backed by
managed Supabase. The `web/` directory contains the locally verified one-user
owner center and product-first decision workspace: exact dependencies and
lockfile, strict RPC adapters, one persistent auth session, actor-scoped
recovery, one Korean shell with `필요 정보`, `판매 판단`, and `근거·이력` as
its three primary destinations, all ten owner fields on one page, and an
answer-first 상품 → 홈쇼핑 → PPL/no-PPL recommendation. It also contains explicit
review/activation confirmation, history/restore, an installable static-only
shell, Vitest coverage, and a loopback-only Playwright harness. Use Node.js
22.12 or newer (the exact development line is pinned in `web/.nvmrc`):

Primary owner-settings status, history headings, and restore actions use
business copy without database IDs. Troubleshooting IDs are available only by
opening each closed `기술 정보` disclosure; restore commands still use the
selected activation ID internally.

```bash
cd web
test -d node_modules
npm run test
npm run typecheck
npm run build:ci
npm run test:e2e
```

The unified-UI cumulative run reports 28 Vitest files / 304 tests, TypeScript
PASS, `build:ci` with 106 transformed modules and a 9-file distribution check,
17 Playwright tests on temporary loopback 4174, a synthetic-public production
build with the same 106-module / 9-file summary, and project smoke `OK`. The
production check uses synthetic public configuration in an isolated worktree;
it does not read or copy the teaching checkout's ignored local configuration.

The owner center, product-first decision workspace, installability assets, and
static-only offline shell are complete local slices, not product availability.
Managed hosting and physical Edge installation remain later work. Offline
business operation, authenticated-response caching, business DTO/draft
persistence, and command-body persistence remain prohibited.

Even after local web tests pass, do not choose a host, deploy, alter managed
Supabase Auth/redirect settings, provision managed users, or claim a physical
Windows/Edge install. Those are a separate owner-authorized activation task.

#### Task 6 local acceptance profile

The accepted local profile is `PPL_GATE_D=manual_only`. It uses fresh
test-owned scratch databases on `127.0.0.1:54322`, a temporarily authorized
local Auth/Kong endpoint on `127.0.0.1:54321`, the preserved lockfile-resolved
`web/node_modules`, installed Chromium, and synthetic fixtures only. It does not
run a seed, mutate the default database, acquire a dependency/browser, or read a
private workbook.

The producing commands report: public-RPC E2E `2 passed`; complete DB `508
passed`; import `157 passed, 1 skipped` with the sole skip `Gate D manual_only:
Task 4 SKIPPED-NOT-APPLICABLE`; unit and `--runxfail` `120 passed` each; web
unit `304 passed`; dynamic DB-to-web acceptance `5 passed`; Playwright `17
passed`; explicit RLS/grant/API/write/evaluation selection `204 passed`; and
project smoke `OK`. The ignored comparison artifact is supplied only to the
dedicated acceptance config:

```bash
PPL_GATE_D=manual_only \
  /Users/hyungkoookkim/evidence-ledger/.venv/bin/python -m pytest import/tests -q
cd web
PPL_E2E_INPUT=/absolute/ignored/acceptance-UUID/e2e-comparison.json \
  ./node_modules/.bin/vitest run --config vitest.acceptance.config.ts
npm run test:all
```

`vitest.acceptance.config.ts` sets the dedicated acceptance marker. Without
that config, the default unit collection proves it does not read the dynamic
artifact; with that config, a missing, relative, symlink-escaped, or malformed
artifact fails closed. A green local profile still grants no deployment,
managed-user provisioning, policy activation, or physical installation.

---

## §2 Installation

```bash
# 1. Clone and enter the repo
git clone https://github.com/hkk009008-svg/evidence-ledger.git
cd evidence-ledger

# 2. Create the project virtual environment (repo-root .venv is what the
#    harness scripts expect — see §5 worktree caveat)
python3 -m venv .venv

# 3. Install dependencies
#    import/requirements.txt = pytest, psycopg[binary], openpyxl (pipeline + db tests)
#    requirements-dev.txt    = pytest>=8.0 (governance-gate test runner)
.venv/bin/pip install -r import/requirements.txt -r requirements-dev.txt

# 4. Start the local Supabase stack (Docker must be running)
supabase start

# 5. Legacy two-account synthetic/development compatibility only
#    (not the selected one-user product setup; DOCUMENT-ONLY here)
scripts/seed_users.sh PASSWORD1 PASSWORD2

```

Notes on step 5 (`scripts/seed_users.sh` — documented, deliberately NOT run while the
stack is shared infra: it mutates the default database's `auth.users` and
`app.members`):

- Usage: `scripts/seed_users.sh` takes exactly two non-empty positional password
  arguments (`scripts/seed_users.sh:3-10`). Passwords are supplied at invocation;
  no password is committed or printed.
- The script is local-only by construction: the API and Postgres URLs plus the two
  fixed local email addresses are constants (`scripts/seed_users.sh:13-18`). Never
  adapt or run it against a remote project.
- It reads the local service-role key from `supabase status --output json`
  (`scripts/seed_users.sh:28-38`), follows full Admin API pages for each fixed
  account, and creates only an absent account (`scripts/seed_users.sh:94-172`).
  Existing accounts are reused; a concurrent create collision is resolved by
  re-listing server state, so reruns and concurrent invocations converge.
- Both curl calls start with `--disable --noproxy '*'`, and service-role headers
  are read from a private file rather than exposed in curl's argument vector
  (`scripts/seed_users.sh:101-104`, `:152-160`). Admin API UUIDs are canonicalized
  and held only in shell variables; response and header files are mode 0600 under
  a private temporary directory and are removed on exit
  (`scripts/seed_users.sh:6`, `:20-25`, `:36-91`, `:175-180`).
- One local Postgres transaction upserts those exact UUIDs as the two active
  `owner` rows and verifies the active-owner count (`scripts/seed_users.sh:182-211`).
  The only success output is `local owners ready: 2` (`scripts/seed_users.sh:213`);
  it never prints a UUID, password, or service-role key.

Production membership is different: an owner supplies the production auth UUIDs
and provisions `app.members` out of band through the controlled database channel.
No production email, UUID, credential, or other production identifier is committed.

The selected deployment has one operational user, one owner account, one
persistent authenticated session, one laptop, and one program. Two people may
share that laptop and operating process; the product does not model them as two
accounts, sessions, approvals, or personas.
The two-account seed command above remains a legacy local-development
compatibility path for the public v1 activation/ruling procedures and synthetic
tests; it is not the selected production operating model. The private
`owner-settings-api-v1` and local Korean owner center now exist, but no real
owner value, installed PWA, managed deployment, or runtime activation is
created by local implementation or synthetic verification.

### One-user owner-settings workflow (local source only)

After a separately authorized deployment and one-owner provisioning, the one
authenticated owner session reads the server-owned `필요 정보` status. Each
field starts unanswered. `아직 모름` persists an explicit unknown state with
no value; `초안 저장` appends protected server-side draft revisions for the
changed fields in server order.
Saving never changes the current active policy.

A complete draft is reviewed before the separate `정책 활성화` confirmation.
Activation rechecks the reviewed digest, current active owner, and active-policy
head atomically and materializes the versioned `single_owner_v1` /
`manual_only` policy only when every guard passes. An incomplete replacement
draft leaves the current active version in use. History is immutable; restore
copies an older version into a new draft and never activates it directly.
Offline, logout, actor change, stale bindings, unavailable transport, and an
unresolved actor-scoped command journal fail closed and clear visible private
state before another mutation.

This describes implemented local behavior, not an executed owner action. No
real value, policy row, Gate-D ruling, activation, managed project change, or
Windows installation has been performed.

---

## §3 Running the Program

The operational program documented here is the import pipeline. It has two
lanes. Both are Python CLIs; run them from the repo root — the
signed import writes its report CSVs to the **relative** path `data/reports/`
(`import/run_import.py:364-371` internal lane, agency lane `:223-227`), so cwd matters.

### Internal workbook lane — `import/run_import.py`

Flags (argparse, `import/run_import.py:277-283`): exactly one of `--workbook`
(internal lane; `--year` int becomes required) or `--agency-workbook` (agency
lane; year is inferred from the snapshot sheets, `--year` is not used), plus
`--checklist` (required), `--entered-by` (required), `--db-name` (default
`postgres`), `--propose-only` (store_true). The DSN is hardcoded to the local
stack: `postgresql://postgres:postgres@127.0.0.1:54322/` + db-name.

```bash
# Pass 1 — propose-only: parse the workbook and write the merge checklist.
# No DB access at all on this path (import/run_import.py:296-299).
.venv/bin/python import/run_import.py \
  --workbook data/홈쇼핑분석.xlsx \
  --year 2026 \
  --checklist data/merges.csv \
  --entered-by owner1 \
  --propose-only
# prints: 체크리스트 작성 완료: … — decision 열을 채운 뒤 다시 실행하세요

# Proposal creation is exclusive: an existing path raises FileExistsError and
# preserves every byte. Choose a new path; there is no overwrite/force mode.
# The owner edits this one created file in place and fills every decision with
# MERGE or KEEP.

# Pass 2 — signed import: ONE transaction; any rejected row rolls back everything.
.venv/bin/python import/run_import.py \
  --workbook data/홈쇼핑분석.xlsx \
  --year 2026 \
  --checklist data/merges.csv \
  --entered-by owner1
# success prints: 완료: slots=… results=… warnings=… diffs=…
```

### Agency schedule lane — `--agency-workbook` (T14 item 6)

Same two-pass shape, second evidence source (루템/vendor placement agency's
편성 공유 workbook). Owner decisions are encoded in the loader
(`import/load_agency.py`; 만원→KRW, package→first-air-month, PS ≠ PS MAX,
source='agency_excel_import'):

```bash
# Pass 1 — propose-only (no DB writes)
.venv/bin/python import/run_import.py \
  --agency-workbook "data/TalkFile_루템 편성 공유.xlsx" \
  --checklist data/agency_merges.csv \
  --entered-by owner1 \
  --propose-only

# Pass 2 — signed load: ONE transaction; loud allocation-skips for schedule
# rows with no matching internal slot (forward-schedule semantics); scope-
# overlap re-runs are blocked.
.venv/bin/python import/run_import.py \
  --agency-workbook "data/TalkFile_루템 편성 공유.xlsx" \
  --checklist data/agency_merges.csv \
  --entered-by owner1
```

P&L never mixes the two lanes: agency allocations surface only as
reconciliation columns (ADR-002; `supabase/migrations/20260704001000_source_aware_ppl_views.sql`).

Behavior you must know before running pass 2:

- New internal rows and anomalies carry immutable workbook-bound references in
  the form `sha256:<full-64-hex>:방송스케줄!rN`. The parser computes that digest
  once, the importer reuses it, and reconciliation queries the exact complete
  emitted reference. Existing database rows are not rewritten or backfilled.
- An unsigned/undecided checklist row aborts before any DB work:
  `read_checklist` raises `ValueError` listing the undecided rows
  (`import/propose_merges.py:72-76`, called at `import/run_import.py:301`
  internal lane, `:122` agency lane).
- Re-run guard: an advisory lock + pre-check on `(workbook_sha256, year)` against
  existing `trust.evidence` `import_root` rows blocks a duplicate import with
  `재실행 차단: 동일 워크북이 이미 반영됨` (`import/run_import.py:322-333`). The
  agency lane's twin is lane-wide: keyed `(workbook_sha256, snapshot_scope)` plus
  a family-overlap block while agency-sourced rows are live (`:145-191`). Both
  guards key on exact file bytes — re-saving the workbook in Excel changes the
  sha and will NOT be caught. `--propose-only` never checks the guard.
- Reject = full rollback: any loader reject prints `거부된 행 발생 — 전체 롤백` and
  exits 1 inside the transaction (`import/run_import.py:348-351` internal lane,
  `:216-219` agency lane).
- Alias decisions fail closed before canonical entity materialization. Both
  loaders aggregate every existing alias that points at a different canonical
  identity; after each race-safe `ON CONFLICT DO NOTHING`, they re-read the
  authoritative target. A contradiction raises `AliasConflictError`, and the
  surrounding one transaction rolls back.
- A negative agency cost remains an exact signed `Decimal` plus a typed
  `negative_cost` anomaly, but non-proposal import prints
  `반영 차단(대행사 비용)` and exits 1 before checklist reading, DSN
  construction, or `psycopg.connect`. No refund or credit meaning is inferred.
- Dropped-row accounting is loud: a per-reason Korean warning is printed whenever
  the parser dropped rows (`import/run_import.py:387-392`); kept-row coercions
  for PPL amount annotations and derived-cell formula errors get separate loud
  lines (`:393-405`).
- Every internal-lane run writes 4 evidence rows (import_root, merge_checklist,
  import_report, reconciliation_report) and 2 CSVs under `data/reports/`
  (`import/run_import.py:339-381`); an agency run writes 3 (no
  reconciliation_report) and 1 CSV (`:196-241`) — see §8.

### Agency 편성공유 lane — `import/parse_agency_schedule.py` (propose-only, no DB)

```bash
.venv/bin/python import/parse_agency_schedule.py /path/to/편성공유.xlsx --out-dir data/agency-out
# prints: 완료 (propose-only): snapshots=… all_rows=… collapsed=… anomalies=… merges=…
```

CLI: positional `workbook` + required `--out-dir` (`import/parse_agency_schedule.py:655-659`);
writes `agency_merges.csv`, `agency_placements.csv`, `agency_anomalies.csv`
and prints the complete proposal summary (`import/parse_agency_schedule.py:672-690`).
The parser has no top-level DB dependency; the CLI lazily imports the canonical
ADR-006 proposal policy at :666-670. The signed agency load is `run_import.py`'s
`--agency-workbook` lane (above), landed as T14 item 6.

### Other entry points

- `import/measure_manual_example.py` — committed measurement instrument backing
  the docs/MANUAL.md §3.5 worked example; creates a scratch DB, imports the
  synthetic fixture, queries `biz.slot_pnl`, drops the scratch DB. Flag:
  `--db-name-prefix` (default `manual_measure`) (`import/measure_manual_example.py:53-55`).
  Needs the live stack.
- `import/profile_agency_workbook.py` — read-only JSON profiler of the agency
  workbook; positional `workbook` + `--out` (`import/profile_agency_workbook.py:234-236`).
  Its counts are looser than the real parser's — do not treat them as equal.

---

## §4 Configuration Reference

### `supabase/config.toml` (stack config — edits require a stack restart, see §7)

| Key | Value | Where | Why it matters |
|-----|-------|-------|----------------|
| `[api]` port | 54321 | `supabase/config.toml:10` | REST/GoTrue endpoint used by supported clients and the seed script |
| `[api]` schemas | includes `biz`, `trust`; excludes `app` | `supabase/config.toml:13` | Removing biz/trust breaks supported reads; exposing app would break the private membership boundary |
| `[api]` max_rows | 1000 | `supabase/config.toml:18` | Hard cap on EVERY PostgREST response — larger result sets silently truncate; clients must paginate |
| `[db]` port | 54322 | `supabase/config.toml:35` | Postgres; the hardcoded DSN in run_import and all test conftests |
| `[db]` major_version | 17 | `supabase/config.toml:42` | Must match any remote; pinned |
| `[auth]` enable_signup | **false** | `supabase/config.toml:176` | Blocks self-signup (GOTRUE_DISABLE_SIGNUP); it is an account-creation fence, not the database authorization fence |
| `[auth]` enable_anonymous_sign_ins | false | `supabase/config.toml:178` | No anonymous sessions |
| `[auth]` jwt_expiry | 3600 | `supabase/config.toml:165` | 1h tokens |
| `[auth]` enable_refresh_token_rotation | true | `supabase/config.toml:171` | Refresh tokens rotate |
| `[auth.email]` enable_signup | **true** | `supabase/config.toml:225` | **Load-bearing asymmetry — MUST stay true.** See below |
| `[auth.sms]` enable_signup | false | `supabase/config.toml:263` | No SMS signup |

**The dual enable_signup posture pin.** `[auth.email] enable_signup = true` looks
like a signup hole but is deliberate: the CLI maps this key to
`GOTRUE_EXTERNAL_EMAIL_ENABLED`, and `false` disables the ENTIRE email provider —
including password login for the two seeded users (HTTP 422
`email_provider_disabled`), not just signup (comment at
`supabase/config.toml:219-224`). Self-signup is blocked separately by the
top-level `[auth] enable_signup = false`. This pins the regression fixed in
commit 2a78ec4, where setting the email key false locked both users out. The
posture is regression-pinned twice: `db/tests/test_auth_posture.py:53`
(password login reachable) and `db/tests/test_auth_posture.py:81` (self-signup
disabled), plus a ci_smoke HALF A check. Do not "fix" this asymmetry. Separately,
database reads require an active `app.members` row and public write RPCs require
an active owner (`supabase/migrations/20260717000100_app_membership.sql:68-118`,
`:120-141`, `:268-295`;
`supabase/migrations/20260717000300_ppl_offer_write_path.sql:806-1321`).
Authentication alone grants neither business-row visibility nor owner mutation
authority.

**Environment variable overrides:**

| Var | Overrides key | Notes |
|-----|--------------|-------|
| `CI` | ci_smoke doc-anchor gate severity | When set, doc-anchor drift is WARN-only instead of hard-fail (`scripts/ci_smoke.py:198-222`) |

---

## §5 Running Tests

Bare `pytest` runs ONLY `tests/` — the governance suite — per
`pyproject.toml:15` testpaths. The domain suites must be invoked explicitly.
`filterwarnings = ["error"]` promotes any new warning to a failure
(`pyproject.toml:20-29`).

**Worktree caveat:** `scripts/db_test.sh:3-4`, `scripts/import_test.sh:3-4`, and
`scripts/ci_local.sh:4-5` all resolve `.venv/bin/python` from their own repo
root. Fresh git worktrees have no `.venv`, so there the scripts fail with
`.venv/bin/python: No such file or directory` (reproduced 2026-07-04) — bootstrap
a worktree-local `.venv` (§2 step 3) or run the underlying pytest command with an
explicit interpreter instead.

| Suite | Command | Expected | Verification evidence |
|-------|---------|----------|---------------------|
| db (live stack) | `.venv/bin/python -m pytest db/tests -q` (or `scripts/db_test.sh`) | 508 passed | **Task 6 local execution evidence** — `508 passed`; this acceptance does not start or alter the local stack |
| import (live stack; accepted absence branch) | `PPL_GATE_D=manual_only .venv/bin/python -m pytest import/tests -q` (or `PPL_GATE_D=manual_only scripts/import_test.sh`) | 157 passed, 1 exact Task-4 not-applicable skip | **Task 6 local execution evidence** — full execution uses scratch databases on the already-running local stack |
| governance unit | `.venv/bin/python -m pytest tests/unit -q` | 120 passed | **Task 6 local execution evidence** — `120 passed`; this is not a remote GitHub Actions result |
| CI import-hermetic lane (no stack; nine files) | `.venv/bin/python -m pytest import/tests/test_parse_workbook.py import/tests/test_parse_agency_schedule.py import/tests/test_propose_merges.py import/tests/test_load_agency_unit.py import/tests/test_profile_agency_workbook.py import/tests/test_alias_integrity_unit.py import/tests/test_run_import_unit.py import/tests/test_reconcile_unit.py import/tests/test_checklist_coverage_unit.py --tb=short -q` | 121 passed | **Packet 4 local execution evidence** — `121 tests collected`, including all 13 checklist-coverage tests; this is not a remote GitHub Actions result |
| web (complete local gate) | `cd web && npm run test:all` | 304 Vitest passed, then 17 Playwright passed | **Unified beta UI cumulative evidence** — preserved dependencies, installed Chromium, and temporary loopback 4174; no acquisition or managed endpoint |
| governance smoke (all-in-one) | `.venv/bin/python scripts/ci_smoke.py` | exit 0, final line `OK` | Required after local integration |

Collected inventory is not execution evidence. The merge postcheck reruns the
web and governance-smoke rows without starting, stopping, resetting, or
reconfiguring services; live DB/import execution remains a separate local-stack
verification.

The live-DB tests are hermetic w.r.t. the default database: each test creates
its own scratch database, applies all `supabase/migrations/*.sql`, and drops it
WITH (FORCE) in teardown. Four fixtures, four name prefixes — when hunting
for scratch databases leaked by a crashed run, grep pg for ALL four:

- `test_<12hex>` — db suite (fixture `db/tests/conftest.py:38-56`; name `:40`)
- `load_<12hex>` — the 9 loader live tests (fixture
  `import/tests/test_load_staging.py:20-37`; name `:22`)
- `import_<12hex>` — the 7 end-to-end import tests (fixture
  `import/tests/test_import_end_to_end.py:21-33`; name `:23`)
- `agency_<12hex>` — the 19 agency-load live tests (fixture
  `import/tests/test_agency_load.py:30-42`; name `:32`)

They need the stack up and superuser postgres/postgres on 54322 — nothing else.

### One-user policy foundation verification and safety boundary

Foundation Tasks 1-4 are local, runtime-inactive infrastructure. Database tests
create ephemeral scratch databases and synthetic policy/approval rows; a test
activation is neither a real activation nor a managed-runtime activation. Use
only an already-running local listener at `127.0.0.1:54322`; if unavailable,
stop without starting, stopping, resetting, or reconfiguring services.

Run the corrected cumulative gate from the repository root:

```bash
env -u GIT_INDEX_FILE rg -n "<>2|\)=2|두 명" \
  supabase/migrations/20260717000500_decision_policy.sql \
  supabase/migrations/20260717000600_offer_evaluation.sql

env -u GIT_INDEX_FILE .venv/bin/python -m pytest \
  db/tests/test_ppl_decision_policy.py \
  db/tests/test_ppl_offer_evaluation.py \
  db/tests/test_ppl_offer_cutoff.py \
  db/tests/test_rls_grants.py \
  db/tests/test_selling_package_domain.py \
  db/tests/test_selling_package_evaluation.py \
  db/tests/test_selling_package_api.py \
  db/tests/test_selling_package_security.py -q

env -u GIT_INDEX_FILE .venv/bin/python scripts/ci_smoke.py
shasum -a 256 \
  docs/domain/selling-package-api-v1.md \
  docs/domain/ppl-offer-api-v1.md
env -u GIT_INDEX_FILE git diff --check \
  5c12411d63a940508a396e4ccbd0f95e072724bf..HEAD
env -u GIT_INDEX_FILE git diff --name-only \
  8e4e7b8a91369dedf051e73fa11204ebef5128dd..HEAD
env -u GIT_INDEX_FILE git diff --name-only \
  5c12411d63a940508a396e4ccbd0f95e072724bf..HEAD
```

The source-boundary scan must return only the preserved public-v1 checks in
`20260717000500_decision_policy.sql` (currently lines 895 and 898). The expected
contract hashes are `cc4d6d552ae75afca04fd2a5e2bb2e92b26812192b0668408908af60a1cf086d`
for `selling-package-api-v1.md` and
`1c0f4f58632e14243f373c36abb3a78b08807cdd9dccd54eeb3cc8a16d5503a6`
for `ppl-offer-api-v1.md`. The Task-4 range must contain only
`ARCHITECTURE.md`, `DECISIONS.md`, and `OPERATIONS.md`; the cumulative range
must contain the eight accepted migration/test paths plus those three docs.

Do not infer private rates or amounts from workbooks, history, source code,
defaults, fixtures, or chat. The local owner center accepts them only through a
protected server-side draft; `아직 모름` carries no value. The implementation
and its synthetic tests create no real policy, approval, Gate-D ruling,
activation, booking, spend, managed data, or deployment. After a separately
authorized real owner action records Gate D as `manual_only` and activates a
policy, the client must reread
`get_ppl_decision_capabilities` before treating the decision workflow as usable.

### Governance gates (each directly invocable with `.venv/bin/python scripts/NAME.py`)

| Gate | One-line purpose |
|------|------------------|
| `ci_smoke.py` | Single entry point: HALF A hermetic project smoke (module imports, migration inventory, DDL string pins, MANUAL stamp, auth-posture pin) + HALF B all governance gates below (`scripts/ci_smoke.py:2-48`). Exit 0 pass / 1 gate broke |
| `check_placeholders.py` | Fail-closed scan for adoption-skeleton tokens outside `scripts/placeholder_allowlist.txt` |
| `check_arch_freshness.py` | Fails if ARCHITECTURE.md body changed vs merge-base without a Last-verified stamp bump (flag: `--base` plus a git ref) |
| `check_doc_claims.py` | Verifies doc file:line anchors (default doc ARCHITECTURE.md; pass other docs as args); `--fix` auto-repairs, `--sha-refs` checks commit-SHA citations |
| `check_no_ceremony.py` | Anti-ceremony rules R1-R6: R4 requires the exact non-comment workflow line `run: python scripts/run_regression_pins.py` and the runner's exact `tests/unit --runxfail -q` argv; comments, step names, unrelated strings, alternate scripts, and folded commands do not satisfy it. R1/R2/R3/R5/R6 and reviewer-result semantics are unchanged |
| `consume_reviewer_result.py` | Consumes a reviewer-result/1 block; re-runs its pinned pytest commands to catch fabricated summaries (ci_smoke runs only its schema-validation half) |

Severity notes: doc-anchor drift hard-fails locally but is WARN-only under
`CI` (`scripts/ci_smoke.py:198-222`); commit-SHA drift is always WARN
(`scripts/ci_smoke.py:224-237`).

**This doc is outside every automatic gate.** The smoke's doc-anchor gate runs
check_doc_claims on ARCHITECTURE.md ONLY (`scripts/ci_smoke.py:203`),
check_arch_freshness hardcodes ARCHITECTURE.md (`scripts/check_arch_freshness.py:31`),
and the commit-SHA WARN set is DECISIONS/ARCHITECTURE
(`scripts/check_doc_claims.py:1480-1485`). Nothing machine-verifies
OPERATIONS.md's file:line anchors or its Last-verified footer — they rot
silently. Whenever you edit this doc (or code it anchors into), re-verify by
hand and bump the footer yourself:

```bash
.venv/bin/python scripts/check_doc_claims.py OPERATIONS.md   # exit 0 = anchors hold
```

---

## §6 Common Workflows

### Full local verification (main checkout, stack up)

```bash
PPL_GATE_D=manual_only scripts/ci_local.sh
```

Expected: DB 508 passed, then import 157 passed with the one exact
`Gate D manual_only: Task 4 SKIPPED-NOT-APPLICABLE` skip
(`scripts/ci_local.sh:4-5`).
Requires the repo-root `.venv` and an already-running local stack. The direct
lane evidence is recorded in §5; `scripts/ci_local.sh` itself was not run in
this review session.

### Governance smoke at session start (explicit)

Run the smoke directly at the start of each local session:

```bash
.venv/bin/python scripts/ci_smoke.py
```

The command prints each gate result and must end with `OK`. There is no
automatic local enforcement; local operators are responsible for invoking the
command before relying on repository state. CI remains the binding remote
enforcement path (ADR-013).

### CI (GitHub Actions, `.github/workflows/ci.yml`)

Triggers: **push to main only**, every pull request, and manual
workflow_dispatch (`.github/workflows/ci.yml:32-36`); runs are
concurrency-cancelled per ref (`.github/workflows/ci.yml:38-40`). Four parallel
jobs, all must pass (maiden green run: 28669957605):

| Job | What it runs |
|-----|--------------|
| smoke | `python scripts/ci_smoke.py` (fetch-depth 0 so arch-freshness can resolve a merge-base, `.github/workflows/ci.yml:53`; installs BOTH requirements files, `:64`) |
| pytest-unit | `pytest tests/unit -q`, then `python scripts/run_regression_pins.py`, then `check_no_ceremony.py` (`.github/workflows/ci.yml:90-98`). The fixed standard-library runner uses the active interpreter, no shell, and exactly `tests/unit --runxfail -q`, propagating the child exit code. Task 6 locally executed 120 unit tests; no new remote run is claimed |
| import-hermetic | nine hermetic suite files / 121 tests, including all 13 checklist-coverage tests; the three live-DSN files remain excluded (`.github/workflows/ci.yml:118-135`) |
| db-tests | supabase/setup-cli@v1 pinned `2.109.0` + GITHUB_TOKEN (`.github/workflows/ci.yml:155-163`), `supabase start`, `pytest db/tests -q` — no seeded users needed (`:171-182`) |

### Placeholder allowlist shrink discipline

When you fill a skeleton doc (like this one), you must **delete its path from
`scripts/placeholder_allowlist.txt` in the same change** — otherwise
check_placeholders keeps allowing tokens in that file forever. Then run:

```bash
.venv/bin/python scripts/check_placeholders.py
```

Expected: `PLACEHOLDER CHECK — PASS`. When the allowlist is empty and the scan
is clean, the repo is fully bound.

### Last-verified stamp duty (ARCHITECTURE.md edits)

Any commit that changes the substantive body of ARCHITECTURE.md must also bump a
`*Last verified:*` stamp line in it, or `check_arch_freshness.py` exits 1
(enforced in ci_smoke and the smoke CI job). The gate is inert while
ARCHITECTURE.md has no merge-base version (prints a visible skip note) — the
first commit that lands the real file must self-police its stamp.

Packet 4 changes the R4 witness and documentation only; the
architecture-freshness mechanism itself remains unchanged.

```bash
.venv/bin/python scripts/check_arch_freshness.py            # vs merge-base
.venv/bin/python scripts/check_arch_freshness.py --base main
```

---

## §7 Troubleshooting

| Symptom | Likely cause | Fix |
|---------|-------------|-----|
| Login returns 422 `email_provider_disabled` | `[auth.email] enable_signup` was set to false — this kills the whole email provider including password login (`supabase/config.toml:219-224`) | Restore `enable_signup = true` at `supabase/config.toml:225`, restart the stack. Self-signup stays blocked by `[auth] enable_signup = false` |
| Both users suddenly cannot log in ("invalid credentials") or see no business rows after a reset | `supabase db reset` wipes the seeded `auth.users` accounts and leaves the re-created `app.members` table empty | Re-seed both layers with `scripts/seed_users.sh PASSWORD1 PASSWORD2`. Avoid `db reset` entirely while the stack is shared infra |
| config.toml edit has no effect | Stack config is read at start | `supabase stop && supabase start` (owner-gated on the shared stack — the harness safety classifier can block restarts, `docs/HANDOFF-phase1-2026-07-02.md:125-126`) |
| CI db-tests job fails installing the supabase CLI | setup-cli `latest` resolves via unauthenticated GitHub API — rate-limited on the maiden run | Keep the version pin `2.109.0` AND the GITHUB_TOKEN env (`.github/workflows/ci.yml:153-161`) |
| `scripts/db_test.sh: line 4: .venv/bin/python: No such file or directory` | Running the harness scripts from a git worktree — worktrees have no `.venv` | Run the underlying pytest with an explicit interpreter, e.g. `/path/to/main-checkout/.venv/bin/python -m pytest db/tests -q` from the worktree root |
| Bare `pytest` is green but db/import bugs slip through | testpaths runs only `tests/` (`pyproject.toml:15`) | Invoke the domain suites explicitly (§5) |
| Query silently returns exactly 1000 rows | `max_rows = 1000` caps every PostgREST response (`supabase/config.toml:18`) | Paginate in the supported consumer; do not raise the cap casually |
| `재실행 차단: 동일 워크북이 이미 반영됨` on import | Re-run guard: an `import_root` evidence row already exists for this (workbook_sha256, year) (`import/run_import.py:322-333`) | This is the fence working. A genuinely new import needs a genuinely new workbook file; note a re-saved-in-Excel copy changes the sha and will NOT be blocked |
| `FileExistsError` while creating a merge checklist | The requested owner file already exists; proposal creation is exclusive (`import/propose_merges.py:57-63`) | Preserve that file. Choose a new proposal path; do not overwrite or delete the owner-signed bytes |
| `contradictory alias bindings` | A proposed alias already resolves to a different canonical identity, or a concurrent insert won with a different target (`import/alias_integrity.py:24-128`) | Stop the complete import and reconcile the owner decision; do not silently remap or retry around the conflict |
| `반영 차단(대행사 비용)` with `negative_cost:<source_ref>` | The parser retained a signed negative Decimal but refund/credit semantics are not approved (`import/parse_agency_schedule.py:481-485`; `import/run_import.py:100-145`) | Correct or separately adjudicate the source. The blocker occurs before any database connection |
| A previously green suite reddens after a dep/Python upgrade, failure is a warning | `filterwarnings = ["error"]` (`pyproject.toml:20-29`) | Fix the warning, or pin a narrow exception with a dated comment like the existing openpyxl ResourceWarning one |
| Files exist in `data/reports/` but no matching trust.evidence rows | The CSVs are written inside the import transaction before commit; a rejected/rolled-back run leaves the files with their evidence discarded (`import/run_import.py:354-363` comment; agency `:221-242`) | Expected: the next successful run rewrites them. Trust the evidence chain, not stray CSVs |

---

## §8 Logs & Observability

- Import-run reports: `data/reports/import_report.csv` (per-row warnings) and
  `data/reports/reconciliation_diff.csv` (recomputed-vs-workbook metric diffs),
  written relative to cwd (`import/run_import.py:364-371`); the agency lane
  writes `data/reports/agency_import_report.csv` (`:223-227`). All are
  gitignored (real data). Each CSV's sha256 over its exact on-disk bytes is
  bound into the corresponding evidence payload (`import/run_import.py:373-381`,
  agency `:228-241`), so a reviewer can re-verify file integrity against the
  ledger.
- The audit log IS the ledger: every signed internal import appends 4
  hash-chained rows to `trust.evidence` — kinds `import_root` (incl.
  rows_scanned/emitted/dropped and parse anomalies), `merge_checklist`,
  `import_report` (uncapped warnings), `reconciliation_report` (all diffs)
  (`import/run_import.py:339-381`); a signed agency load appends the first 3
  kinds with lane-tagged payloads (`:196-241`).
- Key stdout markers (Korean, deliberate loud channels): `재실행 차단` =
  duplicate-import fence fired; `거부된 행 발생 — 전체 롤백` = reject + full
  rollback; `경고: 내부 파서가 N개 행을 드롭했습니다` = parser drop accounting
  (`import/run_import.py:387-392`); `완료: slots=… results=…` /
  `완료 (agency): placements=…` = success summaries.
- Governance smoke writes per-gate results directly to stdout and ends with
  `OK` on success; failures are visible in the same command output.
- CI: `gh run view RUN_ID` / `gh run watch`; maiden green run 28669957605.
- Stack introspection: Supabase Studio at `http://127.0.0.1:54323`
  (`supabase/config.toml:97`); captured local email UI at 54324
  (`supabase/config.toml:108`).

---

## §9 Upgrading & Migrations

- **Schema changes are append-only**: add a NEW timestamp-prefixed file to
  `supabase/migrations/` (basename must match `YYYYMMDDHHMMSS_` — ci_smoke HALF A
  pins this), never edit a landed migration. Scratch-DB tests re-apply the whole
  sorted chain per test (`db/tests/conftest.py:14-31`), so the chain must stay
  replayable from zero.
- The P&L view formulas are an explicit hypothesis pending import-parity
  adjudication: any formula change = a new migration + test update, per the
  pinned header (`supabase/migrations/20260702000500_biz_metric_views.sql:2-8`).
- Keep the `CREATE ROLE` existence guards
  (`supabase/migrations/20260702000100_schemas_roles.sql:10-17`): roles are
  cluster-level and shared across scratch DBs — dropping the guard breaks every
  second scratch-DB run.
- Applying migrations to the shared default database is owner-gated
  (`supabase db reset` is destructive — §7). The test suites never need it.
- Task 2 provides no supported online explicit-timestamp repair path for
  reference rows. A direct administrative timestamp bypasses the global
  snapshot barrier and is limited to isolated synthetic fixtures. Any future
  production break-glass runbook requires separate owner approval, quiesced
  readers, discarded outstanding cursors, and a preserved reference watermark.
- Supabase CLI upgrades: bump the local CLI and the CI pin
  (`.github/workflows/ci.yml:159`) together; Postgres stays on major_version 17
  (`supabase/config.toml:42`) until a deliberate migration.
- Python/dependency upgrades: floor is 3.11 (`pyproject.toml:9`);
  `filterwarnings = ["error"]` means upgrades can redden suites for
  warning-only reasons — budget for that (`pyproject.toml:20-29`).

---

## §10 Security Notes

- **No secrets in the repo.** Local stack keys (anon + service-role) are the
  Supabase local demo keys, read live from `supabase status`.
  Seed passwords are CLI arguments only; fixed passwords are not recorded here.
- **Two-layer account and authorization fence**: self-signup and anonymous
  sign-ins are off (`supabase/config.toml:176`, `:178`), while the private,
  unexposed `app.members` registry independently limits active membership to at
  most two rows (`supabase/migrations/20260717000100_app_membership.sql:1-45`).
  Active members may read; only active owners may call the public write wrappers
  (`:68-141`, `:268-295`). Production auth UUIDs are owner-provisioned out of
  band, and no production identifier is committed.
- **Least privilege, DB-enforced**: authenticated base-table
  INSERT/UPDATE/DELETE remains revoked
  (`supabase/migrations/20260702000800_rls_grants.sql:31-38`). The `app` schema is
  absent from the PostgREST schema list; neither `app.members` nor private
  `app.command_receipts` has a client table grant. The two legacy trusted
  writers plus three Task-2 terminal writers are ungranted, while only the
  owner-authorizing wrappers and active-member read RPCs are executable by
  `authenticated`
  (`supabase/config.toml:13`;
  `supabase/migrations/20260717000100_app_membership.sql:1-20`, `:290-295`;
  `supabase/migrations/20260717000200_ppl_offer_domain.sql:541-569`;
  `supabase/migrations/20260717000300_ppl_offer_write_path.sql:1328-1337`,
  `:1392-1393`, `:1727-1728`).
  `anon` gets no business access; the pre-staged AI roles remain nologin with
  zero grants until Phase 3
  (`supabase/migrations/20260702000100_schemas_roles.sql:10-17`).
- **Real data never leaves the machine**: `data/` and `*.xlsx` are gitignored;
  never commit the real workbook (`docs/HANDOFF-phase1-2026-07-02.md:128-129`).
- Rotation: nothing to rotate in the local-only Phase-1 posture. If the backend
  ever moves off the local stack, this section must be rewritten first for real
  keys and the supported client boundary.

---
*Last verified: 2026-07-23 @ 40c84bb3308a178a08af2a04d74ba711a955262b + owner identifier containment cumulative verification*
