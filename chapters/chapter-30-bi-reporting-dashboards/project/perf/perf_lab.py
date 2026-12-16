"""Why dashboards are slow and how pre-aggregation fixes it.

Builds a 10M-row order fact in DuckDB (synthetic, same shape as fct_orders), then
times the queries an 8-tile dashboard sends:
  1. on the raw fact,
  2. on a daily x city rollup,
  3. with a result cache (the second viewer of the same dashboard),
and shows incremental refresh of the rollup (only the new day is recomputed).
Absolute times depend on your laptop; the ratios are the lesson.
"""
from __future__ import annotations

import time
from functools import lru_cache

import duckdb

N = 10_000_000

TILES = {
    "net revenue":        "SELECT SUM(net_revenue) FROM {t}",
    "orders":             "SELECT SUM(orders) FROM {t}",
    "aov":                "SELECT SUM(net_revenue) / SUM(delivered) FROM {t}",
    "revenue by city":    "SELECT city, SUM(net_revenue) FROM {t} GROUP BY 1",
    "daily revenue":      "SELECT day, SUM(net_revenue) FROM {t} GROUP BY 1 ORDER BY 1",
    "cancellation rate":  "SELECT SUM(cancelled) / SUM(all_orders) FROM {t}",
    "last 7 days":        "SELECT SUM(net_revenue) FROM {t} WHERE day > DATE '2026-12-24'",
    "city x week":        "SELECT city, date_trunc('week', day) w, SUM(net_revenue) FROM {t} GROUP BY 1, 2",
}

RAW_VIEW = """
CREATE OR REPLACE VIEW v_raw AS
SELECT day, city, 1 AS all_orders,
       CASE WHEN status <> 'cancelled' THEN 1 ELSE 0 END AS orders,
       CASE WHEN status = 'delivered' THEN 1 ELSE 0 END AS delivered,
       CASE WHEN status = 'cancelled' THEN 1 ELSE 0 END AS cancelled,
       CASE WHEN status = 'delivered' THEN amount ELSE 0 END AS net_revenue
FROM big_orders"""


def setup(con: duckdb.DuckDBPyConnection, n: int = N) -> None:
    con.execute(f"""
    CREATE OR REPLACE TABLE big_orders AS
    SELECT i AS order_id,
           DATE '2026-01-01' + CAST(i % 365 AS INTEGER) AS day,
           (['Bengaluru','Pune','Hyderabad','Chennai','Mumbai','Delhi'])[1 + CAST(hash(i) % 6 AS INTEGER)] AS city,
           CASE WHEN i % 20 = 0 THEN 'cancelled' WHEN i % 50 = 7 THEN 'refunded' ELSE 'delivered' END AS status,
           CAST(120 + (hash(i * 7) % 78000) / 100.0 AS DECIMAL(12,2)) AS amount
    FROM range({n}) t(i)""")
    con.execute(RAW_VIEW)


def build_rollup(con) -> float:
    t = time.perf_counter()
    con.execute("CREATE OR REPLACE TABLE agg AS SELECT day, city, SUM(all_orders) all_orders, SUM(orders) orders, "
                "SUM(delivered) delivered, SUM(cancelled) cancelled, SUM(net_revenue) net_revenue "
                "FROM v_raw GROUP BY 1, 2")
    return time.perf_counter() - t


def time_dashboard(con, table: str, runs: int = 3) -> float:
    best = float("inf")
    for _ in range(runs):
        t = time.perf_counter()
        for sql in TILES.values():
            con.execute(sql.format(t=table)).fetchall()
        best = min(best, time.perf_counter() - t)
    return best


def incremental_refresh(con, new_day: str = "2027-01-01", rows: int = 30_000) -> tuple[float, float]:
    """Append a new day of orders, then refresh only that day in the rollup."""
    con.execute(f"""INSERT INTO big_orders
        SELECT {N} + i, DATE '{new_day}', 'Pune', 'delivered', 300.00 FROM range({rows}) t(i)""")
    t = time.perf_counter()
    con.execute(f"DELETE FROM agg WHERE day = DATE '{new_day}'")
    con.execute(f"""INSERT INTO agg SELECT day, city, SUM(all_orders), SUM(orders), SUM(delivered),
        SUM(cancelled), SUM(net_revenue) FROM v_raw WHERE day = DATE '{new_day}' GROUP BY 1, 2""")
    inc = time.perf_counter() - t
    full = build_rollup(con)
    return inc, full


def main() -> dict[str, float]:
    con = duckdb.connect()
    con.execute("SET threads = 4")
    t = time.perf_counter()
    setup(con)
    print(f"built {N:,} raw rows in {time.perf_counter() - t:.1f}s")
    rollup_s = build_rollup(con)
    rows = con.execute("SELECT COUNT(*) FROM agg").fetchone()[0]
    print(f"rollup: {rows:,} rows (day x city), built in {rollup_s:.2f}s")

    raw = time_dashboard(con, "v_raw")
    agg = time_dashboard(con, "agg")


    @lru_cache(maxsize=128)
    def cached(sql: str):
        return con.execute(sql).fetchall()

    for sql in TILES.values():
        cached(sql.format(t="v_raw"))           # first viewer fills the cache
    t = time.perf_counter()
    for sql in TILES.values():
        cached(sql.format(t="v_raw"))           # second viewer
    hit = time.perf_counter() - t

    same = all(
        [tuple(round(float(x), 2) if isinstance(x, (int, float)) or hasattr(x, "as_tuple") else x for x in r)
         for r in sorted(con.execute(sql.format(t="v_raw")).fetchall(), key=str)] ==
        [tuple(round(float(x), 2) if isinstance(x, (int, float)) or hasattr(x, "as_tuple") else x for x in r)
         for r in sorted(con.execute(sql.format(t="agg")).fetchall(), key=str)]
        for sql in TILES.values())
    inc, full = incremental_refresh(con)

    print(f"\n8-tile dashboard, best of 3:")
    print(f"  raw fact ({N:,} rows) : {raw * 1000:8.1f} ms")
    print(f"  daily x city rollup   : {agg * 1000:8.1f} ms   ({raw / agg:,.0f}x faster)")
    print(f"  result cache hit      : {hit * 1000:8.3f} ms")
    print(f"  same answers raw vs rollup: {same}")
    print(f"\nrefresh after one new day:")
    print(f"  incremental (one day) : {inc * 1000:8.1f} ms")
    print(f"  full rebuild          : {full * 1000:8.1f} ms   ({full / inc:,.0f}x slower)")
    return {"raw": raw, "agg": agg, "hit": hit, "same": float(same), "inc": inc, "full": full}


if __name__ == "__main__":
    main()
