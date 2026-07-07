"""Measure cross-source PPL reconciliation from the live local ledger DB.

This script is a committed measurement instrument, not a committed report.
Its output contains real business figures and should be written only to
gitignored local artifacts such as .superpowers/sdd/.
"""
import argparse
import dataclasses
import datetime as dt
import decimal
import pathlib
from collections.abc import Iterable

import psycopg

DEFAULT_DSN = "postgresql://postgres:postgres@127.0.0.1:54322/postgres"


@dataclasses.dataclass(frozen=True)
class MonthRow:
    month: str
    paid_total: decimal.Decimal | int | float
    internal_air_alloc: decimal.Decimal | int | float
    agency_air_alloc: decimal.Decimal | int | float
    paid_minus_internal_air_alloc: decimal.Decimal | int | float


@dataclasses.dataclass(frozen=True)
class MonthSummary:
    total_paid: decimal.Decimal
    total_internal_air_alloc: decimal.Decimal
    total_agency_air_alloc: decimal.Decimal
    total_paid_minus_internal_air_alloc: decimal.Decimal
    months_with_timing_lag: int
    months_with_agency_evidence: int
    interpretation: str


INTERPRETATION = (
    "paid_total is pay-month evidence; alloc_total and agency_alloc_total are air-month evidence; "
    "nonzero diff is timing-lag/adjudication material, not a corruption verdict"
)


def _money(v) -> decimal.Decimal:
    if v is None:
        return decimal.Decimal(0)
    return decimal.Decimal(str(v))


def summarize_months(rows: Iterable[MonthRow]) -> MonthSummary:
    rows = list(rows)
    total_paid = sum((_money(r.paid_total) for r in rows), decimal.Decimal(0))
    total_internal = sum((_money(r.internal_air_alloc) for r in rows), decimal.Decimal(0))
    total_agency = sum((_money(r.agency_air_alloc) for r in rows), decimal.Decimal(0))
    total_diff = sum((_money(r.paid_minus_internal_air_alloc) for r in rows), decimal.Decimal(0))
    return MonthSummary(
        total_paid=total_paid,
        total_internal_air_alloc=total_internal,
        total_agency_air_alloc=total_agency,
        total_paid_minus_internal_air_alloc=total_diff,
        months_with_timing_lag=sum(1 for r in rows if _money(r.paid_minus_internal_air_alloc) != 0),
        months_with_agency_evidence=sum(1 for r in rows if _money(r.agency_air_alloc) != 0),
        interpretation=INTERPRETATION,
    )


def _krw(v: decimal.Decimal | int | float) -> str:
    return f"{int(_money(v)):,} KRW"


def _fetch_month_rows(conn) -> list[MonthRow]:
    return [
        MonthRow(str(month), paid, internal_alloc, agency_alloc, diff)
        for month, paid, internal_alloc, diff, agency_alloc in conn.execute(
            """SELECT month, paid_total, alloc_total, diff, agency_alloc_total
               FROM biz.ppl_monthly
               ORDER BY month"""
        )
    ]


def _fetch_one(conn, sql: str):
    return conn.execute(sql).fetchone()


def _fetch_all(conn, sql: str):
    return conn.execute(sql).fetchall()


def build_report(conn, generated_at: str) -> str:
    months = _fetch_month_rows(conn)
    summary = summarize_months(months)

    evidence = _fetch_all(
        conn,
        """SELECT id, kind, coalesce(payload->>'lane', 'internal') AS lane
           FROM trust.evidence
           ORDER BY id""",
    )
    slot_counts = _fetch_one(
        conn,
        """SELECT count(*) AS slots,
                  count(*) FILTER (WHERE gross_amount IS NOT NULL) AS result_slots,
                  count(*) FILTER (WHERE coalesce(agency_ppl_allocated, 0) <> 0) AS slots_with_agency_evidence
           FROM biz.slot_pnl""",
    )
    placement_source = _fetch_all(
        conn,
        """SELECT source, count(*), coalesce(sum(amount), 0)
           FROM biz.ppl_placements
           GROUP BY source
           ORDER BY source""",
    )
    allocation_source = _fetch_all(
        conn,
        """SELECT source, count(*), coalesce(sum(amount), 0)
           FROM biz.ppl_allocations
           GROUP BY source
           ORDER BY source""",
    )

    lines: list[str] = [
        "# Cross-source PPL reconciliation readout",
        "",
        f"Generated: `{generated_at}`",
        "",
        "This file is local-only and contains real business figures. Do not commit it.",
        "",
        "## Owner Briefing",
        "",
        "- 현재 화면/뷰는 내부 PPL `지급월`과 슬롯 기준 `방송월` 안분을 비교합니다.",
        "- 대행사 비용은 별도 대조 열(`agency_alloc_total`)로만 보이며 손익에 중복 반영되지 않습니다.",
        "- `비용 월`을 지급월 기준으로 확정하려면 대행사 파일에는 지급월이 없으므로 별도 입력/매핑 결정이 필요합니다.",
        "- 현재 상태에서는 대행사 비용을 방송월 대조 증거로 읽고, `diff`는 오류 판정이 아니라 시차/정산 확인 대상으로 봅니다.",
        "",
        "## Interpretation",
        "",
        "- `paid_total` is internal pay-month evidence from `biz.ppl_payments`.",
        "- `alloc_total` is internal air-month allocation evidence from slots.",
        "- `agency_alloc_total` is agency air-month allocation evidence and never enters P&L arithmetic.",
        "- A nonzero `diff = paid_total - alloc_total` is timing-lag/adjudication material, not a corruption verdict.",
        "",
        "## Totals",
        "",
        f"- Paid total: `{_krw(summary.total_paid)}`",
        f"- Internal air-month allocation total: `{_krw(summary.total_internal_air_alloc)}`",
        f"- Agency air-month allocation total: `{_krw(summary.total_agency_air_alloc)}`",
        f"- Paid minus internal air-month total: `{_krw(summary.total_paid_minus_internal_air_alloc)}`",
        f"- Months with nonzero timing-lag diff: `{summary.months_with_timing_lag}`",
        f"- Months with agency evidence: `{summary.months_with_agency_evidence}`",
        "",
        "## Monthly Rows",
        "",
        "| month | paid_total | internal_air_alloc | agency_air_alloc | paid_minus_internal_air_alloc |",
        "|---|---:|---:|---:|---:|",
    ]
    for r in months:
        lines.append(
            f"| {r.month} | {_krw(r.paid_total)} | {_krw(r.internal_air_alloc)} | "
            f"{_krw(r.agency_air_alloc)} | {_krw(r.paid_minus_internal_air_alloc)} |"
        )

    lines.extend([
        "",
        "## Shape Checks",
        "",
        f"- slot_pnl rows / result rows / rows with agency allocation: `{slot_counts[0]}` / `{slot_counts[1]}` / `{slot_counts[2]}`",
        "- ppl_placements by source:",
    ])
    for source, count, amount in placement_source:
        lines.append(f"  - `{source}`: rows `{count}`, amount `{_krw(amount)}`")
    lines.append("- ppl_allocations by source:")
    for source, count, amount in allocation_source:
        lines.append(f"  - `{source}`: rows `{count}`, amount `{_krw(amount)}`")

    lines.extend([
        "",
        "## Evidence Rows",
        "",
        "| id | kind | lane |",
        "|---:|---|---|",
    ])
    for row in evidence:
        lines.append(f"| {row[0]} | {row[1]} | {row[2]} |")
    lines.append("")
    return "\n".join(lines)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dsn", default=DEFAULT_DSN)
    ap.add_argument("--out", type=pathlib.Path, help="optional local markdown output path")
    args = ap.parse_args(argv)

    generated_at = dt.datetime.now(dt.UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    with psycopg.connect(args.dsn) as conn:
        report = build_report(conn, generated_at)

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(report, encoding="utf-8")
        print(args.out)
    else:
        print(report)


if __name__ == "__main__":
    main()
