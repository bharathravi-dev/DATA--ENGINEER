"""Scenario: finance says the warehouse total doesn't match the source system. Reconcile in levels:
counts and sums per day, then row hashes to find missing, extra and changed rows."""
import duckdb
import numpy as np
import pandas as pd

rng = np.random.default_rng(23)
n = 200_000
src = pd.DataFrame({"order_id": np.arange(n), "order_date": pd.Timestamp("2026-12-01") + pd.to_timedelta(rng.integers(0, 7, n), "D"),
                    "status": rng.choice(["delivered", "cancelled"], n, p=[0.93, 0.07]),
                    "amount": rng.uniform(150, 1200, n).round(2)})
tgt = src.copy()
tgt = tgt.drop(index=rng.choice(tgt[tgt.order_date == "2026-12-04"].index, 37, replace=False))   # failed micro-batch
upd = rng.choice(tgt[tgt.status == "cancelled"].index, 12, replace=False)
tgt.loc[upd, "status"] = "delivered"                              # target missed 12 later cancellations
extra = tgt.sample(5, random_state=1)
tgt = pd.concat([tgt, extra])                                                                  # duplicates from a retry
con = duckdb.connect()
con.register("src", src)
con.register("tgt", tgt)

print("== Level 1: totals ==")
print(con.execute("SELECT (SELECT count(*) FROM src), (SELECT count(*) FROM tgt), "
                  "(SELECT round(sum(amount), 2) FROM src), (SELECT round(sum(amount), 2) FROM tgt)").fetchone())
print("\n== Level 2: per day (find where) ==")
for r in con.execute("""SELECT s.d, s.c, t.c, round(t.a - s.a, 2) FROM
    (SELECT order_date d, count(*) c, sum(amount) a FROM src GROUP BY 1) s JOIN
    (SELECT order_date d, count(*) c, sum(amount) a FROM tgt GROUP BY 1) t USING (d) WHERE s.c <> t.c ORDER BY 1""").fetchall():
    print(f"{r[0]:%Y-%m-%d}: source {r[1]:,} target {r[2]:,} amount diff {r[3]:,}")
print("\n== Level 3: row hashes (find which) ==")
h = "md5(concat_ws('|', order_id, order_date, status, amount))"
res = con.execute(f"""WITH s AS (SELECT order_id, {h} hs FROM src), t AS (SELECT order_id, {h} ht, count(*) OVER (PARTITION BY order_id) k FROM tgt)
  SELECT count(*) FILTER (WHERE t.order_id IS NULL) missing, count(*) FILTER (WHERE s.order_id IS NULL) extra,
         count(*) FILTER (WHERE hs <> ht) changed, count(DISTINCT order_id) FILTER (WHERE k > 1) duplicated
  FROM s FULL JOIN t USING (order_id)""").fetchone()
print(f"missing in target: {res[0]}, only in target: {res[1]}, changed: {res[2]}, duplicated ids: {res[3]}")
print("Totals can match while rows differ (12 status changes don't move the amount): always go to level 3.")
