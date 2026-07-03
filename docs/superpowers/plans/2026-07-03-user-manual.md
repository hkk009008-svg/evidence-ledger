# User Manual (docs/MANUAL.md) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Produce `docs/MANUAL.md` — the Korean, layered, no-emoji user manual for 증거원장 per the approved spec `docs/superpowers/specs/2026-07-03-user-manual-design.md`.

**Architecture:** One markdown document, four layers (첫 만남 → 신뢰의 약속 → 한 숫자의 여정 → 설계 이유) + appendices, written sequentially section-by-section (same file → tasks are strictly sequential, one implementer at a time). Every factual claim traces to the Claim-Source Table below; a whole-document editorial pass unifies tone; the final review hunts overclaims.

**Tech Stack:** Markdown only (no HTML). Verification via grep/python one-liners given in each task. Word/PDF export is out of scope for this plan (on-demand, later).

## Global Constraints

Copied/derived verbatim from the spec (`2026-07-03-user-manual-design.md`) — every task inherits these:

- **Korean throughout, 합니다체.** Technical terms carry the English original in parentheses at FIRST use only — e.g. `증거 체인(hash chain)`.
- **NO emoji or icons anywhere.** Lint definition: zero characters from Unicode emoji/dingbat blocks (≥ U+1F000, U+2600–U+27BF, U+2190-arrows excluded — `→` is allowed typography). Status markers are bold bracketed text only.
- **Legal marker set (exactly these four):** `**[사용 가능]**`, `**[개발 중]**`, `**[예정]**`, `**[소유자 확정 전]**`. No other bracketed badges.
- **Synthetic data only.** The worked example uses the committed fixture row (Task 3). NO number from the real workbook or the real agency file may appear. Real-file provenance (sha256) is allowed only in 부록 C where it names the operator's own artifact.
- **Never present a T14-pending hypothesis as fact** — the three hypotheses always carry `**[소유자 확정 전]**`.
- **Section anchors are fixed** (`## 0.` … `## 4.`, `## 부록 A/B/C`) — later tasks and the README link rely on them.
- **Terminology is fixed** (drafters use these Korean terms consistently; Task 5 renders the same table into 부록 A):
  - broadcast_slots → 방송 슬롯(slot) · broadcast_results → 방송 실적(result) · supersede → 대체 기록(supersede) · latest_results → 최신 실적 뷰 · trust.evidence → 증거 원장(evidence ledger) · hash chain → 해시 체인 · ppl_placements → PPL 계약(placement) · ppl_allocations → PPL 안분(allocation) · reconciliation → 대조 검증(reconciliation) · merge checklist → 병합 체크리스트 · view → 뷰(view) · fence → 구조적 방어선(fence) · commission model → 수수료 모델 · owner gate → 소유자 게이트
- **Length budgets (soft, ±30%):** §0 ≈150 단어, §1 ≈350, §2 ≈700, §3 ≈1,500, §4 ≈600, 부록 ≈700.
- Git hygiene: prefix all git commands with `env -u GIT_INDEX_FILE `. Never commit `.superpowers/` or `data/`.

## Claim-Source Table (binding; line refs as of commit 467584f — re-verify on read)

| Claim domain | Source(s) |
|---|---|
| Program definition, 2-user, Korean-first, trust purpose | spec `2026-07-02-evidence-ledger-design.md` §1; README.md |
| Build phases / what exists per phase | spec §13; plan `2026-07-02-phase1-foundation.md` task table; handoff `docs/HANDOFF-phase1-2026-07-02.md` status table |
| Derived metrics only as views (달성률·전환율·영업이익·B.E.P) | spec §4.1; migration `20260702000500_metric_views.sql:10–77` (slot_pnl, ppl_monthly) |
| Results immutable; supersede + reason; one root per slot; TRUNCATE blocked | spec §4.1; migration `20260702000300_biz_broadcasts.sql:24–87` |
| Evidence append-only, server-computed `content_sha256 = sha256(payload::text)`, `chain_hash = sha256(coalesce(prev_hash,'') || content_sha256)`, advisory-lock serialization | spec §4.2; migration `20260702000600_trust_evidence.sql:2–60` |
| 6 commission models 정률/반특/완특/직매입/반반특/정액 | spec §2; migration `20260702000300` CHECK list |
| Entities as lookup rows + owner-approved aliases; resolver precedence | spec §4.1 §9.2; migration `20260702000200_entities.sql:2–38`, `20260702000700_rpcs.sql:8–24` |
| Client SELECT-only, signups disabled, write RPCs revoked | spec §3.1; migrations `20260702000700:97–100`, `20260702000800` (RLS/grants); `supabase/config.toml` `[auth] enable_signup = false` (top-level; `[auth.email] enable_signup`은 2a78ec4부터 의도적으로 `true` — CLI가 GOTRUE_EXTERNAL_EMAIL_ENABLED로 매핑해 `false`면 가입만이 아니라 비밀번호 로그인까지 막힘) |
| Import lane: one transaction, propose-only, signed checklist, re-run guard (sha256+year, advisory lock), evidence kinds, reconciliation 0.5% tolerance | `import/run_import.py` (guard ~:53–76), `import/propose_merges.py:24–76`, `import/reconcile.py:15–40`; spec §9 |
| Placement dedup key (show, producer, month) | `import/load_staging.py:104–121` |
| Agency 편성공유 lane: 48 snapshots, per-placement costs, latest-mention collapse (1,014), tie-break anomalies, propose-only | `docs/data-sources/2026-07-03-agency-schedule-analysis.md`; `import/parse_agency_schedule.py`; plan Task 17 |
| Worked-example numbers | `import/tests/make_fixture.py` DATA row 1: `("01/02(금)", "GS", "알부민 3+3", "반특", 379000, 0.25, 100000000, 90000000, 80000000, 5000000, "잘살면좋자나", "유안", 13200000, 0.9)`; slot_pnl outputs MEASURED per Task 3 Step 3 (never hand-computed) |
| T14-pending hypotheses (정액 P&L 처리, B.E.P 기준, 방영월-지급월) | plan Task 7 headers; handoff T14 agenda items 3–4 |
| Grounded chat, query catalog, verifier, evidence cards | spec §5–§6 — design only, mark **[예정]** |
| Prediction gate, grading, learning loop | spec §7–§8 — design only, mark **[예정]** |
| Verification culture (independent Codex cross-checks, teeth tests) | handoff "Codex verification" section; `.superpowers/sdd/progress.md` GO entry (cite as practice, no internal SHAs in the manual) |

## File Structure

- Create: `docs/MANUAL.md` (grown task-by-task; each task appends its sections)
- Modify: `README.md` (status line + manual link — Task 6)
- No new scripts, no test files (verification = inline commands below).

---

### Task 1: Skeleton + §0 읽는 법 + §1 첫 만남

**Files:**
- Create: `docs/MANUAL.md`

**Interfaces:**
- Produces: document header, marker legend, fixed section anchors `## 0.`/`## 1.` and placeholder-free stubs are NOT allowed — this task writes §0 and §1 COMPLETE and adds nothing beyond them (later sections do not exist yet; no empty headings for them).
- Produces for later tasks: the footer line `*Last verified: 2026-07-03 @ <short-sha>*` at document end (each later task's commit updates `<short-sha>`).
  Footer convention: `<short-sha>` = HEAD at the time the task VERIFIED the document (pre-commit); Task 6 sets the final value.

- [ ] **Step 1: Draft the file** with exactly: H1 title `# 증거원장 사용 설명서`; one-line marker legend (`이 문서의 상태 표시: **[사용 가능]** 지금 쓸 수 있음 · **[개발 중]** 만드는 중 · **[예정]** 설계 완료, 개발 전`); `## 0. 이 문서를 읽는 법` — router paragraph (5분 코스 → 1장 / 숫자를 왜 믿어도 되는지 → 2장 / 내부 작동 → 3장 / 설계 이유 → 4장; 두 부록 안내); `## 1. 증거원장은 무엇인가` — (a) one-paragraph definition sourced from spec §1 (두 사람만 쓰는 홈쇼핑 P&L 기록 시스템 + 증거에 묶인 AI 조수 — wording fresh, claims sourced), (b) capability table with markers exactly: 방송 목록·상세 보기 **[예정]** / 월별 PPL 요약 **[예정]** / 데이터 입력 화면 **[예정]** / 질문(근거 있는 채팅) **[예정]** / 추천 받기(예측 기록) **[예정]** / 엑셀 이력 가져오기 **[사용 가능]** (운영자 도구 — 실데이터 반영은 소유자 승인 후), (c) 지금 상태 paragraph: Phase 1 진행 중, 데이터베이스·가져오기 도구는 완성/검증, 화면(앱)은 설계 완료·개발 착수 전 (source: handoff status table — T15 brief exists/not dispatched, T16 not started), (d) footer line.
- [ ] **Step 2: Verify structure**
Run: `grep -c '^## ' docs/MANUAL.md` → Expected: `2`. Run: `grep -n 'Last verified' docs/MANUAL.md` → Expected: 1 hit, last line.
- [ ] **Step 3: Verify no emoji**
Run: `python3 -c "t=open('docs/MANUAL.md',encoding='utf-8').read(); bad=[c for c in t if ord(c)>=0x1F000 or (0x2600<=ord(c)<=0x27BF)]; print('EMOJI:',bad); raise SystemExit(1 if bad else 0)"` → Expected: `EMOJI: []`, exit 0.
- [ ] **Step 4: Verify markers legal**
Run: `grep -o '\*\*\[[^]]*\]\*\*' docs/MANUAL.md | sort -u` → Expected: subset of the four legal markers.
- [ ] **Step 5: Commit**
`env -u GIT_INDEX_FILE git add docs/MANUAL.md && env -u GIT_INDEX_FILE git commit -m "docs(manual): skeleton + 읽는 법 + 첫 만남 (§0–§1)"`

### Task 2: §2 네 가지 신뢰의 약속

**Files:**
- Modify: `docs/MANUAL.md` (append `## 2.` before the footer)

**Interfaces:**
- Consumes: terminology table (Global Constraints); §1 capability names (refer to features by the same names).
- Produces: the four promise headings `### 약속 1…4` that §3 subsections cite back to ("이 단계가 약속 2를 지키는 방법입니다" style links).

- [ ] **Step 1: Draft §2** — intro sentence + four `### 약속 N` subsections + closing thesis. Per promise: 2–3 sentence plain statement, then a `**이 약속이 없다면:**` counterexample story (invented scenario, no real data), then one-line `근거:` naming the mechanism in Korean (not file paths — §3 carries the technical detail). Content per Claim-Source Table rows: promises 1 (views only), 2 (supersede/immutability), 3 (hash chain), 4 (AI fences — mark the not-yet-built parts **[예정]** inline). Close with `### 약속은 프롬프트가 아니라 구조다` — 3–4 sentences on fences vs instructions (spec §5).
- [ ] **Step 2: Verify required elements**
Run: `grep -c '^### 약속' docs/MANUAL.md` → Expected: `4`. Run: `grep -c '이 약속이 없다면' docs/MANUAL.md` → Expected: `4`. Run: `grep -c '약속은 프롬프트가 아니라 구조' docs/MANUAL.md` → Expected: ≥1.
- [ ] **Step 3: Re-run emoji + marker checks** (Task 1 Steps 3–4 commands, same expectations).
- [ ] **Step 4: Commit**
`env -u GIT_INDEX_FILE git add docs/MANUAL.md && env -u GIT_INDEX_FILE git commit -m "docs(manual): 네 가지 신뢰의 약속 (§2)"`

### Task 3: §3 한 숫자의 여정 — 3.1~3.6 (built layers) with MEASURED example

**Files:**
- Modify: `docs/MANUAL.md` (append `## 3.` + `### 3.1`…`### 3.6`)

**Interfaces:**
- Consumes: fixture row (Claim-Source Table); promise headings from Task 2.
- Produces: `### 3.N` anchors; the worked example's measured numbers reused verbatim in 3.5.

- [ ] **Step 1: MEASURE the worked example (before writing).** Follow `import/tests/test_import_end_to_end.py` setup to run the fixture import against a scratch database (supabase stack must be running), then query the example slot's P&L:
```bash
cd /Users/hyungkoookkim/evidence-ledger && .venv/bin/python - <<'EOF'
# Mirrors the e2e test flow: fresh scratch db, migrations, fixture import, then slot_pnl for the 01/02 GS row.
# Adapt from import/tests/test_import_end_to_end.py::test_full_import_on_fixture (fixture build, propose, sign-all, import).
# Final query: SELECT * FROM biz.slot_pnl WHERE broadcast_date='2026-01-02' AND channel_code='GS';
EOF
```
(Write the actual script by copying the e2e test's helper calls — `make_fixture.build`, propose/sign, `run_import.main`, then psycopg SELECT. Print all slot_pnl columns.) Record the exact query + output in your task report; the manual uses THESE numbers (판매가 379,000원, 목표 1억 → 총주문 9,000만 등 from the fixture, plus the view-computed 수수료 수익/영업이익/달성률 exactly as printed).
- [ ] **Step 2: Draft 3.1–3.6** following the storyline in the spec outline: 편성(3.1: 방송 슬롯, 수수료 모델 6종 나열) → 실적(3.2: root 실적, 최신 실적 뷰, "한 방송에 root는 하나" fence) → 정정(3.3: 대체 기록 + 이유 필수 + 원본 보존 + TRUNCATE도 막힘) → PPL 연결(3.4: PPL 계약과 안분, 안분 방법이 버전으로 기록됨) → P&L(3.5: measured numbers 사용; 공식은 뷰가 계산; 세 가지 **[소유자 확정 전]** 가설 명시) → 증거 봉인(3.6: 가져오기 근거(import_root), 해시 체인, "지우거나 고치면 체인이 끊긴다"). Each subsection ends with a plain-text reference box:
```
> 참조: `biz.broadcast_slots` · 스펙 §4.1
```
(one line per subsection, matching the Claim-Source Table).
- [ ] **Step 3: Verify**
Run: `grep -c '^### 3\.' docs/MANUAL.md` → Expected: `6`. Run: `grep -c '\[소유자 확정 전\]' docs/MANUAL.md` → Expected: `3`. Run: `grep -c '^> 참조:' docs/MANUAL.md` → Expected: `6`. Re-run emoji + marker checks.
- [ ] **Step 4: Verify no real-data leakage**
Run: `grep -nE '379,?000|잘살면좋자나|유안' docs/MANUAL.md` → all hits must be fixture values in §3 (fixture uses real-world-style names by design — acceptable because the committed fixture already contains them; NO number may come from 홈쇼핑분석.xlsx or the agency file).
- [ ] **Step 5: Commit**
`env -u GIT_INDEX_FILE git add docs/MANUAL.md && env -u GIT_INDEX_FILE git commit -m "docs(manual): 한 숫자의 여정 3.1–3.6 (측정된 예시 사용)"`

### Task 4: §3.7~3.9 — future layers + data provenance

**Files:**
- Modify: `docs/MANUAL.md` (append `### 3.7`–`### 3.9`)

**Interfaces:**
- Consumes: §2 promise anchors; terminology table.
- Produces: `### 3.9` data-source narrative that 부록 C (Task 5) references.

- [ ] **Step 1: Draft 3.7–3.9.** 3.7 질문하면 무슨 일이 일어나는가 **[예정]**: 질의 카탈로그(query catalog) → SELECT 전용 실행 → 검증기(verifier) → 증거 카드; "AI가 SQL을 자유 작성하지 않습니다" (spec §5–6). 3.8 추천을 받으면 **[예정]**: 예측이 먼저 봉인-기록되고, 실적이 들어오면 채점됩니다; 반성(reflection) 기록 (spec §7–8). 3.9 데이터는 어디서 오는가: 내부 워크북 lane (병합 체크리스트에 소유자가 서명해야 반영; 같은 파일 재실행은 차단; 반영 후 대조 검증 보고서) + 대행사 편성 공유 lane (48개 스냅샷, 방송별 PPL 비용·대행사, 최신 언급 수집 1,014건, 이상 징후는 시끄럽게 기록) + 소유자 게이트: 실데이터는 소유자 승인 후에만 (handoff T14). Reference boxes for all three.
- [ ] **Step 2: Verify**
Run: `grep -c '^### 3\.' docs/MANUAL.md` → Expected: `9`. Run: `grep -c '^> 참조:' docs/MANUAL.md` → Expected: `9`. Re-run emoji + marker checks.
- [ ] **Step 3: Commit**
`env -u GIT_INDEX_FILE git add docs/MANUAL.md && env -u GIT_INDEX_FILE git commit -m "docs(manual): 한 숫자의 여정 3.7–3.9 (예정 기능 + 데이터 출처)"`

### Task 5: §4 설계 이유 + 부록 A/B/C

**Files:**
- Modify: `docs/MANUAL.md` (append `## 4.`, `## 부록 A/B/C` before footer)

**Interfaces:**
- Consumes: terminology table (부록 A renders it verbatim, plus 3–6 additional terms actually used in §2–§3); §3.9 lane names; operator commands from `import/run_import.py --help` behavior.
- Produces: final document body (Task 6 only touches README + footer).

- [ ] **Step 1: Draft §4** — three beats: (1) 실패 이야기에서 시작 (스프레드시트의 조용한 손상 / AI의 그럴듯한 거짓말 — invented illustrative stories), (2) 결정 다이제스트 as a 5-row table (결정 / 대신 택할 수 있었던 것 / 왜): fence-not-prompt, append-only+해시, 클라이언트 쓰기 금지, 소유자 게이트, 파생값은 뷰로만 (spec §5 §14), (3) 검증 문화 한 단락: 독립 교차검증(별도 AI 검증자), 방어선을 실제로 부숴보는 테스트, 커밋된 측정 도구 (handoff Codex section — practice-level claims only, no SHAs).
- [ ] **Step 2: Draft 부록 A** (용어집 table = Global Constraints terminology + additions), **부록 B** (FAQ, minimum 4 entries: 숫자가 이상해요 → 대조 검증과 대체 기록 절차 / 수정하고 싶어요 → 지우지 않고 대체 / 가져오기를 다시 하고 싶어요 → 재실행 차단과 소유자 절차 / AI 답을 어디까지 믿나요 → 증거 카드 확인법 **[예정]**), **부록 C** (운영자 절차, owner-only, 4 numbered procedures with the REAL commands: `--propose-only` 실행 → `data/merges.csv` 서명 → 본 실행 → 대조 diff 판정; agency lane propose-only 실행; each step's expected console output summarized from the import modules).
- [ ] **Step 3: Verify**
Run: `grep -c '^## 부록' docs/MANUAL.md` → Expected: `3`. Run: `grep -c '^## ' docs/MANUAL.md` → Expected: `8` (0,1,2,3,4,A,B,C). FAQ count: `grep -c '^### Q' docs/MANUAL.md` → Expected: ≥4. Re-run emoji + marker checks.
- [ ] **Step 4: Commit**
`env -u GIT_INDEX_FILE git add docs/MANUAL.md && env -u GIT_INDEX_FILE git commit -m "docs(manual): 설계 이유 + 부록 (§4, A–C)"`

### Task 6: README refresh + whole-document lint

**Files:**
- Modify: `README.md`
- Modify: `docs/MANUAL.md` (footer sha only)

**Interfaces:**
- Consumes: final MANUAL.md anchors.

- [ ] **Step 1: Update README** — replace the stale `Status: design approved 2026-07-02; implementation not started.` line with current truth (Phase 1 진행 중: DB 스키마·가져오기 파이프라인 완성 및 검증, 화면 개발 중 — keep to one line) and add under **Start here**: `사용 설명서: [docs/MANUAL.md](docs/MANUAL.md) — 사용자용 (한국어).`
- [ ] **Step 2: Full lint** — run ALL checks: emoji scan (expect exit 0), marker legality (subset of 4), `grep -c '^## '` → 8, `grep -c '^### 3\.'` → 9, `grep -c '\[소유자 확정 전\]'` → 3, `grep -c '^> 참조:'` → 9, footer present with CURRENT short sha (update it in this task).
- [ ] **Step 3: Commit**
`env -u GIT_INDEX_FILE git add README.md docs/MANUAL.md && env -u GIT_INDEX_FILE git commit -m "docs: README status refresh + manual link; manual footer sha"`

### Task 7: Whole-document Korean tone & consistency editorial pass

**Files:**
- Modify: `docs/MANUAL.md`

**Interfaces:**
- Consumes: the complete document; terminology table.

- [ ] **Step 1: Editorial pass** — read the ENTIRE document aloud-level carefully; fix: 합니다체 consistency (no 해요체/반말 leaks), terminology drift vs the table (e.g. 대체 기록 used everywhere supersede is meant), English-in-parens appearing more than once per term, sentence length (split anything > ~45 어절), duplicated explanations across layers (keep the deepest, link the shallower), section budgets (±30%).
- [ ] **Step 2: Re-run full lint** (Task 6 Step 2 list — all expectations unchanged; footer sha updated).
- [ ] **Step 3: Commit**
`env -u GIT_INDEX_FILE git add docs/MANUAL.md && env -u GIT_INDEX_FILE git commit -m "docs(manual): 문체·용어 통일 편집 (editorial pass)"`

---

## Final review (orchestrator-dispatched, after Task 7)

Per spec §5: the final whole-branch review for this plan is an **overclaim hunt** — reviewer receives MANUAL.md + the Claim-Source Table and must answer, per section: "does the manual promise anything the cited source does not enforce?" Special attention: (a) every **[사용 가능]** maps to tested, working functionality; (b) §2 promise 4 and §3.7–3.8 never read as if chat/prediction exist today; (c) the three hypotheses still carry **[소유자 확정 전]**; (d) 부록 C commands match `import/run_import.py` and `import/parse_agency_schedule.py` argument-for-argument. Then owner read (the user) before any export.

## Plan self-review record (2026-07-03)

- Spec coverage: §2 audience/language/no-emoji/scope/home → Global Constraints + Tasks 1/6; §3 outline → Tasks 1–5 map one-to-one to layers/appendices; §4 content rules 1–5 → Claim-Source Table, [소유자 확정 전] checks (Tasks 3/6), fixture-only rule (Task 3 Step 4), footer discipline (Tasks 1/6/7), README fix (Task 6); §5 production → sequential tasks + Task 7 + final overclaim review; §6 non-goals — no export/CI/in-app tasks included. No gaps found.
- Placeholder scan: Task 3 Step 1 contains a deliberately skeletal script block with explicit instructions to adapt the named e2e test helpers — that is the instruction, not a TBD; all other steps carry exact content/commands.
- Consistency: marker set, anchor counts (## = 8, ### 3.N = 9, 약속 = 4, 참조 = 9, 가설 = 3) used identically across Tasks 3–7 lints.

## Production record postscript (2026-07-03, post-completion)

Executed subagent-driven: 7 tasks + final overclaim review, 2 review-blocking
findings fixed (T1 marker truthfulness — plan-authored; T2 formula-verification
overclaim), 1 Blocking final-review fix resolved by COMMITTING the measurement
instrument (`import/measure_manual_example.py`) so §4's measured-claim is true.
NOTE: the `[소유자 확정 전]` lint expectation changed 3 → 4 after the final fix
wave added the marker to the line-3 legend (3 in §3.5 + 1 legend definition) —
future re-lints should expect 4. Footer convention: sha = pre-commit HEAD at
verification; bump at each phase wrap.
