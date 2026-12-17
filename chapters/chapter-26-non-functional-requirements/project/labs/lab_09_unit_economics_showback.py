"""Lab 09 (lesson 11): FinOps part 1: tagging, showback, chargeback and unit economics.

A synthetic 60-day cloud billing export (⚠️ illustrative costs) for FoodRun's data platform, queried with DuckDB:
1. How much spend has no owner (untagged)?
2. Showback by team, with shared platform costs allocated by usage (chargeback-ready).
3. Unit economics: cost per 1,000 orders, per TB processed, per dashboard query, and the trend.
4. Budget guardrail: forecast month-end spend and alert early.
"""
import random
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import duckdb
import pandas as pd
from common import title

rnd = random.Random(9)
RES = [  # resource, service, team tag, pipeline tag, base daily cost
    ("dbx-jobs-orders", "databricks_jobs", "orders", "orders_silver", 180),
    ("dbx-jobs-payouts", "databricks_jobs", "finance", "payouts", 90),
    ("dbx-stream-cityops", "databricks_jobs", "ops", "city_ops_stream", 240),
    ("dbx-sql-warehouse", "databricks_sql", "analytics", "bi", 160),
    ("kafka-cluster", "msk", "platform", "shared", 210),
    ("lake-storage", "s3", "platform", "shared", 120),
    ("ml-gpu-adhoc", "ec2", None, None, 70),                      # nobody tagged it
    ("old-hive-cluster", "emr", None, None, 95),                  # forgotten after the migration
]
start = date(2026, 1, 1)
bill, volume = [], []
for i in range(60):
    d = start + timedelta(days=i)
    growth = 1 + i * 0.004
    orders = int(1_000_000 * growth * rnd.uniform(0.95, 1.05))
    tb = orders / 1_000_000 * 2.6 * rnd.uniform(0.9, 1.1)
    queries = int(9_000 * rnd.uniform(0.9, 1.1))
    volume.append(dict(day=d, orders=orders, tb_processed=tb, dashboard_queries=queries))
    for name, svc, team, pipe, base in RES:
        cost = base * rnd.uniform(0.9, 1.1)
        if name == "dbx-stream-cityops" and i >= 40:
            cost *= 1.8                                           # someone set the trigger to 1 s on day 40
        if name in ("dbx-jobs-orders", "lake-storage"):
            cost *= growth
        bill.append(dict(day=d, resource=name, service=svc, team=team, pipeline=pipe, cost=round(cost, 2)))
con = duckdb.connect()
con.register("bill", pd.DataFrame(bill))
con.register("volume", pd.DataFrame(volume))

title("1. Untagged spend")
tot, untagged = con.execute("SELECT SUM(cost), SUM(cost) FILTER (WHERE team IS NULL) FROM bill").fetchone()
print(f"  total {tot:,.0f}; untagged {untagged:,.0f} ({untagged / tot:.1%})")
for r in con.execute("SELECT resource, service, ROUND(SUM(cost)) FROM bill WHERE team IS NULL GROUP BY ALL ORDER BY 3 DESC").fetchall():
    print(f"   {r[0]:<18} {r[1]:<6} {r[2]:>8,.0f}")
print("  Untagged = unowned = nobody turns it off. Enforce tags at creation (policy, lab 10), not by asking.")

title("2. Showback by team, shared platform cost allocated by compute usage")
rows = con.execute("""
WITH direct AS (SELECT team, SUM(cost) AS direct FROM bill WHERE team NOT IN ('platform') AND team IS NOT NULL GROUP BY team),
     shared AS (SELECT SUM(cost) AS s FROM bill WHERE team = 'platform')
SELECT team, ROUND(direct), ROUND(direct / SUM(direct) OVER () * (SELECT s FROM shared)) AS shared_alloc,
       ROUND(direct + direct / SUM(direct) OVER () * (SELECT s FROM shared)) AS total
FROM direct ORDER BY total DESC""").fetchall()
print(f"  {'team':<10} {'direct':>9} {'+ shared':>9} {'= total':>9}")
for t, dcost, s, total in rows:
    print(f"  {t:<10} {dcost:>9,.0f} {s:>9,.0f} {total:>9,.0f}")
print("  Showback = show teams this. Chargeback = actually bill their budget. Start with showback;")
print("  allocation rules (by usage, by headcount, by data volume) are a negotiation, write them down.")

title("3. Unit economics")
per_day = con.execute("""SELECT v.day, v.orders, v.tb_processed, v.dashboard_queries, SUM(b.cost) AS cost
    FROM bill b JOIN volume v USING (day) GROUP BY ALL ORDER BY v.day""").df()
for period, sel in [("days 1-30", per_day.iloc[:30]), ("days 31-60", per_day.iloc[30:])]:
    c = sel["cost"].sum()
    print(f"  {period}: per 1k orders {c / (sel['orders'].sum() / 1000):.3f}  per TB {c / sel['tb_processed'].sum():,.0f}"
          f"  per dashboard query {c / sel['dashboard_queries'].sum():.3f}")
stream = con.execute("""SELECT day >= DATE '2026-02-10' AS after, ROUND(AVG(cost)) FROM bill
    WHERE resource = 'dbx-stream-cityops' GROUP BY 1 ORDER BY 1""").fetchall()
print(f"  city_ops_stream daily cost: {stream[0][1]:,.0f} before day 40 -> {stream[1][1]:,.0f} after; orders didn't 1.8x")
print("  Total cost rising with volume is fine. Cost PER ORDER rising is a signal: here a trigger interval change.")

title("4. Budget guardrail: forecast and alert")
BUDGET = 35_000   # monthly
feb = per_day[per_day["day"] >= pd.Timestamp("2026-02-01")]
for upto in [7, 14, 21]:
    spent = feb.iloc[:upto]["cost"].sum()
    forecast = spent / upto * 28
    flag = "ALERT: forecast over budget" if forecast > BUDGET else "ok"
    print(f"  Feb day {upto:>2}: spent {spent:>8,.0f}, forecast {forecast:>8,.0f} vs budget {BUDGET:,}  {flag}")
print("  The forecast alert on day 14 leaves two weeks to act; an 'over budget' alert on day 27 leaves none.")
