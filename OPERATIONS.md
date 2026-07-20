# OPERATIONS.md — evidence-ledger (증거원장)

> Run, configure, and troubleshoot the program.
> For *what* the program does and *why* it is shaped this way, see
> [ARCHITECTURE.md](ARCHITECTURE.md) and [DECISIONS.md](DECISIONS.md).

---

## §1 Prerequisites

- OS: macOS (the verified dev machine; Docker Desktop + Xcode are macOS-hosted). CI runs the four Python lanes on ubuntu-latest (`.github/workflows/ci.yml:45`).
- Runtime: Python >= 3.11 (`pyproject.toml:9` — tomllib floor; no 3.12+ features in the tree).
- Docker Desktop — hard requirement for `supabase start` (`README.md:19`). Verified this session: `docker --version` → `Docker version 29.6.1`.
- supabase CLI **2.109.0** — the version the stack was verified against and the CI pin (`.github/workflows/ci.yml:159`). Verified this session: `supabase --version` → `2.109.0`. Keep local and CI on the same pin.
- Xcode + xcodegen — iOS lane only (generate `ios/EvidenceLedger/EvidenceLedger.xcodeproj` from `ios/EvidenceLedger/project.yml`). Not needed for the DB/import/governance lanes.
- codex CLI — repo verification convention: independent read-only cross-checks at verification decision points; e.g. the Phase-1 final review independently audited the iOS write surface (`docs/HANDOFF-phase1-2026-07-02.md:29-31`).

One-time macOS install (from the quickstart, `README.md:19-23`):

```bash
brew install supabase/tap/supabase xcodegen && brew install --cask docker
```

### Windows web foundation — local Tasks 5A/5B

The approved PPL client pivot is an internet-required Windows PWA backed by
managed Supabase. The `web/` directory now contains the reviewed Task-5A/5B
foundation: exact dependencies and lockfile, strict RPC adapters, auth/session
fencing, actor-scoped recovery, Vitest tests, and a Vite build. Use Node.js
22.12 or newer (the exact development line is pinned in `web/.nvmrc`):

```bash
cd web
npm ci
npm test
npm run typecheck
npm run build:ci
```

This is not yet the complete product. Task 5C still owns the Korean
product-first decision workspace; Task 5D owns installability, the static-only
offline shell, security acceptance, preview, and Playwright coverage. Offline
operation, authenticated-response caching, business DTO/draft persistence, and
command-body persistence remain prohibited. Existing iOS setup below remains
valid and is not part of the PWA task.

Even after local web tests pass, do not choose a host, deploy, alter managed
Supabase Auth/redirect settings, provision managed users, or claim a physical
Windows/Edge install. Those are a separate owner-authorized activation task.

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

# 5. Seed the two user accounts — DOCUMENT-ONLY here, see warning below
scripts/seed_users.sh PASSWORD1 PASSWORD2

# 6. iOS config: copy the sample plist and fill it, then generate the project
cp ios/EvidenceLedger/Sources/Config.sample.plist ios/EvidenceLedger/Sources/Config.plist
# edit Config.plist: keep SUPABASE_URL http://127.0.0.1:54321 for local dev and
# paste SUPABASE_ANON_KEY from `supabase status`
cd ios/EvidenceLedger && xcodegen generate && open EvidenceLedger.xcodeproj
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

The selected future deployment has one operational user and one owner account.
The two-account seed command above remains a legacy local-development
compatibility path for the public v1 activation/ruling procedures and synthetic
tests; it is not the selected production operating model. The private
`owner-settings-api-v1` and local Task-5A/5B controller now exist, but no real
owner values, complete settings page, installed PWA, or managed activation are
created by this repository integration.

Note on step 6: the app hard-crashes at launch with
`Config.plist 누락 — Config.sample.plist를 복사해 채우세요` when Config.plist is
missing from the bundle (`ios/EvidenceLedger/Sources/AppConfig.swift:9`).
Config.sample.plist itself is excluded from the app's build phase — it is a
template only, never read at runtime (`ios/EvidenceLedger/project.yml:14-18`).

---

## §3 Running the Program

The runnable program is the import pipeline (the iOS app is run from Xcode after
§2 step 6). Two lanes. Both are Python CLIs; run them from the repo root — the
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

# (owner fills every row's decision column with MERGE or KEEP)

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
| `[api]` port | 54321 | `supabase/config.toml:10` | REST/GoTrue endpoint the iOS app and seed script hit |
| `[api]` schemas | includes `biz`, `trust`; excludes `app` | `supabase/config.toml:13` | Removing biz/trust 404s iOS queries; exposing app would break the private membership boundary |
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

### `ios/EvidenceLedger/Sources/Config.plist` (iOS app config, not committed)

| Key | Required | Sample value | Notes |
|-----|----------|--------------|-------|
| `SUPABASE_URL` | yes | `http://127.0.0.1:54321` | `ios/EvidenceLedger/Sources/Config.sample.plist:5`; ATS only allows plain-http to LOCAL hosts (`ios/EvidenceLedger/Sources/Info.plist:5-9`) — a non-local http URL fails ATS |
| `SUPABASE_ANON_KEY` | yes | paste from `supabase status` | `ios/EvidenceLedger/Sources/Config.sample.plist:6` |

Missing Config.plist = fatalError at launch (`ios/EvidenceLedger/Sources/AppConfig.swift:9`).

**Environment variable overrides:**

| Var | Overrides key | Notes |
|-----|--------------|-------|
| `SIM_DEVICE` | xcodebuild simulator destination in `scripts/ci_local.sh:9` | Default `iPhone 17` — the verified dev machine has no such device; use `SIM_DEVICE="iPhone 17 Pro"` (`docs/HANDOFF-phase1-2026-07-02.md:108-110`) |
| `CI` | ci_smoke doc-anchor gate severity | When set, doc-anchor drift is WARN-only instead of hard-fail (`scripts/ci_smoke.py:198-222`) |

---

## §5 Running Tests

Bare `pytest` runs ONLY `tests/` — the governance suite — per
`pyproject.toml:15` testpaths. The domain suites must be invoked explicitly.
`filterwarnings = ["error"]` promotes any new warning to a failure
(`pyproject.toml:20-29`).

**Worktree caveat:** `scripts/db_test.sh:3-4`, `scripts/import_test.sh:3-4`, and
`scripts/ci_local.sh:4-10` all resolve `.venv/bin/python` from their own repo
root. Fresh git worktrees have no `.venv`, so there the scripts fail with
`.venv/bin/python: No such file or directory` (reproduced 2026-07-04) — bootstrap
a worktree-local `.venv` (§2 step 3) or run the underlying pytest command with an
explicit interpreter instead.

| Suite | Command | Expected | Verification evidence |
|-------|---------|----------|---------------------|
| db (live stack) | `.venv/bin/python -m pytest db/tests -q` (or `scripts/db_test.sh`) | 506 passed | **Integration inventory** — `506 tests collected`; this integration postcheck does not start or alter the local stack |
| import (live stack; 93 hermetic + 35 live-DB) | `.venv/bin/python -m pytest import/tests -q` (or `scripts/import_test.sh`) | 128 passed | **Integration inventory** — `128 tests collected`; full execution requires the already-running local stack |
| governance unit | `.venv/bin/python -m pytest tests/unit -q` | 94 passed | **Integration inventory** — `94 tests collected` |
| CI import-hermetic lane (no stack; five files) | `.venv/bin/python -m pytest import/tests/test_parse_workbook.py import/tests/test_parse_agency_schedule.py import/tests/test_propose_merges.py import/tests/test_load_agency_unit.py import/tests/test_profile_agency_workbook.py -q` | 80 passed | **Integration inventory** — `80 tests collected` |
| web (Vitest) | `cd web && npm test` | 140 passed across 11 files | **Operator2 GO at `edd148f`** — `140 passed`; rerun after local integration |
| iOS (7 XCTest) | `env -u GIT_INDEX_FILE xcodebuild -project ios/EvidenceLedger/EvidenceLedger.xcodeproj -scheme EvidenceLedger -destination 'platform=iOS Simulator,name=iPhone 17 Pro' test` | 7/7 | **Recorded direct xcodebuild evidence (2026-07-18)** — `Executed 7 tests, with 0 failures`; `** TEST SUCCEEDED **` |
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
defaults, fixtures, or chat. They may be entered only through the future
owner-center flow. This foundation creates no real policy, approval, Gate-D
ruling, activation, booking, spend, managed data, deployment, or owner-center
runtime. After separately authorized owner-center work records Gate D as
`manual_only` and activates a real policy, the client must reread
`get_ppl_decision_capabilities` before treating the decision workflow as usable.

### Governance gates (each directly invocable with `.venv/bin/python scripts/NAME.py`)

| Gate | One-line purpose |
|------|------------------|
| `ci_smoke.py` | Single entry point: HALF A hermetic project smoke (module imports, migration inventory, DDL string pins, MANUAL stamp, auth-posture pin) + HALF B all governance gates below (`scripts/ci_smoke.py:2-48`). Exit 0 pass / 1 gate broke |
| `check_placeholders.py` | Fail-closed scan for adoption-skeleton tokens outside `scripts/placeholder_allowlist.txt` |
| `check_arch_freshness.py` | Fails if ARCHITECTURE.md body changed vs merge-base without a Last-verified stamp bump (flag: `--base` plus a git ref) |
| `check_doc_claims.py` | Verifies doc file:line anchors (default doc ARCHITECTURE.md; pass other docs as args); `--fix` auto-repairs, `--sha-refs` checks commit-SHA citations |
| `check_no_ceremony.py` | Anti-ceremony rules R1-R6: a green/PASS signal must be backed by actually executing the check (xfail strictness, CI must run pytest --runxfail, reviewer-result rules) |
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
SIM_DEVICE="iPhone 17 Pro" scripts/ci_local.sh
```

Expected: db 506 passed, import 128 passed, then xcodebuild runs the 7 iOS tests
(`scripts/ci_local.sh:4-10`; skips iOS with a message if the project is not
generated). Requires repo-root `.venv`, Docker/stack, and Xcode. The direct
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
| pytest-unit | `pytest tests/unit -q`, then `pytest tests/unit --runxfail -q` (executes strict-xfail pins; also satisfies check_no_ceremony R4 — do not remove the flag, `.github/workflows/ci.yml:94-99`), then `check_no_ceremony.py` |
| import-hermetic | five hermetic suite files / 80 tests; the three live-DSN files are excluded (`.github/workflows/ci.yml:127-134`) |
| db-tests | supabase/setup-cli@v1 pinned `2.109.0` + GITHUB_TOKEN (`.github/workflows/ci.yml:155-163`), `supabase start`, `pytest db/tests -q` — no seeded users needed (`:171-182`) |

iOS is intentionally omitted (no paid macOS runner) — commented stub at
`.github/workflows/ci.yml:184-197`; the iOS lane stays local via ci_local.sh.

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
| iOS Simulator login fails with correct password | Simulator typing drops characters | Paste credentials with cmd+V (`docs/HANDOFF-phase1-2026-07-02.md:122-124`); if xcodebuild booted a duplicate simulator, grep Booted in `xcrun simctl list devices` output and shut extras down |
| `scripts/db_test.sh: line 4: .venv/bin/python: No such file or directory` | Running the harness scripts from a git worktree — worktrees have no `.venv` | Run the underlying pytest with an explicit interpreter, e.g. `/path/to/main-checkout/.venv/bin/python -m pytest db/tests -q` from the worktree root |
| xcodebuild: no simulator named "iPhone 17" | `scripts/ci_local.sh:9` default device does not exist on this machine | `SIM_DEVICE="iPhone 17 Pro" scripts/ci_local.sh` |
| iOS app crashes at launch: `Config.plist 누락` | Config.plist missing from the bundle (`ios/EvidenceLedger/Sources/AppConfig.swift:9`) | §2 step 6: copy Config.sample.plist to Config.plist, fill both keys, regenerate |
| iOS queries 404 on `biz.slot_pnl` | `biz`/`trust` removed from `[api]` schemas | Restore `supabase/config.toml:13`, restart stack |
| Bare `pytest` is green but db/import bugs slip through | testpaths runs only `tests/` (`pyproject.toml:15`) | Invoke the domain suites explicitly (§5) |
| Query silently returns exactly 1000 rows | `max_rows = 1000` caps every PostgREST response (`supabase/config.toml:18`) | Paginate in the client; do not raise the cap casually |
| `재실행 차단: 동일 워크북이 이미 반영됨` on import | Re-run guard: an `import_root` evidence row already exists for this (workbook_sha256, year) (`import/run_import.py:322-333`) | This is the fence working. A genuinely new import needs a genuinely new workbook file; note a re-saved-in-Excel copy changes the sha and will NOT be blocked |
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
  Supabase local demo keys, read live from `supabase status`. The iOS
  `Config.plist` (which holds the anon key) is not committed; only
  `Config.sample.plist` with a placeholder is (`ios/EvidenceLedger/Sources/Config.sample.plist:5-6`).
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
  ever moves off the local stack, this section must be rewritten first (real
  keys, ATS exception review — local-networking-only today,
  `ios/EvidenceLedger/Sources/Info.plist:5-9`).

---
*Last verified: 2026-07-20 @ cdd71c0 + edd148f integration*
