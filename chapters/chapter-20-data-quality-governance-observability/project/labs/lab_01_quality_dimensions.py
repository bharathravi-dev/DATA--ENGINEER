"""Lab 01: measure the data quality dimensions on FoodRun orders with plain SQL, as a daily scorecard."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import con, title  # noqa: E402

c = con()

title("1. one query, five dimensions, last 7 days")
scorecard = c.sql("""
WITH o AS (SELECT * FROM orders WHERE order_date >= DATE '2026-03-01'),
per_day AS (
  SELECT order_date,
         count(*)                                                        AS rows,
         -- completeness: required fields present
         avg((o.city IS NOT NULL)::INT)                                  AS completeness,
         -- validity (the measurable part of accuracy): values in allowed ranges / sets
         avg((o.amount > 0 AND o.status IN ('delivered','cancelled','refunded'))::INT) AS validity,
         -- consistency: agrees with other data and with itself
         avg((c.customer_id IS NOT NULL AND (delivered_at IS NULL OR delivered_at >= ordered_at))::INT) AS consistency,
         -- uniqueness: one row per order_id
         count(DISTINCT order_id) / count(*)                             AS uniqueness
  FROM o LEFT JOIN (SELECT customer_id FROM customers) c USING (customer_id)
  GROUP BY order_date)
SELECT p.order_date, p.rows, round(completeness*100,2) AS "complete%", round(validity*100,2) AS "valid%",
       round(consistency*100,2) AS "consistent%", round(uniqueness*100,2) AS "unique%",
       strftime(a.landed_at, '%H:%M') AS landed,
       -- timeliness: landed by the 06:00 SLA the next morning
       CASE WHEN a.landed_at <= p.order_date + INTERVAL 1 DAY + INTERVAL 6 HOUR THEN 'on time' ELSE 'LATE' END AS timeliness
FROM per_day p JOIN arrivals a USING (order_date)
ORDER BY p.order_date
""")
print(scorecard.df().to_string(index=False))

title("2. thresholds turn numbers into pass/fail")
rules = {"complete%": 99.0, "valid%": 99.5, "consistent%": 99.0, "unique%": 100.0}
for row in scorecard.df().itertuples(index=False):
    fails = [f"{k}={v}" for k, v in zip(scorecard.columns[2:6], row[2:6]) if v < rules[k]]
    if row[-1] == "LATE":
        fails.append(f"timeliness=landed {row[-2]}")
    print(f"  {str(row[0])[:10]}  {'OK  ' if not fails else 'FAIL'}  {', '.join(fails)}")

print("  2026-03-06 'fails' consistency with 5 bad rows out of 490: a percentage threshold on a small day is noisy.")
print("  Real suites combine a rate with a minimum count, or use warn and fail levels (lab 03).")

title("3. what the failures are: drill down")
print("  2026-03-03 negative amounts:", c.sql("SELECT count(*) FROM orders WHERE order_date='2026-03-03' AND amount<=0").fetchone()[0])
print("  2026-03-04 duplicated order_ids:", c.sql(
    "SELECT count(*) FROM (SELECT order_id FROM orders WHERE order_date='2026-03-04' GROUP BY 1 HAVING count(*)>1)").fetchone()[0])
print("  orphan customer_ids (all days):", c.sql(
    "SELECT count(*) FROM orders o ANTI JOIN customers c USING (customer_id)").fetchone()[0])
print("  delivered before ordered (all days):", c.sql(
    "SELECT count(*) FROM orders WHERE delivered_at < ordered_at").fetchone()[0])

title("4. completeness at the record level: reconcile with the source's control totals")
rec = c.sql("""SELECT a.order_date, a.rows AS source_rows, count(o.order_id) AS lake_rows
               FROM arrivals a LEFT JOIN orders o USING (order_date) WHERE a.order_date >= '2026-03-01'
               GROUP BY ALL ORDER BY 1""").fetchall()
for d, s, lk in rec:
    print(f"  {d}  source {s:5d}  lake {lk:5d}  {'match' if s == lk else 'MISMATCH'}")
print("  Every file arrived whole. Note 2026-03-06: 490 rows matches the source, so the drop happened upstream,")
print("  and no row-level check catches it. Only a volume monitor compared with history does (lab 08).")
