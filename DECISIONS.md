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
