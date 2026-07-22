# PPL Offer Task 6 — Local Milestone Acceptance and Truth Sync Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> `superpowers:subagent-driven-development`, `superpowers:test-driven-development`,
> `superpowers:requesting-code-review`, and
> `superpowers:verification-before-completion`. Steps use checkbox (`- [ ]`)
> syntax for tracking.

**Contract:** `ppl-offer-api-v1`, SHA-256
`1c0f4f58632e14243f373c36abb3a78b08807cdd9dccd54eeb3cc8a16d5503a6`.

**Status:** **DIRECTOR LOCAL ACCEPTANCE CANDIDATE GREEN; IMMUTABLE OPERATOR2
REVIEW PENDING.** Tasks 1, 2, 3, and all four Task-5 slices have reviewed local
GO, and Gate D is accepted as `manual_only`. If Gate D is
`manual_csv_xlsx`, Task 4 must also have reviewed local GO. If Gate D is
`manual_only`, Task 4 is recorded exactly `SKIPPED-NOT-APPLICABLE (owner
selected manual_only)` and this task proves the file-import surface is absent.
This task cannot choose Gate D or substitute synthetic test votes for the
selected quorum's real owner receipt.

**Goal:** From a healthy local stack using fresh per-test scratch databases and
a synthetic browser boundary, prove the complete
create/revise/scenario/seal/decide/recover/evidence flow,
database-to-web contract parity, Gate-D import parity or exact absence, PWA
installability/offline posture, and truthful local documentation.

**Architecture:** One canonical fixture extractor binds API §6 to committed
synthetic JSON. Database acceptance exercises public RPCs against a fresh
scratch database and emits one ignored, synthetic comparison response; the
reviewed Task-5 decoder consumes that exact response without a bridge or a
second DTO implementation. Web browser acceptance remains mocked at the
Supabase HTTP boundary while backend correctness remains proven by the database
suite.

**Tech Stack:** Python/pytest/psycopg and local Supabase for backend acceptance;
Node.js `>=22.12.0`, Vitest, Vite production preview, and Playwright Chromium for
web acceptance.

## Global constraints

- Use synthetic data only. Never seed, load, inspect, copy, log, or commit real
  business data, owner credentials, workbooks, provider data, or managed-project
  responses.
- Do not modify any file under `ios/`; the existing client remains unchanged and
  is not an acceptance dependency for the new PPL workflow.
- Do not change the frozen API bytes during Task 6. A hash mismatch returns to
  the owning API-plan task before acceptance restarts.
- Do not add a second web decoder, response mapper, formula, or transport. Task 6
  imports the exact exports reviewed in Task 5.
- Do not use the developer/default database. Every database test uses the
  existing scratch-database fixture after tracked migrations and no seed.
- Use only the preserved lockfile-resolved dependency tree and installed
  Chromium during the routed acceptance. Dependency or browser acquisition is a
  separate authority.
- Do not select a production host, deploy, mutate managed Supabase Auth or
  project settings, provision users, install on a physical Windows device,
  push, or merge.
- Local implementation GO is not activation GO. Documentation uses
  `[로컬 검증 완료·활성화 전]`, never `[사용 가능]`, until the separately
  authorized activation packet passes.
- Task 6 ends in one reviewed local commit. A Task-6 finding is fixed before
  that sole commit; any later correction requires a separately routed additive
  commit. A finding in Tasks 1–5 returns to the owning task and requires a
  fresh full acceptance run.

## Files

- Create: `scripts/extract_ppl_offer_api_golden.py`
- Create: `tests/unit/test_ppl_offer_api_golden.py`
- Create: `tests/fixtures/ppl_offer_api_v1/normal-command.json`
- Create: `tests/fixtures/ppl_offer_api_v1/normal-response.json`
- Create: `tests/fixtures/ppl_offer_api_v1/replay-response.json`
- Create: `tests/fixtures/ppl_offer_api_v1/empty-read.json`
- Create: `tests/fixtures/ppl_offer_api_v1/stale-head-error.json`
- Create: `tests/fixtures/ppl_offer_api_v1/policy-inactive-error.json`
- Create: `tests/fixtures/ppl_offer_api_v1/unknown-field-error.json`
- Create: `tests/fixtures/ppl_offer_api_v1/payload-limit-error.json`
- Create: `tests/fixtures/ppl_offer_api_v1/confirmed-absent.json`
- Create: `tests/fixtures/ppl_offer_api_v1/comparison-missing-scenario.json`
- Create: `db/tests/test_ppl_offer_m1_e2e.py`
- Create: `import/tests/test_ppl_offer_contract_parity.py`
- Create: `web/vitest.acceptance.config.ts`
- Create: `web/acceptance/golden-contract.test.ts`
- Create: `web/acceptance/db-artifact.test.ts`
- Modify: `ARCHITECTURE.md`
- Modify: `OPERATIONS.md`
- Modify: `docs/MANUAL.md`
- Modify: `README.md`
- Modify: `docs/superpowers/plans/2026-07-17-ppl-offer-decision-engine-milestone1.md`
- Modify: `docs/superpowers/plans/2026-07-17-ppl-offer-task6-acceptance.md`
- Create only under ignored scratch:
  `.superpowers/sdd/ppl-offer-decision-m1/acceptance-<uuid>/`

No generated source file is written into `web/src`, no fixture is copied into a
runtime bundle, and no test artifact is tracked outside the ten canonical JSON
fixtures.

## Task-5 decoder interface consumed by acceptance

Task 5 must already export these reviewed functions from
`web/src/api/decoders.ts`; Task 6 may not rename, wrap, or duplicate them:

```ts
export function decodeReadResponse(
  name: ReadRpcName,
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

If the reviewed Task 5 names differ, stop Task 6 and return the finding to the
owning task. Task 6 must not invent an acceptance-only adapter or rewrite a
reviewed Task 5 commit.

---

## Step 1: Write the frozen golden extractor and red tests

- [ ] Create `scripts/extract_ppl_offer_api_golden.py` with this complete body.
  It reads only the named API file, verifies the byte hash, rejects duplicate
  JSON keys/non-JSON constants/non-synthetic references, and writes the ten
  canonical UTF-8 fixtures. It has no network, database, workbook, credential,
  or environment-secret access.

```python
#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import sys

API_SHA256 = "1c0f4f58632e14243f373c36abb3a78b08807cdd9dccd54eeb3cc8a16d5503a6"
SECTIONS = {
    "6.1 Normal command request and response": (
        "normal-command.json",
        "normal-response.json",
    ),
    "6.2 Replay response": ("replay-response.json",),
    "6.3 Empty/null read": ("empty-read.json",),
    "6.4 Stale head": ("stale-head-error.json",),
    "6.5 Policy inactive": ("policy-inactive-error.json",),
    "6.6 Unknown field": ("unknown-field-error.json",),
    "6.7 Payload limit": ("payload-limit-error.json",),
    "6.8 Confirmed-absent recovery": ("confirmed-absent.json",),
    "6.9 Missing-scenario comparison": ("comparison-missing-scenario.json",),
}


class GoldenError(RuntimeError):
    pass


def _object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    value: dict[str, object] = {}
    for key, item in pairs:
        if key in value:
            raise GoldenError(f"duplicate JSON key: {key}")
        value[key] = item
    return value


def _constant(value: str) -> object:
    raise GoldenError(f"non-JSON constant: {value}")


def _synthetic(value: object, path: str = "/") -> None:
    if isinstance(value, dict):
        for key, item in value.items():
            if (
                key in {"name_ko", "title", "label_ko"}
                and isinstance(item, str)
                and "합성" not in item
            ):
                raise GoldenError(f"non-synthetic label at {path}{key}")
            _synthetic(item, f"{path}{key}/")
    elif isinstance(value, list):
        for index, item in enumerate(value):
            _synthetic(item, f"{path}{index}/")
    elif (
        isinstance(value, str)
        and "://" in value
        and not value.startswith("synthetic://")
    ):
        raise GoldenError(f"non-synthetic reference at {path}")


def extract(api: pathlib.Path, out: pathlib.Path) -> None:
    raw = api.read_bytes()
    if hashlib.sha256(raw).hexdigest() != API_SHA256:
        raise GoldenError("API SHA-256 mismatch")
    text = raw.decode("utf-8")
    heading_re = re.compile(r"^### (6\.[1-9] .+)$", re.MULTILINE)
    headings = list(heading_re.finditer(text))
    found = [match.group(1) for match in headings]
    if found != list(SECTIONS):
        raise GoldenError(f"missing, duplicate, or reordered headings: {found!r}")
    payloads: dict[str, bytes] = {}
    for index, match in enumerate(headings):
        end = (
            headings[index + 1].start()
            if index + 1 < len(headings)
            else text.find("\n## 7.", match.end())
        )
        if end < 0:
            raise GoldenError("missing API section 7 boundary")
        section = text[match.end() : end]
        blocks = re.findall(r"```json\n(.*?)\n```", section, flags=re.DOTALL)
        names = SECTIONS[match.group(1)]
        if len(blocks) != len(names):
            raise GoldenError(f"wrong JSON block count for {match.group(1)}")
        for name, block in zip(names, blocks, strict=True):
            try:
                value = json.loads(
                    block,
                    object_pairs_hook=_object,
                    parse_constant=_constant,
                )
            except (json.JSONDecodeError, UnicodeError) as error:
                raise GoldenError(f"invalid JSON in {name}: {error}") from error
            _synthetic(value)
            payloads[name] = (
                json.dumps(
                    value,
                    ensure_ascii=False,
                    sort_keys=True,
                    separators=(",", ":"),
                )
                + "\n"
            ).encode("utf-8")
    expected = {name for names in SECTIONS.values() for name in names}
    if set(payloads) != expected:
        raise GoldenError("fixture inventory mismatch")
    out.mkdir(parents=True, exist_ok=True)
    extras = {path.name for path in out.glob("*.json")} - expected
    if extras:
        raise GoldenError(f"unexpected existing fixture(s): {sorted(extras)}")
    for name in sorted(payloads):
        (out / name).write_bytes(payloads[name])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--api",
        type=pathlib.Path,
        default=pathlib.Path("docs/domain/ppl-offer-api-v1.md"),
    )
    parser.add_argument(
        "--out",
        type=pathlib.Path,
        default=pathlib.Path("tests/fixtures/ppl_offer_api_v1"),
    )
    args = parser.parse_args(argv)
    try:
        extract(args.api, args.out)
    except GoldenError as error:
        print(f"PPL golden extraction failed: {error}", file=sys.stderr)
        return 1
    print(f"wrote 10 synthetic fixtures to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] Create `tests/unit/test_ppl_offer_api_golden.py`. Its tests must:

  1. import the extractor from its exact path;
  2. extract into `tmp_path` and compare all ten files byte-for-byte with the
     tracked directory;
  3. require one final LF, canonical sorted compact JSON, and exact inventory;
  4. rerun `_synthetic` over every fixture;
  5. pin the missing-scenario cross-field shape;
  6. append one byte to a temporary API copy and require `API SHA-256 mismatch`;
  7. place `extra.json` in output and require a closed-inventory failure;
  8. prove duplicate keys and non-JSON constants fail.

- [ ] Run red before creating the script or tracked fixtures:

```bash
/Users/hyungkoookkim/evidence-ledger/.venv/bin/python -m pytest \
  tests/unit/test_ppl_offer_api_golden.py -q
```

Expected red: missing extractor/fixture paths only. A syntax error or malformed
test fixture is test-authoring failure.

- [ ] Add the extractor, run it once, and rerun the test:

```bash
/Users/hyungkoookkim/evidence-ledger/.venv/bin/python \
  scripts/extract_ppl_offer_api_golden.py
/Users/hyungkoookkim/evidence-ledger/.venv/bin/python -m pytest \
  tests/unit/test_ppl_offer_api_golden.py -q
```

Expected: `wrote 10 synthetic fixtures ...` and all golden tests pass.

## Step 2: Prove the canonical fixtures through the reviewed web decoder

- [ ] Create `web/vitest.acceptance.config.ts` with this complete body:

```ts
import { defineConfig } from "vitest/config";

export default defineConfig({
  test: {
    environment: "node",
    env: { PPL_TASK6_ACCEPTANCE: "1" },
    include: ["acceptance/**/*.test.ts"],
    passWithNoTests: false,
    testTimeout: 10_000,
  },
});
```

- [ ] Create `web/acceptance/golden-contract.test.ts`. It reads the exact ten
  root fixtures with `node:fs`, rejects any extra/missing name, and calls only
  the Task-5 exports:

  - `normal-command.json` → `decodeCommandRequest("create_ppl_vendor", value)`;
  - normal/replay responses → `decodeCommandResponse("create_ppl_vendor", value)`;
  - empty read → `decodeReadResponse("list_ppl_choice_set_cards", value)`;
  - confirmed absent → `decodeReadResponse("get_ppl_command_result", value)`;
  - missing scenario → `decodeReadResponse("get_ppl_offer_comparison", value)`;
  - the four error fixtures → independently parse `details`, require its
    code/path/`message_ko` to match the literal client mapping, reject a
    one-field Korean-copy drift, then call `decodePostgrestError(value)`.

  Add one table-driven mutation per fixture that inserts an extra nested key and
  require `WireContractError`. Do not copy fixture JSON into TypeScript.

- [ ] Run the fixture-parity test after authoring it:

```bash
cd web
./node_modules/.bin/vitest run --config vitest.acceptance.config.ts \
  acceptance/golden-contract.test.ts
```

Expected: the static fixtures pass the exact reviewed Task-5 decoders, with
every unknown-key mutation rejected. Because Task 5 is already reviewed, do not
manufacture a missing-file red; a real decoder/fixture mismatch is a Task-5 or
frozen-contract failure and must be repaired in its owning task.

## Step 3: Write the complete public-RPC database E2E

- [ ] Create `db/tests/test_ppl_offer_m1_e2e.py` as a self-contained
  pytest/psycopg suite. It imports no helper from another PPL test and uses
  public RPCs for the business workflow plus only the explicitly named internal
  as-of verification helper and catalog assertions. Define exact helpers `cmd`, `auth`,
  `reset_auth`, `rpc`, `data`, `seed_references`, `vendor_choice`,
  `create_offers`, `activate_synthetic_policy`, `record_scenario`,
  `exhaust_read`, and `write_artifact` in that file.

The main test must execute these assertions in order:

1. Insert exactly one active synthetic owner; assert the active member and
   active owner counts are both exactly one. The nonmember UUID has no row; do
   not insert another active member in the main test.
2. Seed only synthetic channel/product/program/slot references.
3. Through public RPCs, create one vendor, one choice set, three offers, and one
   second revision; assert heads and append-only counts.
4. Complete the reviewed synthetic owner-settings draft through public RPCs,
   review it as the same owner, and activate the `single_owner_v1`/`manual_only`
   policy. These are test-only and do not represent a real owner business
   ruling or activation.
5. Read formula/rule/method inputs through public
   `get_ppl_scenario_requirements`, record one complete manual scenario set per
   current offer, seal once, retry the same command UUID/envelope, and assert
   `replayed` changes false→true while `data` is byte-equivalent as JSON.
6. Recover that command by actor/operation/UUID and require `state=applied` plus
   the replay envelope. Recover a fresh UUID and require locked
   `confirmed_absent` with `response:null`.
7. Assert exactly one evaluation batch and one matching trust evidence root.
8. Create a later offer revision, call the internal as-of helper only as
   superuser for verification, and require the old cutoff snapshot hash and
   offer IDs to remain stable.
9. Reject an owner decision bound to the stale batch. Record a scenario for the
   later revision, reseal, and require three server actions.
10. Probe each otherwise eligible owner decision inside a rolled-back
    transaction; then submit two eligible decisions concurrently through two
    authenticated connections. Require one winner, the exact serialized loser
    `PPL_STALE_EVALUATION`, one booking, committed amount within the synthetic
    policy, and idempotent replay of the winner.
11. Exhaust reference, scenario-requirement, choice-card, comparison, evidence,
    and history pagination with `limit=1`; retain identical headers/snapshot,
    reject duplicate IDs, and require terminal `next_cursor:null`.
12. Authenticate the no-row nonmember and require no commercial data and false
    capabilities. Put viewer capability in a separate fresh test with exactly
    two active members (one owner, one viewer), so the main one-owner invariant
    is never weakened.
13. Assert no placement/allocation/outcome/provider row is created.
14. If `PPL_E2E_OUTPUT` is set, require the lexical ignored root to be a real
    directory whose strict realpath is unchanged, require both lexical and
    resolved containment for an absolute nonsymlink output, reject a root or
    descendant symlink escape, refuse a pre-existing file, and write exactly:

```json
{"artifact_schema_version":1,"contract_version":"ppl-offer-api-v1","source":"synthetic_db_e2e","comparison_response":{}}
```

After separately exhausting the `limit=1` pagination path, issue one final
`get_ppl_offer_comparison` request with `limit=50`, require all three items and
`next_cursor:null`, and write that exact unchanged public read envelope as
`comparison_response`. It is never a client-assembled page or direct table
projection. Use a fixed local scratch DSN formed from the validated test
database name; do not reuse a connection object's passwordless DSN.

- [ ] Run the completed acceptance file. Because Tasks 1–5 already have GO,
  do not manufacture a failure to make this acceptance-only test appear red:

```bash
RUN_DIR="$PWD/.superpowers/sdd/ppl-offer-decision-m1/acceptance-red"
mkdir -p "$RUN_DIR"
test ! -e "$RUN_DIR/e2e-comparison.json"
PPL_E2E_OUTPUT="$RUN_DIR/e2e-comparison.json" \
  /Users/hyungkoookkim/evidence-ledger/.venv/bin/python -m pytest \
  db/tests/test_ppl_offer_m1_e2e.py -q
```

Expected: all tests pass and exactly one nonempty ignored artifact is written.
A collection error, fixture exception, assertion optimization, extra member,
or artifact written before the test passes blocks Task 6.

## Step 4: Bind Gate D to executable import parity or exact absence

- [ ] Create `import/tests/test_ppl_offer_contract_parity.py`. At module load,
  require `PPL_GATE_D` to be exactly `manual_only`; any missing/other value is
  a hard error for this accepted route.

The selected `manual_only` branch records the already accepted wire status by
activating one complete synthetic `single_owner_v1` draft in the fresh test
database and reads it back through `get_ppl_decision_capabilities`. Those test
rows prove runtime behavior only; the ignored acceptance record separately
cites the accepted one-user/manual-only route evidence. A future
`manual_csv_xlsx` branch must arrive with its own reviewed ruling and Task-4 GO.

For `manual_only`, the test must require:

- capability `initial_format_status=manual_only`;
- every Task-4-created production path from the Task-4 plan absent;
- `to_regprocedure('biz.approve_ppl_offer_import(jsonb)') is null`;
- no import UI or import RPC call under `web/src`;
- the frozen superset API still documents `approve_ppl_offer_import`;
- the file-lane parity test is the sole expected skip, with reason exactly
  `Gate D manual_only: Task 4 SKIPPED-NOT-APPLICABLE`.

A future `manual_csv_xlsx` acceptance requires its own reviewed Task-4
implementation, ruling, replacement parity test, and route. It is not selected
or executable by changing this run's environment variable.

- [ ] Run exactly the accepted branch:

```bash
PPL_GATE_D=manual_only \
  /Users/hyungkoookkim/evidence-ledger/.venv/bin/python -m pytest \
  import/tests/test_ppl_offer_contract_parity.py -q
```

Expected: `manual_only` has one exact expected skip. Any other skip blocks
acceptance.

## Step 5: Consume the ignored database artifact in the reviewed web decoder

- [ ] Create `web/acceptance/db-artifact.test.ts` with this complete body:

```ts
import { readFileSync, realpathSync } from "node:fs";
import { dirname, resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";

import { decodeReadResponse } from "../src/api/decoders";

const WEB_ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const REPO_ROOT = resolve(WEB_ROOT, "..");
const LEXICAL_ROOT = resolve(REPO_ROOT, ".superpowers/sdd/ppl-offer-decision-m1");

function resolveAcceptanceRoot(
  marker: string | undefined,
  resolvePath: (path: string) => string = realpathSync,
): string | null {
  if (marker !== "1") return null;
  const physicalRoot = resolvePath(LEXICAL_ROOT);
  if (physicalRoot !== LEXICAL_ROOT) {
    throw new Error("acceptance scratch root must not be a symlink");
  }
  return physicalRoot;
}

function exactObject(value: unknown): Record<string, unknown> {
  if (typeof value !== "object" || value === null || Array.isArray(value)) {
    throw new Error("acceptance artifact must be an object");
  }
  return value as Record<string, unknown>;
}

describe("database-to-web PPL contract", () => {
  it("reads the synthetic comparison only in the dedicated acceptance run", () => {
    const marker = process.env.PPL_TASK6_ACCEPTANCE;
    if (marker !== "1") {
      let resolvedScratch = false;
      expect(resolveAcceptanceRoot(marker, () => {
        resolvedScratch = true;
        throw new Error("default collection must not resolve acceptance scratch");
      })).toBeNull();
      expect(resolvedScratch).toBe(false);
      expect(() => resolveAcceptanceRoot("1", () => "/tmp/outside")).toThrow(
        "acceptance scratch root must not be a symlink",
      );
      expect(process.env.PPL_E2E_INPUT).toBeUndefined();
      return;
    }
    const allowedRoot = resolveAcceptanceRoot(marker);
    if (allowedRoot === null) throw new Error("acceptance scratch is unavailable");
    const configured = process.env.PPL_E2E_INPUT;
    if (configured === undefined || !configured.startsWith("/")) {
      throw new Error("PPL_E2E_INPUT must be an absolute path");
    }
    const lexicalInput = resolve(configured);
    if (
      lexicalInput !== configured
      || !lexicalInput.startsWith(`${LEXICAL_ROOT}${sep}`)
    ) {
      throw new Error("PPL_E2E_INPUT is outside ignored acceptance scratch");
    }
    const input = realpathSync(lexicalInput);
    if (!input.startsWith(`${allowedRoot}${sep}`)) {
      throw new Error("PPL_E2E_INPUT is outside ignored acceptance scratch");
    }
    const artifact = exactObject(JSON.parse(readFileSync(input, "utf8")));
    expect(Object.keys(artifact).sort()).toEqual([
      "artifact_schema_version",
      "comparison_response",
      "contract_version",
      "source",
    ]);
    expect(artifact.artifact_schema_version).toBe(1);
    expect(artifact.contract_version).toBe("ppl-offer-api-v1");
    expect(artifact.source).toBe("synthetic_db_e2e");
    const decoded = decodeReadResponse(
      "get_ppl_offer_comparison",
      artifact.comparison_response,
    );
    expect(decoded.schema_version).toBe(1);
    expect(decoded.warnings).toEqual([]);
  });
});
```

Default collection never resolves the ignored directory. The dedicated branch
requires both lexical and resolved containment and rejects a symlinked scratch
root before reading. The local cast is only from a just-validated generic
object to inspect its four artifact wrapper keys; it never casts the
comparison. The reviewed strict decoder owns all business DTO validation.

- [ ] Run the dynamic parity gate with the artifact produced by Step 3:

```bash
cd web
PPL_E2E_INPUT="$RUN_DIR/e2e-comparison.json" \
  ./node_modules/.bin/vitest run --config vitest.acceptance.config.ts \
  acceptance/db-artifact.test.ts
```

Expected: one passing test, zero skips. A missing/pre-existing/untrusted-path
artifact or malformed server response blocks acceptance.

## Step 6: Run one seed-free scratch-database acceptance sequence

- [ ] From the repository root, use this exact sequence. Set `PPL_GATE_D` only
  from the recorded owner ruling. The local Supabase services must already be
  healthy. Do not stop, start, reset, seed, prune, or otherwise mutate the
  developer/default database; pytest creates and drops its own scratch
  databases.

```bash
set -euo pipefail
ROOT="$(env -u GIT_INDEX_FILE git rev-parse --show-toplevel)"
cd "$ROOT"
PPL_GATE_D=manual_only
PYTHON=/Users/hyungkoookkim/evidence-ledger/.venv/bin/python
test -x "$PYTHON"
"$PYTHON" -c '
import sys
if sys.flags.optimize != 0:
    raise SystemExit("optimized assertions are forbidden")
if sys.version_info < (3, 11):
    raise SystemExit("Python 3.11 or newer is required")
import psycopg
import pytest
'
node -e 'const [major,minor]=process.versions.node.split(".").map(Number);if(major<22||(major===22&&minor<12))process.exit(1)'

supabase status >/dev/null

RUN_ID="$($PYTHON -c 'import uuid; print(uuid.uuid4())')"
RUN_DIR="$ROOT/.superpowers/sdd/ppl-offer-decision-m1/acceptance-$RUN_ID"
mkdir -p "$RUN_DIR"
E2E_ARTIFACT="$RUN_DIR/e2e-comparison.json"
test ! -e "$E2E_ARTIFACT"

PPL_E2E_OUTPUT="$E2E_ARTIFACT" "$PYTHON" -m pytest \
  db/tests/test_ppl_offer_m1_e2e.py -q
test -s "$E2E_ARTIFACT"

"$PYTHON" -m pytest db/tests -q
PPL_GATE_D="$PPL_GATE_D" "$PYTHON" -m pytest import/tests -q
"$PYTHON" -m pytest tests/unit -q
"$PYTHON" -m pytest tests/unit --runxfail -q

cd web
test -d node_modules
./node_modules/.bin/playwright --version
npm run test
npm run build:ci
PPL_E2E_INPUT="$E2E_ARTIFACT" \
  ./node_modules/.bin/vitest run --config vitest.acceptance.config.ts
npm run test:e2e
cd ..

"$PYTHON" scripts/ci_smoke.py
env -u GIT_INDEX_FILE git diff --check
env -u GIT_INDEX_FILE git status --short --branch
```

Expected: every command exits zero. `manual_only` has only the one documented
import-parity skip. Browser tests make no unmocked Supabase request. Record the
accepted Gate-D value, exact pass/skip counts,
artifact SHA-256, and commands in `$RUN_DIR/acceptance.md`. The directory stays
ignored and contains synthetic evidence only.

## Step 7: Run explicit privilege, absence, storage, and frozen-client gates

- [ ] Run the executable database grant/RLS/receipt pins and source scans:

```bash
/Users/hyungkoookkim/evidence-ledger/.venv/bin/python -m pytest \
  db/tests/test_rls_grants.py \
  db/tests/test_ppl_offer_api_contract.py \
  db/tests/test_ppl_offer_write_path.py \
  db/tests/test_ppl_offer_evaluation.py -q
rg -n '^\s*schemas\s*=' supabase/config.toml
rg -n '\.from\(' web/src --glob '!**/*.test.*'
rg -n 'dangerouslySetInnerHTML|sb_secret_[A-Za-z0-9_-]{16,}|eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+|BEGIN [A-Z ]*PRIVATE KEY' \
  web/src web/public --glob '!**/*.test.*'
rg -n -i 'labangba|naver.*datalab|cookie|captcha|scrap|provider.*(url|key)' \
  supabase import scripts tests web
env -u GIT_INDEX_FILE git ls-files 'data/**' '*.xlsx' \
  'ios/EvidenceLedger/Sources/Config.plist' 'web/.env.local'
BASE="$(cat .superpowers/sdd/ppl-offer-decision-m1/task5-base.txt)"
test -z "$(env -u GIT_INDEX_FILE git diff --name-only "$BASE" -- ios)"
```

Expected: database pins pass. Exposed schemas remain the reviewed public set;
`app` and `decision` are absent. Direct web table access, secrets, provider
collection code, tracked real-data/config files, and iOS changes are absent
after contextual review. The only client-visible RPCs are the frozen ordinary
allowlist; operations-only RPCs remain absent from web production source.

## Step 8: Define the final-byte advisory review contract

- [ ] Only after Step 9 truth sync and its final gate refresh, launch two fresh
  read-only reviews over the exact final uncommitted bytes: one specification
  review and one code-quality/security review. Require each to classify
  Critical/Important/Nit findings across:

  - contract hash, closed schemas, errors, scalars, and pagination;
  - authorization-before-parse, RLS, grants, view nesting, and receipt privacy;
  - revisions, concurrency, VAT/formula/action/rounding, cutoff, and hash;
  - Gate-D ruling, import prevalidation/atomicity/evidence or exact absence;
  - static fixture extraction and database-to-web decoder parity;
  - session clearing, actor-scoped recovery, body-lost retirement, and UUID use;
  - Korean workflow, accessibility, storage/cache absence, PWA update/offline;
  - provider, real-data, credential, iOS-change, deployment, push, and merge
    absence.

Record both dispositions and file:line evidence in the ignored run directory
and verify both reviewer processes exit. Resolve every Critical or Important
finding inside scope before the sole commit. A Task-1–5 finding returns to that
task and restarts Step 6. A Task-6 finding is fixed before the sole Task-6
commit and also restarts Step 6.

## Step 9: Synchronize local truth without claiming activation

- [ ] Only after fresh acceptance:

  - update `docs/MANUAL.md` PPL workflow markers to
    `[로컬 검증 완료·활성화 전]`; retain provider, probability, comparable,
    outcome, chat, learning, and model work as planned/unavailable;
  - document Node `>=22.12.0`, locked dependency posture, tests, build, preview, recovery,
    offline behavior, Gate-D local operation, and troubleshooting in
    `OPERATIONS.md`; keep deployment/Auth/user/physical-install instructions
    under a clearly blocked activation section;
  - update `ARCHITECTURE.md` topology, entry points, read/write paths, module
    map, invariants, and command-backed counts; preserve the existing iOS
    topology as historical/current separate functionality;
  - update `README.md` to describe a human-owned, server-calculated local PWA,
    not an autonomous purchase or probabilistic recommendation;
  - check only master-plan boxes actually proven locally and add a distinct
    unchecked activation gate.

Use producing commands next to any count per R-EVIDENCE. Do not convert local
preview/installability evidence into `[사용 가능]`, deployment, managed-user,
or physical-device claims.

- [ ] Rerun documentation and aggregate gates after truth edits:

```bash
/Users/hyungkoookkim/evidence-ledger/.venv/bin/python scripts/ci_smoke.py
cd web
npm run test:all
npm run build:ci
cd ..
rg -n '\[사용 가능\]' docs/MANUAL.md
env -u GIT_INDEX_FILE git diff --check
```

Expected: smoke/web gates pass. Any `[사용 가능]` match must be unrelated
pre-existing functionality supported by current evidence; no new PPL decision
screen or activation claim uses it.

- [ ] With the truth-synchronized gates green, execute both Step-8 advisory
  reviews over these final bytes and resolve every material finding before
  staging.

## Step 10: Review, make one local acceptance commit, and stop

- [ ] Inspect exact scope and staged paths:

```bash
env -u GIT_INDEX_FILE git diff --stat
env -u GIT_INDEX_FILE git diff --check
env -u GIT_INDEX_FILE git status --short --branch
test -z "$(env -u GIT_INDEX_FILE git diff --name-only -- ios)"
```

- [ ] After Task-6 spec and code-quality reviews return GO, stage only the named
  Task-6 fixture/test/acceptance/truth files. Never stage ignored run artifacts:

```bash
env -u GIT_INDEX_FILE git add \
  scripts/extract_ppl_offer_api_golden.py \
  tests/unit/test_ppl_offer_api_golden.py \
  tests/fixtures/ppl_offer_api_v1 \
  db/tests/test_ppl_offer_m1_e2e.py \
  import/tests/test_ppl_offer_contract_parity.py \
  web/vitest.acceptance.config.ts web/acceptance \
  ARCHITECTURE.md OPERATIONS.md docs/MANUAL.md README.md \
  docs/superpowers/plans/2026-07-17-ppl-offer-decision-engine-milestone1.md \
  docs/superpowers/plans/2026-07-17-ppl-offer-task6-acceptance.md
env -u GIT_INDEX_FILE git diff --cached --name-status
env -u GIT_INDEX_FILE git commit -m "test: accept PPL offer decision milestone locally"
```

Expected: one reviewed local Task-6 commit, no iOS/scratch/real-data path, and a
clean task-owned diff. Do not push or merge.

Stop and request a separate owner-authorized activation task. That later task
must choose the HTTPS host/origin, deploy the exact reviewed static build,
configure managed signup/anonymous/redirect settings, verify the approved one
owner account and role boundaries, install/relaunch/update/logout in physical Microsoft
Edge on the Windows laptop, and record rollback/backup/monitoring/support
evidence. None of those external effects or claims is implied by local Task-6
GO.
