"""Entity-resolution proposals → owner-signed merge checklist (spec §9.2)."""
from __future__ import annotations

import csv
import dataclasses
import difflib
import pathlib
from collections import Counter


@dataclasses.dataclass
class MergeRow:
    entity_type: str
    canonical_suggestion: str
    variant: str
    decision: str = ""
    note: str = ""


def _key(s: str) -> str:
    return s.replace(" ", "")


def _group(values: list[str]) -> dict[str, list[str]]:
    """canonical_suggestion -> variants (canonical = most frequent spelling)."""
    freq = Counter(values)
    groups: list[list[str]] = []
    for v in sorted(freq, key=lambda x: -freq[x]):
        kv = _key(v)
        for g in groups:
            kg = _key(g[0])
            if (kg == kv or kg.startswith(kv) or kv.startswith(kg)
                    or difflib.SequenceMatcher(None, kg, kv).ratio() >= 0.66):
                g.append(v)
                break
        else:
            groups.append([v])
    return {g[0]: g for g in groups}


def propose(rows) -> list[MergeRow]:
    fields = {
        "channel": [r.channel_raw for r in rows if r.channel_raw],
        "product": [r.product_raw for r in rows if r.product_raw],
        "tv_show": [r.ppl_show_raw for r in rows if r.ppl_show_raw],
        "producer": [r.producer_raw for r in rows if r.producer_raw],
    }
    out: list[MergeRow] = []
    for etype, values in fields.items():
        for canonical, variants in _group(values).items():
            for v in variants:
                out.append(MergeRow(etype, canonical, v,
                                    note="" if len(variants) > 1 else "단독"))
    return out


def write_checklist(merges: list[MergeRow], path: pathlib.Path) -> None:
    with open(path, "x", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["entity_type", "canonical", "variant", "decision", "note"])
        for m in merges:
            w.writerow([m.entity_type, m.canonical_suggestion, m.variant, m.decision, m.note])


def read_checklist(path: pathlib.Path) -> list[MergeRow]:
    out: list[MergeRow] = []
    undecided: list[str] = []
    with open(path, newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            m = MergeRow(row["entity_type"], row["canonical"], row["variant"],
                         row["decision"].strip().upper(), row.get("note", ""))
            if m.decision not in ("MERGE", "KEEP"):
                undecided.append(f"{m.entity_type}:{m.variant}")
            out.append(m)
    if undecided:
        raise ValueError(f"checklist has undecided decision rows: {undecided}")
    return out
