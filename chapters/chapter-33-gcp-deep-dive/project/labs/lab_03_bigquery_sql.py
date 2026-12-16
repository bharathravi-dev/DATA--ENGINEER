"""Lab 03: BigQuery SQL for nested data, run on DuckDB through sqlglot.

Every query below is BigQuery SQL. common.bq() translates it to DuckDB and runs it.
Checks compare each answer with plain Python over the same JSON.

1. UNNEST an ARRAY<STRUCT> of items: revenue per SKU
2. Keep the nesting: items per order with a correlated UNNEST subquery
3. QUALIFY: dedupe a change feed (latest status per order)
4. MERGE: rerun-safe upsert into a current-state table
5. ARRAY_AGG(STRUCT ...): build nested output (top 3 SKUs per city)
"""
from __future__ import annotations

import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import duckdb  # noqa: E402

from common import bq, bq_df, load_orders, make_data, order_total, write_data  # noqa: E402

CHANGES = """
CREATE OR REPLACE TABLE order_changes AS
SELECT order_id, status, changed_at FROM UNNEST([
  STRUCT(1001 AS order_id, 'placed' AS status, TIMESTAMP '2026-12-01 06:40:00+00' AS changed_at),
  STRUCT(1001 AS order_id, 'delivered' AS status, TIMESTAMP '2026-12-01 07:20:00+00' AS changed_at),
  STRUCT(1001 AS order_id, 'delivered' AS status, TIMESTAMP '2026-12-01 07:20:00+00' AS changed_at),
  STRUCT(1002 AS order_id, 'placed' AS status, TIMESTAMP '2026-12-01 07:00:00+00' AS changed_at),
  STRUCT(1002 AS order_id, 'refunded' AS status, TIMESTAMP '2026-12-02 09:00:00+00' AS changed_at),
  STRUCT(1003 AS order_id, 'placed' AS status, TIMESTAMP '2026-12-01 08:00:00+00' AS changed_at)
])"""

LATEST = """
SELECT order_id, status, changed_at
FROM order_changes
WHERE TRUE
QUALIFY ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY changed_at DESC) = 1"""

MERGE = """
MERGE order_status AS t
USING (SELECT order_id, status, changed_at FROM order_changes WHERE TRUE
       QUALIFY ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY changed_at DESC) = 1) AS s
ON t.order_id = s.order_id
WHEN MATCHED AND s.changed_at > t.changed_at THEN UPDATE SET status = s.status, changed_at = s.changed_at
WHEN NOT MATCHED THEN INSERT (order_id, status, changed_at) VALUES (s.order_id, s.status, s.changed_at)"""


def main() -> dict:
    orders = make_data()
    write_data(orders)
    con = duckdb.connect()
    con.execute("SET TimeZone = 'UTC'")
    load_orders(con)
    res = {}

    print("1) revenue per SKU (UNNEST)")
    sql = """SELECT i.sku, SUM(i.qty) AS units, ROUND(SUM(i.qty * i.price), 2) AS revenue
             FROM orders AS o, UNNEST(o.items) AS i
             WHERE o.status = 'delivered'
             GROUP BY i.sku ORDER BY revenue DESC"""
    print("   duckdb translation of the FROM clause:", bq_sql_from(sql))
    df = bq_df(con, sql)
    print(df.head(4).to_string(index=False))
    py = defaultdict(float)
    for o in orders:
        if o["status"] == "delivered":
            for i in o["items"]:
                py[i["sku"]] += i["qty"] * i["price"]
    ok1 = all(abs(py[r.sku] - r.revenue) < 0.01 for r in df.itertuples())
    print(f"   matches Python: {ok1}")
    res["sku_total"] = round(float(df.revenue.sum()), 2)

    print("\n2) keep nesting: order totals with a correlated UNNEST subquery")
    sql = """SELECT order_id, ARRAY_LENGTH(items) AS n_items,
                    (SELECT ROUND(SUM(i.qty * i.price), 2) FROM UNNEST(items) AS i) AS total
             FROM orders ORDER BY order_id LIMIT 3"""
    df = bq_df(con, sql)
    print(df.to_string(index=False))
    ok2 = all(abs(order_total(orders[k]) - df.total[k]) < 0.01 for k in range(3))
    print(f"   matches Python: {ok2}")

    print("\n3) QUALIFY: latest status per order from a change feed with a duplicate")
    bq(con, CHANGES)
    df = bq_df(con, LATEST + " ORDER BY order_id")
    print(df.to_string(index=False))
    ok3 = df.status.tolist() == ["delivered", "refunded", "placed"]

    print("\n4) MERGE into a current-state table, run twice")
    bq(con, "CREATE OR REPLACE TABLE order_status (order_id INT64, status STRING, changed_at TIMESTAMP)")
    counts = []
    for run in (1, 2):
        before = bq(con, "SELECT COUNT(*), COUNTIF(status = 'placed') FROM order_status")[0]
        bq(con, MERGE)
        after = bq(con, "SELECT COUNT(*), COUNTIF(status = 'placed') FROM order_status")[0]
        counts.append(after)
        print(f"   run {run}: rows {before[0]} -> {after[0]}")
    ok4 = counts[0] == counts[1] == (3, 1)

    print("\n5) ARRAY_AGG(STRUCT): top 3 SKUs per city as a nested column")
    sql = """WITH s AS (
               SELECT o.city, i.sku, SUM(i.qty) AS units
               FROM orders AS o, UNNEST(o.items) AS i GROUP BY o.city, i.sku
               QUALIFY ROW_NUMBER() OVER (PARTITION BY o.city ORDER BY SUM(i.qty) DESC, i.sku) <= 3)
             SELECT city, ARRAY_AGG(STRUCT(sku, units) ORDER BY units DESC, sku) AS top_skus
             FROM s GROUP BY city ORDER BY city"""
    # BigQuery also allows ARRAY_AGG(... ORDER BY units DESC LIMIT 3); DuckDB doesn't, so QUALIFY does the top-3.
    rows = bq(con, sql)
    for city, top in rows:
        print(f"   {city:10s} " + ", ".join(f"{t['sku']} ({t['units']})" for t in top))
    pyc = defaultdict(Counter)
    for o in orders:
        for i in o["items"]:
            pyc[o["city"]][i["sku"]] += i["qty"]
    ok5 = all([t["sku"] for t in top] == [s for s, _ in sorted(pyc[c].items(), key=lambda kv: (-kv[1], kv[0]))[:3]]
              for c, top in rows)

    oks = [ok1, ok2, ok3, ok4, ok5]
    print(f"\nchecks passed: {sum(oks)} of {len(oks)}")
    res.update(oks=oks)
    return res


def bq_sql_from(sql: str) -> str:
    from common import to_duckdb
    t = to_duckdb(sql)[0]
    return t[t.index("FROM"):t.index("WHERE")].strip()


if __name__ == "__main__":
    main()
