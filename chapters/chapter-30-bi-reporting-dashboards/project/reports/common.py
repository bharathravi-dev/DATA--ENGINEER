"""Shared report data: last full week by city, from the semantic layer."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "metrics"), str(ROOT / "gold"), str(ROOT / "dashboard")]
from build_dashboard import last_full_weeks  # noqa: E402
from build_gold import connect  # noqa: E402
from semantic import Layer  # noqa: E402

METRICS = ["net_revenue", "orders", "aov", "cancellation_rate", "late_delivery_rate"]


def weekly_report_data():
    con = connect()
    layer = Layer()
    wk, prev = last_full_weeks(con)
    by_city = layer.query(METRICS, by=["week", "city"], con=con)
    by_city["week"] = by_city.week.astype(str)
    cur = by_city[by_city.week == str(wk)].drop(columns="week").set_index("city")
    pre = by_city[by_city.week == str(prev)].drop(columns="week").set_index("city")
    total = layer.query(METRICS, by=["week"], con=con)
    total["week"] = total.week.astype(str)
    tot_cur = total[total.week == str(wk)].iloc[0]
    tot_pre = total[total.week == str(prev)].iloc[0]
    daily = layer.query(["net_revenue", "orders"], by=["day"], con=con)
    daily = daily[(daily.day.astype(str) >= str(wk)) & (daily.day.astype(str) < str(wk + (wk - prev)))]
    return {"week": wk, "prev": prev, "cur": cur, "pre": pre, "tot_cur": tot_cur, "tot_pre": tot_pre, "daily": daily}
