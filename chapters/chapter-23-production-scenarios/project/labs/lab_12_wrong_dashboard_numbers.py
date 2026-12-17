"""Lab 12 (scenario 12): a stakeholder says yesterday's revenue on the dashboard is wrong. Work the problem
layer by layer (dashboard -> gold -> silver -> bronze -> source) with queries, find the cause, fix it, and
write the incident note. The data hides one real bug; finding it is the exercise."""
import random
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import duckdb  # noqa: E402

from common import title  # noqa: E402

rnd = random.Random(12)
con = duckdb.connect()
rows = []
for d in range(1, 8):
    for i in range(4_000):
        ts_utc = datetime(2026, 3, d) + timedelta(seconds=rnd.uniform(0, 86_400)) - timedelta(hours=5, minutes=30)
        rows.append((d * 100_000 + i, ts_utc, rnd.choice(["Pune", "Delhi", "Mumbai"]), round(rnd.uniform(150, 1500), 2),
                     rnd.choices(["delivered", "cancelled"], [92, 8])[0]))
con.execute("CREATE TABLE source_payments (order_id BIGINT, paid_at_utc TIMESTAMP, city TEXT, amount DOUBLE, status TEXT)")
con.executemany("INSERT INTO source_payments VALUES (?, ?, ?, ?, ?)", rows)
con.execute("CREATE TABLE bronze AS SELECT * FROM source_payments")
con.execute("CREATE TABLE silver AS SELECT * FROM bronze WHERE status = 'delivered'")
# gold was changed on 03-06 by a refactor: business day is now computed with CAST(paid_at_utc AS DATE)
con.execute("""CREATE TABLE gold_daily AS
  SELECT CASE WHEN paid_at_utc >= TIMESTAMP '2026-03-06 00:00:00' - INTERVAL '5 hours 30 minutes'
              THEN CAST(paid_at_utc AS DATE)                                  -- new code (since 03-06): UTC date
              ELSE CAST(paid_at_utc + INTERVAL '5 hours 30 minutes' AS DATE)   -- old code: IST business date
         END AS business_date, city, round(sum(amount), 2) AS revenue, count(*) AS orders
  FROM silver GROUP BY ALL""")

title("1. the complaint: 'Revenue for 03-05 looks ~20% high and 03-07 ~20% low'")
print(con.execute("SELECT business_date, round(sum(revenue)) revenue, sum(orders) orders FROM gold_daily GROUP BY 1 ORDER BY 1").df().to_string(index=False))

title("2. clarify before touching anything")
for q in ["Which metric, which filter, which dashboard? (revenue, all cities, the daily ops dashboard)",
          "Compared with what? (the payment gateway report / finance's spreadsheet / last week)",
          "Since when? (03-05 onward) -> what changed around then? (deploys, source changes, late data)"]:
    print("  -", q)

title("3. walk the layers: same metric, same definition, each layer")
src = con.execute("""SELECT CAST(paid_at_utc + INTERVAL '5 hours 30 minutes' AS DATE) d, round(sum(amount)) FROM source_payments
                     WHERE status = 'delivered' GROUP BY 1 ORDER BY 1""").fetchall()
slv = con.execute("""SELECT CAST(paid_at_utc + INTERVAL '5 hours 30 minutes' AS DATE) d, round(sum(amount)) FROM silver GROUP BY 1 ORDER BY 1""").fetchall()
gld = con.execute("SELECT business_date, round(sum(revenue)) FROM gold_daily GROUP BY 1 ORDER BY 1").fetchall()
print(f"  {'date':12s} {'source':>12s} {'silver':>12s} {'gold':>12s}")
g = dict(gld)
for (d, s), (_, v) in zip(src, slv):
    mark = "   <- differs" if g.get(d) != s else ""
    print(f"  {str(d):12s} {s:>12,.0f} {v:>12,.0f} {g.get(d, 0):>12,.0f}{mark}")
print("  Source and silver agree on every day; gold differs from 03-05 on: the bug is in the silver -> gold step.")

title("4. narrow it down inside gold")
hrs = con.execute("""SELECT hour(paid_at_utc + INTERVAL '5 hours 30 minutes') AS ist_hour, count(*) FROM silver
                     WHERE CAST(paid_at_utc + INTERVAL '5 hours 30 minutes' AS DATE) = DATE '2026-03-06'
                       AND CAST(paid_at_utc AS DATE) = DATE '2026-03-05' GROUP BY 1 ORDER BY 1""").fetchall()
print(f"  03-06 IST orders that gold put on 03-05... by IST hour: {hrs[:6]}")
print("  Only orders between 00:00 and 05:30 IST move: that's a UTC vs IST date. The 03-06 refactor changed")
print("  the business-date expression to CAST(paid_at_utc AS DATE). Code review missed it; no test covered it.")

title("5. fix, backfill the affected days, verify, communicate")
con.execute("""CREATE OR REPLACE TABLE gold_daily AS SELECT CAST(paid_at_utc + INTERVAL '5 hours 30 minutes' AS DATE) AS business_date,
               city, round(sum(amount), 2) AS revenue, count(*) AS orders FROM silver GROUP BY ALL""")
gld = dict(con.execute("SELECT business_date, round(sum(revenue)) FROM gold_daily GROUP BY 1").fetchall())
assert all(gld[d] == s for d, s in src)
print("  gold now matches the source for every day.")
print("""  Incident note (short): 'Revenue 03-06 to 03-07 was misallocated between days (orders 00:00-05:30 IST counted on
  the previous day) after a refactor on 03-06. Totals were right; daily split was wrong. Fixed and restated
  03-05 to 03-07 at 11:20. Prevention: test for the IST business-date rule; reconciliation check source vs gold
  per day, alerting on any difference.'""")
