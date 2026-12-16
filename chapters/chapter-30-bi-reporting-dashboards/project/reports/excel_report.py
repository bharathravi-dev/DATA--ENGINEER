"""Weekly city report as a formatted Excel file (what Finance and Ops actually open).

    python reports/excel_report.py   -> results/foodrun_weekly_<week>.xlsx

Sheets: Summary (KPIs with week-over-week change), By city (conditional
formatting on the change), Daily (with a native Excel line chart), Definitions.
"""
from __future__ import annotations

import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.chart import LineChart, Reference
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import METRICS, ROOT, Layer, weekly_report_data  # noqa: E402

LABEL = {"net_revenue": "Net revenue (INR)", "orders": "Orders", "aov": "Average order value (INR)",
         "cancellation_rate": "Cancellation rate", "late_delivery_rate": "Late delivery rate"}
FMT = {"net_revenue": "#,##0", "orders": "#,##0", "aov": "#,##0.00", "cancellation_rate": "0.0%",
       "late_delivery_rate": "0.0%"}
HEAD = PatternFill("solid", fgColor="1F3B57")
BOLD_WHITE = Font(bold=True, color="FFFFFF")


def header(ws, row: int, values: list[str]) -> None:
    for i, v in enumerate(values, start=1):
        c = ws.cell(row=row, column=i, value=v)
        c.fill, c.font = HEAD, BOLD_WHITE
        c.alignment = Alignment(horizontal="center")


def autosize(ws) -> None:
    for col in ws.columns:
        width = max(len(str(c.value or "")) for c in col) + 2
        ws.column_dimensions[get_column_letter(col[0].column)].width = min(max(width, 10), 60)


def build(out_dir: Path = ROOT / "results") -> Path:
    d = weekly_report_data()
    wb = Workbook()
    ws = wb.active
    ws.title = "Summary"
    ws["A1"] = f"FoodRun weekly report: week of {d['week']}"
    ws["A1"].font = Font(bold=True, size=14)
    ws["A2"] = f"Compared with the week of {d['prev']}. Source: semantic layer (metrics.yml)."
    header(ws, 4, ["Metric", "This week", "Previous week", "Change"])
    for i, m in enumerate(METRICS, start=5):
        ws.cell(row=i, column=1, value=LABEL[m])
        a = ws.cell(row=i, column=2, value=float(d["tot_cur"][m]))
        b = ws.cell(row=i, column=3, value=float(d["tot_pre"][m]))
        a.number_format = b.number_format = FMT[m]
        # a live formula, so the sheet still works if someone edits a number
        if "rate" in m:
            ch = ws.cell(row=i, column=4, value=f"=B{i}-C{i}")
            ch.number_format = '+0.0%;-0.0%'
        else:
            ch = ws.cell(row=i, column=4, value=f"=B{i}/C{i}-1")
            ch.number_format = '+0.0%;-0.0%'
    autosize(ws)

    wc = wb.create_sheet("By city")
    cols = ["City"] + [LABEL[m] for m in METRICS] + ["Revenue change"]
    header(wc, 1, cols)
    for r, city in enumerate(sorted(d["cur"].index), start=2):
        wc.cell(row=r, column=1, value=city)
        for j, m in enumerate(METRICS, start=2):
            c = wc.cell(row=r, column=j, value=float(d["cur"].loc[city, m]))
            c.number_format = FMT[m]
        prev_rev = float(d["pre"].loc[city, "net_revenue"])
        c = wc.cell(row=r, column=len(cols), value=float(d["cur"].loc[city, "net_revenue"]) / prev_rev - 1)
        c.number_format = '+0.0%;-0.0%'
    last = len(d["cur"]) + 1
    rng = f"{get_column_letter(len(cols))}2:{get_column_letter(len(cols))}{last}"
    wc.conditional_formatting.add(rng, CellIsRule(operator="lessThan", formula=["0"],
                                                  fill=PatternFill("solid", fgColor="F8D7DA")))
    wc.conditional_formatting.add(rng, CellIsRule(operator="greaterThanOrEqual", formula=["0"],
                                                  fill=PatternFill("solid", fgColor="D4EDDA")))
    wc.freeze_panes = "B2"
    wc.auto_filter.ref = f"A1:{get_column_letter(len(cols))}{last}"
    autosize(wc)

    wd = wb.create_sheet("Daily")
    header(wd, 1, ["Day", "Net revenue (INR)", "Orders"])
    for r, row in enumerate(d["daily"].itertuples(index=False), start=2):
        wd.cell(row=r, column=1, value=str(row.day)[:10])
        wd.cell(row=r, column=2, value=float(row.net_revenue)).number_format = "#,##0"
        wd.cell(row=r, column=3, value=int(row.orders))
    chart = LineChart()
    chart.title, chart.y_axis.title, chart.height, chart.width = "Daily net revenue", "INR", 7, 16
    chart.add_data(Reference(wd, min_col=2, min_row=1, max_row=len(d["daily"]) + 1), titles_from_data=True)
    chart.set_categories(Reference(wd, min_col=1, min_row=2, max_row=len(d["daily"]) + 1))
    wd.add_chart(chart, "E2")
    autosize(wd)

    wdef = wb.create_sheet("Definitions")
    header(wdef, 1, ["Metric", "Definition"])
    layer = Layer()
    for r, m in enumerate(METRICS, start=2):
        wdef.cell(row=r, column=1, value=LABEL[m])
        wdef.cell(row=r, column=2, value=layer.metrics[m].get("description", ""))
    autosize(wdef)

    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"foodrun_weekly_{d['week']}.xlsx"
    wb.save(out)
    return out


if __name__ == "__main__":
    print(f"wrote {build()}")
