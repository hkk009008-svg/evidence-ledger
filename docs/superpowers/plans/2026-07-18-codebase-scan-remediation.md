# Codebase Scan Remediation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make the staged governance retirement internally consistent, fix the real leap-day profiler crash, and make both agency propose-only CLIs apply the same ADR-006 checklist policy.

**Architecture:** Preserve the existing staged deletions and append a narrow superseding ADR rather than rewriting history. Fix the profiler at its invalid year-shift boundary. Keep `load_agency.propose_agency` as the single proposal-policy implementation and have the standalone parser CLI call it lazily, leaving parsing and database access separate.

**Tech Stack:** Python 3, pytest, openpyxl, Swift/XCTest, Markdown ADRs, repository smoke gates.

## Global Constraints

- Preserve every pre-existing staged deletion and modification; do not restore, rewrite, or absorb unrelated user changes.
- Prefix ordinary Git and pytest commands with `env -u GIT_INDEX_FILE` where applicable.
- Use red-green TDD for both Python behavior changes.
- Keep real workbooks and generated business-data reports out of Git.
- Do not change the iOS models or views.
- Do not commit, merge, push, or publish without a separate user authorization.
- Keep `DECISIONS.md` append-only: ADR-001 remains unchanged and ADR-008 records its partial supersession.

## File Structure

- `import/tests/test_profile_agency_workbook.py`: new leap-day profiler regression.
- `import/profile_agency_workbook.py`: guarded year correction.
- `import/tests/test_parse_agency_schedule.py`: standalone CLI policy regression.
- `import/parse_agency_schedule.py`: canonical proposal-policy use and exclusion warnings.
- `DECISIONS.md`: append ADR-008.
- `ARCHITECTURE.md`: remove dead Claude-process claims, index ADR-008, and refresh import-suite facts.
- `OPERATIONS.md`: replace automatic SessionStart-hook instructions with the explicit smoke command.
- `RUNBOOK-DAILY.md`: route process questions to retained live documents and commands.
- `coordination/presence/README.md`: remove the dead `CLAUDE.md` reference.

---

### Task 1: Guard leap-day profiling

**Files:**
- Create: `import/tests/test_profile_agency_workbook.py`
- Modify: `import/profile_agency_workbook.py:132-139`

**Interfaces:**
- Consumes: `profile_agency_workbook.profile(path: str | Path) -> dict`.
- Produces: unchanged profile schema; invalid `+1 year` correction leaves the original date and records no year bug.

- [ ] **Step 1: Write the failing leap-day regression**

```python
import datetime as dt
import pathlib
import sys

import openpyxl

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from profile_agency_workbook import profile  # noqa: E402


def test_leap_day_with_mismatched_weekday_is_not_false_corrected(tmp_path):
    path = tmp_path / "leap-day-agency.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "PS 0228"
    ws.append(["날짜", "요일", "홈쇼핑 방송"])
    ws.append([dt.datetime(2028, 2, 29), "월", "GS 1200"])
    wb.save(path)

    result = profile(path)

    assert result["summary"]["year_bug_count"] == 0
    assert result["sheet_stats"][0]["date_min"] == "2028-02-29"
    assert result["sheet_stats"][0]["date_max"] == "2028-02-29"
```

- [ ] **Step 2: Run the regression and verify RED**

Run:

```bash
env -u GIT_INDEX_FILE .venv/bin/python -m pytest \
  import/tests/test_profile_agency_workbook.py -q
```

Expected: FAIL at `profile_agency_workbook.py:135` with `ValueError` because
`2028-02-29` cannot be replaced with year 2029.

- [ ] **Step 3: Add the minimal guard**

Replace the unguarded correction block with:

```python
                if d.weekday() != WD[wd_s]:
                    try:
                        corr = d.replace(year=d.year + 1)
                    except ValueError:
                        corr = None
                    if corr is not None and corr.weekday() == WD[wd_s]:
                        year_bugs.append([name, row[0].row, str(d), wd_s, str(corr)])
                        d = corr
                        n_yearbug += 1
```

- [ ] **Step 4: Verify GREEN and the existing parser date tests**

Run:

```bash
env -u GIT_INDEX_FILE .venv/bin/python -m pytest \
  import/tests/test_profile_agency_workbook.py \
  import/tests/test_parse_agency_schedule.py -q
```

Expected: both files pass with no warnings.

- [ ] **Step 5: Review checkpoint**

Run `env -u GIT_INDEX_FILE git diff -- import/profile_agency_workbook.py import/tests/test_profile_agency_workbook.py` and confirm the diff contains only the regression and minimal guard. Do not commit.

---

### Task 2: Canonicalize the standalone agency checklist

**Files:**
- Modify: `import/tests/test_parse_agency_schedule.py:1-12,334-355`
- Modify: `import/parse_agency_schedule.py:611-630,653-678`

**Interfaces:**
- Consumes: `load_agency.propose_agency(output)`, `agency_channel_exclusions(output)`, and `agency_product_exclusions(output)`.
- Produces: the same three CSV paths as before; `agency_merges.csv` now follows ADR-006 and includes product rows.

- [ ] **Step 1: Add the failing CLI policy regression**

Add `csv`, `parse_agency_schedule as agency_parser`, and
`AgencyPlacementRow` to the test imports, then add:

```python
def _cli_row(source_ref, *, item, channel, company, show, agency):
    return AgencyPlacementRow(
        source_ref=source_ref,
        family="PS",
        item_raw=item,
        air_date=datetime.date(2026, 1, 3),
        overnight=False,
        weekday_ok=True,
        ppl_show_raw=show,
        ppl_qualifier=None,
        channel_raw=channel,
        start_time_raw="09:00",
        company_raw=company,
        issue_raw=None,
        cost=100,
        agency_raw=agency,
        note_raw=None,
        snapshot_date=datetime.date(2026, 1, 2),
    )


def test_cli_merge_checklist_uses_adr006_policy(tmp_path, monkeypatch, capsys):
    rows = [
        _cli_row("PS 0102!r2", item="PS", channel="GS", company="NS 불가",
                 show="쇼A", agency="유안"),
        _cli_row("PS 0102!r3", item="미정", channel="NS", company="농",
                 show="쇼B", agency="이안"),
    ]
    parsed = AgencyParseOutput(snapshots=[], collapsed=rows,
                               anomalies=[], all_rows=rows)
    monkeypatch.setattr(agency_parser, "parse", lambda _: parsed)
    out_dir = tmp_path / "agency-out"

    agency_parser.main(["ignored.xlsx", "--out-dir", str(out_dir)])

    with (out_dir / "agency_merges.csv").open(
            newline="", encoding="utf-8-sig") as handle:
        checklist = list(csv.DictReader(handle))
    pairs = {(row["entity_type"], row["variant"]) for row in checklist}
    assert {row["entity_type"] for row in checklist} == {
        "channel", "product", "tv_show", "producer",
    }
    assert ("channel", "농") in pairs
    assert ("channel", "NS 불가") not in pairs
    assert ("product", "PS") in pairs
    assert ("product", "미정") not in pairs
    stdout = capsys.readouterr().out
    assert "홈쇼핑사 열 메모 1종 채널 후보에서 제외" in stdout
    assert "상품 placeholder 1종 상품 후보에서 제외" in stdout
```

- [ ] **Step 2: Run the CLI regression and verify RED**

Run:

```bash
env -u GIT_INDEX_FILE .venv/bin/python -m pytest \
  import/tests/test_parse_agency_schedule.py::test_cli_merge_checklist_uses_adr006_policy -q
```

Expected: FAIL because the current CLI includes `NS 불가`, emits no product
rows, and prints no ADR-006 exclusion warnings.

- [ ] **Step 3: Replace raw-stream checklist generation with canonical policy**

Inside `main()`, after parsing, add the lazy import and canonical proposal:

```python
    from load_agency import (  # lazy: parser imports stay DB-independent
        agency_channel_exclusions,
        agency_product_exclusions,
        propose_agency,
    )

    merges = propose_agency(output)
    write_checklist(merges, out_dir / "agency_merges.csv")

    memos = agency_channel_exclusions(output)
    if memos:
        names = ", ".join(f"{v}={n}" for v, n in sorted(memos.items()))
        print(f"경고: 홈쇼핑사 열 메모 {len(memos)}종 채널 후보에서 제외 "
              f"({names}) — ADR-006 seam 1")
    placeholders = agency_product_exclusions(output)
    if placeholders:
        names = ", ".join(f"{v}={n}" for v, n in sorted(placeholders.items()))
        print(f"경고: 상품 placeholder {len(placeholders)}종 상품 후보에서 제외 "
              f"({names}) — ADR-006 seam 4")
```

Remove the local `_group()` loop from `main()`. Keep `entity_streams()` but
expand its docstring to say it is a raw compatibility stream and must not be
used to generate an owner-signable ADR-006 checklist. Remove the now-unused
`MergeRow` and `_group` imports from `parse_agency_schedule.py`, retaining only
`write_checklist` from `propose_merges`.

- [ ] **Step 4: Verify GREEN and canonical loader-policy tests**

Run:

```bash
env -u GIT_INDEX_FILE .venv/bin/python -m pytest \
  import/tests/test_parse_agency_schedule.py \
  import/tests/test_load_agency_unit.py -q
```

Expected: both files pass; the direct CLI regression observes four entity
types and both warnings.

- [ ] **Step 5: Review checkpoint**

Run `env -u GIT_INDEX_FILE git diff -- import/parse_agency_schedule.py import/tests/test_parse_agency_schedule.py` and confirm the signed-load path is untouched. Do not commit.

---

### Task 3: Record and propagate the governance retirement

**Files:**
- Modify: `DECISIONS.md` (append only)
- Modify: `ARCHITECTURE.md:3-25,195-220,338-345`
- Modify: `OPERATIONS.md:325-337,426-427`
- Modify: `RUNBOOK-DAILY.md:39-50`
- Modify: `coordination/presence/README.md:18-21`

**Interfaces:**
- Consumes: approved decision to preserve the staged retirement.
- Produces: ADR-008 plus live operational documentation with no dead process links.

- [ ] **Step 1: Append ADR-008 without editing ADR-001**

Append this decision to `DECISIONS.md`:

```markdown

---

## ADR-008: Retire Claude-specific process surfaces; retain executable governance (2026-07-18)

**Status:** Accepted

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
```

- [ ] **Step 2: Update the retained documentation**

Make these exact semantic replacements:

- `ARCHITECTURE.md`: name `ARCHITECTURE.md`, `OPERATIONS.md`, and executable
  gates as the truth/process layers; rename the governance subsystem to
  “gates and CI”; replace the former-hooks placeholder with the explicit smoke
  command and ADR-008 tradeoff; add ADR-008 to the decision index and mark the
  Claude-specific portion of ADR-001 superseded.
- `OPERATIONS.md`: rename “automatic” session smoke to “explicit”; remove the
  dead hook behavior and bad-bootstrap-hint discussion; state the command,
  expected final `OK`, and the lack of automatic local enforcement; replace
  the logging bullet with the direct smoke output behavior.
- `RUNBOOK-DAILY.md`: route session startup, multi-task planning, Git sharp
  edges, measurement evidence, and decision provenance to retained files and
  commands (`RUNBOOK-DAILY.md`, `OPERATIONS.md`, `ARCHITECTURE.md`, and
  `DECISIONS.md`).
- `coordination/presence/README.md`: replace the `CLAUDE.md` link with ADR-008
  and the retained single-controller/collision-signal description.

- [ ] **Step 3: Prove no live dead references remain**

Run:

```bash
rg -n "CLAUDE\.md|AGENTS\.md|docs/protocol/claude|PROTOCOL-RULES-LOG|\.claude/hooks" \
  ARCHITECTURE.md OPERATIONS.md RUNBOOK-DAILY.md coordination
```

Expected: no live documentation matches. Historical mentions in
`DECISIONS.md` are allowed and intentionally excluded from this command.

- [ ] **Step 4: Run documentation gates**

Run:

```bash
env -u GIT_INDEX_FILE .venv/bin/python scripts/check_doc_claims.py ARCHITECTURE.md
env -u GIT_INDEX_FILE .venv/bin/python scripts/ci_smoke.py
```

Expected: anchor checks pass and smoke ends with `OK`.

- [ ] **Step 5: Review checkpoint**

Run `env -u GIT_INDEX_FILE git diff -- DECISIONS.md ARCHITECTURE.md OPERATIONS.md RUNBOOK-DAILY.md coordination/presence/README.md` and confirm ADR-001 is unchanged. Do not commit.

---

### Task 4: Refresh complete validation truth

**Files:**
- Modify: `ARCHITECTURE.md:60,170,213,334` with observed import count/timing only

**Interfaces:**
- Consumes: completed Tasks 1-3 and the full local verification output.
- Produces: one complete, current verification inventory and final review evidence.

- [ ] **Step 1: Run all Python lanes separately**

```bash
env -u GIT_INDEX_FILE .venv/bin/python scripts/ci_smoke.py
env -u GIT_INDEX_FILE .venv/bin/python -m pytest tests/unit -q
env -u GIT_INDEX_FILE .venv/bin/python -m pytest db/tests -q
env -u GIT_INDEX_FILE .venv/bin/python -m pytest import/tests -q
```

Expected: smoke `OK`; unit 49 pass; DB 78 pass; import count increases by the
two new regressions and all pass.

- [ ] **Step 2: Run iOS tests with simulator access**

```bash
env -u GIT_INDEX_FILE xcodebuild \
  -project ios/EvidenceLedger/EvidenceLedger.xcodeproj \
  -scheme EvidenceLedger \
  -destination 'platform=iOS Simulator,name=iPhone 17 Pro' test
```

Expected: 7 tests, 0 failures, `** TEST SUCCEEDED **`. If sandboxed Xcode
caches or CoreSimulator are denied, rerun the identical command with approved
simulator/cache access; do not classify that denial as an app regression.

- [ ] **Step 3: Update only measured architecture facts**

Replace the old import count and timing in `ARCHITECTURE.md` with the exact
values from Step 1. Keep `tests/unit` separate from `ci_smoke.py` and retain the
DB suite's live-stack wording.

- [ ] **Step 4: Run final repository checks**

```bash
env -u GIT_INDEX_FILE .venv/bin/python scripts/ci_smoke.py
env -u GIT_INDEX_FILE git diff --check
env -u GIT_INDEX_FILE git status --short --branch
env -u GIT_INDEX_FILE git diff --cached --name-status
```

Expected: smoke `OK`, no whitespace errors, pre-existing staged deletions
remain staged, and all newly created remediation files remain visible for
review without any commit or publication.

- [ ] **Step 5: Final handoff**

Report the exact test counts, the real profiler and CLI behavior changes, the
ADR-008 governance disposition, and the unchanged iOS product decision. List
all files changed and explicitly state that no commit, merge, or push occurred.
