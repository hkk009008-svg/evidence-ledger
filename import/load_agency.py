"""Agency-lane DB load: collapsed 편성 공유 rows -> biz (T14 item 6 build half).

루템 identity (owner decision Q2, 2026-07-04, .superpowers/sdd/progress.md T14
entry): **루템 is OUR VENDOR/MANUFACTURER** — the counterparty whose placement
agency shares the 편성 공유 schedule workbook. That makes this lane a second,
independent evidence source for facts the ledger already models; every row it
writes carries source='agency_excel_import', and the workbook identity
(sha256) is bound into the hash-chained import_root evidence by run_import.py.

Owner decisions encoded here (all 2026-07-04, same progress.md entry):
  Q1 — 비용 unit is 만원: multiplied by ``MANWON`` (10,000) to KRW at load
       time, so ppl_placements/ppl_allocations store KRW like the internal
       lane (420 -> 4,200,000 KRW).
  Q2 — source='agency_excel_import' (see above); 대행사 = the ledger's
       biz.producers (analysis §4).
  Q3 — 알부민 / PS / PS MAX / 마그네슘 are FOUR DISTINCT canonical products;
       mid-schedule transitions are real product changes. Entity resolution
       goes through the same owner-approved alias flow as the internal lane
       (propose -> approve -> load); ``propose_agency`` NEVER suggests
       merging PS into PS MAX (or any product into any other).
  Q4 — package deals spanning months -> ONE placement with period_month =
       FIRST air month; linked slots keep their real air dates via
       ppl_allocations (equal split); the package is noted in the placement's
       source_ref and each allocation's method_reason.

Load semantics (mirrors load_staging.py's trust mechanics):
  - one placement per costed collapsed row (the agency file carries a
    per-placement 비용 per slot row — unlike the internal workbook's monthly
    amount repeated across rows, so there is no (show, producer, month)
    dedup here; packages dedup on their date-set key instead). A deduped
    package MEMBER row is folded loudly, never silently: a divergent amount,
    an uncovered air DATE, or an uncovered broadcast SLOT (same date but a
    time/channel the first mention's fan-out never allocated — same-day
    rebroadcasts are real, C-15) each leave a source_ref'd Korean warning
    (round-2 review finding 1);
  - allocations link placements to EXISTING internal-lane broadcast_slots by
    (air_date, resolved channel, parser-normalized start_time). A costed row
    with no matching slot keeps its placement (the cost evidence is the
    reconciliation value of this source) but the skipped linkage is LOUD:
    a source_ref'd Korean warning + an ``allocations_skipped_no_slot`` count
    that run_import.py binds into the import_report evidence. The agency
    lane NEVER fabricates slots (it has no commission economics to put on
    them). start_time_raw is gated by ``_time_ok`` before the ::time cast:
    the T17 parser falls back to the RAW broadcast string when the cell has
    no time token ('NS 불가'), and such costed rows take the same loud
    kept-placement path (``allocations_skipped_bad_time``) — never a psycopg
    InvalidDatetimeFormat crash (T14 build review round 1);
  - dual-loading both lanes into one DB is SAFE: P&L views count internal-lane
    allocations only; agency-lane sums surface as separate reconciliation
    columns (migration 10 / ADR-002 — cross-lane double-count guard).
  - loud-keep (ADR-006, owner 2026-07-07): a weekday-mismatch row (seam 3) and
    a costed row with an empty/noise 홈쇼핑 방송 cell (no channel, seam 2) are
    KEPT as placements with a loud warning — no slot allocation for the
    channel-less case — rather than rejected. company_raw memo strings (seam 1)
    and placeholder product tokens (seam 4) are excluded from the entity
    streams + warned. The ONLY remaining reject is a costed row with no PPL
    name (no tv_show entity -> no placement constructible), which is loud and
    aborts the one-transaction load in run_import.py.
"""
from __future__ import annotations

import dataclasses
import datetime
import pathlib
import re
import sys
from decimal import Decimal

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from alias_integrity import (  # noqa: E402
    AliasBinding,
    insert_alias_checked,
    validate_alias_plan,
)
from load_staging import _canonical_map  # noqa: E402
from propose_merges import MergeRow, _group  # noqa: E402

# Q1 (owner decision 2026-07-04): 비용 unit is 만원 -> x10,000 to KRW at load.
MANWON = 10_000


def _cost_to_krw(cost: Decimal) -> int:
    """Convert an exact 만원 amount to an exact whole-KRW integer."""
    krw = cost * Decimal(MANWON)
    if krw != krw.to_integral_value():
        raise ValueError(f"cost does not represent whole KRW: {cost}")
    return int(krw)

# Channel alias table from docs/data-sources/2026-07-03-agency-schedule-analysis.md
# §4: agency-file spellings + 홈쇼핑사 short codes -> internal biz.channels codes.
# Used as canonical SUGGESTIONS in the propose step; the owner still signs the
# checklist (Q3: same propose -> approve -> load flow as the internal lane).
#
# ADR-006 seam 3 (owner 2026-07-07): 'GSD'/'LTD' now map to the BASE codes
# 'GS'/'LT'. The owner's session-2 override merged the split channels GS_D/LT_D
# back into GS/LT, so live biz.channels carries only the 8 base codes — the old
# 'GS_D'/'LT_D' suggestions would insert channel codes that do not exist
# internally AND break _find_slot matching for those rows. '롯데' is added as an
# LT spelling; lookup is case-insensitive (see _channel_alias). Also doubles as
# the WHITELIST for company_raw (홈쇼핑사 열) — see _is_channel_spelling (seam 1).
AGENCY_CHANNEL_ALIASES = {
    "NS": "NS", "농": "NS",
    "GS": "GS", "GSD": "GS", "지": "GS",
    "HNS": "H&S", "홈앤": "H&S", "홈엔": "H&S",
    "KT": "KT", "케이": "KT",
    "SK": "SK", "에스": "SK",
    "SSG": "SSG", "슥": "SSG", "숙": "SSG",
    "LT": "LT", "LTD": "LT", "롯": "LT", "롯데": "LT",
    "CJ": "CJ", "CJD": "CJ", "씨": "CJ",
}
# Case-insensitive view of the alias table (ADR-006 seam 3): 'sk'/'SK'/'Sk' and
# '롯데' all resolve. company_raw is not upper-cased by the parser (unlike
# channel_raw), so casefold matching is required for the whitelist to catch it.
_ALIAS_CASEFOLD = {k.casefold(): v for k, v in AGENCY_CHANNEL_ALIASES.items()}

# ADR-006 seam 4 (owner 2026-07-07): placeholder product tokens seen in the
# 아이템 열 that are NOT real products. Excluded from the product entity stream
# (the placement still loads and keeps its raw product text; it just gets no
# product entity/alias), each surfaced as a loud warning. Exact owner-ruled set
# — note 'PS MAX 런칭' is NOT here (the owner merged it into PS MAX via the
# checklist), and '정률'-style channel memos live on the company_raw seam (1).
PRODUCT_PLACEHOLDER_TOKENS = {
    "미정", "아이템 미정", "아이템미정", "PS 예정", "PS? 마그네슘? 재방이 롯데임",
}


def _channel_alias(raw):
    """Case-insensitive §4 alias lookup (ADR-006 seam 3): 'sk'->'SK',
    '롯데'->'LT', '농'->'NS'. Returns None when the value is not a known channel
    spelling (so callers can treat it as unknown/memo)."""
    return _ALIAS_CASEFOLD.get(raw.casefold()) if raw else None


def _is_channel_spelling(company_raw) -> bool:
    """WHITELIST test for company_raw (홈쇼핑사 열), ADR-006 seam 1.

    That column doubles as a free-text memo column ('NS 불가', 'GS, LT 가능',
    '편성비중 이슈', 'PPL 삭제 완료', '롯데->홈앤으로 이동', '정률', …). Only values
    in the (case-folded) alias table are real channel spellings; everything else
    is a memo and must be excluded from the channel entity stream (and warned).
    Token-matching is deliberately NOT used: '정률' has no space and no issue
    token, so parse_agency_schedule._looks_like_issue_text would pass it — only
    the whitelist catches it. channel_raw (the real channel column, regex-guarded
    by the parser) is NOT whitelisted; unknown channel_raw values still propose."""
    return _channel_alias(company_raw) is not None


def _is_product_placeholder(product) -> bool:
    """ADR-006 seam 4: True for an owner-ruled placeholder product token."""
    return product in PRODUCT_PLACEHOLDER_TOKENS

# Q3 (owner decision 2026-07-04): the four canonical products this source
# names. Documented here so the no-auto-merge rule below has a face.
Q3_CANONICAL_PRODUCTS = ("알부민", "PS", "PS MAX", "마그네슘")


@dataclasses.dataclass
class AgencyLoadReport:
    placements_inserted: int = 0
    allocations_inserted: int = 0
    allocations_skipped_no_slot: int = 0
    allocations_skipped_bad_time: int = 0
    rows_without_cost: int = 0
    # ADR-006 loud-keep accounting (owner 2026-07-07):
    placements_without_channel: int = 0       # seam 2: costed rows, no channel
    rows_weekday_mismatch: int = 0            # seam 3: weekday_ok=False, kept
    channel_memos_excluded: dict = dataclasses.field(default_factory=dict)  # seam 1 {value: count}
    product_placeholders_excluded: dict = dataclasses.field(default_factory=dict)  # seam 4 {value: count}
    warnings: list = dataclasses.field(default_factory=list)   # (source_ref, msg)
    rejects: list = dataclasses.field(default_factory=list)    # (source_ref, msg)


# ---------------------------------------------------------------------------
# Pure helpers
# ---------------------------------------------------------------------------

def product_of(row) -> str:
    """Per-row product identity: the 아이템 column when present, else the
    sheet family. Q3: mid-schedule 아이템 transitions (PS -> PS MAX) are REAL
    product changes — each row keeps its own product, never folded."""
    return row.item_raw or row.family


_PKG_DATE_RE = re.compile(r"(\d{1,2})\s*/\s*(\d{1,2})")
# Text allowed BETWEEN consecutive package dates: joiners (+, /), whitespace,
# parens/commas, and weekday qualifiers like (수). Anything else (e.g.
# '1/5 방송분 1/8로 변경' — a schedule-change note) is NOT a package.
_PKG_BETWEEN_RE = re.compile(r"^[\s+/(),·~월화수목금토일요일]*$")


def package_dates(issue_raw, air_date: datetime.date | None):
    """Detect a package-deal note and return (sorted dates | None, warning | None).

    Q4 (owner decision 2026-07-04): a package spanning months becomes ONE
    placement whose period_month is the FIRST air month of these dates.
    Recognized real-file forms (analysis §4): '12/24+01/15',
    '(09/14+12/28+1/11 합쳐서 15000)', '3/11(수) / 3/30(월) / 4/21(화)'.
    A multi-date note that is NOT date-joined (free text between the dates)
    is returned as a LOUD suspect warning instead of a silent guess — the
    row loads as a single-slot placement and the owner adjudicates.

    Year inference: package dates cluster around the row's air date; a token
    month more than 6 months ahead of the anchor is the PRIOR year, more than
    6 months behind is the NEXT year (mirrors the parser's snapshot-window
    reasoning for the year-entry bug).
    """
    if not issue_raw or air_date is None:
        return None, None
    text = str(issue_raw)
    tokens = []
    for m in _PKG_DATE_RE.finditer(text):
        mo, d = int(m.group(1)), int(m.group(2))
        if 1 <= mo <= 12 and 1 <= d <= 31:
            tokens.append((m, mo, d))
    if len(tokens) < 2:
        return None, None
    joined = all(_PKG_BETWEEN_RE.match(text[a.end():b.start()])
                 for (a, _, _), (b, _, _) in zip(tokens, tokens[1:]))
    if not joined and "합쳐서" not in text:
        return None, (f"패키지 의심 노트 (수동 확인 필요, 단일 슬롯으로 처리): "
                      f"{text!r} — 날짜 토큰 {len(tokens)}개")
    dates: list[datetime.date] = []
    for _, mo, d in tokens:
        year = air_date.year
        delta = mo - air_date.month
        if delta > 6:
            year -= 1
        elif delta < -6:
            year += 1
        try:
            dates.append(datetime.date(year, mo, d))
        except ValueError:
            return None, (f"패키지 노트의 날짜 해석 불가 (단일 슬롯으로 처리): "
                          f"{text!r} — {mo}/{d}")
    return sorted(set(dates)), None


def _equal_split(total: int, n: int) -> list[int]:
    """Split total into n integer parts summing exactly to total; the
    remainder rides on the FIRST part (deterministic, first air date)."""
    base = total // n
    parts = [base] * n
    parts[0] += total - base * n
    return parts


def snapshot_scope(output) -> str:
    """Deterministic re-run-guard scope: latest snapshot date per family,
    sorted — e.g. 'PS@2026-01-05;알부민@2026-01-05'. Together with the
    workbook sha256 this keys the agency re-run guard (trust parity (a))."""
    latest: dict[str, datetime.date] = {}
    for s in output.snapshots:
        if s.snapshot_date is None:
            continue
        cur = latest.get(s.family)
        if cur is None or s.snapshot_date > cur:
            latest[s.family] = s.snapshot_date
    return ";".join(f"{fam}@{d.isoformat()}"
                    for fam, d in sorted(latest.items()))


def scope_families(scope: str) -> set[str]:
    """Families named in a snapshot_scope string ('PS@2026-01-05;알부민@…').

    Used by run_import's scope-overlap guard (round-2 review finding 2): an
    UPDATED re-share of the cumulative workbook (new snapshot sheet appended)
    changes both the sha256 and the per-family latest date, so the
    exact-identity guard passes — overlap must therefore be detected at
    FAMILY granularity, ignoring the date part of each scope entry. Any
    family already loaded means the new workbook still carries the
    already-loaded snapshot rows (snapshot files accumulate history)."""
    return {part.rsplit("@", 1)[0] for part in scope.split(";") if part}


# ---------------------------------------------------------------------------
# Propose step (checklist generation — Q3-aware, §4-informed)
# ---------------------------------------------------------------------------

def agency_channel_exclusions(output) -> dict[str, int]:
    """Distinct company_raw (홈쇼핑사 열) memo strings excluded from the channel
    entity stream (ADR-006 seam 1) with their occurrence counts. A memo is any
    company_raw value not in the §4 alias whitelist. run_import surfaces these
    as loud warnings in the propose-only path; the load path re-derives them in
    _ensure_entities so the warning also rides the sha-bound import evidence."""
    excluded: dict[str, int] = {}
    for r in output.all_rows or output.collapsed:
        if r.company_raw and not _is_channel_spelling(r.company_raw):
            excluded[r.company_raw] = excluded.get(r.company_raw, 0) + 1
    return excluded


def agency_product_exclusions(output) -> dict[str, int]:
    """Distinct placeholder product tokens excluded from the product entity
    stream (ADR-006 seam 4) with their occurrence counts."""
    excluded: dict[str, int] = {}
    for r in output.all_rows or output.collapsed:
        prod = product_of(r)
        if _is_product_placeholder(prod):
            excluded[prod] = excluded.get(prod, 0) + 1
    return excluded


def propose_agency(output) -> list[MergeRow]:
    """Owner-signable merge checklist for the agency lane.

    - channel: channel_raw (the real, regex-guarded channel column) always
      proposes — spellings in AGENCY_CHANNEL_ALIASES get their §4 internal
      canonical, unknown spellings fall back to _group(). company_raw (홈쇼핑사
      열) is a memo-bearing column: only whitelisted alias spellings enter the
      channel stream; memo strings are excluded + warned (ADR-006 seam 1).
    - product: each distinct value is its OWN canonical — Q3 forbids
      suggesting PS -> PS MAX (prefix similarity would auto-group them);
      the owner may still MERGE by editing the checklist. Owner-ruled
      placeholder tokens are excluded + warned (ADR-006 seam 4).
    - tv_show / producer: _group() as in the T17 propose lane.
    """
    channel_vals: list[str] = []
    product_vals: list[str] = []
    show_vals: list[str] = []
    producer_vals: list[str] = []
    for r in output.all_rows or output.collapsed:
        if r.channel_raw:
            channel_vals.append(r.channel_raw)          # real channel column
        if r.company_raw and _is_channel_spelling(r.company_raw):
            channel_vals.append(r.company_raw)          # seam 1: whitelist only
        prod = product_of(r)
        if not _is_product_placeholder(prod):           # seam 4: drop placeholders
            product_vals.append(prod)
        if r.ppl_show_raw:
            show_vals.append(r.ppl_show_raw)
        if r.agency_raw:
            producer_vals.append(r.agency_raw)

    merges: list[MergeRow] = []

    known = {v for v in channel_vals if _channel_alias(v) is not None}
    for v in sorted(known):
        merges.append(MergeRow("channel", _channel_alias(v), v,
                               note="분석문서 §4 별칭표"))
    unknown = [v for v in channel_vals if _channel_alias(v) is None]
    for canonical, variants in _group(unknown).items():
        for v in variants:
            merges.append(MergeRow("channel", canonical, v,
                                   note="" if len(variants) > 1 else "단독"))

    # Q3: exact-value canonicals only — never suggest folding one product
    # into another (PS vs PS MAX especially).
    for v in sorted(set(product_vals)):
        note = ("T14 Q3: 고유 상품 (자동 병합 금지)"
                if v in Q3_CANONICAL_PRODUCTS else "단독")
        merges.append(MergeRow("product", v, v, note=note))

    for etype, values in (("tv_show", show_vals), ("producer", producer_vals)):
        for canonical, variants in _group(values).items():
            for v in variants:
                merges.append(MergeRow(etype, canonical, v,
                                       note="" if len(variants) > 1 else "단독"))
    return merges


# ---------------------------------------------------------------------------
# Entity materialization (same owner-approved alias flow as the internal lane)
# ---------------------------------------------------------------------------

def agency_entity_pairs(rows):
    """Yield (entity_type, raw) for every entity field _ensure_entities
    MATERIALIZES for every collapsed agency row — the single source of the agency
    (etype, raw) write universe: _ensure_entities' DB-write path AND run_import's
    pre-write coverage guard both consume this, so the guard can never demand
    checklist coverage for a variant the loader never writes.

    ADR-006 seams 1+4 are encoded HERE so the yield-set stays EXACTLY the
    write-set (no-drift property):
      - seam 1 — company_raw (홈쇼핑사 열) is a memo-bearing column; only values
        passing the §4 whitelist (_is_channel_spelling) are real channel
        spellings and get yielded. Memo strings ('NS 불가', '정률', …) are NOT
        yielded — _ensure_entities counts + warns them, never writes them, so
        the guard must not demand coverage for them either.
      - seam 4 — a placeholder product token (_is_product_placeholder, e.g.
        '미정') is never yielded as a product entity (same reason).
    channel_raw / tv_show / producer always yield when truthy."""
    for r in rows:
        for etype, raw in (("channel", r.channel_raw), ("product", product_of(r)),
                           ("tv_show", r.ppl_show_raw), ("producer", r.agency_raw)):
            if etype == "product" and _is_product_placeholder(raw):
                continue  # seam 4: placeholder tokens never become product entities
            if raw:
                yield (etype, raw)
        if r.company_raw and _is_channel_spelling(r.company_raw):
            yield ("channel", r.company_raw)  # seam 1: §4 whitelist spellings only


def _ensure_entities(conn, rows, checklist, entered_by):
    """Insert canonical entities + owner-approved aliases (Q3 flow parity
    with load_staging._ensure_entities); aliases carry
    source='agency_excel_import' (Q2).

    ADR-006 seams 1+4: company_raw memo strings (홈쇼핑사 열) and placeholder
    product tokens are NOT materialized as entities — they are collected per
    distinct value so load_agency() can surface a loud warning and bind the
    exclusion into the sha-bound import evidence. Returns
    (seen, channel_ids, excluded_memos, excluded_products)."""
    cmap = _canonical_map(checklist)
    seen = {"channel": {}, "product": {}, "tv_show": {}, "producer": {}}
    # WRITE universe = agency_entity_pairs, verbatim (the SAME generator
    # run_import's pre-write coverage guard consumes — no-drift property). The
    # generator already encodes ADR-006 seams 1+4, so nothing memo/placeholder
    # reaches `seen` here.
    for etype, raw in agency_entity_pairs(rows):
        seen[etype][raw] = cmap.get((etype, raw), raw)
    alias_bindings = [
        AliasBinding(etype, variant, canonical)
        for etype, mapping in seen.items()
        for variant, canonical in mapping.items()
        if variant != canonical
    ]
    validate_alias_plan(conn, alias_bindings)
    # ADR-006 seams 1+4 accounting: the values agency_entity_pairs deliberately
    # does NOT yield (company_raw memo strings, placeholder product tokens) are
    # counted in a SEPARATE pass — the exact complement of the generator's
    # exclusion tests — so load_agency() can surface a loud warning + bind the
    # exclusion into the sha-bound import evidence. Kept separate from the write
    # loop so counting can never perturb the write universe.
    excluded_memos: dict[str, int] = {}
    excluded_products: dict[str, int] = {}
    for r in rows:
        prod = product_of(r)
        if _is_product_placeholder(prod):  # seam 4 (complement of the generator)
            excluded_products[prod] = excluded_products.get(prod, 0) + 1
        if r.company_raw and not _is_channel_spelling(r.company_raw):  # seam 1
            excluded_memos[r.company_raw] = excluded_memos.get(r.company_raw, 0) + 1
    inserts = {
        "channel":  "INSERT INTO biz.channels(code, name_ko) VALUES (%s,%s) ON CONFLICT (code) DO NOTHING",
        "product":  "INSERT INTO biz.products(name_ko) VALUES (%s) ON CONFLICT (name_ko) DO NOTHING",
        "tv_show":  "INSERT INTO biz.tv_shows(name_ko) VALUES (%s) ON CONFLICT (name_ko) DO NOTHING",
        "producer": "INSERT INTO biz.producers(name_ko) VALUES (%s) ON CONFLICT (name_ko) DO NOTHING",
    }
    id_lookup = {
        "channel":  "SELECT id FROM biz.channels WHERE code=%s",
        "product":  "SELECT id FROM biz.products WHERE name_ko=%s",
        "tv_show":  "SELECT id FROM biz.tv_shows WHERE name_ko=%s",
        "producer": "SELECT id FROM biz.producers WHERE name_ko=%s",
    }
    for etype, mapping in seen.items():
        for canonical in sorted(set(mapping.values())):
            if etype == "channel":
                conn.execute(inserts[etype], (canonical, canonical))
            else:
                conn.execute(inserts[etype], (canonical,))
        for variant, canonical in mapping.items():
            if variant != canonical:
                eid = conn.execute(id_lookup[etype], (canonical,)).fetchone()[0]
                insert_alias_checked(
                    conn,
                    AliasBinding(etype, variant, canonical),
                    eid,
                    "agency_excel_import",
                    entered_by,
                )
    channel_ids = {
        canonical: conn.execute("SELECT biz.resolve_channel(%s)",
                                (canonical,)).fetchone()[0]
        for canonical in set(seen["channel"].values())
    }
    return seen, channel_ids, excluded_memos, excluded_products


# Strict HH:MM — exactly what _find_slot's ::time cast may see (besides None).
_HHMM_RE = re.compile(r"^(?:[01]\d|2[0-3]):[0-5]\d$")


def _time_ok(start_time_raw) -> bool:
    """Gate before the ::time cast in _find_slot: None (no time cell — matches
    NULL-start_time slots via IS NOT DISTINCT FROM) or strict HH:MM only.

    The parser returns the raw broadcast string when the cell carries no
    3-4 digit time token (real rows: 'NS 불가', 'GSD 확인중',
    'SSG체크해볼것', 'Gs 가부킹중') and rejects invalid matched HHMM tokens.
    This gate remains defense in depth so no malformed direct caller can
    reach psycopg's ::time cast. Non-conforming costed rows take the loud
    kept-placement / skipped-linkage path in load_agency()."""
    return start_time_raw is None or bool(_HHMM_RE.match(start_time_raw))


def _find_slot(conn, air_date, channel_id, start_time_raw):
    """('one', id) | ('none', None) | ('many', count). Linkage key = the
    parser-normalized (air_date, channel, HH:MM start time) — analysis §6's
    join key. Same-day rebroadcasts can legitimately duplicate a key (C-15):
    ambiguity is reported, never guessed. Callers must pre-gate
    start_time_raw with _time_ok (the ::time cast is unguarded here)."""
    rows = conn.execute(
        """SELECT id FROM biz.broadcast_slots
            WHERE broadcast_date = %s AND channel_id = %s
              AND start_time IS NOT DISTINCT FROM %s::time""",
        (air_date, channel_id, start_time_raw),
    ).fetchall()
    if not rows:
        return "none", None
    if len(rows) > 1:
        return "many", len(rows)
    return "one", rows[0][0]


# ---------------------------------------------------------------------------
# Load
# ---------------------------------------------------------------------------

def load_agency(conn, output, checklist, entered_by) -> AgencyLoadReport:
    rep = AgencyLoadReport()
    rows = sorted(output.collapsed,
                  key=lambda r: (r.family, r.air_date or datetime.date.min,
                                 r.channel_raw or "", r.start_time_raw or "",
                                 r.source_ref))
    seen, channel_ids, excluded_memos, excluded_products = _ensure_entities(
        conn, rows, checklist, entered_by)
    # ADR-006 seams 1+4: excluded memo/placeholder values surface one loud,
    # aggregated warning per distinct value (parity with run_import's
    # dropped-row style); the counts also ride the sha-bound import evidence.
    rep.channel_memos_excluded = excluded_memos
    rep.product_placeholders_excluded = excluded_products
    for val, n in sorted(excluded_memos.items()):
        rep.warnings.append((
            "<집계:홈쇼핑사메모>",
            f"홈쇼핑사 열 메모 문자열 '{val}' {n}건 — 채널 엔티티에서 제외 "
            f"(별칭표 화이트리스트 밖, ADR-006 seam 1)"))
    for val, n in sorted(excluded_products.items()):
        rep.warnings.append((
            "<집계:상품placeholder>",
            f"상품 placeholder 토큰 '{val}' {n}건 — 상품 엔티티에서 제외 "
            f"(행은 유지, 비용 있는 행만 placement 반영, ADR-006 seam 4)"))

    # package dedup: (family, show, producer, date-set) -> (placement_id, krw,
    # dates_all, first mention's channel + start time). Amount is NOT in the
    # key so a divergent second mention warns loudly (first mention wins —
    # parity with the internal lane's PPL금액 divergence warning). The channel
    # + start time record what slot keys the first mention's fan-out actually
    # covered: a member row whose own (date, channel, time) slot was never
    # fanned out must warn, not silently vanish (round-2 review finding 1).
    package_seen: dict[tuple, tuple[int, int, tuple, str, str | None]] = {}

    for r in rows:
        if not r.weekday_ok:
            # ADR-006 seam 3 (owner 2026-07-07): weekday mismatch is a LOUD
            # WARNING, not a reject. The row is kept and processed normally
            # (same loud-keep principle as the no-slot forward-schedule path);
            # a reject would abort the whole one-transaction load.
            rep.rows_weekday_mismatch += 1
            rep.warnings.append((
                r.source_ref,
                "요일 불일치 (데이터 손상 의심) — 경고만 발생, 행은 반영됨 "
                "(ADR-006 seam 3)"))
            # fall through: keep the row
        if r.cost is None:
            # NO PPL / 보상건 / noise rows are costless BY DESIGN — negative
            # evidence, accounted (not silently vanished, not a reject).
            rep.rows_without_cost += 1
            continue
        if not r.ppl_show_raw:
            # The one remaining reject: a costed row with no PPL name has no
            # tv_show entity, so no placement can be created at all (the INSERT
            # keys on tv_show). Rule #13: the other former rejects (weekday,
            # channel-less) became loud-keeps because a placement IS still
            # constructible for them; this one is not, so it stays a reject.
            rep.rejects.append((r.source_ref,
                                "비용은 있으나 PPL 명이 없음 — placement 생성 불가"))
            continue

        krw = _cost_to_krw(r.cost)  # Q1: 만원 -> exact whole KRW
        show = seen["tv_show"][r.ppl_show_raw]
        producer = seen["producer"].get(r.agency_raw) if r.agency_raw else None
        if r.channel_raw:
            chan = seen["channel"][r.channel_raw]
            chan_id = channel_ids[chan]
        else:
            # ADR-006 seam 2 (owner 2026-07-07): a costed row with an empty /
            # noise 홈쇼핑 방송 cell has no channel, so no slot can ever be
            # found. It LOADS as a placement (the cost evidence is this source's
            # reconciliation value — loader docstring principle) with NO slot
            # allocation, surfacing a loud warning. Formerly a reject that
            # aborted the whole load (61 such rows in the real 0706 workbook).
            chan = None
            chan_id = None
            rep.placements_without_channel += 1
            rep.warnings.append((
                r.source_ref,
                "비용은 있으나 홈쇼핑 방송(채널) 셀이 비어 있거나 노이즈 — "
                "슬롯 연결 없이 placement만 반영 (ADR-006 seam 2)"))

        pkg_dates, pkg_warn = package_dates(r.issue_raw, r.air_date)
        if pkg_warn:
            rep.warnings.append((r.source_ref, pkg_warn))

        if pkg_dates:
            # Q4: ONE placement per package; period_month = FIRST air month.
            dates_all = sorted(set(pkg_dates) | {r.air_date})
            pkg_key = (r.family, show, producer, tuple(pkg_dates))
            if pkg_key in package_seen:
                _pid, first_krw, first_dates, first_chan, first_time = \
                    package_seen[pkg_key]
                if krw != first_krw:
                    rep.warnings.append((
                        r.source_ref,
                        f"패키지 금액 불일치 (divergent): 최초 반영값 {first_krw} 유지, "
                        f"이 행 값 {krw} 무시됨 — 패키지 {r.issue_raw!r}"))
                if r.air_date not in first_dates:
                    # a member row airing on a date the first mention's fan-out
                    # did NOT cover: its slot linkage cannot be silently lost
                    rep.warnings.append((
                        r.source_ref,
                        f"패키지 구성일 불일치: 이 행의 방송일 "
                        f"{r.air_date.isoformat()}이 최초 언급의 안분 대상에 없음 "
                        f"— 안분 보류, 수동 확인 필요 (패키지 {r.issue_raw!r})"))
                elif (chan, r.start_time_raw) != (first_chan, first_time):
                    # same date, but a DIFFERENT slot key (time and/or channel
                    # — same-day rebroadcasts are real, C-15): the first
                    # mention's fan-out only covered (date, first_chan,
                    # first_time), so this member's own broadcast slot never
                    # received an allocation. That fold must be as LOUD as the
                    # uncovered-DATE path above (round-2 review finding 1).
                    rep.warnings.append((
                        r.source_ref,
                        f"패키지 구성 슬롯 불일치: 이 행의 방송 슬롯 "
                        f"({r.air_date.isoformat()} {chan} "
                        f"{r.start_time_raw or '시간없음'})이 최초 언급이 안분한 슬롯 "
                        f"({first_chan} {first_time or '시간없음'})과 달라 안분을 "
                        f"받지 못함 — 수동 확인 필요 (같은 날 재방송 가능, C-15; "
                        f"패키지 {r.issue_raw!r})"))
                continue  # package already materialized by its first mention
            period = dates_all[0].replace(day=1)
            note = str(r.issue_raw).strip()
            source_ref = f"{r.source_ref} (패키지: {note})"  # Q4: package noted
            amounts = _equal_split(krw, len(dates_all))
            method = "equal_split"
            method_reason = (f"패키지 딜 ({note}): 총액 {krw} KRW를 "
                             f"{len(dates_all)}개 방송일에 균등 안분 "
                             f"(T14 Q4 결정 2026-07-04)")
        else:
            dates_all = [r.air_date]
            period = r.air_date.replace(day=1)
            source_ref = r.source_ref
            amounts = [krw]
            method = "manual"
            method_reason = "대행사 스케줄 단일 슬롯 연결 (비용 전액)"

        placement_id = conn.execute(
            """INSERT INTO biz.ppl_placements
                 (tv_show_id, producer_id, amount, period_month, source, source_ref, entered_by)
               VALUES ((SELECT id FROM biz.tv_shows WHERE name_ko=%s),
                       (SELECT id FROM biz.producers WHERE name_ko=%s),
                       %s, %s, 'agency_excel_import', %s, %s)
               RETURNING id""",
            (show, producer, krw, period, source_ref, entered_by),
        ).fetchone()[0]
        rep.placements_inserted += 1
        if pkg_dates:
            package_seen[pkg_key] = (placement_id, krw, tuple(dates_all),
                                     chan, r.start_time_raw)
        if chan_id is None:
            # ADR-006 seam 2: channel-less placement is kept, but there is no
            # channel to key a slot on — skip allocation entirely (never a
            # KeyError on seen["channel"][None]).
            continue

        for d, amt in zip(dates_all, amounts):
            if not _time_ok(r.start_time_raw):
                # parser fallback left a non-HH:MM string (e.g. the raw
                # broadcast cell 'NS 불가') — never castable to ::time. Same
                # kept-placement semantics as the no-slot path, distinct
                # accounting, loud source_ref'd warning.
                rep.allocations_skipped_bad_time += 1
                rep.warnings.append((
                    r.source_ref,
                    f"홈쇼핑 방송 셀에서 시간(HH:MM)을 추출하지 못함 "
                    f"(원본 {r.start_time_raw!r}) — 슬롯 연결 불가로 안분 보류, "
                    f"placement는 반영됨 ({d.isoformat()} "
                    f"{seen['channel'][r.channel_raw]})"))
                continue
            status, slot = _find_slot(conn, d, chan_id, r.start_time_raw)
            if status == "none":
                rep.allocations_skipped_no_slot += 1
                rep.warnings.append((
                    r.source_ref,
                    f"연결할 내부 방송 슬롯 없음 ({d.isoformat()} "
                    f"{seen['channel'][r.channel_raw]} {r.start_time_raw or '시간없음'}) "
                    f"— 안분 보류, placement는 반영됨"))
                continue
            if status == "many":
                rep.allocations_skipped_no_slot += 1
                rep.warnings.append((
                    r.source_ref,
                    f"동일 키의 내부 슬롯이 {slot}개 ({d.isoformat()} "
                    f"{seen['channel'][r.channel_raw]} {r.start_time_raw or '시간없음'}) "
                    f"— 모호하여 안분 보류 (같은 날 재방송 가능, C-15)"))
                continue
            conn.execute(
                """INSERT INTO biz.ppl_allocations
                     (placement_id, slot_id, amount, method, method_reason, source, source_ref, entered_by)
                   VALUES (%s,%s,%s,%s,%s,'agency_excel_import',%s,%s)
                   ON CONFLICT (placement_id, slot_id) DO NOTHING""",
                (placement_id, slot, amt, method, method_reason,
                 r.source_ref, entered_by),
            )
            rep.allocations_inserted += 1
    return rep
