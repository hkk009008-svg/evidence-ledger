# 증거원장 사용 설명서 (User Manual) — Design

*Approved by owner 2026-07-03 (brainstorming session; all structural choices
selected by owner from presented options).*

## 1. Purpose

A guide-manual for the program's users to read, learn, and understand how
증거원장 works, the reasoning behind it, and its inner workings. It is the
user-facing counterpart to the engineering spec
(`2026-07-02-evidence-ledger-design.md`): the spec tells builders what to build;
the manual tells the two executives what they are using, why they can trust it,
and what happens under the hood.

## 2. Audience, language, scope, home (owner-selected)

- **Audience:** both app users (owner + second executive), one document, layered
  depth — each reader stops at their level.
- **Language:** Korean throughout (합니다체). Every technical term carries its
  English original in parentheses at first use — e.g. 증거 체인(hash chain) —
  so deep layers stay cross-referenceable to the English spec.
- **NO emoji or icons anywhere.** Status markers are bold bracketed text:
  **[사용 가능]** / **[개발 중]** / **[예정]**. Reference boxes use plain text
  headings. (Owner directive 2026-07-03.)
- **Scope:** the FULL designed program (P&L record, evidence sealing, grounded
  chat, prediction gate, learning loop) — the trust reasoning only makes sense
  as a whole — with a status marker on every feature so readers always know
  what is real today. Markers updated at each phase wrap.
- **Home:** `docs/MANUAL.md`, versioned with the code, single source of truth.
  Word/PDF copies for the second executive are generated on demand at
  milestones (docx export, same no-emoji rule) and are NOT committed.

## 3. Structure — layered manual with an embedded narrative (A+C hybrid)

`docs/MANUAL.md`, one file, four layers plus appendices. Layer 3 (inner
workings) is told as the journey of ONE synthetic broadcast through the whole
system, so mechanisms are introduced exactly where the story touches them; the
rest of the document is a lookup-friendly layered reference.

### Outline

**Header:** title; status-marker legend; `*Last verified: <date> @ <commit>*`
footer at document end.

**0. 이 문서를 읽는 법** — router: 5-minute course → §1; why you can trust the
numbers → §2; how it works inside → §3; why it was built this way → §4.

**1. 증거원장은 무엇인가 (첫 만남)** — one-paragraph definition (2인용 홈쇼핑
P&L system-of-record + 증거 기반 AI 조수); capability list with status markers
(방송 목록/상세 보기 [개발 중], PPL 월별 요약 [개발 중], 데이터 입력 폼 [예정],
질문/근거 채팅 [예정], 추천/예측 게이트 [예정], 엑셀 이력 가져오기 [사용 가능]
— 운영자 도구); honest 지금 상태 paragraph (Phase 1 진행 중).

**2. 네 가지 신뢰의 약속** — the trust model in plain Korean; each promise
paired with a counterexample story ("이 약속이 없으면 무슨 일이 생기는가"):
1. 모든 숫자는 DB에서 결정론적으로 계산된다 — 달성률·전환율·영업이익은 저장되지
   않고 항상 뷰(view)로 계산된다 (spec §4.1).
2. 기록은 지워지지 않는다 — 수정은 이유가 붙은 새 기록(supersede)으로만
   (spec §4.1).
3. 증거는 해시 체인(hash chain)으로 봉인된다 — 조작하면 체인이 끊어져 들킨다
   (spec §4.2).
4. AI는 마음대로 말할 수 없다 — SELECT 전용 역할 + 질의 카탈로그 + 검증기;
   추천은 예측 기록 후에만 (spec §5–§7).
Closing thesis: 약속은 프롬프트가 아니라 구조다 (fences, not prompts; spec §5).

**3. 한 숫자의 여정 (작동 원리)** — narrative follows the SYNTHETIC fixture
broadcast (the 01/02(금) GS 알부민 3+3 row from `import/tests/make_fixture.py`;
never real data):
- 3.1 방송이 예정된다 → broadcast_slots, 수수료 모델 6종
- 3.2 결과가 들어온다 → broadcast_results (root), latest_results
- 3.3 숫자가 정정된다 → supersede 체인, 이유 필수, 원본 보존
- 3.4 PPL 비용이 연결된다 → placements/allocations, 안분 방법 버전 기록
- 3.5 P&L이 계산된다 → slot_pnl 공식; 미확정 가설 3건은 **[소유자 확정 전]**
  마커 필수 (정액 P&L 처리, B.E.P 기준, 방영월-지급월)
- 3.6 증거가 봉인된다 → trust.evidence, 가져오기 근거(import_root)
- 3.7 [예정] 질문하면 무슨 일이 일어나는가 → 질의 카탈로그, 검증기, 증거 카드
- 3.8 [예정] 추천을 받으면 → 예측 먼저 기록, 나중에 채점
- 3.9 데이터는 어디서 오는가 → 두 소스: 내부 워크북 가져오기(재실행 가드, 병합
  체크리스트, 대조 보고서) + 대행사 편성 공유(스냅샷, 최신 언급 수집); 실데이터
  반영은 소유자 게이트 뒤
Each subsection ends with a plain-text 참조 박스: table/view names in code
font + source spec §.

**4. 왜 이렇게 만들었나 (설계 이유)** — failure stories first (스프레드시트의
조용한 손상, AI의 그럴듯한 거짓말), then the decision digest (구조적 fence vs
프롬프트 / append-only + 해시 체인 / 클라이언트 쓰기 금지 / 소유자 게이트 /
파생값은 뷰로만), then verification culture (독립 교차검증(Codex), 이빨 있는
테스트, 커밋된 측정 도구). Pointers into spec §5/§14 for full depth.

**부록 A. 용어집** — 한/영 대조 (slot, supersede, evidence chain, placement,
allocation, reconciliation, checklist, …).
**부록 B. FAQ** — "숫자가 이상해요", "수정하고 싶어요", "가져오기를 다시 하고
싶어요", "AI 답을 어디까지 믿나요".
**부록 C. 운영자 절차** — owner-only: 가져오기 실행, 체크리스트 서명, 대조 diff
판정, 내보내기(export) 생성.

## 4. Content rules (the manual holds itself to the system's standard)

1. **No invented facts.** Every mechanism claim in layers 2–4 traces to a
   verifiable source (spec §, migration file, import module, or the
   data-source analysis doc). The claim→source traceability table lives in the
   writing PLAN (not in the user-facing text); the review step checks drafts
   against it. Counts/measurements come from committed instruments or are
   omitted.
2. **Hypotheses stay labeled.** The three T14-pending formula hypotheses always
   carry **[소유자 확정 전]** — never presented as settled fact.
3. **Synthetic example only.** §3's broadcast is the committed test fixture's
   synthetic row. No real business data in the manual, ever (global constraint).
4. **Anti-drift.** `*Last verified: <date> @ <commit>*` footer. Update
   triggers: (a) every phase wrap; (b) any user-facing behavior change — added
   to the handoff definition-of-done. No CI freshness gate now (deferred until
   the manual has weekly readers).
5. **Exports are artifacts, not sources.** Word/PDF generated on demand,
   not committed. The stale README status line ("implementation not started")
   is corrected in the same change that lands the manual.

## 5. Production approach

After this spec is approved: writing-plans → implementation with parallel
section drafters (each constrained to its cited sources), an adversarial
reviewer hunting OVERCLAIMS (anywhere the manual promises more than the code
enforces), a Korean tone/consistency editor pass, then owner read. First
edition documents today's truth (Phase 1 mid-flight; markers honest); ships as
a normal repo commit.

## 6. Non-goals (this edition)

- No in-app help surface (future phase; the H2-per-topic structure is designed
  to split cleanly when that arrives).
- No CI manual-freshness gate.
- No bilingual duplication (Korean canonical; English lives in the spec).
- No per-screen manual set (revisit when in-app help exists).

## 7. Success criteria

- The second executive can read §0–§2 cold and answer: what is this app, what
  can it do today, and why is a number in it more trustworthy than the
  spreadsheet.
- A technical reader can go from any §3 참조 박스 to the exact spec section or
  table it describes.
- Nothing in the manual overclaims: every [사용 가능] marker corresponds to a
  working, tested feature; every hypothesis carries its marker.
- No emoji or icons anywhere in the document or its exports.
