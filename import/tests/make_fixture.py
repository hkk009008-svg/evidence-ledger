"""Builds a synthetic mini-workbook replicating 홈쇼핑분석.xlsx quirks. NO real data."""
import datetime
import pathlib

import openpyxl

HEADER = [
    "밴더\n수수료", "세트\n원가", "PPL\n조건", "연결방송", "월\n소팅", "방송\n일자", "홈사",
    "시작\n시간", "운영상품", "방송\n구분", "판매가", "수수료", "목표금액", "목표\n수량",
    "정액비(+)", " 총주문(+)", "종합\n달성률", " 순주문(+)", "전환률", "최종\n달성",
    "PPL\n안분비용", "적용\n수량", "영업이익", "최종달성\n키인", "B.E.P", "송출사",
    "PPL명", "제작사", "PPL금액", "PPL비용지급일", "지급월", "비고",
]

# (date-with-weekday, channel, product, model, price, rate, target, gross, net,
#  ppl_alloc, show, producer, ppl_amount, workbook_achievement)
DATA = [
    ("01/02(금)", "GS",   "알부민 3+3", "반특", 379000, 0.25, 100000000, 90000000, 80000000, 5000000, "잘살면좋자나", "유안", 13200000, 0.9),
    ("01/02(금)", "GS입고","알부민 3+3", "정률", 379000, 0.45, 50000000, 60000000, 50000000, 0, "", "", None, 1.2),
    ("01/03(토)", "NS",   "두뇌엔 PS진", "반특", 379000, 0.25, 80000000, 70000000, 60000000, 4000000, "잘살면 좋잖아", "488", 71500000, 0.875),
    ("01/03(토)", "KT",   "알부민 3+3", "완특", 369000, 0.15, 60000000, 55000000, 50000000, 3000000, "잘살면 좋잖아", "488스튜디오", 71500000, 0.9166),
    ("01/04(일)", "SK",   "알부민 3+3", "정률", 369000, 0.45, 40000000, 45000000, 40000000, 0, "", "", None, 1.125),
    ("01/05(월)", "H&S",  "두뇌엔 PS진", "정률", 379000, 0.44, 90000000, 80000000, 70000000, 6000000, "기분좋은날", "유안", 55000000, 0.888),
    # deliberate derived-cell mismatch: workbook says 0.5,真 value = 60/90 = 0.666…
    ("01/06(화)", "NS",   "알부민 3+3", "반특", 369000, 0.25, 90000000, 60000000, 50000000, 2000000, "장수상회", "이안", 30000000, 0.5),
    # planned row: no results yet
    ("01/10(토)", "GS",   "알부민 3+3", "반특", 379000, 0.25, 120000000, None, None, None, "", "", None, None),
]


def build(path: pathlib.Path) -> None:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "방송스케줄"
    for _ in range(8):
        ws.append(["", "임의 메모", "", "확인 필요"])       # rows 1-8: junk annotations
    ws.append(["키인"] * 12 + ["자동계산"] * 20)             # row 9: marker
    ws.append(["노부장"] * 12 + [""] * 20)                   # row 10: owners
    ws.append([]); ws.append([])                             # rows 11-12
    ws.append(HEADER)                                        # row 13: header
    for d_idx, (d, ch, prod, model, price, rate, target, gross, net,
         alloc, show, producer, ppl_amt, wb_ach) in enumerate(DATA):
        conv = (net / gross) if (gross and net) else None
        # Keep string "10:25:00" for SK row (01/04(일)), use datetime.time for others
        start_time = "10:25:00" if d == "01/04(일)" else datetime.time(10, 25)
        ws.append([
            0.03, 129181.8, "", "", d.split("/")[0] + "월", d, ch, start_time, prod, model,
            price, rate, target, 848, 1000000, gross, wb_ach, net, conv, wb_ach,
            alloc, "", 600000, wb_ach, 0.9, "채널A" if show else "", show, producer,
            ppl_amt, "", "", "",
        ])

    # Drop-case rows (Finding 2 — internal parser must not silently swallow
    # these on REAL sheets). Each carries enough signal to be a plausible data
    # row (a product and/or a date) but fails a required-field / date-format
    # check, so it is dropped from `rows` -- that drop MUST be loud (anomaly
    # + counts), mirroring the agency parser's contract. A genuinely empty
    # trailing row (no date AND no product) stays quiet.

    def _drop_row(date_cell, product_cell):
        return [
            0.03, 129181.8, "", "", "1월", date_cell, "NS",
            datetime.time(12, 0), product_cell, "반특",
            379000, 0.25, 100000000, 848, 1000000, None, None, None, None, None,
            None, "", 600000, None, 0.9, "", "", "", None, "", "", "",
        ]

    # (i) missing required field: product present, 방송일자 blank.
    ws.append(_drop_row(None, "누락날짜상품"))
    # (ii) unparseable date: both present, but 방송일자 is not MM/DD(요일).
    ws.append(_drop_row("날짜미상", "형식오류상품"))

    ws2 = wb.create_sheet("PPL 지급 요약")
    ws2.append(["[홈쇼핑] 비용 관련", ""])
    ws2.append(["비용 월", "PPL 계"])
    for month, amt in [("1월", 0), ("5월", 437800000), ("6월", 398200000)]:
        ws2.append([month, amt])
    wb.save(path)


if __name__ == "__main__":
    import sys
    build(pathlib.Path(sys.argv[1]))
