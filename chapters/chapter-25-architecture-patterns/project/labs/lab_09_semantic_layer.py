"""Lab 09 (lesson 09): three teams, three 'revenue' numbers, one semantic layer.

1. Finance, marketing and ops each wrote their own revenue SQL. They disagree.
2. The semantic layer (semantic.py + semantic/metrics.yaml) compiles one definition to SQL.
3. New dimensions (cuisine) come from joins defined once.
4. Ratio metrics: average of averages vs ratio of totals.
"""
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import duckdb
import pandas as pd
import semantic
from common import order_events, restaurants, title, true_net_revenue

events = order_events(30_000, seed=91, days=1)
con = duckdb.connect()
con.register("ev", pd.DataFrame(events))
con.execute("CREATE TABLE order_events AS SELECT * FROM ev")
con.register("rs", pd.DataFrame(restaurants(), columns=["restaurant_id", "name", "city", "cuisine"]))
con.execute("CREATE TABLE restaurants AS SELECT * FROM rs")
DAY = date(2026, 3, 1)

title("1. Three teams, three numbers")
team_sql = {
    "marketing (GMV: every order placed)":
        "SELECT SUM(amount) FROM order_events WHERE type = 'placed' AND CAST(event_time AS DATE) = ?",
    "ops (delivered, incl. QA restaurants)":
        "SELECT SUM(amount) FROM order_events WHERE type = 'delivered' AND CAST(event_time AS DATE) = ?",
    "finance (delivered - refunds, excl. QA)":
        """SELECT SUM(CASE type WHEN 'delivered' THEN amount WHEN 'refunded' THEN -amount END)
           FROM order_events WHERE restaurant_id NOT IN (1, 2) AND CAST(event_time AS DATE) = ?""",
}
for team, sql in team_sql.items():
    print(f"  {team:<42} {con.execute(sql, [DAY]).fetchone()[0]:>16,.2f}")
print("  Same word, three numbers: the CEO sees two of them in one meeting and trusts neither.")

title("2. One definition, compiled")
sql = semantic.compile_query(["net_revenue", "delivered_orders", "average_order_value"], ["city"],
                             where=f"day = DATE '{DAY}'")
print("  " + sql.replace("\n", "\n  "))
rows = con.execute(sql).fetchall()
for r in rows:
    print(f"  {r[0]:<10} net {r[1]:>13,.2f}   orders {r[2]:>5}   AOV {r[3]:>7,.2f}")
truth = true_net_revenue(events, DAY)
assert {r[0]: r[1] for r in rows} == truth
print(f"  total net revenue {sum(r[1] for r in rows):,.2f} = the finance definition, now the ONLY definition")
print("  Marketing's number isn't wrong, it's a different metric: add it as 'gmv', with its own name.")

title("3. A new dimension without new SQL")
sql = semantic.compile_query(["net_revenue"], ["cuisine"], where="city = 'Pune'")
for c, v in con.execute(sql).fetchall():
    print(f"  Pune / {c:<13} {v:>12,.2f}")
try:
    semantic.compile_query(["revenue"], ["city"])
except KeyError as e:
    print(f"  asking for an undefined metric fails loudly: {e}")

title("4. Ratio metrics: never average the averages")
per_city = con.execute(semantic.compile_query(["average_order_value", "delivered_orders"], ["city"])).fetchall()
avg_of_avgs = sum(r[1] for r in per_city) / len(per_city)
overall = con.execute(semantic.compile_query(["average_order_value"], [])).fetchone()[0]
print(f"  average of the per-city AOVs: {avg_of_avgs:,.2f}")
print(f"  AOV from totals (correct):    {overall:,.2f}")
print("  They differ because cities have different order counts (small here because the made-up cities are")
print("  similar; with real, skewed cities the gap is much bigger). The semantic layer stores the ratio as")
print("  sum/sum, so any rollup (city -> country) stays right.")
