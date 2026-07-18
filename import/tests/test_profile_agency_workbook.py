import datetime as dt
import pathlib
import sys

import openpyxl

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from profile_agency_workbook import profile  # noqa: E402


def test_leap_day_with_mismatched_weekday_is_not_false_corrected(tmp_path):
    path = tmp_path / "leap-day-agency.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "PS 0228"
    ws.append(["날짜", "요일", "홈쇼핑 방송"])
    ws.append([dt.datetime(2028, 2, 29), "월", "GS 1200"])
    wb.save(path)

    result = profile(path)

    assert result["summary"]["year_bug_count"] == 0
    assert result["sheet_stats"][0]["date_min"] == "2028-02-29"
    assert result["sheet_stats"][0]["date_max"] == "2028-02-29"
