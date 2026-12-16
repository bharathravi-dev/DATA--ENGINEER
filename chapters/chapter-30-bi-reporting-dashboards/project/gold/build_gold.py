"""Build FoodRun's Gold layer as a star schema in DuckDB: what BI tools connect to.

    python gold/build_gold.py            # writes gold/foodrun_gold.duckdb

Raw CSVs (data/make_data.py) -> dim_date, dim_user, dim_restaurant, fct_orders,
fct_sessions, plus agg_daily_city (a rollup for fast dashboards).
"""
from __future__ import annotations

import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "out"
DB = ROOT / "gold" / "foodrun_gold.duckdb"
CUISINES = ["South Indian", "North Indian", "Chinese", "Biryani", "Pizza"]

SQL = """
CREATE OR REPLACE TABLE raw_users  AS SELECT * FROM read_csv_auto('{raw}/users.csv');
CREATE OR REPLACE TABLE raw_events AS SELECT * FROM read_csv_auto('{raw}/events.csv');
CREATE OR REPLACE TABLE raw_orders AS SELECT * FROM read_csv_auto('{raw}/orders.csv');
CREATE OR REPLACE TABLE raw_restaurants AS SELECT * FROM read_csv_auto('{raw}/restaurants.csv');

-- Date dimension: one row per day, with the attributes reports group by
CREATE OR REPLACE TABLE dim_date AS
SELECT CAST(strftime(d, '%Y%m%d') AS INTEGER) AS date_key, CAST(d AS DATE) AS date,
       year(d) AS year, month(d) AS month, strftime(d, '%b') AS month_name,
       CAST(date_trunc('week', d) AS DATE) AS week_start, isodow(d) AS day_of_week,
       isodow(d) IN (6, 7) AS is_weekend
FROM range(DATE '2026-09-01', DATE '2026-12-31', INTERVAL 1 DAY) t(d);

CREATE OR REPLACE TABLE dim_user AS
SELECT ROW_NUMBER() OVER (ORDER BY user_id) AS user_key, user_id, city, platform, signup_date
FROM raw_users;

CREATE OR REPLACE TABLE dim_restaurant AS
SELECT ROW_NUMBER() OVER (ORDER BY restaurant_id) AS restaurant_key, restaurant_id,
       'Restaurant ' || restaurant_id AS restaurant_name, city,
       ({cuisines})[1 + (restaurant_id % 5)] AS cuisine
FROM raw_restaurants;

-- Order fact. Status is derived deterministically so metric definitions matter:
-- every 20th order is cancelled, and order_id % 50 = 7 is refunded.
CREATE OR REPLACE TABLE fct_orders AS
SELECT o.order_id,
       CAST(strftime(o.order_time, '%Y%m%d') AS INTEGER) AS date_key,
       u.user_key, r.restaurant_key, o.order_time AS order_ts,
       CASE WHEN o.order_id % 20 = 0 THEN 'cancelled'
            WHEN o.order_id % 50 = 7 THEN 'refunded' ELSE 'delivered' END AS status,
       CAST(o.amount AS DECIMAL(12, 2)) AS amount,
       o.delivery_minutes, o.delivery_minutes > 60 AS is_late
FROM raw_orders o
JOIN dim_user u ON u.user_id = o.user_id
JOIN dim_restaurant r ON r.restaurant_id = o.restaurant_id;

CREATE OR REPLACE TABLE fct_sessions AS
SELECT e.session_id,
       CAST(strftime(MIN(e.event_time), '%Y%m%d') AS INTEGER) AS date_key,
       ANY_VALUE(u.user_key) AS user_key, ANY_VALUE(e.platform) AS platform,
       ANY_VALUE(e.channel) AS channel,
       BOOL_OR(e.event = 'checkout') AS reached_checkout,
       BOOL_OR(e.event = 'order_placed') AS ordered
FROM raw_events e JOIN dim_user u USING (user_id)
GROUP BY e.session_id;

-- Rollup for dashboards: one row per day x city (about 300 rows instead of thousands)
CREATE OR REPLACE TABLE agg_daily_city AS
SELECT d.date, r.city,
       COUNT(*) FILTER (WHERE f.status <> 'cancelled') AS orders,
       SUM(f.amount) FILTER (WHERE f.status = 'delivered') AS net_revenue,
       COUNT(*) FILTER (WHERE f.status = 'delivered') AS delivered_orders,
       COUNT(*) FILTER (WHERE f.status = 'cancelled') AS cancelled_orders,
       COUNT(*) AS all_orders,
       COUNT(*) FILTER (WHERE f.status = 'delivered' AND f.is_late) AS late_orders
FROM fct_orders f JOIN dim_date d USING (date_key) JOIN dim_restaurant r USING (restaurant_key)
GROUP BY 1, 2;

-- Load metadata, so dashboards can show a freshness banner
CREATE OR REPLACE TABLE meta_load AS
SELECT now() AS loaded_at, (SELECT MAX(order_ts) FROM fct_orders) AS max_order_ts;

DROP TABLE raw_users; DROP TABLE raw_events; DROP TABLE raw_orders; DROP TABLE raw_restaurants;
"""


def ensure_raw() -> None:
    if not (RAW / "orders.csv").exists():
        sys.path.insert(0, str(ROOT / "data"))
        from make_data import build, write  # type: ignore
        write(build())


def build(db: Path = DB) -> Path:
    ensure_raw()
    db.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(db))
    cuisines = "[" + ", ".join(f"'{c}'" for c in CUISINES) + "]"
    con.execute(SQL.format(raw=RAW.as_posix(), cuisines=cuisines))
    con.close()
    return db


def connect(read_only: bool = True) -> duckdb.DuckDBPyConnection:
    if not DB.exists():
        build()
    return duckdb.connect(str(DB), read_only=read_only)


if __name__ == "__main__":
    build()
    con = connect()
    for t in ["dim_date", "dim_user", "dim_restaurant", "fct_orders", "fct_sessions", "agg_daily_city"]:
        print(f"{t:16} {con.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0]:>7} rows")
