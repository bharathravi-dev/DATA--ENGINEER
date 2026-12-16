"""Scenario: the warehouse bill doubled this month. Find the cause in the query history and fix it."""
import duckdb
import numpy as np
import pandas as pd

rng = np.random.default_rng(23)
rows = []
for day in range(1, 31):
    for _ in range(400):                                                        # normal analyst and pipeline queries
        user, text = [("etl_nightly", "MERGE INTO silver.orders ..."), ("analyst_a", "SELECT ... FROM gold.daily_city_kpis"),
                      ("analyst_b", "SELECT ... FROM gold.restaurant_scorecard"),
                      ("finance_report", "SELECT ... FROM gold.revenue_by_day")][rng.integers(0, 4)]
        rows.append((day, user, text, rng.gamma(2, 3)))
    if day >= 12:                                                               # new dashboard from day 12
        for _ in range(24 * 60):                                                # refreshes every minute, full scan
            rows.append((day, "bi_service", "SELECT * FROM silver.orders WHERE ... (live ops tile)", 9.0 + rng.normal(0, 1)))
q = pd.DataFrame(rows, columns=["day", "user_name", "query_text", "credits_x1000"])
con = duckdb.connect()
con.register("query_history", q)

print("== Daily credits ==")
d = con.execute("SELECT day, round(sum(credits_x1000)/1000, 1) FROM query_history GROUP BY 1 ORDER BY 1").fetchall()
print("day 1-11 avg:", round(np.mean([x[1] for x in d[:11]]), 1), " day 12-30 avg:", round(np.mean([x[1] for x in d[11:]]), 1))
print("\n== Top query patterns by cost since day 12 ==")
for r in con.execute("""SELECT user_name, left(query_text, 52), count(*) runs, round(sum(credits_x1000)/1000, 1) credits
                        FROM query_history WHERE day >= 12 GROUP BY ALL ORDER BY credits DESC LIMIT 3""").fetchall():
    print(f"{r[0]:14s} {r[1]:52s} runs {r[2]:6,}  credits {r[3]:8,}")
before = con.execute("SELECT sum(credits_x1000)/1000 FROM query_history").fetchone()[0]
fixed = con.execute("""SELECT sum(CASE WHEN user_name = 'bi_service' THEN credits_x1000 / 15 / 20 ELSE credits_x1000 END)/1000
                       FROM query_history""").fetchone()[0]
print(f"\nFix: materialise the tile into a small gold table refreshed every 15 min (1/15 of runs) that scans ~1/20"
      f" of the data:\nmonth credits {before:,.0f} -> {fixed:,.0f} ({1 - fixed / before:.0%} lower)")
print("Prevent: resource monitors / budgets with alerts, query tags per dashboard, a weekly top-10 cost review.")
