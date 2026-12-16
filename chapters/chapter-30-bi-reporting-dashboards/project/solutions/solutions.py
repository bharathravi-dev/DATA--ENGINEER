"""Code-checked solutions for exercises 1-9 (see ../../15-solutions.md).

Each answer is computed one way and checked against a second, independent way
(pandas on gold tables, or the semantic layer). Exercise 10 is a written design.
Run: python solutions/solutions.py
"""
from __future__ import annotations

import sys
import tempfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "metrics"), str(ROOT / "gold"), str(ROOT / "dashboard")]

import pandas as pd  # noqa: E402
import yaml  # noqa: E402
from openpyxl import Workbook, load_workbook  # noqa: E402

from build_gold import connect  # noqa: E402
from semantic import Layer  # noqa: E402

con = connect(read_only=True) if "read_only" in connect.__code__.co_varnames else connect()
layer = Layer()
RESULTS: list[tuple[int, str, bool]] = []


def check(n: int, title: str, ok: bool, show=None) -> None:
    RESULTS.append((n, title, bool(ok)))
    print(f"\n=== Exercise {n}: {title}  [{'OK' if ok else 'MISMATCH'}]")
    if show is not None:
        print(show.to_string(index=False) if isinstance(show, pd.DataFrame) else show)


def orders_df() -> pd.DataFrame:
    return con.execute("""SELECT o.*, d.date, d.week_start, r.city, r.cuisine
                          FROM fct_orders o JOIN dim_date d USING (date_key)
                          JOIN dim_restaurant r USING (restaurant_key)""").df()


O = orders_df()
DLV = O[O.status == "delivered"]

# 1. November AOV by city: right (ratio of sums) vs wrong (average of daily AOVs)
right = con.execute("""
SELECT r.city, ROUND(SUM(amount) / COUNT(*), 2) AS aov_right
FROM fct_orders o JOIN dim_date d USING (date_key) JOIN dim_restaurant r USING (restaurant_key)
WHERE status = 'delivered' AND d.month = 11 GROUP BY 1 ORDER BY 1""").df()
wrong = con.execute("""
WITH daily AS (
  SELECT r.city, d.date, SUM(amount) / COUNT(*) AS aov
  FROM fct_orders o JOIN dim_date d USING (date_key) JOIN dim_restaurant r USING (restaurant_key)
  WHERE status = 'delivered' AND d.month = 11 GROUP BY 1, 2)
SELECT city, ROUND(AVG(aov), 2) AS aov_avg_of_days FROM daily GROUP BY 1 ORDER BY 1""").df()
sem = layer.query(["aov"], by=["month", "city"], con=con)
sem = sem[pd.to_datetime(sem.month) == "2026-11-01"].sort_values("city")
both = right.merge(wrong, on="city")
check(1, "November AOV by city, ratio after aggregation",
      (both.aov_right.values - sem.aov.round(2).values).__abs__().max() < 0.01, both)

# 2. Week-over-week net revenue change by city, week of 2026-11-02
wow = con.execute("""
WITH w AS (
  SELECT r.city, d.week_start, SUM(amount) AS rev
  FROM fct_orders o JOIN dim_date d USING (date_key) JOIN dim_restaurant r USING (restaurant_key)
  WHERE status = 'delivered' AND d.week_start IN (DATE '2026-10-26', DATE '2026-11-02') GROUP BY 1, 2)
SELECT city,
       ROUND(SUM(rev) FILTER (WHERE week_start = DATE '2026-11-02'), 2) AS this_week,
       ROUND(SUM(rev) FILTER (WHERE week_start = DATE '2026-10-26'), 2) AS last_week,
       ROUND(100 * (this_week / last_week - 1), 1) AS wow_pct
FROM w GROUP BY 1 ORDER BY wow_pct""").df()
p = DLV[DLV.week_start.isin(pd.to_datetime(["2026-10-26", "2026-11-02"]))]
pv = p.pivot_table(index="city", columns="week_start", values="amount", aggfunc="sum")
pv.columns = ["last_week", "this_week"]
pv = pv.reindex(wow.city)
check(2, "WoW net revenue by city", (pv.this_week.round(2).values == wow.this_week.values).all()
      and (pv.last_week.round(2).values == wow.last_week.values).all(), wow)

# 3. Weekly x cuisine rollup with additive columns; parity vs the fact table
con.execute("""CREATE OR REPLACE TEMP TABLE agg_weekly_cuisine AS
SELECT d.week_start, r.cuisine,
       SUM(amount) FILTER (WHERE status = 'delivered') AS net_revenue,
       COUNT(*) FILTER (WHERE status = 'delivered') AS delivered_orders,
       COUNT(*) AS all_orders,
       COUNT(*) FILTER (WHERE status = 'cancelled') AS cancelled_orders
FROM fct_orders o JOIN dim_date d USING (date_key) JOIN dim_restaurant r USING (restaurant_key)
GROUP BY 1, 2""")
from_rollup = con.execute("""SELECT cuisine, ROUND(SUM(net_revenue) / SUM(delivered_orders), 2) AS aov,
       ROUND(SUM(cancelled_orders) / SUM(all_orders), 4) AS cancellation_rate
FROM agg_weekly_cuisine GROUP BY 1 ORDER BY 1""").df()
from_fact = layer.query(["aov", "cancellation_rate"], by=["cuisine"], con=con).sort_values("cuisine")
ok3 = ((from_rollup.aov.values - from_fact.aov.round(2).values).__abs__().max() < 0.01
       and (from_rollup.cancellation_rate.values - from_fact.cancellation_rate.round(4).values).__abs__().max() < 1e-4)
check(3, "Weekly x cuisine rollup re-aggregates to the same AOV and cancellation rate", ok3, from_rollup)

# 4. Fan-out: joining orders to sessions on user double-counts revenue
fanned = con.execute("""SELECT ROUND(SUM(o.amount), 2) FROM fct_orders o
  JOIN fct_sessions s USING (user_key) WHERE o.status = 'delivered'""").fetchone()[0]
fixed = con.execute("""
WITH o AS (SELECT user_key, SUM(amount) rev FROM fct_orders WHERE status = 'delivered' GROUP BY 1),
     s AS (SELECT user_key, COUNT(*) sessions FROM fct_sessions GROUP BY 1)
SELECT ROUND(SUM(o.rev), 2), SUM(s.sessions) FROM o LEFT JOIN s USING (user_key)""").fetchone()
truth = round(float(DLV.amount.sum()), 2)
check(4, "Fan-out: aggregate each fact to the join key first", abs(float(fixed[0]) - truth) < 0.01 and float(fanned) > truth,
      f"fanned-out revenue {fanned:,.2f}  vs  correct {fixed[0]:,.2f} (pandas {truth:,.2f})")

# 5. Freshness check
def is_fresh(now: datetime, max_lag_hours: float) -> tuple[bool, float]:
    ts = con.execute("SELECT max(order_ts) FROM fct_orders").fetchone()[0]
    lag = (now - ts).total_seconds() / 3600
    return lag <= max_lag_hours, round(lag, 1)

a = is_fresh(datetime(2026, 11, 15, 0, 5), 26)
b = is_fresh(datetime(2026, 11, 17, 9, 0), 26)
check(5, "Freshness: fresh on Nov 15, stale on Nov 17", a[0] and not b[0],
      f"Nov 15 00:05 -> fresh={a[0]} lag={a[1]} h;  Nov 17 09:00 -> fresh={b[0]} lag={b[1]} h")

# 6. RLS: a west manager role, deny by default, never widen
import rls  # noqa: E402

rls.ACCESS["west.manager@foodrun.example"] = ["Pune"]
f1 = rls.apply_rls("west.manager@foodrun.example", {"city": ["Pune", "Bengaluru"]})
f2 = rls.apply_rls("west.manager@foodrun.example", None)
f3 = rls.apply_rls("west.manager@foodrun.example", {"city": "Chennai"})
rev = layer.query(["net_revenue"], by=["city"], filters=f2, con=con)
check(6, "RLS for a west manager", f1["city"] == ["Pune"] and f2["city"] == ["Pune"]
      and f3["city"] == ["__no_access__"] and rev.city.tolist() == ["Pune"],
      f"asked [Pune, Bengaluru] -> {f1['city']}; asked nothing -> {f2['city']}; asked Chennai -> {f3['city']}")

# 7. Add refunded_orders and refund_rate to the semantic layer (without editing metrics.yml)
spec = yaml.safe_load((ROOT / "metrics" / "metrics.yml").read_text())
spec["metrics"]["refunded_orders"] = {"description": "Orders refunded after delivery.", "entity": "orders",
                                      "agg": "count", "filter": "status = 'refunded'"}
spec["metrics"]["refund_rate"] = {"description": "Refunded / all orders.", "entity": "orders",
                                  "ratio": ["refunded_orders", "all_orders"]}
with tempfile.NamedTemporaryFile("w", suffix=".yml", delete=False) as fh:
    yaml.safe_dump(spec, fh)
l2 = Layer(Path(fh.name))
rr = l2.query(["refunded_orders", "all_orders", "refund_rate"], by=["city"], con=con).sort_values("city")
pd_rr = O.groupby("city").status.apply(lambda s: (s == "refunded").mean()).reindex(rr.city)
check(7, "refund_rate metric matches pandas", (rr.refund_rate.values - pd_rr.round(4).values).__abs__().max() < 1e-9,
      rr.assign(refund_rate=rr.refund_rate.round(4)))
print("compiled SQL:\n" + l2.compile(["refund_rate"], by=["city"]))

# 8. Anomaly flag: daily net revenue more than 3 sigma from the trailing 28-day mean
daily = con.execute("""
WITH d AS (SELECT dd.date, COALESCE(SUM(amount) FILTER (WHERE status = 'delivered'), 0) AS rev
           FROM dim_date dd LEFT JOIN fct_orders o USING (date_key)
           WHERE dd.date <= DATE '2026-11-14' GROUP BY 1)
SELECT date, rev,
       AVG(rev) OVER w AS mean28, STDDEV_SAMP(rev) OVER w AS sd28
FROM d WINDOW w AS (ORDER BY date ROWS BETWEEN 28 PRECEDING AND 1 PRECEDING) ORDER BY date""").df()
daily["z"] = (daily.rev - daily.mean28) / daily.sd28
s = daily.set_index("date").rev
pmean = s.shift(1).rolling(28, min_periods=1).mean()
psd = s.shift(1).rolling(28, min_periods=2).std()
pz = ((s - pmean) / psd).values
same8 = pd.Series(daily.z.values).round(6).equals(pd.Series(pz).round(6))
flags = daily[daily.z.abs() > 3][["date", "rev", "mean28", "z"]].round(2)
check(8, "3-sigma daily revenue anomalies (window SQL == pandas rolling)", same8,
      flags if len(flags) else "no anomalies flagged")

# 9. Excel summary with live formulas, read back to prove they are formulas
wb = Workbook(); ws = wb.active; ws.title = "Summary"
ws.append(["Metric", "This week", "Last week", "Change"])
tot = wow[["this_week", "last_week"]].sum()
ws.append(["Net revenue", float(tot.this_week), float(tot.last_week), "=B2/C2-1"])
ws["D2"].number_format = "0.0%"
out = Path(tempfile.gettempdir()) / "ex9_summary.xlsx"
wb.save(out)
back = load_workbook(out)["Summary"]
check(9, "Excel change cell is a formula, not a pasted value",
      back["D2"].value == "=B2/C2-1" and back["D2"].number_format == "0.0%",
      f"D2 = {back['D2'].value!r}, format {back['D2'].number_format}, "
      f"value Excel will show = {float(tot.this_week) / float(tot.last_week) - 1:.1%}")

print("\nSummary:", sum(ok for *_, ok in RESULTS), "of", len(RESULTS), "exercises check out")
sys.exit(0 if all(ok for *_, ok in RESULTS) else 1)
