# About this document

This file is the **agent-agnostic root** for AI coding tools working in this
repo (Codex, Cursor, Aider, Copilot, Claude Code, etc.). Everything below is
the agent-agnostic project guide — canonical project facts plus the discipline
that ships clean code here.

**Claude Code specifically:** `CLAUDE.md` is the Claude-specific companion.
It mirrors this file's discipline section using Claude's actual tool mechanics
(subagent dispatch, `Skill` invocation, `AskUserQuestion`, background tasks).
Claude Code agents read **both** files; this one defines the principles,
`CLAUDE.md` defines the mechanics.

**Codex specifically:** Codex reads this file directly. In this repo Codex is
the **standing independent verifier** (R-CODEX-VERIFY below): it runs read-only
(`codex exec --sandbox read-only`), re-derives verdicts from the actual diff
and a fresh test run, and never trusts the implementer's prose report. Codex
holds no push, commit, or spend authority.

**Non-Claude agents:** read this file as your source of truth. Translate the
principles ("fresh context per task", "two-stage review", "verify-before-acting")
into your tool's analogous mechanisms (new chat session, manual diff review,
`git grep` for verification, etc.).

# Session-start protocol (read me first)

**Truth lives in `ARCHITECTURE.md` at the repo root.** This file (AGENTS.md)
is the *process layer* — agent-agnostic principles (multi-task orchestration,
session discipline) shared by all AI coding tools. `ARCHITECTURE.md` is the
*truth layer* — verified facts about the project, with file:line references and
a smoke-invariants section. When they disagree about facts, `ARCHITECTURE.md` wins.

Both files drift from the actual code between sessions. Before doing any
non-trivial work, verify against current source. If a claim is stale,
**fix the relevant file in the same change** that exposes the staleness —
don't let a wrong claim survive your session.

Trust the code; update the prose when it diverges.

**Binding state (2026-07-03, ADR-001):** `ARCHITECTURE.md` and `OPERATIONS.md`
are still unfilled skeletons from the governance-bundle bind. Until the fill
session lands, the approved design spec
(`docs/superpowers/specs/2026-07-02-evidence-ledger-design.md`) + `README.md`
are the working truth layer. Skeleton placeholder tokens are tracked by
`scripts/check_placeholders.py` via `scripts/placeholder_allowlist.txt` —
the allowlist is the binding-debt meter (empty allowlist = fully bound).

## Load policy (how to use this file)

This file is an **operative router**: it holds only what must be active *before
you know the task*. Everything task-specific lives in linked docs, pulled on demand.

- Do NOT read linked protocol docs at session start.
- Read a linked doc only when its trigger fires.
- When dispatching a subagent, include only the relevant rule IDs + the task
  brief — never inherited doctrine. Subagents prefix all git with
  `env -u GIT_INDEX_FILE` (subagent shell state does not persist).

## R-START — session-start checklist
Scope: both
Trigger: start of every session, before non-trivial work.
Action: (1) Run the project smoke block — `.venv/bin/python scripts/ci_smoke.py`; if it
fails, the doc is stale OR the working tree is broken — fix one before proceeding.
(2) Skim `ARCHITECTURE.md` §2 topology; spot-check
`ls import/ supabase/migrations/ ios/EvidenceLedger/Sources/ db/tests/`.
(3) `git log --oneline -20`; if a commit touched a module documented in
`ARCHITECTURE.md` since its `*Last verified:*` footer, re-read that section
against the code. (4) If you find a stale claim, fix `ARCHITECTURE.md` first,
in the same commit (or a `docs:` prep commit right before) the task lands.
Evidence: smoke output captured; the fixing commit when a claim was stale.
Details: docs/protocol/claude/core.md

# Data protection (R-DATA — real business data is NEVER committed)
Scope: both
Trigger: any commit, fixture, test, doc, or log that could carry business data.
Action: real business data never enters git history. `data/` and `*.xlsx`
(the 홈쇼핑분석 workbooks and any other real workbook) plus
`ios/EvidenceLedger/Sources/Config.plist` (Supabase keys) are gitignored —
see the `.gitignore` block headed "real business data: NEVER committed
(spec Global Constraint)" (`data/`, `*.xlsx`) and the xcode block
(`Config.plist`). Never `git add -f` past those patterns; never paste real
revenue/cost/rate figures into committed docs, tests, or fixtures. Tests and
screens use synthetic fixtures only until the T14 owner gate
(docs/HANDOFF-phase1-2026-07-02.md) approves real-data import.
Evidence: `git show --stat` before push shows no data paths; the .gitignore block.

# The owners' intent for this app (read the design spec)

**The owner-approved design spec —
[docs/superpowers/specs/2026-07-02-evidence-ledger-design.md](docs/superpowers/specs/2026-07-02-evidence-ledger-design.md)
— is the canonical expression of the owners' intent.** Read it early to
internalize *what we build*: a two-user, trust-first home-shopping P&L system
of record + evidence-grounded AI assistant (spec §1 purpose, §4 data model,
§5 trust fences, §13 build phases). `docs/MANUAL.md` is the Korean owner-facing
manual — keep it true as screens ship (same staleness discipline as
`ARCHITECTURE.md`; plain-text status markers, no emoji). When a decision trades
off against a trust fence or an owner-stated need, **surface it rather than
silently making the call.**

# Repo doc map

| Need to | Read |
|---|---|
| Get oriented (purpose + quick start) | [README.md](README.md) |
| Understand the code (verified truth — what's where, what does what) | [ARCHITECTURE.md](ARCHITECTURE.md) |
| See the approved design (architecture, data model, trust fences, phases) | [docs/superpowers/specs/2026-07-02-evidence-ledger-design.md](docs/superpowers/specs/2026-07-02-evidence-ledger-design.md) |
| Read the owner manual (Korean, user-facing) | [docs/MANUAL.md](docs/MANUAL.md) |
| See where Phase 1 stands + the T14 owner-gate agenda | [docs/HANDOFF-phase1-2026-07-02.md](docs/HANDOFF-phase1-2026-07-02.md) |
| Run / configure / troubleshoot | [OPERATIONS.md](OPERATIONS.md) |
| See WHY the architecture is shaped this way (ADR log) | [DECISIONS.md](DECISIONS.md) |
| Full process detail (core protocol / orchestration) | [docs/protocol/claude/core.md](docs/protocol/claude/core.md), [docs/protocol/claude/orchestration.md](docs/protocol/claude/orchestration.md) |
| Rule provenance (codified SHAs, empirical basis, beneficiary/consent) | [docs/PROTOCOL-RULES-LOG.md](docs/PROTOCOL-RULES-LOG.md) |
| See the common daily loop (implement → verify → GO → push) | [RUNBOOK-DAILY.md](RUNBOOK-DAILY.md) |

Don't duplicate ARCHITECTURE.md content here. Record load-bearing subsystem facts in
`ARCHITECTURE.md`; for decisions (with rationale), append to `DECISIONS.md` — never
edit prior entries.

# Impact analysis before editing

Before modifying a function, class, or method, gauge its blast radius with
grep + Read (the de-facto method across every session to date):

- `grep -rn 'symbolName' --include='*.py' .` to find the definition + callers;
  Read the call sites; grep imports for cross-file references. Same discipline
  for SQL (grep `supabase/migrations/` + `db/tests/`) and Swift
  (grep `ios/EvidenceLedger/Sources/`).
- Report the direct callers + risk to the user before editing a high-fanout
  symbol.
- Before committing, run `git show --stat` / `git diff` to confirm the changed
  scope matches intent.

For renames / extracts / splits: grep the symbol across the repo first
(callers, imports, string references), update every site, then re-grep to
confirm none remain. Don't find-and-replace blind to the call graph.

# Verification discipline (R-EVIDENCE)
Scope: both
Trigger: making any specific factual/inventory claim — "N files", "Y functions",
"Z tests", "N LOC", "present in <path>", "absent from <path>", "X is unused".
Action: cite the producing command's output in the same change (paste command +
output, or `verified via $ <cmd> → <result>`). A command scoped to one path proves
only that path — re-run at the wider scope before making a wider claim. If you
cannot run the verifying command, label the claim **unverified** rather than
asserting it. Never assert authority over an unverified factual claim.
Evidence: the command + its output, in the doc/commit body (cite or don't claim).
Details: docs/protocol/claude/core.md ("Verification discipline for factual
claims"; the 24-vs-1 origin story).

# Measurement-as-artifact (R-MEASURE)
Scope: both
Trigger: recording a number that backs a GO/NO-GO verdict, a gate threshold,
or a spec/record claim (P&L figures, reconciliation diffs, prices, durations, counts).
Action: the number must be produced by a COMMITTED script/command and
persisted to (or directly citable from) a committed artifact in the same change
that records it. Ad-hoc runtime measurements may be recorded only when
explicitly labeled estimate / runtime-unreproducible. Extends R-EVIDENCE from
"cite the command" to "commit the instrument". (In this repo the archetype is
`import/measure_manual_example.py` — formula claims are verified by a committed
instrument, not a REPL paste. Never persist real business figures to a
committed artifact — R-DATA wins; cite the instrument + a gitignored local run.)
Evidence: script path + artifact cited next to the number.
Details: docs/PROTOCOL-RULES-LOG.md (R-MEASURE entry).

# Verification tiering (R-VERIFY-TIER)
Scope: both
Trigger: about to launch a 3rd+ independent verification pass on a claim two
independent passes already confirmed; OR confirming a code defect you are NOT
fixing this session.
Action: (A) For doc-only notes about an already-known/deferred defect, convergence =
TWO independent passes confirming the same file:line claims (a Codex read-only
cross-check counts as one). A 3rd pass is allowed ONLY for a genuinely different
question, stated before launch. Does NOT relax per-commit production-code
verification (R-CODEX-VERIFY below).
(B) An agent-confirmed defect left unfixed this session must ship a
`pytest.mark.xfail(strict=True, reason=...)` pin in the same session, or be labeled
`test-infeasible` with a one-line reason in the handoff — so CI, not the next
session's agents, re-verifies.
Evidence: the stated new question for any 3rd pass; the xfail pin (or test-infeasible label).
Details: docs/protocol/claude/core.md (R-VERIFY-TIER).

# Multi-task orchestration (R-ORCH)
Scope: both
Trigger: a plan with ≥5 independent sub-tasks OR ≥800 LOC of total change; or a
user-referenced plan file under `docs/superpowers/plans/`.
Action: orchestrate — do NOT implement in main context. Main holds the plan + task
state + a short summary per task; a fresh-context implementer (new subagent / new
chat session) does each task, then a spec review + a code-quality review of the
actual diff per task. **Never run two implementers in parallel on shared files**
(sequential only); reviews go after implementation. A single change OR
tightly-coupled work → stay in main context.
Evidence: one commit per task (clean BASE..HEAD range); task state.
Details: docs/protocol/claude/orchestration.md.

# Implementation safety rules (specific, repeatedly useful — tied to prior CRITICALs)

## R-BRIEF — brief-pattern adherence
Scope: both
Trigger: a brief says "mirror pattern X at file:line" or "use the existing _foo_-style helper".
Action: verify the FULL shape of X (signature, scope params, error handling,
RLS/grant posture) before implementing — brief-pattern references are implicit
specs. If the named helper doesn't exist or the wording is ambiguous, report the
divergence BEFORE implementing. Composes with Rule #12.

## R-SCOPE — two-user data-scoping check (generalized from the origin bundle's R-PID)
Scope: both
Trigger: adding/touching any query, view, RPC, or migration that reads or writes
business rows (`biz`, `trust`, `learn` schemas).
Action: verify the RLS/grant posture explicitly — inspect a sibling migration in
`supabase/migrations/` and the pins in `db/tests/test_rls_grants.py` to confirm
the new surface carries the same read-only/append-only fences. Do NOT assume the
two-user model makes scoping moot: the fences (append-only performance rows,
view-only computed metrics, no client mutation path) are the product.

## R-SKILL — project-skill load triggers
Scope: both
Trigger: about to author, modify, review, or debug (a) `db/` or `supabase/`
trust-fence code — schema, RLS, evidence chain, metric views; (b) `import/`
parser / reconciliation / merge code; (c) `ios/` browse or display code
(KRW formatting, read-only posture).
Action: invoke the matching project skill BEFORE writing or judging the code.
Planned skills: `db-trust` (a), `import-parsers` (b), `ios-krw-browse` (c) —
NOT yet authored (a binding-session work item). Until they land, read the
design spec §4 (data model) + §5 (trust fences) and `docs/MANUAL.md` instead,
and name the prior that shaped your verdict in the work product.

## Rule #12 — grep-the-writes
Scope: both
Trigger: a brief names a schema field / dict key / mutator / write-path as a target of new code.
Action: grep the production WRITE site (not just the type declaration) to prove the
symbol is populated at runtime — type-declaration is not write-evidence. Cite the grep.
Details: docs/PROTOCOL-RULES-LOG.md (Rule 12 registry row).

## Rule #13 — symmetric-surface audit
Scope: both
Trigger: adding/modifying a surface (RPC, view, policy, parser, endpoint) that
bypasses a fence, gates on a persistent flag, or touches shared state other
surfaces touch.
Action: audit ALL sibling surfaces on the same fence/flag/state for parallel checks
the new one should mirror — and for checks the existing ones may be missing; fold the
fix or document the exemption.
Details: docs/PROTOCOL-RULES-LOG.md (Rule 13 registry row).

# Operating model — one controller, ephemeral subagents, independent Codex verification

The origin bundle's four-seat director/operator machinery (mailbox protocol,
seat roster/skills, wave gates, signed threeway bus) was deliberately NOT bound
here (ADR-001). Two tree-collision atoms WERE kept — `coordination/bin/claim-lock`
/`release-lock` and the `coordination/presence/` active-writer signal — because
two sessions editing one tree is a recorded near-miss here. This repo runs:

- **One controller session** (Claude Code) — holds the plan, dispatches work,
  is the committer of record.
- **Ephemeral implementer / reviewer subagents** — fresh context per task
  (R-ORCH); subagents never push and hold no standing authority.
- **Codex as the standing INDEPENDENT verifier** — a separate harness
  (`codex exec`), not another Claude context.

Two standing owner directives (2026-07-03; recorded in
docs/HANDOFF-phase1-2026-07-02.md "Standing directives") are project rules:

## R-CODEX-VERIFY — independent cross-check on every important verification
Scope: both
Trigger: any important verification — a task GO/NO-GO, a whole-branch review, a
trust-fence / money-math / auth-posture change, any real-data step.
Action: obtain a Codex cross-check via `codex exec --sandbox read-only` in
addition to any Claude-side review; record both verdicts in `.superpowers/sdd/`
(gitignored scratch ledger). After any Codex background run, verify the process
actually exited (one zombied on 2026-07-02).

## R-OPUS-IMPL — implementation model floor
Scope: both
Trigger: dispatching an implementer or fix subagent.
Action: run it on opus. Reviewer/reader subagents may use lighter models.

## Pair Operating Contract (reduced: controller + Codex)

Efficient pair work is the short controller → verifier artifact loop:

- Controller scopes the smallest sufficient change and commits it.
- Codex verifies only the named commit/artifact, read-only, and returns
  GO / NITS / FAIL with file:line evidence; the verdict is recorded in
  `.superpowers/sdd/`.
- NITS → controller lands the nit-fix diff, Codex re-verifies the diff only.
- No push before GO where R-CODEX-VERIFY triggers.
- A green gate banner is not a correctness proof — cite the executed test run,
  not the banner (`scripts/check_no_ceremony.py` enforces the detectable cases).

Load-bearing invariants (kept from the origin doctrine):

- **User (owner) is principal.** Direct instructions override everything.
- **Git is the durable record.** Briefs and verdicts live in `.superpowers/sdd/`
  (scratch); facts live in committed docs; when they disagree, git wins.

# Coordinating with CLAUDE.md

This file (`AGENTS.md`) and `CLAUDE.md` are sibling documents. They share the
session-start protocol, the rules, and the operating model. They diverge only on
tooling specifics (CLAUDE.md adds Claude Code tool mechanics: subagent dispatch,
`AskUserQuestion`, background tasks, skill invocation).

**If a Claude Code agent reads both files** and the guidance differs, the
order of precedence is:
1. The user-principal's explicit instructions (highest)
2. `CLAUDE.md` Claude-specific extensions
3. This file's universal principles
4. The model's default behavior (lowest)

**If a non-Claude agent reads only this file:** the universal principles
above are complete and standalone. Apply them with your tool's analogous
mechanisms. The `CLAUDE.md` references are optional reading.
