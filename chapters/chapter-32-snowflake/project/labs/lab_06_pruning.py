"""Lab 06: micro-partition pruning, clustering and why ORDER BY on load matters.

Snowflake stores tables as immutable micro-partitions (50-500 MB uncompressed)
and keeps min/max per column per partition. A filter skips partitions whose
range can't match. This lab builds 2M synthetic order rows in DuckDB, cuts them
into 200 "micro-partitions" two ways (arrival order vs clustered by date), and
counts what a date filter must scan. It also computes clustering depth, the
number SYSTEM$CLUSTERING_INFORMATION reports.
"""
from __future__ import annotations

from datetime import date

import duckdb

N, PARTS = 2_000_000, 200


def partitions(con, order_by: str) -> list[tuple]:
    return con.execute(f"""
        WITH t AS (SELECT *, (row_number() OVER (ORDER BY {order_by}) - 1) * {PARTS} // {N} AS mp FROM orders)
        SELECT mp, min(order_date), max(order_date), min(city), max(city) FROM t GROUP BY mp ORDER BY mp""").fetchall()


def scanned(parts, lo, hi) -> int:
    return sum(1 for _, mn, mx, *_ in parts if not (mx < lo or mn > hi))


def depth(parts) -> float:
    """Average number of partitions overlapping each partition's date range (1.0 = perfectly clustered)."""
    tot = 0
    for _, mn, mx, *_ in parts:
        tot += sum(1 for _, a, b, *_ in parts if not (b < mn or a > mx))
    return tot / len(parts)


def main() -> dict:
    con = duckdb.connect()
    con.execute(f"""CREATE TABLE orders AS
        SELECT i AS order_id,
               DATE '2026-01-01' + CAST(floor(i / {N} * 365 + (hash(i) % 40)::INT - 20) AS INT) AS order_date,  -- mostly in time order, some late
               ['Bengaluru','Chennai','Hyderabad','Pune'][1 + (hash(i * 7) % 4)::INT] AS city,
               ((hash(i) % 900)::INT + 100) AS amount
        FROM range({N}) r(i)""")
    shuffled = partitions(con, "hash(order_id)")          # e.g. loaded from many sources in random order
    arrival = partitions(con, "order_id")                 # natural load order (mostly by time)
    clustered = partitions(con, "order_date")             # after reclustering on order_date
    lo, hi = "2026-06-01", "2026-06-07"
    print(f"{N:,} rows in {PARTS} micro-partitions; query: WHERE order_date BETWEEN '{lo}' AND '{hi}'\n")
    print(f"{'layout':28}{'partitions scanned':>20}{'clustering depth':>18}")
    out = {}
    for name, p in [("random load order", shuffled), ("arrival order (by time)", arrival),
                    ("clustered on order_date", clustered)]:
        sc = scanned(p, date.fromisoformat(lo), date.fromisoformat(hi))
        d = depth(p)
        out[name] = (sc, round(d, 2))
        print(f"{name:28}{sc:>13} of {PARTS}{d:>18.2f}")
    city_scan = sum(1 for *_, a, b in clustered if a <= "Pune" <= b)
    print(f"\nWHERE city = 'Pune' on the date-clustered table scans {city_scan} of {PARTS}: "
          "clustering helps only the columns it's on.")
    out["city_scan"] = city_scan
    return out


if __name__ == "__main__":
    main()
