"""Pure parser: 홈쇼핑분석.xlsx → normalized rows. No DB access here."""
from __future__ import annotations

import dataclasses
import datetime
import hashlib
import pathlib
import re

import openpyxl

WEEKDAYS = "월화수목금토일"
DATE_RE = re.compile(r"^(\d{2})/(\d{2})\(([월화수목금토일])\)$")


@dataclasses.dataclass
class BroadcastRow:
    source_ref: str
    broadcast_date: datetime.date
    weekday_ok: bool
    start_time: datetime.time | None
    channel_raw: str
    product_raw: str
    commission_model: str
    sale_price: float | None
    commission_rate: float | None
    vendor_fee_rate: float | None
    set_cost: float | None
    fixed_fee: float | None
    target_amount: float | None
    target_qty: float | None
    gross_amount: float | None
    net_amount: float | None
    ppl_show_raw: str
    producer_raw: str
    ppl_amount: float | None
    ppl_allocated: float | None
    responsible: str
    derived_cells: dict


def _json_safe(value):
    """A raw cell value as it may ride the hash-chained import_root evidence
    (run_import._evidence json.dumps it): dates, datetimes and times become
    their ISO string, JSON scalars stay as they are, anything else its str()."""
    if isinstance(value, (datetime.date, datetime.time)):
        return value.isoformat()
    if value is None or isinstance(value, (str, int, float)):
        return value
    return str(value)


@dataclasses.dataclass
class WorkbookAnomaly:
    """A row the internal parser dropped, made loud (Finding 2 — parity with
    the agency parser's Anomaly contract). `kind` values:
      - `missing_required_field`: a plausible data row (carries a 방송일자 OR a
        운영상품, but not both) dropped because a required field is blank.
      - `unparseable_date`: both required fields present, but 방송일자 does not
        match the MM/DD(요일) form -- air date cannot be derived, row dropped.
    Field coercions keep the row (they are not counted as drops):
      - `unparsed_start_time`: a non-blank 시작시간 that is not a time cell
        (text, date-time, ...) -- start_time becomes None; the value is in
        `detail`.
      - `nonnumeric_ppl_payment`: a 'N월' row of the PPL 지급 요약 sheet whose
        amount is neither a number nor a numeric string -- that month's
        payment is not loaded (`sheet`/`row` point at the summary sheet).
    Field naming mirrors the agency parser's Anomaly (source_ref/kind/detail),
    with `sheet`/`row`/`raw_date`/`raw_product` added for provenance. A
    genuinely empty row (no 방송일자 AND no 운영상품) is NOT an anomaly.
    The raw values are kept JSON-safe (see _json_safe): a date-typed cell is
    recorded as its ISO string, never as a datetime the evidence cannot hold."""
    source_ref: str
    sheet: str
    row: int
    kind: str
    detail: str
    raw_date: object = None
    raw_product: object = None

    def __post_init__(self):
        self.raw_date = _json_safe(self.raw_date)
        self.raw_product = _json_safe(self.raw_product)


@dataclasses.dataclass
class ParseOutput:
    rows: list[BroadcastRow]
    ppl_payments: list[tuple[datetime.date, int]]
    workbook_sha256: str
    anomalies: list[WorkbookAnomaly] = dataclasses.field(default_factory=list)
    rows_scanned: int = 0
    rows_emitted: int = 0
    rows_dropped: int = 0
    dropped_by_reason: dict = dataclasses.field(default_factory=dict)


def _clean(h) -> str:
    return str(h).replace("\n", "").strip() if h is not None else ""


def parse(path: pathlib.Path, year: int) -> ParseOutput:
    workbook_sha256 = hashlib.sha256(path.read_bytes()).hexdigest()
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    ws = wb["방송스케줄"]
    all_rows = list(ws.iter_rows(values_only=True))

    header_idx = next(
        i for i, r in enumerate(all_rows)
        if "방송구분" in {_clean(c) for c in r} and "운영상품" in {_clean(c) for c in r}
    )
    hdr = [_clean(c) for c in all_rows[header_idx]]
    col = {name: idx for idx, name in enumerate(hdr)}

    def get(row, name):
        idx = col.get(name)
        return row[idx] if idx is not None and idx < len(row) else None

    rows: list[BroadcastRow] = []
    anomalies: list[WorkbookAnomaly] = []
    dropped_by_reason: dict[str, int] = {}
    rows_scanned = 0
    sheet_name = "방송스케줄"

    def source_ref(sheet: str, row_no: int) -> str:
        return f"sha256:{workbook_sha256}:{sheet}!r{row_no}"

    def _drop(row_no, kind, raw_date, product, detail):
        dropped_by_reason[kind] = dropped_by_reason.get(kind, 0) + 1
        anomalies.append(WorkbookAnomaly(
            source_ref=source_ref(sheet_name, row_no), sheet=sheet_name, row=row_no,
            kind=kind, detail=detail, raw_date=raw_date, raw_product=product))

    def _coerce_derived(v, col, row_no):
        # Derived/reconciliation cells can carry propagated Excel error strings
        # ('#DIV/0!' etc.) — reconcile()'s float() would crash at the END of the
        # one-transaction import. Coerce to None with a loud kinded anomaly
        # (row kept); numeric strings survive as numbers. Same doctrine as
        # nonnumeric_ppl_amount (FINDING-nonnumeric-derived-cells-2026-07-07).
        if not isinstance(v, str):
            return v
        try:
            return float(v.strip().replace(",", "")) if v.strip() else None
        except ValueError:
            anomalies.append(WorkbookAnomaly(
                source_ref=source_ref(sheet_name, row_no), sheet=sheet_name, row=row_no,
                kind="nonnumeric_derived_cell",
                detail=f"{col}={v!r} -> None (수식 오류 전파, 대사 제외, 행 유지)",
                raw_date=None, raw_product=None))
            return None

    for i, r in enumerate(all_rows[header_idx + 1:], start=header_idx + 2):
        raw_date, product = get(r, "방송일자"), get(r, "운영상품")
        if not raw_date and not product:
            continue  # genuinely empty row -> quiet, not an anomaly (parity w/ agency)
        if not raw_date or not product:
            # Finding 2: a plausible data row missing a required field must be
            # LOUD, not silently dropped (this is the exact defect class 302058f
            # fixed on the agency side).
            rows_scanned += 1
            missing = "방송일자" if not raw_date else "운영상품"
            _drop(i, "missing_required_field", raw_date, product,
                  f"missing={missing!r} raw_date={raw_date!r} product={product!r}")
            continue
        rows_scanned += 1
        m = DATE_RE.match(str(raw_date).strip())
        if not m:
            # unparseable 방송일자 -> air date cannot be derived; loud drop.
            _drop(i, "unparseable_date", raw_date, product,
                  f"raw_date={raw_date!r} product={product!r}")
            continue
        try:
            d = datetime.date(year, int(m.group(1)), int(m.group(2)))
        except ValueError as exc:
            _drop(
                i,
                "unparseable_date",
                raw_date,
                product,
                f"raw_date={raw_date!r} product={product!r} error={exc}",
            )
            continue
        st = get(r, "시작시간")
        if not isinstance(st, datetime.time) and str(st or "").strip():
            # only a real time cell is a start time; any other non-blank value
            # loads as a slot without one -- loud, never a silent None.
            anomalies.append(WorkbookAnomaly(
                source_ref=source_ref(sheet_name, i), sheet=sheet_name, row=i,
                kind="unparsed_start_time",
                detail=f"시작시간={st!r} -> None (시간 셀이 아님, 행 유지)",
                raw_date=raw_date, raw_product=product))
        ppl_amount = get(r, "PPL금액")
        if isinstance(ppl_amount, str):
            s_val = ppl_amount.strip().replace(",", "")
            try:
                ppl_amount = int(float(s_val)) if s_val else None
            except ValueError:
                # Owner ruling 2026-07-07: annotation strings ('4/3 KT 합') mean
                # this row's PPL cost is consolidated into the referenced row's
                # amount — no independent amount here. Keep the row (its 안분
                # still loads); record the original text as a loud anomaly.
                anomalies.append(WorkbookAnomaly(
                    source_ref=source_ref(sheet_name, i), sheet=sheet_name, row=i,
                    kind="nonnumeric_ppl_amount",
                    detail=f"PPL금액={ppl_amount!r} -> None (합산 표기, 행 유지)",
                    raw_date=raw_date, raw_product=product))
                ppl_amount = None
        rows.append(BroadcastRow(
            source_ref=source_ref("방송스케줄", i),
            broadcast_date=d,
            weekday_ok=WEEKDAYS[d.weekday()] == m.group(3),
            start_time=st if isinstance(st, datetime.time) else None,
            channel_raw=str(get(r, "홈사") or "").strip(),
            product_raw=str(product).strip(),
            commission_model=str(get(r, "방송구분") or "").strip(),
            sale_price=get(r, "판매가"),
            commission_rate=get(r, "수수료"),
            vendor_fee_rate=get(r, "밴더수수료"),
            set_cost=get(r, "세트원가"),
            fixed_fee=get(r, "정액비(+)"),
            target_amount=get(r, "목표금액"),
            target_qty=get(r, "목표수량"),
            gross_amount=get(r, "총주문(+)"),
            net_amount=get(r, "순주문(+)"),
            ppl_show_raw=str(get(r, "PPL명") or "").strip(),
            producer_raw=str(get(r, "제작사") or "").strip(),
            ppl_amount=ppl_amount,
            ppl_allocated=get(r, "PPL안분비용"),
            responsible=str(get(r, "비고") or "").strip(),
            derived_cells={
                "achievement_rate": _coerce_derived(get(r, "종합달성률"), "종합달성률", i),
                "conversion_rate": _coerce_derived(get(r, "전환률"), "전환률", i),
                "operating_profit": _coerce_derived(get(r, "영업이익"), "영업이익", i),
            },
        ))

    payments: list[tuple[datetime.date, int]] = []
    payment_sheet = "PPL 지급 요약"
    ws2 = wb[payment_sheet]
    for row_no, r in enumerate(ws2.iter_rows(values_only=True), start=1):
        m = re.match(r"^(\d{1,2})월$", str(r[0]).strip()) if r and r[0] else None
        if not m:
            continue
        amount = r[1]
        if isinstance(amount, str):
            # numeric strings survive as numbers (same doctrine as PPL금액)
            s_val = amount.strip().replace(",", "")
            try:
                amount = int(float(s_val)) if s_val else None
            except ValueError:
                pass
        if isinstance(amount, (int, float)):
            payments.append((datetime.date(year, int(m.group(1)), 1), int(amount)))
        elif amount is not None:
            # a month row whose amount is not a number: never a silent skip
            anomalies.append(WorkbookAnomaly(
                source_ref=source_ref(payment_sheet, row_no), sheet=payment_sheet,
                row=row_no, kind="nonnumeric_ppl_payment",
                detail=f"{r[0]}={r[1]!r} -> 반영 안 함 (지급액이 숫자가 아님)",
                raw_date=r[0], raw_product=None))
    return ParseOutput(
        rows=rows, ppl_payments=payments, workbook_sha256=workbook_sha256,
        anomalies=anomalies,
        rows_scanned=rows_scanned, rows_emitted=len(rows),
        rows_dropped=rows_scanned - len(rows),
        dropped_by_reason=dropped_by_reason,
    )
