# Data-source analysis — 루템 편성 공유 (agency-shared PPL schedule)

*Analyzed 2026-07-03. Instrument: `import/profile_agency_workbook.py` (committed
with this doc). All numbers below reproduce via:*

```
.venv/bin/python import/profile_agency_workbook.py "<path-to>/TalkFile_루템 편성 공유.xlsx"
```

## 1. Provenance

| | |
|---|---|
| File | `TalkFile_루템 편성 공유.xlsx` (KakaoTalk-shared; NOT committed — `*.xlsx` gitignored) |
| SHA-256 | `7db343a63160d9c149796aee5bc5796b9d88576a7e896d224c8792dc32339c39` |
| Size / mtime | 562,030 bytes / 2026-07-03 12:06 |
| Producer | External placement agency ("루템" — owner to confirm identity), shared with us |

This is a **second, independent source** for facts the ledger already models —
exactly the multi-source case the spec anticipates (spec §4.1: "onboarding a new
source is a data insert, not a migration"; §2: cross-source consistency is an
entity-resolution + reconciliation task).

## 2. What the file is

48 sheets, each a **dated snapshot of the forward PPL/broadcast schedule** for a
product family:

- **알부민 (albumin)** — 31 snapshots, `알부민 1222` … `알부민 0326_오후버전` (Dec 2025 → Mar 2026)
- **PS / PS MAX (이시형 PS)** — 17 snapshots, `PS (0115)` … `PS 0630 및 마그네슘 (2)` (Jan → Jun 2026); later snapshots add an `아이템` column carrying `마그네슘` rows and the `PS MAX` 런칭 (launched 6/17)

Sometimes two snapshots per day (`알부민 1222` + `알부민 1222 오후`) — intra-day
schedule churn is captured.

Row = one home-shopping broadcast slot, with the TV PPL segment that feeds it:
날짜/요일 (air date/weekday), PPL 명 (TV program carrying the PPL), 종료시간 (PPL
segment end), 홈쇼핑 방송 (channel + start time, e.g. `NS 0530`), 이슈사항 (issues,
later sheets), 홈쇼핑사 (channel company code), **비용 (PPL cost)**, 대행사
(placement agency), plus package-deal notes (`12/24+01/15`).

## 3. Verified profile (instrument output)

| Metric | Value |
|---|---|
| Sheets / families | 48 (알부민 31, PS 17) |
| Parsed rows (all snapshots) | 8,335 |
| **Unique broadcast-slot keys** (date, channel, time) | **765** |
| Rows carrying a cost | 3,404 → **385 unique costed placements** (date, chan, time, cost) |
| Cost range | 0–8,000 (unit believed 만원 — see §8 Q1) |
| Year-entry bugs corrected via weekday | **995 rows** |
| Unique PPL program strings | 258 (needs normalization) |

Consecutive snapshots overlap ~93–97% on slot keys (e.g. `알부민 1223`→`1224 오전`:
161 shared, 3 dropped, 3 added) — this is a **rolling forward schedule with
version history**, not cumulative data. Latest snapshot per family = current
truth; earlier snapshots = claim history.

## 4. Semantics decoded

**Channel codes** (from `홈쇼핑 방송` prefix + `홈쇼핑사` short codes) — all map to
existing `biz.channels` entities via aliases (data insert, no migration):

| Agency file | Short code | Internal workbook |
|---|---|---|
| NS | 농 | NS |
| GS / GSD | 지 | GS / GS_D |
| HNS / 홈앤 / 홈엔 | 홈앤 | H&S |
| KT | 케이 | KT / 직_KT |
| SK | 에스 | SK |
| SSG (+"케이블") | 슥/숙 | SSG / SSG_C |
| LT / LTD | 롯 | LT / LT_D |
| CJ / CJD | 씨 | CJ |

**대행사 (agencies)** = the ledger's `biz.producers`: 유안 (2,949 mentions), 이안,
**488** (appears in BOTH sources — confirms producers ≡ 대행사), 아이원, 센,
미디어레인, 유림, 밤하늘, 디엔, 웨일즈 + 직거래 variants (유병관/TV조선/KX 직거래).

**Package deals**: notes like `12/24+01/15`, `3/11(수) / 3/30(월) / 4/21(화)`,
`(09/14+12/28+1/11 합쳐서 15000)` — one negotiated amount covering several air
dates. Maps to one `ppl_placements` row fanned out via `ppl_allocations` (the
allocation-method machinery, C-7, exists for exactly this).

**NO PPL rows**: slots airing with no PPL feed — negative evidence, useful for
slot-coverage cross-checks.

**보상건 (compensation)**: rows marked as make-goods for cancelled/결방 segments
(e.g. `2/19 알부민 보상건 PS 변경완료`) — cost NULL by design, not missing data.

## 5. Data-quality traps (parser requirements)

1. **Year-entry bug (995 rows)**: January+ dates stored with the prior default
   year (cell `2025-01-02`, weekday `금` proves 2026-01-02). Same pitfall as the
   internal workbook; correction = weekday annotation + **snapshot-date prior**
   (air dates cluster within ~0–11 months after the sheet's snapshot date).
   Weekday alone mis-corrects far-forward bookings (real 2026-11/12 rows exist).
2. **Overnight slots as strings**: `12/24->25`, `01/16->17`, `3/24->3/25` (with
   `요일` like `화->수`); times like `2500`/`2519` = 25:00 = 01:00 next day.
3. **Header/column drift**: header row at r2 or r3; `이슈사항` appears only in
   later sheets; duplicated `홈쇼핑` headers (`알부민 0317`: H2 AND I2); whole-row
   one-column shifts (`알부민 0313` r4: cost lands in J, agency in K) — visible as
   numeric leakage into the agency vocab (1600, 800, 560…) and issue text in the
   company column (`NS 불가`).
4. **Noise tokens** in the broadcast column: `삭제됨`, `DATA 체크해볼것`, `데이터~`,
   `반납`, typo `SSK` — must be classified, not resolved as channels.
5. **PPL-name qualifiers**: `채널A 잘살면 좋잖아 (12/31)` embeds the original-air
   date of the segment being rerun — strip to show name + keep qualifier as
   attribute (258 raw strings collapse to far fewer shows).

## 6. Relation to the internal workbook (홈쇼핑분석.xlsx)

| | Internal P&L workbook | Agency schedule (this file) |
|---|---|---|
| Sales results, targets, commission economics | ✅ | — |
| PPL cost | monthly totals + formula allocation (안분, cols O/U/AC–AE) | **per-placement cost** (비용) |
| Who sold the placement | — | **대행사** per row |
| PPL→slot linkage | inferred by formula | **explicit** (`NS 0530` per PPL row) |
| Schedule versions | single snapshot | **48 dated snapshots** |
| Join keys | date + channel + start time (after alias normalization) | same |

The agency file independently sources `biz.ppl_placements` (amount, producer,
period) and `biz.ppl_allocations` (placement→slot) — the two tables Phase 1
populates only from internal formula data. Cross-source reconciliation
(agency-claimed cost vs internal PPL totals per month) is a
`reconciliation_report` evidence artifact, same pattern as import parity.

## 7. Utilization plan (what the system allows)

**Allowed now (Phase 1, no schema change):**
- Committed profiling instrument (this doc's numbers) — done.
- **T17 parser** (`import/parse_agency_schedule.py`): snapshot-aware parse,
  latest-snapshot-wins collapse, year/overnight/drift handling, entity-vocab
  extraction reusing `propose_merges._group()` (source-agnostic by design) →
  owner-signed merge checklist, `--propose-only` reports into `data/`
  (gitignored). **No DB writes.**
- Channel/producer/show aliases: pure `entity_aliases` data inserts at load time.

**Gated at T14 (owner decisions batched, per standing directive #2):**
- Real-data load (placements + allocations + import_root evidence with this
  file's SHA-256) — rides the same owner gate as the internal real import.
- Cross-source cost reconciliation adjudication.

**Explicitly deferred (Phase 3 evidence ledger):** modeling the 48-snapshot claim
timeline as first-class claim/supersede history. Phase 1 keeps latest-wins +
full provenance (`source_ref = <sheet>!r<row>`), so nothing is lost.

## 8. Owner questions (batched into the T14 agenda — do not drip)

1. **Cost units**: 비용 420–8,000 — 만원 (so 420만–8,000만 KRW)? Consistent with
   `PPL 지급 요약` monthly totals (~4.4억/month), but unverified. [unverified]
2. **루템 identity**: vendor/manufacturer name? Becomes the evidence-source label.
3. **Product mapping**: 알부민/PS/PS MAX/마그네슘 → which canonical `biz.products`
   rows? (PS→PS MAX transition and 알부민↔PS swaps appear mid-schedule.)
4. **Package deals spanning months** (e.g. `12/28+01/01`): one placement in which
   `period_month`? Interacts with the air-month-vs-pay-month question already on
   the T14 agenda.
