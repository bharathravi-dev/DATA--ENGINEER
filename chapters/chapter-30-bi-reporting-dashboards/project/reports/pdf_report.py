"""One-page weekly PDF for leadership: KPI table, daily revenue chart, city table.

    python reports/pdf_report.py   -> results/foodrun_weekly_<week>.pdf
"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import METRICS, ROOT, weekly_report_data  # noqa: E402

INK, INK2, GRID, BLUE = "#191919", "#666666", "#e7e7e7", "#257de0"


def fmt(m: str, v: float) -> str:
    if "rate" in m:
        return f"{v * 100:.1f}%"
    if m == "orders":
        return f"{v:,.0f}"
    return f"₹{v:,.0f}"


def change(m: str, cur: float, pre: float) -> str:
    if "rate" in m:
        return f"{(cur - pre) * 100:+.1f} pts"
    return f"{(cur / pre - 1) * 100:+.1f}%"


def build(out_dir: Path = ROOT / "results") -> Path:
    d = weekly_report_data()
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"foodrun_weekly_{d['week']}.pdf"
    plt.rcParams.update({"font.size": 9, "text.color": INK, "axes.labelcolor": INK2,
                         "xtick.color": INK2, "ytick.color": INK2, "axes.edgecolor": "#c2c2c2"})
    with PdfPages(out) as pdf:
        fig = plt.figure(figsize=(8.27, 11.69))   # A4 portrait
        fig.text(0.07, 0.95, "FoodRun weekly report", fontsize=18, weight="bold")
        fig.text(0.07, 0.925, f"Week of {d['week']} vs week of {d['prev']} · net revenue = delivered orders only",
                 color=INK2)
        ax = fig.add_axes([0.07, 0.72, 0.86, 0.17]); ax.axis("off")
        names = {"net_revenue": "Net revenue", "orders": "Orders", "aov": "Avg order value",
                 "cancellation_rate": "Cancellation rate", "late_delivery_rate": "Late deliveries"}
        rows = [[names[m], fmt(m, d["tot_cur"][m]), fmt(m, d["tot_pre"][m]),
                 change(m, float(d["tot_cur"][m]), float(d["tot_pre"][m]))] for m in METRICS]
        t = ax.table(cellText=rows, colLabels=["Metric", "This week", "Previous", "Change"], loc="upper left",
                     cellLoc="right", colLoc="right", colWidths=[0.34, 0.22, 0.22, 0.22])
        t.scale(1, 1.6)
        for (r, c), cell in t.get_celld().items():
            cell.set_edgecolor(GRID)
            if c == 0:
                cell.set_text_props(ha="left"); cell._loc = "left"
            if r == 0:
                cell.set_text_props(weight="bold", color=INK2)

        ax2 = fig.add_axes([0.1, 0.43, 0.83, 0.23])
        days = [str(x)[5:10] for x in d["daily"].day]
        vals = [float(v) for v in d["daily"].net_revenue]
        ax2.plot(days, vals, color=BLUE, lw=2, marker="o", ms=4)
        ax2.set_title("Daily net revenue (INR)", loc="left", fontsize=11, color=INK)
        ax2.grid(axis="y", color=GRID, lw=0.8); ax2.set_axisbelow(True)
        for s in ("top", "right", "left"):
            ax2.spines[s].set_visible(False)
        ax2.set_ylim(0, max(vals) * 1.2)
        ax2.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"₹{v / 1000:.0f}K"))
        ax2.annotate(f"₹{vals[-1]:,.0f}", (days[-1], vals[-1]), textcoords="offset points", xytext=(6, 6),
                     ha="left", color=INK)

        ax3 = fig.add_axes([0.07, 0.08, 0.86, 0.28]); ax3.axis("off")
        ax3.set_title("By city", loc="left", fontsize=11)
        rows = []
        for city in sorted(d["cur"].index):
            c, p = d["cur"].loc[city], d["pre"].loc[city]
            rows.append([city, fmt("net_revenue", c.net_revenue), change("net_revenue", float(c.net_revenue), float(p.net_revenue)),
                         fmt("orders", c.orders), fmt("cancellation_rate", c.cancellation_rate),
                         fmt("late_delivery_rate", c.late_delivery_rate)])
        t3 = ax3.table(cellText=rows, colLabels=["City", "Net revenue", "Change", "Orders", "Cancelled", "Late"],
                       loc="upper left", cellLoc="right", colLoc="right")
        t3.scale(1, 1.6)
        for (r, c), cell in t3.get_celld().items():
            cell.set_edgecolor(GRID)
            if r == 0:
                cell.set_text_props(weight="bold", color=INK2)
        fig.text(0.07, 0.03, "Generated from the FoodRun semantic layer. Questions: data-team channel.", color=INK2, fontsize=8)
        pdf.savefig(fig)
        plt.close(fig)
    return out


if __name__ == "__main__":
    print(f"wrote {build()}")
