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

import openpyxl
from openpyxl.utils import column_index_from_string, get_column_letter

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from propose_merges import MergeRow, _group, write_checklist  # noqa: E402

WEEKDAYS = "월화수목금토일"
WD = {c: i for i, c in enumerate(WEEKDAYS)}

_OVERNIGHT_DATE_RE = re.compile(r"^\s*(\d{1,2})[/.](\d{1,2})\s*(?:->|→)\s*\d{1,2}\s*$")
_OVERNIGHT_WD_RE = re.compile(r"^\s*([월화수목금토일])\s*(?:->|→)\s*([월화수목금토일])\s*$")
_CHAN_RE = re.compile(r"^\s*([A-Za-z가-힣&]+)")
_TIME_RE = re.compile(r"(\d{3,4})")
_QUALIFIER_RE = re.compile(r"^(.*?)\s*\((\d{1,2}/\d{1,2})\)\s*$")
_NOISE_TOKENS = {"삭제됨", "DATA 체크해볼것", "데이터~", "반납"}

SNAPSHOT_WINDOW_BEFORE_DAYS = 45
SNAPSHOT_WINDOW_AFTER_DAYS = 400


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
    cost: int | None
    agency_raw: str | None
    note_raw: str | None
    snapshot_date: datetime.date | None


@dataclasses.dataclass
class Anomaly:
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

def sheet_snapshot_date(name: str) -> datetime.date | None:
    """Snapshot date from sheet name 'MMDD' token. December -> prior year."""
    m = re.search(r"(\d{4})", name)
    if not m:
        return None
    mmdd = m.group(1)
    mo, d = int(mmdd[:2]), int(mmdd[2:])
    if not (1 <= mo <= 12 and 1 <= d <= 31):
        return None
    try:
        return datetime.date(2025 if mo == 12 else 2026, mo, d)
    except ValueError:
        return None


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
    window), overnight string 'MM/DD->DD' with weekday 'X->Y', plain string
    dates (unparseable -> None).
    """
    overnight = False

    if isinstance(raw_date, str):
        m_wd = _OVERNIGHT_WD_RE.match(str(wd_raw)) if wd_raw else None
        m_date = _OVERNIGHT_DATE_RE.match(raw_date)
        if m_date:
            overnight = True
            mo, d = int(m_date.group(1)), int(m_date.group(2))
            year = 2025 if mo == 12 else 2026
            try:
                cand = datetime.date(year, mo, d)
            except ValueError:
                return None, overnight, False, "year_ambiguous"
            start_wd = m_wd.group(1) if m_wd else None
            ok = _weekday_matches(cand, start_wd)
            if ok is None:
                return cand, overnight, True, None  # no annotation to contradict it
            if ok:
                return cand, overnight, True, None
            # try snapshot-window-consistent year correction
            corrected = cand.replace(year=cand.year + 1)
            if _weekday_matches(corrected, start_wd) and _in_snapshot_window(corrected, snapshot):
                return corrected, overnight, True, None
            return cand, overnight, False, "year_ambiguous"
        return None, False, False, None  # unparseable string date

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

    return None, False, False, None


def _in_snapshot_window(d: datetime.date, snapshot: datetime.date | None) -> bool:
    if snapshot is None:
        return True  # no snapshot to bound against -> don't reject on window alone
    lo = snapshot - datetime.timedelta(days=SNAPSHOT_WINDOW_BEFORE_DAYS)
    hi = snapshot + datetime.timedelta(days=SNAPSHOT_WINDOW_AFTER_DAYS)
    return lo <= d <= hi


def _normalize_time(raw) -> tuple[str | None, bool]:
    """Return (HH:MM string, overnight_bump). Times >=2400 -> next-day HH-24:MM."""
    if raw is None or raw == "":
        return None, False
    if isinstance(raw, datetime.time):
        return raw.strftime("%H:%M"), False
    s = str(raw).strip()
    m = _TIME_RE.search(s)
    if not m:
        return s or None, False
    digits = m.group(1)
    val = int(digits)
    hh, mm = divmod(val, 100) if len(digits) == 4 else (val, 0)
    if hh >= 24:
        hh -= 24
        return f"{hh:02d}:{mm:02d}", True
    return f"{hh:02d}:{mm:02d}", False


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
    tm_raw, overnight_bump = _normalize_time(s)
    return chan, tm_raw, None, overnight_bump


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


def _to_cost(raw) -> tuple[int | None, bool]:
    """Return (cost|None, non_numeric_flag). Non-empty non-numeric -> flagged."""
    if raw is None or raw == "":
        return None, False
    if isinstance(raw, (int, float)):
        return int(raw), False
    return None, True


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
        if rec.get("date") is None and rec.get("broadcast") is None:
            continue

        row_no = r[0].row
        source_ref = f"{sheet_name}!r{row_no}"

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

        ppl_show_raw, ppl_qualifier = _strip_qualifier(rec.get("ppl"))

        cost, non_numeric = _to_cost(rec.get("cost"))
        if non_numeric:
            anomalies.append(Anomaly(source_ref, "non_numeric_cost", f"cost={rec.get('cost')!r}"))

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
# Collapse: latest-snapshot-wins per slot key within a family
# ---------------------------------------------------------------------------

def _slot_key(row: AgencyPlacementRow):
    chan = (row.channel_raw or "").upper()
    return (row.air_date, chan, row.start_time_raw)


def _collapse(all_rows: list[AgencyPlacementRow]) -> list[AgencyPlacementRow]:
    """Latest-snapshot-wins per slot key within a family.

    Slot-key MEMBERSHIP is decided by each family's latest snapshot (a
    rolling forward schedule with version history, not cumulative data —
    §3 of the analysis doc): a slot present only in an earlier snapshot and
    absent from the latest one fell out of the schedule and is dropped from
    `collapsed`, though it is retained in `all_rows`/`snapshots`. When a slot
    key recurs (updated cost, etc.) across snapshots, the row from the
    latest snapshot date supplies the value.
    """
    latest_snapshot_by_family: dict[str, datetime.date] = {}
    for row in all_rows:
        if row.snapshot_date is None:
            continue
        cur = latest_snapshot_by_family.get(row.family)
        if cur is None or row.snapshot_date > cur:
            latest_snapshot_by_family[row.family] = row.snapshot_date

    latest_keys: set[tuple] = set()
    for row in all_rows:
        if row.air_date is None:
            continue
        if row.snapshot_date == latest_snapshot_by_family.get(row.family):
            latest_keys.add((row.family, _slot_key(row)))

    best: dict[tuple, AgencyPlacementRow] = {}
    for row in all_rows:
        if row.air_date is None:
            continue
        key = (row.family, _slot_key(row))
        if key not in latest_keys:
            continue  # earlier-snapshot-only: fell out of the rolling schedule
        cur = best.get(key)
        if cur is None or (row.snapshot_date or datetime.date.min) >= (cur.snapshot_date or datetime.date.min):
            best[key] = row
    return list(best.values())


# ---------------------------------------------------------------------------
# Top-level parse
# ---------------------------------------------------------------------------

def parse(path: pathlib.Path) -> AgencyParseOutput:
    wb = openpyxl.load_workbook(path, data_only=True)
    snapshots: list[SnapshotSheet] = []
    all_rows: list[AgencyPlacementRow] = []
    anomalies: list[Anomaly] = []

    for ws in wb.worksheets:
        name = ws.title.strip()
        snap = sheet_snapshot_date(name)
        family = _family(name)
        header_row, hdr = _find_header(ws)
        if header_row is None:
            snapshots.append(SnapshotSheet(name, family, snap, 0))
            continue
        cols = _canon_cols(hdr)
        rows, row_anoms = _extract_rows(ws, header_row, cols, name, family, snap)
        all_rows.extend(rows)
        anomalies.extend(row_anoms)
        snapshots.append(SnapshotSheet(name, family, snap, len(rows)))

    collapsed = _collapse(all_rows)
    return AgencyParseOutput(snapshots=snapshots, collapsed=collapsed,
                              anomalies=anomalies, all_rows=all_rows)


# ---------------------------------------------------------------------------
# Entity-vocab extraction (Task 12 checklist lane)
# ---------------------------------------------------------------------------

def entity_streams(output: AgencyParseOutput) -> dict[str, list[str]]:
    """channel: broadcast-prefix tokens + company codes; producer: 대행사;
    tv_show: PPL names (qualifier already stripped)."""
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

    streams = entity_streams(output)
    merges: list[MergeRow] = []
    for etype, values in streams.items():
        for canonical, variants in _group(values).items():
            for v in variants:
                merges.append(MergeRow(etype, canonical, v,
                                        note="" if len(variants) > 1 else "단독"))
    write_checklist(merges, out_dir / "agency_merges.csv")
    _write_placements(output.collapsed, out_dir / "agency_placements.csv")
    _write_anomalies(output.anomalies, out_dir / "agency_anomalies.csv")

    print(f"완료 (propose-only): snapshots={len(output.snapshots)} "
          f"all_rows={len(output.all_rows)} collapsed={len(output.collapsed)} "
          f"anomalies={len(output.anomalies)} merges={len(merges)}")
    print(f"출력: {out_dir}/agency_merges.csv, agency_placements.csv, agency_anomalies.csv")


if __name__ == "__main__":
    main()
