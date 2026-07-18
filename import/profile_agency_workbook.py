"""Profile an agency-shared PPL schedule workbook (편성 공유 family).

Read-only analysis instrument: no DB writes. Emits a JSON profile of sheet
structure, entity vocabularies, snapshot lineage, cost coverage, and data-quality
anomalies (year-entry bugs detected via weekday annotations, overnight date
strings, header/column drift). The numbers in
docs/data-sources/*agency-schedule* are produced by this script.

Usage:
    .venv/bin/python import/profile_agency_workbook.py <workbook.xlsx> [--out profile.json]

The workbook family: one sheet per schedule snapshot, named
"<product-family> MMDD[ variant]" (e.g. "알부민 0326_현재", "PS 0630 및 마그네슘 (2)").
Columns (with per-sheet drift): 날짜, 요일, PPL 명, 종료시간, 홈쇼핑 방송,
[이슈사항], 홈쇼핑사/홈쇼핑/대행사(company), 비용, 대행사(agency), notes.
"""
import argparse
import datetime as dt
import hashlib
import json
import re
from collections import Counter, defaultdict

import openpyxl
from openpyxl.utils import column_index_from_string, get_column_letter

WD = {c: i for i, c in enumerate("월화수목금토일")}
CHAN_RE = re.compile(r"^\s*([A-Za-z가-힣]+)")


def sheet_snapshot_date(name):
    m = re.search(r"(\d{4})", name)
    if not m:
        return None
    mmdd = m.group(1)
    mo, d = int(mmdd[:2]), int(mmdd[2:])
    if not (1 <= mo <= 12 and 1 <= d <= 31):
        return None
    # Workbook spans Dec 2025 -> Jun 2026: December snapshots are 2025.
    return dt.date(2025 if mo == 12 else 2026, mo, d)


def find_header(ws):
    for row in ws.iter_rows(min_row=1, max_row=6):
        for c in row:
            if isinstance(c.value, str) and c.value.strip() == "날짜":
                return c.row, {cc.column_letter: str(cc.value).strip()
                               for cc in row if cc.value is not None}
    return None, {}


def canon_cols(hdr):
    """Map column letters to roles despite header drift (duplicate 홈쇼핑/대행사)."""
    cols = {}
    letters = sorted(hdr, key=column_index_from_string)
    cost_col = next((L for L in letters if hdr[L] == "비용"), None)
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
        elif h in ("홈쇼핑사", "홈쇼핑"):
            cols[L] = "company"
        elif h == "대행사":
            # Two 대행사 headers occur: before 비용 = channel company, after = agency.
            before_cost = cost_col and column_index_from_string(L) < column_index_from_string(cost_col)
            cols[L] = "company" if before_cost else "agency"
    return cols


def parse_date(v, snap):
    """Return (date|None, kind); kind in datetime|overnight|str|none."""
    if isinstance(v, dt.datetime):
        return v.date(), "datetime"
    if isinstance(v, str):
        m = re.match(r"^(\d{1,2})[/.](\d{1,2})\s*(?:->|→)", v.strip())
        if m:
            mo, d = int(m.group(1)), int(m.group(2))
            year = 2025 if mo == 12 else 2026
            try:
                return dt.date(year, mo, d), "overnight"
            except ValueError:
                return None, "str"
        return None, "str"
    return None, "none"


def profile(path):
    wb = openpyxl.load_workbook(path, data_only=True)
    families = defaultdict(list)
    chan_vocab, company_vocab, agency_vocab = Counter(), Counter(), Counter()
    ppl_vocab, item_vocab = Counter(), Counter()
    year_bugs, all_records, sheet_stats = [], [], []

    for ws in wb.worksheets:
        name = ws.title.strip()
        snap = sheet_snapshot_date(name)
        fam = "PS" if name.startswith("PS") else ("알부민" if name.startswith("알부민") else "?")
        hrow, hdr = find_header(ws)
        if hrow is None:
            sheet_stats.append({"sheet": name, "error": "no header"})
            continue
        cols = canon_cols(hdr)
        n_rows = n_cost = n_ppl = n_yearbug = 0
        dates, slot_keys = [], set()
        for row in ws.iter_rows(min_row=hrow + 1):
            rec = defaultdict(lambda: None)
            for c in row:
                role = cols.get(get_column_letter(c.column))
                if role and c.value is not None:
                    if role == "company" and rec["company"] is not None:
                        continue  # duplicated company headers: keep first non-null
                    rec[role] = c.value
            if rec["date"] is None and rec["broadcast"] is None:
                continue
            n_rows += 1
            d, kind = parse_date(rec["date"], snap)
            wd_s = str(rec["weekday"]).strip().strip("'") if rec["weekday"] else ""
            if (d and kind == "datetime" and wd_s in WD
                    and "->" not in wd_s and "=>" not in wd_s):
                if d.weekday() != WD[wd_s]:
                    try:
                        corr = d.replace(year=d.year + 1)
                    except ValueError:
                        corr = None
                    if corr is not None and corr.weekday() == WD[wd_s]:
                        year_bugs.append([name, row[0].row, str(d), wd_s, str(corr)])
                        d = corr
                        n_yearbug += 1
            if d:
                dates.append(d)
            bc = str(rec["broadcast"]).strip() if rec["broadcast"] else ""
            chan, tm = "", ""
            if bc:
                m = CHAN_RE.match(bc)
                if m:
                    chan = m.group(1).upper()
                    chan_vocab[chan] += 1
                tmm = re.search(r"(\d{3,4})", bc)
                if tmm:
                    tm = tmm.group(1)
            if d and chan:
                slot_keys.add((str(d), chan, tm))
            if rec["ppl"]:
                p = re.sub(r"\s+", " ", str(rec["ppl"]).strip())
                if p.upper() != "NO PPL":
                    ppl_vocab[p] += 1
                    n_ppl += 1
            if rec["company"]:
                company_vocab[str(rec["company"]).strip()] += 1
            if rec["agency"]:
                agency_vocab[str(rec["agency"]).strip()] += 1
            if rec["item"]:
                item_vocab[str(rec["item"]).strip()] += 1
            cost = rec["cost"]
            if isinstance(cost, (int, float)):
                n_cost += 1
            all_records.append({
                "sheet": name, "family": fam, "snap": str(snap) if snap else None,
                "date": str(d) if d else (str(rec["date"]) if rec["date"] else None),
                "date_kind": kind, "chan": chan, "time": tm,
                "ppl": re.sub(r"\s+", " ", str(rec["ppl"]).strip()) if rec["ppl"] else None,
                "cost": cost if isinstance(cost, (int, float)) else None,
                "agency": str(rec["agency"]).strip() if rec["agency"] else None,
                "company": str(rec["company"]).strip() if rec["company"] else None,
                "item": str(rec["item"]).strip() if rec["item"] else None,
            })
        families[fam].append(name)
        sheet_stats.append({
            "sheet": name, "family": fam, "snap": str(snap) if snap else None,
            "rows": n_rows, "with_cost": n_cost, "with_ppl": n_ppl,
            "year_bugs": n_yearbug,
            "date_min": str(min(dates)) if dates else None,
            "date_max": str(max(dates)) if dates else None,
            "uniq_slots": len(slot_keys),
        })

    by_sheet_slots = defaultdict(set)
    for r in all_records:
        if r["date"] and r["chan"]:
            by_sheet_slots[r["sheet"]].add((r["date"], r["chan"], r["time"]))
    lineage = {}
    for fam in ("알부민", "PS"):
        ordered = sorted((s for s in sheet_stats if s["family"] == fam and s.get("snap")),
                         key=lambda s: s["snap"])
        lineage[fam] = [
            {"from": a["sheet"], "to": b["sheet"],
             "overlap": len(by_sheet_slots[a["sheet"]] & by_sheet_slots[b["sheet"]]),
             "only_prev": len(by_sheet_slots[a["sheet"]] - by_sheet_slots[b["sheet"]]),
             "only_next": len(by_sheet_slots[b["sheet"]] - by_sheet_slots[a["sheet"]])}
            for a, b in zip(ordered, ordered[1:])
        ]

    uniq_slots = set((r["date"], r["chan"], r["time"])
                     for r in all_records if r["date"] and r["chan"])
    cost_rows = [r for r in all_records if r["cost"] is not None]
    return {
        "workbook_sha256": hashlib.sha256(open(path, "rb").read()).hexdigest(),
        "summary": {
            "sheets": len(sheet_stats),
            "families": {k: len(v) for k, v in families.items()},
            "total_rows": len(all_records),
            "unique_slot_keys": len(uniq_slots),
            "rows_with_cost": len(cost_rows),
            "unique_cost_placements": len(set(
                (r["date"], r["chan"], r["time"], r["cost"]) for r in cost_rows)),
            "cost_min_max": [min(r["cost"] for r in cost_rows),
                             max(r["cost"] for r in cost_rows)] if cost_rows else None,
            "year_bug_count": len(year_bugs),
            "channel_vocab": dict(chan_vocab.most_common()),
            "company_vocab": dict(company_vocab.most_common(40)),
            "agency_vocab": dict(agency_vocab.most_common(40)),
            "item_vocab": dict(item_vocab.most_common()),
            "ppl_programs_unique": len(ppl_vocab),
            "ppl_top": dict(ppl_vocab.most_common(25)),
        },
        "sheet_stats": sheet_stats,
        "lineage": lineage,
        "year_bug_samples": year_bugs[:25],
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("workbook")
    ap.add_argument("--out", help="write full JSON profile here (default: stdout summary only)")
    args = ap.parse_args()
    result = profile(args.workbook)
    if args.out:
        with open(args.out, "w") as f:
            json.dump(result, f, ensure_ascii=False, indent=1)
    print(json.dumps({"workbook_sha256": result["workbook_sha256"],
                      **result["summary"]}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
