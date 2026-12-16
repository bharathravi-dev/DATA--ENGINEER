"""Lab 04: what a BigQuery query costs, computed the way BigQuery bills it.

On-demand BigQuery bills **bytes processed**: the logical size of every column a
query reads, in every partition it can't prune. Logical sizes (BigQuery docs):
INT64/FLOAT64/TIMESTAMP/DATE = 8 bytes, BOOL = 1, STRING = 2 + UTF-8 bytes.
Compression and LIMIT don't change the bill; fewer columns, partitions and
(clustered) blocks do.

The lab builds a 3,000,000-row FoodRun orders table for 2026 (one partition per
day, clustered by city) in DuckDB, measures each column's logical bytes per
partition, and prices five queries. Then it compares on-demand with editions.
"""
from __future__ import annotations

import math

import duckdb

ON_DEMAND_PER_TIB = 6.25          # USD, US multi-region list price, first 1 TiB/month free
SLOT_HOUR = {"Standard": 0.04, "Enterprise": 0.06, "Enterprise Plus": 0.10}   # pay as you go, USD
TIB = 1024 ** 4
BLOCK_ROWS = 2_000                # rows per storage block inside a partition (for cluster pruning)


def build(con):
    con.execute("""
    CREATE OR REPLACE TABLE orders AS
    SELECT i AS order_id, (hash(i) % 500000)::BIGINT AS customer_id,
           ['Bengaluru','Chennai','Hyderabad','Pune'][1 + (hash(i * 7) % 4)::INT] AS city,
           ['android','ios','web'][1 + (hash(i * 3) % 3)::INT] AS platform,
           CASE WHEN hash(i * 11) % 100 < 93 THEN 'delivered' ELSE 'cancelled' END AS status,
           DATE '2026-01-01' + (i % 365)::INT AS order_date,
           TIMESTAMP '2026-01-01' + to_seconds((i % 365) * 86400 + (hash(i) % 86400)::BIGINT) AS placed_at,
           round(80 + (hash(i * 13) % 90000) / 100.0, 2) AS amount,
           'delivery note: ' || repeat('x', (hash(i * 17) % 120)::INT) AS notes
    FROM range(3000000) t(i)""")
    # logical bytes per column per partition, BigQuery rules
    con.execute("""
    CREATE OR REPLACE TABLE col_bytes AS
    SELECT order_date,
           count(*) * 8 AS order_id, count(*) * 8 AS customer_id,
           sum(2 + strlen(city)) AS city, sum(2 + strlen(platform)) AS platform,
           sum(2 + strlen(status)) AS status, count(*) * 8 AS order_date_b,
           count(*) * 8 AS placed_at, count(*) * 8 AS amount, sum(2 + strlen(notes)) AS notes,
           count(*) AS n_rows, count(*) FILTER (WHERE city = 'Pune') AS pune_rows
    FROM orders GROUP BY order_date""")


def bytes_for(con, cols: list[str], days: int | None = None, city: str | None = None) -> int:
    where = f"WHERE order_date > DATE '2026-12-31' - {days}" if days else ""
    rows = con.execute(f"SELECT {', '.join(cols)}, n_rows, pune_rows FROM col_bytes {where}").fetchall()
    total = 0
    for r in rows:
        part_bytes, n, pune = sum(r[:-2]), r[-2], r[-1]
        if city:   # clustered by city: blocks hold one city each (sorted), read only matching blocks
            blocks_total = math.ceil(n / BLOCK_ROWS)
            blocks_read = math.ceil(pune / BLOCK_ROWS)
            part_bytes = part_bytes * blocks_read / blocks_total
        total += part_bytes
    return int(total)


def money(b: int, scale: int = 1) -> str:
    return f"${b * scale / TIB * ON_DEMAND_PER_TIB:,.2f}"


def main() -> dict:
    con = duckdb.connect()
    build(con)
    all_cols = ["order_id", "customer_id", "city", "platform", "status", "order_date_b", "placed_at", "amount", "notes"]
    q = [
        ("SELECT * FROM orders", all_cols, None, None),
        ("SELECT * FROM orders LIMIT 10", all_cols, None, None),
        ("SELECT city, SUM(amount) FROM orders GROUP BY city", ["city", "amount"], None, None),
        ("... WHERE order_date >= '2026-12-25'  (partition filter)", ["city", "amount", "order_date_b"], 7, None),
        ("... and city = 'Pune'  (cluster filter)", ["city", "amount", "order_date_b"], 7, "Pune"),
    ]
    scale = 10_000        # the same table at 30 billion rows
    print("table: 3,000,000 rows, 365 daily partitions, clustered by city\n")
    print(f"{'query':58s} {'bytes billed':>14s} {'cost':>8s} {'at 30B rows':>12s}")
    res = []
    for text, cols, days, city in q:
        b = bytes_for(con, cols, days, city)
        res.append(b)
        print(f"{text:58s} {b:14,d} {money(b):>8s} {money(b, scale):>12s}")
    print(f"\nLIMIT changed nothing; 2 columns instead of 9 cut bytes {res[0] / res[2]:.1f}x; "
          f"the partition filter another {res[2] / res[3]:.0f}x (7 of 365 days, plus the order_date column it reads); "
          f"clustering another {res[3] / res[4]:.1f}x.")

    print("\non-demand vs a 100-slot Enterprise baseline reservation, per month (730 h):")
    reservation = 100 * 730 * SLOT_HOUR["Enterprise"]
    breakeven_tib = reservation / ON_DEMAND_PER_TIB
    print(f"  reservation ${reservation:,.0f}/month = on-demand price of {breakeven_tib:,.0f} TiB scanned")
    for tib in (50, 300, 1500):
        od = max(tib - 1, 0) * ON_DEMAND_PER_TIB
        print(f"  {tib:5d} TiB/month scanned: on-demand ${od:9,.0f}  vs reservation ${reservation:,.0f}"
              f"  -> {'on-demand' if od < reservation else 'reservation'}")
    print("  (editions also autoscale above the baseline, billed per slot-second with a 1-minute minimum)")
    return {"bytes": res, "breakeven_tib": breakeven_tib}


if __name__ == "__main__":
    main()
