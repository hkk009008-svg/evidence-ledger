"""Builds a synthetic agency-schedule workbook (편성 공유 family). NO real data.

Replicates the quirks documented in
docs/data-sources/2026-07-03-agency-schedule-analysis.md §4-5:
  - 3 snapshot sheets across 2 families, header row at r2 in one sheet and r3
    in another
  - a sheet with duplicated 홈쇼핑 header columns (company appears twice)
  - a sheet with BOTH 홈쇼핑 방송 and a separate bare 홈쇼핑 header (company,
    not a broadcast duplicate -- distinct from the duplicated-bare-홈쇼핑 case)
  - year-entry bug (weekday-corrected) vs. far-forward booking (untouched)
  - overnight string date with 요일 X->Y and a >=2400 time
  - real-file overnight/plain string-date variants (full MM/DD right side
    incl. month-crossing, '=>' arrow, Korean 'MM월 DD일', '09//15' double-slash
    typo, +1-year-corrected Korean form) -> all parse, none unparseable
  - NO PPL row, noise-token broadcast cell, package-deal note
  - unparseable string date (stray free text in the 날짜 cell) -> loud
    unparseable_date anomaly, row excluded from collapsed
  - 보상건-style NULL-cost row
  - PPL name with embedded qualifier
  - whole-row one-column shift (cost lands in the agency column)
  - latest-MENTION-per-slot-key collapse (a slot updated between snapshots
    collapses to its newest version; a slot mentioned only in an earlier
    snapshot still collapses, to its last-mentioned version -- plan
    amendment b869a83)
  - a sheet with no header row within the first 6 rows -> sheet_unparseable
    anomaly, zero-row SnapshotSheet, no crash (T17 review MINOR #2)
  - `build_same_date_tie()`: a standalone two-sheet-same-family fixture
    (both sheet-name suffixes mapping to the same snapshot_date) in a
    controllable physical order, for the deterministic tie-break /
    same_snapshot_date_tie regression (T17 review IMPORTANT #1)
"""
import datetime
import pathlib

import openpyxl

# ---------------------------------------------------------------------------
# Sheet 1: 테스트A 0102 — snapshot 2026-01-02, header at row 2, plain columns.
# ---------------------------------------------------------------------------
SHEET1_HEADER = ["날짜", "요일", "PPL 명", "종료시간", "홈쇼핑 방송", "홈쇼핑사", "비용", "대행사"]

# This slot is present in 0102 but ABSENT from 0105 -> mentioned only in an
# earlier snapshot. Under the amended collapse rule it still appears in
# `collapsed`, carrying its LAST-MENTIONED (0102) version (historical slots
# keep their cost evidence for reconciliation -- plan amendment b869a83).
SHEET1_DROPPED_SLOT = [
    datetime.datetime(2026, 1, 3), "토", "새아침드라마", "09:00", "NS 0900", "농", 1200, "유안",
]
# This slot is present in BOTH 0102 and 0105 with a DIFFERENT cost in 0105 ->
# latest-MENTION-wins: the 0105 version must be the one in `collapsed`.
SHEET1_SUPERSEDED_SLOT_OLD = [
    datetime.datetime(2026, 1, 4), "일", "장수의품격", "10:00", "GS 1000", "지", 2000, "이안",
]

SHEET1_ROWS = [SHEET1_DROPPED_SLOT, SHEET1_SUPERSEDED_SLOT_OLD]

# ---------------------------------------------------------------------------
# Sheet 2: 테스트A 0105 — snapshot 2026-01-05, header at row 3 (drift), adds
# 이슈사항 (issue notes -- appears only in later sheets per analysis §5.3).
# Same family as sheet 1 -> supersede/collapse together.
# ---------------------------------------------------------------------------
SHEET2_HEADER = ["날짜", "요일", "PPL 명", "종료시간", "홈쇼핑 방송", "이슈사항", "홈쇼핑사", "비용", "대행사"]

# Row shape: 날짜, 요일, PPL 명, 종료시간, 홈쇼핑 방송, 이슈사항, 홈쇼핑사, 비용, 대행사

# Updated version of the slot from sheet 1 (same air_date/channel/start_time,
# different cost) -> this row wins the collapse.
SHEET2_SUPERSEDED_SLOT_NEW = [
    datetime.datetime(2026, 1, 4), "일", "장수의품격", "10:00", "GS 1000", "", "지", 2500, "이안",
]
# Year-entry bug: cell stores 2025 but 요일=목 only matches if the date is
# actually 2026-01-08 (Thu). 2025-01-08 was a Wednesday.
SHEET2_YEAR_BUG = [
    datetime.datetime(2025, 1, 8), "목", "채널A 밤하늘의별", "11:00", "KT 1100", "", "케이", 1800, "센",
]
# Far-forward booking: correct stored year, ~9 months out from snapshot
# (2026-01-05) -> weekday matches the STORED year already; must NOT be
# "corrected" to a later year.
SHEET2_FAR_FORWARD = [
    datetime.datetime(2026, 10, 6), "화", "가을특집드라마", "12:00", "SK 1200", "", "에스", 3000, "미디어레인",
]
# Overnight string date + overnight weekday annotation + a >=2400 time
# (2500 = 25:00 = next-day 01:00).
SHEET2_OVERNIGHT = [
    "01/16->17", "금->토", "심야PPL드라마", "2500", "SSG 2500", "", "슥", 900, "유림",
]
# NO PPL row: broadcast slot airs with no PPL feed.
SHEET2_NO_PPL = [
    datetime.datetime(2026, 1, 9), "금", "NO PPL", "", "LT 1400", "", "롯", None, "",
]
# Noise-token broadcast cell: must classify as noise, not as a channel.
SHEET2_NOISE = [
    datetime.datetime(2026, 1, 10), "토", "정체불명방송", "13:00", "삭제됨", "", "", None, "",
]
# Package-deal note: one negotiated amount covering several air dates, held
# in 이슈사항 (matches real-file pattern of package notes as free text).
SHEET2_PACKAGE = [
    datetime.datetime(2026, 1, 17), "토", "패키지드라마", "14:00", "CJ 1400", "01/17+01/25", "씨", 4500, "웨일즈",
]
# 보상건 (compensation) row: cost NULL by design, not missing data.
SHEET2_COMPENSATION = [
    datetime.datetime(2026, 1, 11), "일", "보상건 재편성", "15:00", "NS 1500", "", "농", None, "디엔",
]
# PPL name with embedded qualifier (original-air date of the rerun segment).
SHEET2_QUALIFIER = [
    datetime.datetime(2026, 1, 12), "월", "드라마X (12/31)", "16:00", "HNS 1600", "", "홈앤", 1600, "아이원",
]
# Plain (non-string) date, weekday-consistent, no overnight date/weekday
# annotation -- but the broadcast cell's OWN time token is >=2400. This must
# still yield overnight=True + next-day HH-24:MM, independent of the date
# cell's overnight signal (real-file rows like "NS 2500" on a plain datetime
# date -- 298/686 such rows were missed before this was wired through).
SHEET2_PLAIN_DATE_LATE_TIME = [
    datetime.datetime(2026, 1, 13), "화", "심야단독쇼", "17:00", "NS 2500", "", "농", 2000, "센",
]
# Irresolvable year: cell stores 2026-01-20 (화/Tue), 요일 says 월(Mon) --
# matches neither the stored year (2026-01-20 is 화) NOR the +1-year
# correction (2027-01-20 is 수/Wed, not 월 either). Must land on the
# "neither stored year nor +1-year correction is window-consistent" branch:
# weekday_ok=False + year_ambiguous, air_date stays the STORED (uncorrected)
# date -- never silently guessed (T17 review MINOR #3, previously untested).
SHEET2_YEAR_IRRESOLVABLE = [
    datetime.datetime(2026, 1, 20), "월", "미해결연도쇼", "20:00", "MK 2000", "", "명품", 1400, "리버",
]
# Unparseable string date: a non-blank 날짜 cell that is neither a datetime
# nor an overnight 'MM/DD->DD' string (stray free text like 미정). air_date
# stays None, so the row can never earn a slot key and never reaches
# `collapsed`/the placements CSV -- that drop MUST be loud (unparseable_date
# anomaly), never silent (user-manual overclaim review, 2026-07-03).
SHEET2_UNPARSEABLE_DATE = [
    "미정", "", "날짜미정쇼", "21:00", "CJ 2100", "", "씨", 1000, "유안",
]
# BLANK (None) 날짜 cell but a POPULATED 홈쇼핑 방송 (broadcast) cell: distinct
# from unparseable_date (that cell is non-blank stray text; this one is empty).
# The row survives the both-blank row guard, _resolve_date returns air_date=None
# with anomaly_kind=None, so without a dedicated channel the row -- and its cost
# evidence (5000) -- would vanish from every output with NO trace. That drop
# MUST be loud: a distinct `missing_date` anomaly (final whole-branch review
# Finding 1). Real-file condition: a genuinely empty 날짜 cell on a row that
# still carries a broadcast + 비용.
SHEET2_MISSING_DATE = [
    None, "월", "누락날짜쇼", "10:00", "NS 1000", "", "농", 5000, "유안",
]

# --- Real-file overnight/plain string-date variants the original
# _OVERNIGHT_DATE_RE (right side = bare DD only) missed. After 302058f made
# unparseable_date loud, 118 real-workbook rows surfaced -- all of them one
# of the shapes below (counts from data/agency/agency_anomalies.csv). Each
# must parse (weekday/window validation semantics identical to the existing
# overnight branch) and reach `collapsed`, NOT emit unparseable_date. ---

# Overnight with the FULL MM/DD repeated on the right side, month-crossing
# (real shape '04/30->05/01' 목->금, 34 rows). air_date = LEFT side.
SHEET2_OVERNIGHT_FULL_RIGHT_MONTH_CROSS = [
    "04/30->05/01", "목->금", "월말심야쇼", "23:00", "GS 2300", "", "지", 800, "유안",
]
# Overnight with full MM/DD right side, same month ('02/17->02/18', 29 rows).
SHEET2_OVERNIGHT_FULL_RIGHT_SAME_MONTH = [
    "02/17->02/18", "화->수", "이월심야쇼", "22:00", "NS 2200", "", "농", 850, "이안",
]
# Single-digit month/day variant ('3/24->3/25', 14 rows).
SHEET2_OVERNIGHT_FULL_RIGHT_SINGLE_DIGIT = [
    "3/24->3/25", "화->수", "삼월심야쇼", "21:00", "CJ 2100", "", "씨", 900, "센",
]
# '=>' arrow variant with a space before the arrow, month-crossing
# ('1/31 =>2/1' 토->일, 32 rows).
SHEET2_OVERNIGHT_FAT_ARROW = [
    "1/31 =>2/1", "토->일", "월경계심야쇼", "23:30", "SK 2330", "", "에스", 950, "유림",
]
# Korean-form plain date, no overnight ('04월 16일' 목, 5 rows).
SHEET2_KOREAN_DATE = [
    "04월 16일", "목", "한글날짜쇼", "10:00", "LT 1000", "", "롯", 1000, "디엔",
]
# Double-slash typo, plain date form but with an overnight 요일 annotation
# ('09//15' 화->수, 3 rows) -- the X->Y weekday carries the overnight signal.
SHEET2_DOUBLE_SLASH_DATE = [
    "09//15", "화->수", "이중슬래시쇼", "20:00", "HNS 2000", "", "홈앤", 1050, "아이원",
]
# Korean-form date whose weekday only matches the +1-year correction:
# 2026-01-20 is 화, 요일 says 수 -> corrected 2027-01-20 (수) is inside the
# snapshot window (2026-01-05 + 400d) -> same year-correction semantics as
# the datetime branch must apply to the new string forms too.
SHEET2_KOREAN_DATE_YEAR_CORRECTED = [
    "01월 20일", "수", "한글연도보정쇼", "11:00", "MK 1100", "", "명품", 1100, "리버",
]

SHEET2_ROWS = [
    SHEET2_SUPERSEDED_SLOT_NEW, SHEET2_YEAR_BUG, SHEET2_FAR_FORWARD, SHEET2_OVERNIGHT,
    SHEET2_NO_PPL, SHEET2_NOISE, SHEET2_PACKAGE, SHEET2_COMPENSATION, SHEET2_QUALIFIER,
    SHEET2_PLAIN_DATE_LATE_TIME, SHEET2_YEAR_IRRESOLVABLE, SHEET2_UNPARSEABLE_DATE,
    SHEET2_MISSING_DATE,
    SHEET2_OVERNIGHT_FULL_RIGHT_MONTH_CROSS, SHEET2_OVERNIGHT_FULL_RIGHT_SAME_MONTH,
    SHEET2_OVERNIGHT_FULL_RIGHT_SINGLE_DIGIT, SHEET2_OVERNIGHT_FAT_ARROW,
    SHEET2_KOREAN_DATE, SHEET2_DOUBLE_SLASH_DATE, SHEET2_KOREAN_DATE_YEAR_CORRECTED,
]

# ---------------------------------------------------------------------------
# Sheet 3: 테스트B 0105 및 부가 — snapshot 2026-01-05, DIFFERENT family
# ("테스트B"), header at row 2, 아이템 column present, duplicated 홈쇼핑
# header (H2 and I2 both literally "홈쇼핑"), plus a whole-row one-column
# shift (cost lands in the agency column, agency column holds issue text).
# ---------------------------------------------------------------------------
SHEET3_HEADER = [
    "아이템", "날짜", "요일", "PPL 명", "종료시간", "홈쇼핑", "홈쇼핑", "비용", "대행사",
]
# Note: two literal "홈쇼핑" headers -- first (index 5, col F) is the
# broadcast column (channel+time string like "NS 0530"); second (index 6,
# col G) is the company short-code column. Both are labelled "홈쇼핑".

SHEET3_NORMAL = [
    "테스트B", datetime.datetime(2026, 1, 6), "화", "부가아이템쇼", "17:00", "NS 1700", "농", 2200, "센",
]
# Whole-row one-column shift: everything shifted one column to the right of
# where it belongs, so 비용 (numeric) lands in the 대행사 column, and the
# 대행사 column's issue-text ("NS 불가") lands where cost should read -- i.e.
# the row's actual cell-by-cell values: 홈쇼핑(company) cell holds issue text,
# 비용 cell is empty/non-numeric, 대행사 cell holds a bare number.
SHEET3_SHIFTED = [
    "테스트B", datetime.datetime(2026, 1, 7), "수", "이동아이템쇼", "18:00", "GS 1800", "NS 불가", None, 1600,
]

SHEET3_ROWS = [SHEET3_NORMAL, SHEET3_SHIFTED]

# ---------------------------------------------------------------------------
# Sheet 4: 테스트C 0109 — snapshot 2026-01-09, its OWN family (isolated from
# 테스트A's collapse/supersede tests). Header drift variant seen on real
# sheets (e.g. "알부민 1226 오전"): BOTH "홈쇼핑 방송" (broadcast string) AND a
# separate bare "홈쇼핑" (company code) headers present -- NOT a
# duplicated-bare-홈쇼핑 pair. The bare 홈쇼핑 column must map to company, not
# collide with the broadcast column (regression fixture for a header-mapping
# bug found against the real workbook).
# ---------------------------------------------------------------------------
SHEET4_HEADER = ["날짜", "요일", "PPL 명", "종료시간", "홈쇼핑 방송", "홈쇼핑", "비용", "대행사"]
SHEET4_ROWS = [
    [datetime.datetime(2026, 1, 9), "금", "동거동락", "18:00", "SK 1800", "에스", 2600, "이안"],
]

# ---------------------------------------------------------------------------
# Sheet 5: 테스트D 0110 — its own family, header row PAST the 6-row scan
# window (_find_header only scans rows 1-6). Regression fixture: an
# unparseable sheet must be LOUD (sheet_unparseable anomaly + a
# SnapshotSheet(..., 0) entry), not silently swallowed (T17 review MINOR #2).
# ---------------------------------------------------------------------------
SHEET5_HEADER = ["날짜", "요일", "PPL 명", "종료시간", "홈쇼핑 방송", "홈쇼핑사", "비용", "대행사"]
SHEET5_ROWS = [
    [datetime.datetime(2026, 1, 10), "토", "숨은헤더쇼", "19:00", "NS 1900", "농", 1300, "유안"],
]


# ---------------------------------------------------------------------------
# Same-snapshot-date tie fixture (T17 review IMPORTANT #1): two sheets in one
# family both name-map to the SAME snapshot_date via sheet_snapshot_date()
# ('테스트E 0201_오전' and '테스트E 0201_현재' both -> 2026-02-01), each with a
# DIFFERENT cost for the identical slot key. The deterministic winner must be
# the 오후/현재-ranked sheet regardless of which sheet openpyxl iterates
# first -- physical sheet order must never flip the collapsed result.
# ---------------------------------------------------------------------------
SAME_DATE_HEADER = ["날짜", "요일", "PPL 명", "종료시간", "홈쇼핑 방송", "홈쇼핑사", "비용", "대행사"]
SAME_DATE_MORNING_SHEET = "테스트E 0201_오전"
SAME_DATE_CURRENT_SHEET = "테스트E 0201_현재"
SAME_DATE_MORNING_ROWS = [
    [datetime.datetime(2026, 2, 1), "일", "동일날짜쇼", "20:00", "NS 2000", "농", 1100, "유안"],
]
SAME_DATE_CURRENT_ROWS = [
    [datetime.datetime(2026, 2, 1), "일", "동일날짜쇼", "20:00", "NS 2000", "농", 9900, "유안"],
]


def build_same_date_tie(path: pathlib.Path, sheet_order: str) -> None:
    """Two-sheet same-snapshot-date fixture in a controllable physical order.

    sheet_order='morning_first' writes 오전 then 현재 (openpyxl active-sheet
    order); 'current_first' writes 현재 then 오전. The collapsed winner
    (highest cost=9900, from the 현재 sheet) and the same_snapshot_date_tie
    anomaly must both be identical regardless of which order is used.
    """
    wb = openpyxl.Workbook()
    if sheet_order == "morning_first":
        ws_a = wb.active
        ws_a.title = SAME_DATE_MORNING_SHEET
        _write_sheet(ws_a, SAME_DATE_HEADER, header_row=2, rows=SAME_DATE_MORNING_ROWS)
        ws_b = wb.create_sheet(SAME_DATE_CURRENT_SHEET)
        _write_sheet(ws_b, SAME_DATE_HEADER, header_row=2, rows=SAME_DATE_CURRENT_ROWS)
    elif sheet_order == "current_first":
        ws_a = wb.active
        ws_a.title = SAME_DATE_CURRENT_SHEET
        _write_sheet(ws_a, SAME_DATE_HEADER, header_row=2, rows=SAME_DATE_CURRENT_ROWS)
        ws_b = wb.create_sheet(SAME_DATE_MORNING_SHEET)
        _write_sheet(ws_b, SAME_DATE_HEADER, header_row=2, rows=SAME_DATE_MORNING_ROWS)
    else:
        raise ValueError(f"unknown sheet_order: {sheet_order!r}")
    wb.save(path)


def _write_sheet(ws, header, header_row, rows):
    for _ in range(header_row - 1):
        ws.append([])
    ws.append(header)
    for row in rows:
        ws.append(list(row))


# ---------------------------------------------------------------------------
# LOADABLE fixture (T14 item 6 build half): quirk-bearing but load-clean.
# The full build() fixture deliberately contains rows the LOAD lane must
# REJECT (weekday_ok=False -> whole-transaction rollback), so a successful
# end-to-end agency load needs this second workbook: every row either loads
# or is a by-design costless/anomaly row that the lane accounts for loudly.
# Encodes the T14 owner decisions (2026-07-04, .superpowers/sdd/progress.md):
#   Q1 비용 unit = 만원 (e.g. 2500 -> 25,000,000 KRW at load)
#   Q3 PS / PS MAX / 마그네슘 / 알부민 = FOUR DISTINCT canonical products
#      (아이템 column carries the per-row product on PS-family sheets)
#   Q4 package note "01/17+02/21" on a Feb air-date row -> ONE placement,
#      period_month = 2026-01 (FIRST air month), slots keep real air dates
# ---------------------------------------------------------------------------
LOAD_S1_NAME = "알부민 0102"
LOAD_S1_HEADER = ["날짜", "요일", "PPL 명", "종료시간", "홈쇼핑 방송", "홈쇼핑사", "비용", "대행사"]
LOAD_S1_ROWS = [
    # slot mentioned ONLY in this earlier snapshot -> still collapses (last mention)
    [datetime.datetime(2026, 1, 3), "토", "새아침드라마", "09:00", "NS 0900", "농", 1200, "유안"],
    # superseded by the 0105 snapshot's 2500 version -> must NOT load at 2000
    [datetime.datetime(2026, 1, 4), "일", "장수의품격", "10:00", "GS 1000", "지", 2000, "이안"],
]

LOAD_S2_NAME = "알부민 0105"
LOAD_S2_HEADER = ["날짜", "요일", "PPL 명", "종료시간", "홈쇼핑 방송", "이슈사항", "홈쇼핑사", "비용", "대행사"]
LOAD_S2_ROWS = [
    # collapse winner: same slot key as the 0102 row, newer snapshot, cost 2500
    [datetime.datetime(2026, 1, 4), "일", "장수의품격", "10:00", "GS 1000", "", "지", 2500, "이안"],
    # year-entry bug: stored 2025-01-08(수) + 요일 목 -> corrected 2026-01-08
    [datetime.datetime(2025, 1, 8), "목", "밤하늘의별", "11:00", "KT 1100", "", "케이", 1800, "센"],
    # overnight string date + >=2400 time -> air 2026-01-16, start 01:00
    ["01/16->17", "금->토", "심야PPL드라마", "2500", "SSG 2500", "", "슥", 900, "유림"],
    # NO PPL: costless by design (negative evidence, not a reject)
    [datetime.datetime(2026, 1, 9), "금", "NO PPL", "", "LT 1400", "", "롯", None, ""],
    # 보상건: costless by design
    [datetime.datetime(2026, 1, 11), "일", "보상건 재편성", "15:00", "NS 1500", "", "농", None, "디엔"],
    # noise broadcast token: loud parse anomaly, costless -> accounted, not rejected
    [datetime.datetime(2026, 1, 10), "토", "정체불명방송", "13:00", "삭제됨", "", "", None, ""],
    # Q4 package: TWO member rows (one per air date), the SAME note on each --
    # the real-file shape ("one negotiated amount covering several air dates").
    # Must collapse to ONE placement, period_month = 2026-01 (FIRST air month,
    # not the second row's February), 2 slot allocations on the REAL air dates.
    [datetime.datetime(2026, 1, 17), "토", "패키지드라마", "14:00", "CJ 1400", "01/17+02/21", "씨", 4500, "웨일즈"],
    [datetime.datetime(2026, 2, 21), "토", "패키지드라마", "14:00", "CJ 1400", "01/17+02/21", "씨", 4500, "웨일즈"],
    # Q4 package member airing the SAME date as the first mention but at a
    # DIFFERENT time (same-day rebroadcast, C-15): a distinct slot key, so it
    # survives collapse -- but the first mention's fan-out linked 14:00, so
    # this row's own 20:00 slot never receives an allocation. The fold must
    # be LOUD (패키지 구성 슬롯 불일치 warning), never a silent `continue`
    # (round-2 review finding 1: date-only mismatch check).
    [datetime.datetime(2026, 1, 17), "토", "패키지드라마", "20:00", "CJ 2000", "01/17+02/21", "씨", 4500, "웨일즈"],
    # Q4 package with a member-date MISMATCH: the second member row airs on
    # 03/07, a date the shared note does NOT list. Still ONE placement (from
    # the first mention), but the uncovered member's linkage must be LOUD
    # (패키지 구성일 불일치 warning), never a silent drop.
    [datetime.datetime(2026, 1, 24), "토", "패키지드라마2", "16:00", "CJ 1600", "01/24+02/28", "씨", 3000, "웨일즈"],
    [datetime.datetime(2026, 3, 7), "토", "패키지드라마2", "16:00", "CJ 1600", "01/24+02/28", "씨", 3000, "웨일즈"],
    # orphan: costed row with NO matching internal slot -> placement loads,
    # allocation is loudly skipped
    [datetime.datetime(2026, 1, 9), "금", "무연결쇼", "19:00", "NS 1900", "", "농", 700, "디엔"],
    # costed row whose 홈쇼핑 방송 cell carries a channel token but NO 3-4 digit
    # time ('NS 불가' — 4 such costed rows in the real workbook, e.g.
    # '알부민 0324!r83'). The T17 parser's _normalize_time falls back to the
    # RAW cell string, so start_time_raw='NS 불가' reaches the load; the load
    # must route it to the LOUD skipped-linkage path (placement kept,
    # allocation withheld) — never a psycopg InvalidDatetimeFormat crash that
    # kills the whole run and its reject/warning report (T14 build review
    # round 1, trust parity (b)).
    [datetime.datetime(2026, 1, 18), "일", "무시간쇼", "", "NS 불가", "", "농", 560, "디엔"],
]

LOAD_S3_NAME = "PS 0105"
LOAD_S3_HEADER = ["아이템", "날짜", "요일", "PPL 명", "종료시간", "홈쇼핑 방송", "이슈사항", "홈쇼핑사", "비용", "대행사"]
LOAD_S3_ROWS = [
    # Q3: PS and PS MAX are DISTINCT products; 마그네슘 is a third; the 알부민
    # family sheets (no 아이템 column) fall back to family name -> 4 canonicals.
    ["PS", datetime.datetime(2026, 1, 6), "화", "PS쇼핑드라마", "12:00", "SK 1200", "", "에스", 1000, "유안"],
    ["PS MAX", datetime.datetime(2026, 1, 13), "화", "PS맥스드라마", "12:00", "SK 1200", "", "에스", 1100, "유안"],
    ["마그네슘", datetime.datetime(2026, 1, 7), "수", "마그네슘드라마", "10:00", "LT 1000", "", "롯", 800, "이안"],
]


def build_loadable(path: pathlib.Path) -> None:
    """Loadable agency workbook: 3 sheets, 2 families (알부민, PS)."""
    wb = openpyxl.Workbook()
    ws1 = wb.active
    ws1.title = LOAD_S1_NAME
    _write_sheet(ws1, LOAD_S1_HEADER, header_row=2, rows=LOAD_S1_ROWS)
    ws2 = wb.create_sheet(LOAD_S2_NAME)
    _write_sheet(ws2, LOAD_S2_HEADER, header_row=3, rows=LOAD_S2_ROWS)
    ws3 = wb.create_sheet(LOAD_S3_NAME)
    _write_sheet(ws3, LOAD_S3_HEADER, header_row=2, rows=LOAD_S3_ROWS)
    wb.save(path)


# ---------------------------------------------------------------------------
# UPDATED re-share of the loadable workbook (round-2 review finding 2): the
# agency re-shares the SAME cumulative file with one new snapshot sheet
# appended. Every previously loaded sheet is still inside, so wholesale
# re-loading it must be BLOCKED (scope overlap) while agency-lane rows are
# live -- otherwise every already-collapsed row re-inserts as a new placement
# and the reconciliation columns double-count.
# ---------------------------------------------------------------------------
LOAD_V2_SHEET_NAME = "알부민 0110"
LOAD_V2_NEW_ROW = [
    datetime.datetime(2026, 1, 19), "월", "장수의품격", "10:00", "GS 1000", "지", 2600, "이안",
]


def build_loadable_v2(path: pathlib.Path) -> None:
    """build_loadable + one appended snapshot sheet (the steady-state
    re-share shape: snapshot files accumulate, analysis §5 / C-15)."""
    build_loadable(path)
    wb = openpyxl.load_workbook(path)
    ws = wb.create_sheet(LOAD_V2_SHEET_NAME)
    _write_sheet(ws, LOAD_S1_HEADER, header_row=2, rows=[LOAD_V2_NEW_ROW])
    wb.save(path)


# ---------------------------------------------------------------------------
# LOUD-KEEP fixture (ADR-006, owner 2026-07-07): the four agency-lane seams
# that turn former rejects / entity leaks into loud-but-kept behavior. ONE
# 아이템-bearing PS-family sheet; every row is synthetic. Slots the loadable
# rows link to are seeded by the e2e test (LOUD_KEEP_SLOTS there).
#   seam 1 — company_raw (홈쇼핑사 열) memo strings never become channel
#            entities ('NS 불가' spaced-issue text; '정률' has no space and no
#            issue token, so it defeats _looks_like_issue_text — only the alias
#            WHITELIST catches it). The placement still loads.
#   seam 2 — a costed row with an empty/noise 홈쇼핑 방송 cell (no channel) LOADS
#            as a placement with no slot allocation (cost evidence is the value).
#   seam 3 — a weekday_ok=False row is loud-kept (warning), not rejected; with
#            a matching internal slot it still earns its allocation.
#   seam 4 — a placeholder product token ('미정') is excluded from the product
#            entity stream; the placement still loads.
# ---------------------------------------------------------------------------
LOUD_KEEP_SHEET = "PS 0201"
LOUD_KEEP_HEADER = [
    "아이템", "날짜", "요일", "PPL 명", "종료시간", "홈쇼핑 방송", "이슈사항", "홈쇼핑사", "비용", "대행사",
]
LOUD_KEEP_ROWS = [
    # control: loads cleanly, links to its seeded slot
    ["PS", datetime.datetime(2026, 1, 19), "월", "정상쇼", "09:00", "NS 0900", "", "농", 500, "유안"],
    # seam 2: empty 홈쇼핑 방송 cell -> channel_raw None; costed -> loud-keep
    # placement, NO allocation (no channel to find a slot)
    ["PS", datetime.datetime(2026, 1, 20), "화", "채널없는쇼", "10:00", "", "", "", 600, "유안"],
    # seam 2: owner-final PPL cancellation token -> noise_channel_token, not a
    # real PPL channel; still costed, so it loads as a slotless placement
    ["PS", datetime.datetime(2026, 1, 24), "토", "PPL취소쇼", "14:00", "PPL 취소완료", "", "", 650, "유안"],
    # seam 3: stored 2026-01-20 is 화(Tue) but 요일 says 월(Mon) -> weekday_ok
    # False; loud-kept, and with a seeded (2026-01-20, 20:00, NS) slot it still
    # allocates
    ["PS", datetime.datetime(2026, 1, 20), "월", "요일불일치쇼", "20:00", "NS 2000", "", "농", 1400, "유안"],
    # seam 1: company_raw 'NS 불가' is spaced issue text (a memo) -> excluded
    # from the channel entity stream; the placement loads on its real GS channel
    ["PS", datetime.datetime(2026, 1, 21), "수", "메모회사쇼", "11:00", "GS 1100", "", "NS 불가", 900, "유안"],
    # seam 1: company_raw '정률' has no space and no issue token (defeats
    # _looks_like_issue_text) -> only the alias WHITELIST excludes it
    ["PS", datetime.datetime(2026, 1, 22), "목", "정률메모쇼", "12:00", "GS 1200", "", "정률", 950, "유안"],
    # seam 4: 아이템 '미정' is a placeholder product token -> excluded from the
    # product entity stream; the placement loads on its NS channel
    ["미정", datetime.datetime(2026, 1, 23), "금", "미정상품쇼", "13:00", "NS 1300", "", "농", 700, "유안"],
]


def build_loud_keep(path: pathlib.Path) -> None:
    """Single-sheet workbook exercising all four ADR-006 loud-keep seams."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = LOUD_KEEP_SHEET
    _write_sheet(ws, LOUD_KEEP_HEADER, header_row=2, rows=LOUD_KEEP_ROWS)
    wb.save(path)


# ---------------------------------------------------------------------------
# REJECT fixture: after ADR-006 the ONLY remaining agency reject is a costed
# row with no PPL name (no tv_show entity -> no placement can be created). The
# one-transaction rollback mechanic must still fire and discard everything.
# ---------------------------------------------------------------------------
REJECT_NO_PPL_SHEET = "PS거부 0201"
REJECT_NO_PPL_HEADER = ["날짜", "요일", "PPL 명", "종료시간", "홈쇼핑 방송", "홈쇼핑사", "비용", "대행사"]
REJECT_NO_PPL_ROWS = [
    # a clean row that WOULD load — proves the rollback discards even committed-
    # in-txn work when a later row rejects
    [datetime.datetime(2026, 1, 19), "월", "정상쇼", "09:00", "NS 0900", "농", 500, "유안"],
    # costed row with an EMPTY PPL 명 cell -> reject -> whole-transaction rollback
    [datetime.datetime(2026, 1, 20), "화", "", "10:00", "GS 1000", "지", 800, "유안"],
]


def build_reject_no_ppl(path: pathlib.Path) -> None:
    """Workbook whose costed no-PPL row still rejects (ADR-006 keeps this one)."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = REJECT_NO_PPL_SHEET
    _write_sheet(ws, REJECT_NO_PPL_HEADER, header_row=2, rows=REJECT_NO_PPL_ROWS)
    wb.save(path)


def build(path: pathlib.Path) -> None:
    wb = openpyxl.Workbook()
    ws1 = wb.active
    ws1.title = "테스트A 0102"
    _write_sheet(ws1, SHEET1_HEADER, header_row=2, rows=SHEET1_ROWS)

    ws2 = wb.create_sheet("테스트A 0105")
    _write_sheet(ws2, SHEET2_HEADER, header_row=3, rows=SHEET2_ROWS)

    ws3 = wb.create_sheet("테스트B 0105 및 부가")
    _write_sheet(ws3, SHEET3_HEADER, header_row=2, rows=SHEET3_ROWS)

    ws4 = wb.create_sheet("테스트C 0109")
    _write_sheet(ws4, SHEET4_HEADER, header_row=2, rows=SHEET4_ROWS)

    ws5 = wb.create_sheet("테스트D 0110")
    _write_sheet(ws5, SHEET5_HEADER, header_row=8, rows=SHEET5_ROWS)

    wb.save(path)


if __name__ == "__main__":
    import sys
    build(pathlib.Path(sys.argv[1]))
