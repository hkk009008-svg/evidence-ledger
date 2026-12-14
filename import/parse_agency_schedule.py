"""Pure parser: agency-shared PPL schedule workbook (편성 공유 family) -> normalized
rows. No DB access here (Task 17; mirrors the Task 11 parse_workbook.py shape).

Workbook family: one sheet per schedule snapshot, named
"<product-family> MMDD[ variant]" (e.g. "알부민 0326_현재", "PS 0630 및 마그네슘 (2)").
Columns (with per-sheet drift): 날짜, 요일, PPL 명, 종료시간, 홈쇼핑 방송,
[이슈사항], 홈쇼핑사/홈쇼핑(company), 비용, 대행사(agency), plus an optional 아이템
column in later sheets. See docs/data-sources/2026-07-03-agency-schedule-analysis.md
for the full quirk taxonomy this module handles.

CLI (propose-only, mirrors Task 13's run_import.py conventions):
    python import/parse_agency_schedule.py <xlsx> --out-dir data/agency/
writes agency_merges.csv / agency_placements.csv / agency_anomalies.csv under
data/ (gitignored). No DB connection imports anywhere in this module.
"""
from __future__ import annotations

import argparse
import csv
import dataclasses
import datetime
import pathlib
import re
import sys
from decimal import Decimal, InvalidOperation

import openpyxl
from openpyxl.utils import column_index_from_string, get_column_letter

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from propose_merges import write_checklist  # noqa: E402

WEEKDAYS = "월화수목금토일"
WD = {c: i for i, c in enumerate(WEEKDAYS)}

# Overnight date: right side is either a bare DD ('01/16->17') or a full
# MM/DD -- possibly month-crossing ('04/30->05/01'); arrow spellings seen in
# the real file: '->', '→', '=>' (the last with a stray space: '1/31 =>2/1').
_OVERNIGHT_DATE_RE = re.compile(
    r"^\s*(\d{1,2})[/.](\d{1,2})\s*(?:->|→|=>)\s*(?:\d{1,2}[/.])?\d{1,2}\s*$")
_KOREAN_DATE_RE = re.compile(r"^\s*(\d{1,2})\s*월\s*(\d{1,2})\s*일\s*$")
# Plain MM/DD string; [/.]{1,2} also absorbs the real-file '09//15' typo.
_PLAIN_MMDD_RE = re.compile(r"^\s*(\d{1,2})\s*[/.]{1,2}\s*(\d{1,2})\s*$")
_OVERNIGHT_WD_RE = re.compile(r"^\s*([월화수목금토일])\s*(?:->|→)\s*([월화수목금토일])\s*$")
_CHAN_RE = re.compile(r"^\s*([A-Za-z가-힣&]+)")
_TIME_RE = re.compile(r"(\d{3,4})")
_QUALIFIER_RE = re.compile(r"^(.*?)\s*\((\d{1,2}/\d{1,2})\)\s*$")
_NOISE_TOKENS = {"삭제됨", "DATA 체크해볼것", "데이터~", "반납", "PPL 취소완료"}

SNAPSHOT_WINDOW_BEFORE_DAYS = 45
SNAPSHOT_WINDOW_AFTER_DAYS = 400

# Sheet names ('MMDD') and string dates ('MM/DD') carry no year. The year is
# derived from each sheet's own weekday-confirmed dated rows (see
# _derive_snapshot_year). Only when a sheet offers no such evidence does the
# parser ASSUME the era of the first shared workbook -- a December-opened
# twelve months, December DEFAULT_ERA_START_YEAR through November of the next
# year -- and it says so with a `snapshot_year_assumed` anomaly.
DEFAULT_ERA_START_YEAR = 2025


# ---------------------------------------------------------------------------
# Dataclasses (brief §Interfaces)
# ---------------------------------------------------------------------------

@dataclasses.dataclass
class SnapshotSheet:
    sheet_name: str
    family: str
    snapshot_date: datetime.date | None
    n_rows: int


@dataclasses.dataclass
class AgencyPlacementRow:
    source_ref: str
    family: str
    item_raw: str | None
    air_date: datetime.date | None
    overnight: bool
    weekday_ok: bool
    ppl_show_raw: str | None
    ppl_qualifier: str | None
    channel_raw: str | None
    start_time_raw: str | None
    company_raw: str | None
    issue_raw: str | None
    cost: Decimal | None
    agency_raw: str | None
    note_raw: str | None
    snapshot_date: datetime.date | None


@dataclasses.dataclass
class Anomaly:
    """`kind` values emitted by this module: `year_ambiguous` (neither the
    stored year nor a window-consistent +1-year correction matches the
    weekday annotation), `unparseable_date` (non-blank 날짜 cell that parses
    as none of the recognized forms: datetime, overnight 'MM/DD->[MM/]DD'
    (arrows ->, →, =>), Korean 'MM월 DD일', or plain 'MM/DD' -- air_date stays
    None, so the row is excluded from `collapsed`/the placements CSV and
    this anomaly is its only trace in any output), `missing_date` (BLANK/None
    날짜 cell on a row whose 홈쇼핑 방송 (broadcast) cell IS populated -- a
    DIFFERENT condition from unparseable_date, which requires a non-blank
    cell: here the date cell is empty, but the surviving broadcast means the
    row otherwise carries real cost/slot evidence. air_date stays None so the
    row still can't earn a complete identity -> excluded from `collapsed`/the
    placements CSV, making this anomaly its only trace; the `detail` records
    the broadcast + cost so the vanished evidence is recoverable),
    `missing_slot_coordinates` (both date and broadcast are blank but another
    evidence field is populated), `invalid_time_token` (the first matched
    HHMM token has unsupported hours or minutes), `column_shift_suspect`
    (whole-row one-column shift heuristic), `noise_channel_token` (broadcast
    cell matched a known noise token / wasn't a parseable channel),
    `non_numeric_cost`, `non_finite_cost`, or `sub_krw_cost` (비용 cannot be
    represented as a finite whole-KRW Decimal value), `negative_cost` (the
    exact signed Decimal is retained as evidence but blocks import), `sheet_unparseable`
    (no header row found in a sheet's first 6 rows -- `source_ref` =
    `<sheet>!r0`), `same_snapshot_date_tie` (two or more sheets in a family
    collapsed to the same `snapshot_date`; `source_ref` = `<later-sheet>!r0`,
    detail names both sheets + which rule decided the winner: suffix rank
    vs. sheet position), `snapshot_year_assumed` (the YEAR of a sheet's
    'MMDD' snapshot date could not be taken from the sheet's own
    weekday-confirmed dated rows -- there were none, or they pointed before
    the default era -- so the default era year was assumed; `source_ref` =
    `<sheet>!r0`)."""
    source_ref: str
    kind: str
    detail: str


@dataclasses.dataclass
class AgencyParseOutput:
    snapshots: list[SnapshotSheet]
    collapsed: list[AgencyPlacementRow]
    anomalies: list[Anomaly]
    all_rows: list[AgencyPlacementRow] = dataclasses.field(default_factory=list)


# ---------------------------------------------------------------------------
# Sheet-name / snapshot-date parsing
# ---------------------------------------------------------------------------

def _sheet_mmdd(name: str) -> tuple[int, int] | None:
    """(month, day) from the sheet name's 'MMDD' token, or None."""
    m = re.search(r"(\d{4})", name)
    if not m:
        return None
    mmdd = m.group(1)
    mo, d = int(mmdd[:2]), int(mmdd[2:])
    if not (1 <= mo <= 12 and 1 <= d <= 31):
        return None
    return mo, d


def _era_year(era_start_year: int, month: int) -> int:
    """Calendar year of `month` inside the December-opened era that starts in
    December of `era_start_year` (December -> that year, January..November ->
    the next)."""
    return era_start_year if month == 12 else era_start_year + 1


def _era_start_year(snapshot: datetime.date | None) -> int:
    """Start year of the December-opened era a snapshot date falls in; the
    default era when there is no snapshot to place."""
    if snapshot is None:
        return DEFAULT_ERA_START_YEAR
    return snapshot.year if snapshot.month == 12 else snapshot.year - 1


def sheet_snapshot_date(name: str, year: int | None = None) -> datetime.date | None:
    """Snapshot date from sheet name 'MMDD' token.

    `year` is the year derived for this sheet (see _derive_snapshot_year).
    Without it the DEFAULT era is assumed: December -> DEFAULT_ERA_START_YEAR,
    any other month -> the year after. parse() never relies on that silently:
    it reports the assumption as a `snapshot_year_assumed` anomaly.
    """
    mmdd = _sheet_mmdd(name)
    if mmdd is None:
        return None
    mo, d = mmdd
    if year is None:
        year = _era_year(DEFAULT_ERA_START_YEAR, mo)
    try:
        return datetime.date(year, mo, d)
    except ValueError:
        return None


def _confirmed_row_dates(ws, header_row: int, cols: dict[str, str]) -> list[datetime.date]:
    """Air dates of the sheet's rows whose YEAR is proven by the row itself:
    a real date-typed 날짜 cell whose 요일 annotation matches the stored date,
    or matches it one year later (the year-entry bug: 'January typed in
    December keeps the old year'). Rows without a usable annotation, and
    year-less string dates, prove nothing and are left out."""
    confirmed: list[datetime.date] = []
    for r in ws.iter_rows(min_row=header_row + 1):
        raw_date = wd_raw = None
        for c in r:
            if c.value is None:
                continue
            role = cols.get(get_column_letter(c.column))
            if role == "date":
                raw_date = c.value
            elif role == "weekday":
                wd_raw = c.value
        if not isinstance(raw_date, datetime.datetime):
            continue
        d = raw_date.date()
        ok = _weekday_matches(d, wd_raw)
        if ok:
            confirmed.append(d)
        elif ok is False:
            try:
                later = d.replace(year=d.year + 1)
            except ValueError:
                continue
            if _weekday_matches(later, wd_raw):
                confirmed.append(later)
    return confirmed


def _derive_snapshot_year(mo: int, d: int,
                          confirmed: list[datetime.date]) -> int | None:
    """Year of a sheet's 'MMDD' snapshot date, voted by the sheet's own
    weekday-confirmed air dates; None when there are none.

    A sheet is a snapshot of the FORWARD schedule: its rows air from shortly
    before the snapshot date (SNAPSHOT_WINDOW_BEFORE_DAYS) through the
    following months. So each confirmed date votes for the latest year whose
    MMDD lies no more than that many days after it -- the twelve-month bucket
    the date falls in -- and the bucket holding the most rows wins (earliest
    year on a tie: schedules are densest right after the snapshot).
    """
    before = datetime.timedelta(days=SNAPSHOT_WINDOW_BEFORE_DAYS)
    votes: dict[int, int] = {}
    for air in confirmed:
        # 9 years back covers a Feb-29 'MMDD', valid only in leap years
        for year in range(air.year + 1, air.year - 9, -1):
            try:
                candidate = datetime.date(year, mo, d)
            except ValueError:
                continue
            if candidate - before <= air:
                votes[year] = votes.get(year, 0) + 1
                break
    if not votes:
        return None
    top = max(votes.values())
    return min(year for year, n in votes.items() if n == top)


_INTRADAY_RANK = {"오전": 1, "오후": 2, "현재": 3}


def _intraday_rank(sheet_name: str) -> int:
    """Deterministic intra-day ordering for sheets sharing the same MMDD.

    0 = bare 'MMDD' with no recognized suffix (ranks below any suffixed
    variant of the same date); 1 = 오전; 2 = 오후 (also matches 오후버전, since
    the token is a substring match); 3 = 현재 (treated as latest-of-day).
    Order is by *earliest recognized token* left-to-right in the sheet name
    when multiple tokens somehow co-occur, but in practice each sheet name
    carries at most one of these tokens.
    """
    best = 0
    for token, rank in _INTRADAY_RANK.items():
        if token in sheet_name:
            best = max(best, rank)
    return best


def _family(sheet_name: str) -> str:
    return sheet_name.strip().split()[0] if sheet_name.strip() else sheet_name


# ---------------------------------------------------------------------------
# Header-drift column mapping
# ---------------------------------------------------------------------------

def _find_header(ws):
    """Return (header_row_index, {col_letter: header_text}) scanning first 6 rows."""
    for row in ws.iter_rows(min_row=1, max_row=6):
        texts = {c.value.strip() if isinstance(c.value, str) else c.value for c in row}
        if "날짜" in texts and ("PPL 명" in texts or "홈쇼핑 방송" in texts or "홈쇼핑" in texts):
            return row[0].row, {cc.column_letter: str(cc.value).strip()
                                 for cc in row if cc.value is not None}
    return None, {}


def _canon_cols(hdr: dict[str, str]) -> dict[str, str]:
    """Map column letters -> semantic roles despite header drift.

    Duplicated 대행사: first occurrence (before 비용) = company, second
    (after 비용) = agency. Duplicated bare 홈쇼핑 (when 홈쇼핑 방송 is NOT also
    present as its own header): first occurrence = broadcast (channel+time
    string), second = company short code. When 홈쇼핑 방송 IS present as its
    own header, every bare 홈쇼핑 column is unambiguous -> company short code
    (analysis §5.3 duplicated-header quirk is specifically "H2 AND I2 both
    literally 홈쇼핑", i.e. no 홈쇼핑 방송 header on that sheet at all).
    """
    cols: dict[str, str] = {}
    letters = sorted(hdr, key=column_index_from_string)
    cost_col = next((L for L in letters if hdr[L] == "비용"), None)
    has_broadcast_header = any(hdr[L] == "홈쇼핑 방송" for L in letters)
    homeshopping_seen = 0
    for L in letters:
        h = hdr[L]
        if h == "아이템":
            cols[L] = "item"
        elif h == "날짜":
            cols[L] = "date"
        elif h == "요일":
            cols[L] = "weekday"
        elif h.startswith("PPL"):
            cols[L] = "ppl"
        elif h == "종료시간":
            cols[L] = "end_time"
        elif h == "홈쇼핑 방송":
            cols[L] = "broadcast"
        elif h == "이슈사항":
            cols[L] = "issue"
        elif h == "비용":
            cols[L] = "cost"
        elif h == "홈쇼핑사":
            cols[L] = "company"
        elif h == "홈쇼핑":
            if has_broadcast_header:
                cols[L] = "company"
            else:
                # duplicated bare "홈쇼핑" header, no separate 홈쇼핑 방송 column:
                # first occurrence = broadcast, second = company
                homeshopping_seen += 1
                cols[L] = "broadcast" if homeshopping_seen == 1 else "company"
        elif h == "대행사":
            before_cost = cost_col and column_index_from_string(L) < column_index_from_string(cost_col)
            cols[L] = "company" if before_cost else "agency"
    return cols


# ---------------------------------------------------------------------------
# Date / weekday / overnight / time parsing
# ---------------------------------------------------------------------------

def _weekday_matches(d: datetime.date, wd_raw: str | None) -> bool | None:
    """None = no weekday annotation to check against."""
    if not wd_raw:
        return None
    wd_s = str(wd_raw).strip().strip("'")
    if wd_s not in WD:
        return None
    return d.weekday() == WD[wd_s]


def _resolve_date(raw_date, wd_raw, snapshot: datetime.date | None):
    """Return (air_date, overnight, weekday_ok, anomaly_kind|None).

    Handles: datetime cell (with year-bug correction via weekday + snapshot
    window), overnight string 'MM/DD->[MM/]DD' (bare-DD or full-MM/DD right
    side, incl. month-crossing; arrows '->', '→', '=>') with weekday 'X->Y',
    Korean 'MM월 DD일', and plain 'MM/DD' strings (incl. the '09//15'
    double-slash typo) -- a plain-form date whose weekday annotation is the
    overnight 'X->Y' form is still an overnight row. String dates always take
    air_date from the LEFT/only date and validate its weekday against the X
    of 'X->Y' (or the plain annotation), with the same +1-year weekday+window
    correction as the datetime branch. A string date has no year of its own:
    it starts in the December-opened era of the sheet's snapshot date
    (December -> the era's start year, other months -> the year after). With
    no weekday annotation to settle it, it moves one year later only when the
    era date falls outside the snapshot window while the later one is inside
    it AND nearer the snapshot (a schedule running past the era's end, e.g.
    '12/24' in a late-November sheet). Any NON-BLANK cell that yields no date
    -> air_date=None + `unparseable_date`: such rows can never earn a slot
    key, so they are excluded from `collapsed` (the placements CSV) -- the
    anomaly is the only output that records them. Truly empty/blank cells
    stay quiet.
    """
    overnight = False

    if isinstance(raw_date, str):
        if not raw_date.strip():
            return None, False, False, None  # blank cell == empty cell
        m_wd = _OVERNIGHT_WD_RE.match(str(wd_raw)) if wd_raw else None
        m_date = _OVERNIGHT_DATE_RE.match(raw_date)
        if m_date:
            overnight = True
        else:
            m_date = _KOREAN_DATE_RE.match(raw_date) or _PLAIN_MMDD_RE.match(raw_date)
            # plain-form date + overnight weekday annotation ('09//15' 화->수):
            # the X->Y weekday alone carries the overnight signal
            overnight = m_date is not None and m_wd is not None
        if m_date:
            mo, d = int(m_date.group(1)), int(m_date.group(2))
            year = _era_year(_era_start_year(snapshot), mo)
            try:
                cand = datetime.date(year, mo, d)
            except ValueError:
                return None, overnight, False, "year_ambiguous"
            start_wd = m_wd.group(1) if m_wd else wd_raw
            ok = _weekday_matches(cand, start_wd)
            if ok is None:
                # no annotation to contradict it: only the snapshot can place
                # the year. The era date stands unless it lies outside the
                # snapshot window while one year later is inside it and nearer
                # the snapshot (the schedule ran past the era's end).
                if not _in_snapshot_window(cand, snapshot):
                    try:
                        later = cand.replace(year=cand.year + 1)
                    except ValueError:
                        later = None
                    if (later is not None and _in_snapshot_window(later, snapshot)
                            and abs(later - snapshot) < abs(snapshot - cand)):
                        return later, overnight, True, None
                return cand, overnight, True, None
            if ok:
                return cand, overnight, True, None
            # try snapshot-window-consistent year correction (Feb 29 has no
            # +1-year counterpart: leave it ambiguous rather than crash)
            try:
                corrected = cand.replace(year=cand.year + 1)
            except ValueError:
                corrected = None
            if (corrected is not None and _weekday_matches(corrected, start_wd)
                    and _in_snapshot_window(corrected, snapshot)):
                return corrected, overnight, True, None
            return cand, overnight, False, "year_ambiguous"
        return None, False, False, "unparseable_date"

    if isinstance(raw_date, datetime.datetime):
        d = raw_date.date()
        ok = _weekday_matches(d, wd_raw)
        if ok is None or ok:
            return d, False, (ok if ok is not None else True), None
        # weekday mismatches stored year -> try +1 year correction
        try:
            corrected = d.replace(year=d.year + 1)
        except ValueError:
            corrected = None
        if corrected is not None and _weekday_matches(corrected, wd_raw) and _in_snapshot_window(corrected, snapshot):
            return corrected, False, True, None
        # neither stored year nor +1-year correction is window-consistent
        return d, False, False, "year_ambiguous"

    if raw_date is None:
        return None, False, False, None
    return None, False, False, "unparseable_date"  # non-empty, non-date-typed cell


def _in_snapshot_window(d: datetime.date, snapshot: datetime.date | None) -> bool:
    if snapshot is None:
        return True  # no snapshot to bound against -> don't reject on window alone
    lo = snapshot - datetime.timedelta(days=SNAPSHOT_WINDOW_BEFORE_DAYS)
    hi = snapshot + datetime.timedelta(days=SNAPSHOT_WINDOW_AFTER_DAYS)
    return lo <= d <= hi


def _normalize_time(raw) -> tuple[str | None, bool, str | None]:
    """Return (HH:MM, next_day_bump, anomaly_kind).

    Three-digit tokens are left-padded before splitting HHMM. Matched tokens
    outside 00:00..47:59 are invalid rather than fabricated into a time.
    """
    if raw is None or raw == "":
        return None, False, None
    if isinstance(raw, datetime.time):
        return raw.strftime("%H:%M"), False, None
    s = str(raw).strip()
    m = _TIME_RE.search(s)
    if not m:
        return s or None, False, None
    digits = m.group(1).zfill(4)
    hh, mm = int(digits[:-2]), int(digits[-2:])
    if hh > 47 or mm > 59:
        return s, False, "invalid_time_token"
    if hh >= 24:
        hh -= 24
        return f"{hh:02d}:{mm:02d}", True, None
    return f"{hh:02d}:{mm:02d}", False, None


def _extract_channel(broadcast_raw) -> tuple[str | None, str | None, str | None, bool]:
    """Return (channel_raw, start_time_raw, anomaly_kind|None, overnight_bump).

    overnight_bump is True when the broadcast cell's own time token is >=2400
    (e.g. 'NS 2500' -> 01:00 next day) -- independent of any overnight
    signal already carried by the date cell/weekday annotation.
    """
    if broadcast_raw is None:
        return None, None, None, False
    s = str(broadcast_raw).strip()
    if not s:
        return None, None, None, False
    if s in _NOISE_TOKENS or any(tok in s for tok in _NOISE_TOKENS):
        return None, None, "noise_channel_token", False
    m = _CHAN_RE.match(s)
    if not m:
        return None, None, "noise_channel_token", False
    chan = m.group(1).upper()
    tm_raw, overnight_bump, time_anom = _normalize_time(s)
    return chan, tm_raw, time_anom, overnight_bump


def _strip_qualifier(ppl_raw: str | None) -> tuple[str | None, str | None]:
    if not ppl_raw:
        return None, None
    s = re.sub(r"\s+", " ", str(ppl_raw).strip())
    if s.upper() == "NO PPL":
        return None, None
    m = _QUALIFIER_RE.match(s)
    if m:
        return m.group(1).strip(), m.group(2).strip()
    return s, None


def _to_cost(raw) -> tuple[Decimal | None, str | None]:
    """Return an exact 만원 value and any typed parse anomaly."""
    if raw is None or raw == "":
        return None, None
    if isinstance(raw, str):
        cleaned = raw.strip()
        if not cleaned:
            return None, None
        cleaned = cleaned.replace(",", "")
        if cleaned.endswith("만원"):
            cleaned = cleaned.removesuffix("만원").strip()
    else:
        cleaned = str(raw)
    try:
        value = Decimal(cleaned)
    except (InvalidOperation, ValueError):
        return None, "non_numeric_cost"
    if not value.is_finite():
        return None, "non_finite_cost"
    krw = value * Decimal(10_000)
    if krw != krw.to_integral_value():
        return None, "sub_krw_cost"
    return value, None


def _is_blank_cell(value) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


# ---------------------------------------------------------------------------
# Row extraction
# ---------------------------------------------------------------------------

def _extract_rows(ws, header_row: int, cols: dict[str, str], sheet_name: str,
                   family: str, snapshot: datetime.date | None):
    rows: list[AgencyPlacementRow] = []
    anomalies: list[Anomaly] = []
    for r in ws.iter_rows(min_row=header_row + 1):
        rec: dict[str, object] = {}
        seen_company = False
        for c in r:
            role = cols.get(get_column_letter(c.column))
            if role is None or c.value is None:
                continue
            if role == "company":
                if seen_company:
                    continue  # duplicated company-ish header: keep first non-null
                seen_company = True
            rec[role] = c.value

        row_no = r[0].row
        source_ref = f"{sheet_name}!r{row_no}"
        if (_is_blank_cell(rec.get("date"))
                and _is_blank_cell(rec.get("broadcast"))):
            evidence_fields = ("item", "ppl", "company", "issue", "cost", "agency")
            evidence = [(name, rec.get(name)) for name in evidence_fields
                        if not _is_blank_cell(rec.get(name))]
            if evidence:
                detail = " ".join(f"{name}={value!r}" for name, value in evidence)
                anomalies.append(Anomaly(
                    source_ref, "missing_slot_coordinates", detail))
            continue

        air_date, overnight, weekday_ok, date_anom = _resolve_date(
            rec.get("date"), rec.get("weekday"), snapshot)
        if date_anom:
            anomalies.append(Anomaly(source_ref, date_anom,
                                      f"date={rec.get('date')!r} weekday={rec.get('weekday')!r}"))

        broadcast_raw = rec.get("broadcast")
        channel_raw, start_time_raw, chan_anom, time_overnight_bump = _extract_channel(broadcast_raw)
        if chan_anom:
            anomalies.append(Anomaly(source_ref, chan_anom, f"broadcast={broadcast_raw!r}"))
        overnight = overnight or time_overnight_bump

        # Finding 1: BLANK/None 날짜 cell but a POPULATED 홈쇼핑 방송 cell. The
        # both-blank row guard above only skips rows with NEITHER, so this row
        # survives; _resolve_date returned air_date=None with NO anomaly (an
        # empty date cell is quiet by design). Without an air_date it can never
        # earn a complete identity -> it is excluded from `collapsed`/the
        # placements CSV
        # and would otherwise vanish with its cost evidence and no trace. Emit
        # a LOUD, distinct `missing_date` anomaly (only when date_anom didn't
        # already fire, so we never double-report an unparseable/ambiguous
        # date). broadcast present == this row carries real slot/cost evidence.
        cost_preview, _ = _to_cost(rec.get("cost"))
        if (air_date is None and date_anom is None and broadcast_raw is not None
                and str(broadcast_raw).strip()):
            anomalies.append(Anomaly(
                source_ref, "missing_date",
                f"date={rec.get('date')!r} broadcast={broadcast_raw!r} "
                f"cost={cost_preview!r}"))

        ppl_show_raw, ppl_qualifier = _strip_qualifier(rec.get("ppl"))

        cost, cost_anom = _to_cost(rec.get("cost"))
        if cost_anom:
            anomalies.append(Anomaly(source_ref, cost_anom, f"cost={rec.get('cost')!r}"))
        if cost is not None and cost < 0:
            anomalies.append(Anomaly(source_ref, "negative_cost", f"cost={cost!r}"))

        company_raw = str(rec["company"]).strip() if rec.get("company") is not None else None
        agency_raw = rec.get("agency")
        # Column-shift suspect (whole-row one-column shift, analysis §5.3):
        # the 비용 value lands one column right (in the 대행사 cell, as a bare
        # number) while the 홈쇼핑사/홈쇼핑 (company) cell holds issue-like free
        # text instead of a short code, and the true cost cell reads empty.
        # A bare-numeric agency alone is NOT sufficient signal: "488" is a
        # real agency name (analysis §4) that legitimately co-occurs with a
        # NULL cost on 보상건 rows -- only flag when the company cell ALSO
        # looks like issue text (multi-word / known issue phrasing), never on
        # company/agency shape alone.
        shift_suspect = (
            isinstance(agency_raw, (int, float))
            and cost is None
            and company_raw is not None
            and _looks_like_issue_text(company_raw)
        )
        if shift_suspect:
            anomalies.append(Anomaly(source_ref, "column_shift_suspect",
                                      f"company={company_raw!r} cost={rec.get('cost')!r} agency={agency_raw!r}"))
            agency_raw = None  # never let the shifted numeral leak into agency vocab

        agency_str = str(agency_raw).strip() if isinstance(agency_raw, str) and agency_raw.strip() else None

        rows.append(AgencyPlacementRow(
            source_ref=source_ref,
            family=family,
            item_raw=str(rec["item"]).strip() if rec.get("item") else None,
            air_date=air_date,
            overnight=overnight,
            weekday_ok=weekday_ok,
            ppl_show_raw=ppl_show_raw,
            ppl_qualifier=ppl_qualifier,
            channel_raw=channel_raw,
            start_time_raw=start_time_raw,
            company_raw=company_raw,
            issue_raw=str(rec["issue"]).strip() if rec.get("issue") else None,
            cost=cost,
            agency_raw=agency_str,
            note_raw=str(rec["issue"]).strip() if rec.get("issue") else None,
            snapshot_date=snapshot,
        ))
    return rows, anomalies


_ISSUE_TEXT_TOKENS = ("불가", "체크", "확인", "보류", "취소", "변경", "문의")


def _looks_like_issue_text(s: str) -> bool:
    """Company short codes are bare Korean/Latin tokens (농/지/케이/NS/...); a
    multi-word string or one carrying issue phrasing (e.g. 'NS 불가') is
    treated as column-shift evidence, not a legitimate short code."""
    return " " in s or any(tok in s for tok in _ISSUE_TEXT_TOKENS)


# ---------------------------------------------------------------------------
# Collapse: latest mention per complete placement identity (plan amendment
# b869a83, 2026-07-03)
# ---------------------------------------------------------------------------

def _placement_identity(row: AgencyPlacementRow):
    """Stable identity fields for one agency placement mention."""
    return (
        row.family,
        row.air_date,
        (row.channel_raw or "").upper(),
        row.start_time_raw,
        row.item_raw or row.family,
        row.ppl_show_raw,
        row.ppl_qualifier,
        row.agency_raw,
    )


def _sheet_of(row: AgencyPlacementRow) -> str:
    sheet, _, _ = row.source_ref.partition("!r")
    return sheet


def _collapse(all_rows: list[AgencyPlacementRow],
              sheet_rank: dict[str, tuple[int, int]]) -> list[AgencyPlacementRow]:
    """Keep the latest mention of every complete placement identity.

    Identity includes product, PPL, qualifier, and agency in addition to the
    family/date/channel/time coordinates, so distinct placements sharing a
    broadcast slot all survive. Cost and issue text are versioned evidence,
    not identity: a newer mention of the same placement supersedes them.
    Historical placements absent from later forward-schedules retain their
    last mention, while superseded mentions remain in `all_rows` only.

    "Newest" for a given identity is decided by a fully deterministic order
    -- `(snapshot_date, sheet_rank)` -- so the winner never depends on
    dict/iteration incidentals. `sheet_rank` (from `parse()`) is itself
    `(intraday_rank, physical_position)`: two sheets sharing the same
    snapshot_date (e.g. '알부민 0326_현재' and '알부민 0326_오후버전' both map to
    2026-03-26) are ordered by recognized suffix first (오전 < 오후 < 현재),
    falling back to physical worksheet position only when no suffix ranking
    applies -- never a silent same-date coin-flip on sheet iteration order.
    """
    best: dict[tuple, AgencyPlacementRow] = {}
    best_order: dict[tuple, tuple] = {}
    for row in all_rows:
        if row.air_date is None:
            continue
        key = _placement_identity(row)
        rank = sheet_rank.get(_sheet_of(row), (0, 0))
        order = (row.snapshot_date or datetime.date.min, rank[0], rank[1])
        cur_order = best_order.get(key)
        if cur_order is None or order >= cur_order:
            best[key] = row
            best_order[key] = order
    return list(best.values())


# ---------------------------------------------------------------------------
# Top-level parse
# ---------------------------------------------------------------------------

def parse(path: pathlib.Path) -> AgencyParseOutput:
    wb = openpyxl.load_workbook(path, data_only=True)
    snapshots: list[SnapshotSheet] = []
    all_rows: list[AgencyPlacementRow] = []
    anomalies: list[Anomaly] = []
    sheet_rank: dict[str, tuple[int, int]] = {}
    # (family, snapshot_date) -> ordered list of sheet names sharing that date,
    # in the deterministic (intraday_rank, physical_position) order -- used to
    # emit a same_snapshot_date_tie anomaly per affected sheet-pair below.
    same_date_groups: dict[tuple[str, datetime.date], list[str]] = {}

    for position, ws in enumerate(wb.worksheets):
        name = ws.title.strip()
        family = _family(name)
        rank = (_intraday_rank(name), position)
        sheet_rank[name] = rank

        header_row, hdr = _find_header(ws)
        cols = _canon_cols(hdr) if header_row is not None else {}

        # The sheet name gives only 'MMDD': take the year from the sheet's own
        # weekday-confirmed rows; assume the default era only when they are
        # silent (or point before it), and say so.
        mmdd = _sheet_mmdd(name)
        snap = sheet_snapshot_date(name)  # default-era assumption
        year_assumed = None
        if mmdd is not None:
            confirmed = (_confirmed_row_dates(ws, header_row, cols)
                         if header_row is not None else [])
            derived_year = _derive_snapshot_year(*mmdd, confirmed)
            if (derived_year is not None
                    and derived_year >= _era_year(DEFAULT_ERA_START_YEAR, mmdd[0])):
                snap = sheet_snapshot_date(name, derived_year)
            elif snap is not None:
                reason = ("no weekday-confirmed dated row in the sheet"
                          if derived_year is None else
                          f"its weekday-confirmed rows point to "
                          f"{derived_year}, before the default era")
                year_assumed = Anomaly(
                    f"{name}!r0", "snapshot_year_assumed",
                    f"sheet={name!r} snapshot_date={snap.isoformat()} "
                    f"year assumed from the default era "
                    f"(12/{DEFAULT_ERA_START_YEAR}..11/{DEFAULT_ERA_START_YEAR + 1}): "
                    f"{reason}")
        if snap is not None:
            group_key = (family, snap)
            group = same_date_groups.setdefault(group_key, [])
            group.append(name)

        if header_row is None:
            snapshots.append(SnapshotSheet(name, family, snap, 0))
            anomalies.append(Anomaly(f"{name}!r0", "sheet_unparseable",
                                      f"no header row found in first 6 rows of sheet={name!r}"))
            continue
        rows, row_anoms = _extract_rows(ws, header_row, cols, name, family, snap)
        if year_assumed is not None and rows:
            # loud only where the assumed year actually dates something: it
            # orders this sheet's rows in the collapse and bounds their
            # year correction (a sheet with no rows has nothing to mis-date)
            anomalies.append(year_assumed)
        all_rows.extend(rows)
        anomalies.extend(row_anoms)
        snapshots.append(SnapshotSheet(name, family, snap, len(rows)))

    for (family, snap), sheet_names in same_date_groups.items():
        if len(sheet_names) < 2:
            continue
        ordered = sorted(sheet_names, key=lambda n: sheet_rank[n])
        for earlier, later in zip(ordered, ordered[1:]):
            rule = ("suffix rank" if _intraday_rank(earlier) != _intraday_rank(later)
                    else "sheet position")
            anomalies.append(Anomaly(
                f"{later}!r0", "same_snapshot_date_tie",
                f"family={family!r} snapshot_date={snap.isoformat()} "
                f"sheets=({earlier!r}, {later!r}) resolution={rule} "
                f"winner={later!r}"))

    collapsed = _collapse(all_rows, sheet_rank)
    return AgencyParseOutput(snapshots=snapshots, collapsed=collapsed,
                              anomalies=anomalies, all_rows=all_rows)


# ---------------------------------------------------------------------------
# Entity-vocab extraction (Task 12 checklist lane)
# ---------------------------------------------------------------------------

def entity_streams(output: AgencyParseOutput) -> dict[str, list[str]]:
    """Raw compatibility stream: channel includes broadcast-prefix tokens and
    company codes; producer is 대행사; tv_show is PPL names (qualifier already
    stripped). It must not generate an owner-signable ADR-006 checklist.
    """
    channel: list[str] = []
    producer: list[str] = []
    tv_show: list[str] = []
    for row in output.all_rows:
        if row.channel_raw:
            channel.append(row.channel_raw)
        if row.company_raw:
            channel.append(row.company_raw)
        if row.agency_raw:
            producer.append(row.agency_raw)
        if row.ppl_show_raw:
            tv_show.append(row.ppl_show_raw)
    return {"channel": channel, "producer": producer, "tv_show": tv_show}


# ---------------------------------------------------------------------------
# CLI (propose-only)
# ---------------------------------------------------------------------------

def _write_placements(rows: list[AgencyPlacementRow], path: pathlib.Path) -> None:
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow([f.name for f in dataclasses.fields(AgencyPlacementRow)])
        for row in rows:
            w.writerow(dataclasses.astuple(row))


def _write_anomalies(anomalies: list[Anomaly], path: pathlib.Path) -> None:
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["source_ref", "kind", "detail"])
        for a in anomalies:
            w.writerow(dataclasses.astuple(a))


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("workbook")
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args(argv)

    out_dir = pathlib.Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    output = parse(pathlib.Path(args.workbook))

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
    _write_placements(output.collapsed, out_dir / "agency_placements.csv")
    _write_anomalies(output.anomalies, out_dir / "agency_anomalies.csv")

    print(f"완료 (propose-only): snapshots={len(output.snapshots)} "
          f"all_rows={len(output.all_rows)} collapsed={len(output.collapsed)} "
          f"anomalies={len(output.anomalies)} merges={len(merges)}")
    print(f"출력: {out_dir}/agency_merges.csv, agency_placements.csv, agency_anomalies.csv")


if __name__ == "__main__":
    main()
