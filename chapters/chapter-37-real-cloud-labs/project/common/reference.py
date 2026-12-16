"""The single source of truth for what the FoodRun pipeline must produce.

Every cloud's SQL (Athena, BigQuery, Fabric T-SQL, Databricks, Snowflake) and the Glue
PySpark job are compared against these three tables:

    silver.orders        latest event per order (dedup + late events handled)
    gold.daily_city      orders, delivered, revenue, avg delivery minutes per day and city
    gold.top_restaurants top 3 restaurants by delivered revenue in each city

The rules, in plain words:
  1. An order's current state is its event with the latest event_ts (ties: highest event_id).
  2. The business day is the day the order was PLACED, not the day the event arrived.
  3. Revenue counts delivered orders only.
  4. Delivery minutes = seconds between placed_ts and delivered_ts / 60, delivered orders only.
"""
from __future__ import annotations

from pathlib import Path

import duckdb

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "data"

RAW_DDL = """
CREATE SCHEMA IF NOT EXISTS raw;
CREATE SCHEMA IF NOT EXISTS silver;
CREATE SCHEMA IF NOT EXISTS gold;
CREATE OR REPLACE TABLE raw.order_events AS
SELECT event_id, order_id, restaurant_id::INTEGER AS restaurant_id, rider_id::INTEGER AS rider_id, status,
       amount::DECIMAL(10,2) AS amount, event_ts::TIMESTAMP AS event_ts, placed_ts::TIMESTAMP AS placed_ts,
       delivered_ts::TIMESTAMP AS delivered_ts, dt
FROM read_json('{events}', format='newline_delimited', hive_partitioning=true,
     columns={{event_id:'VARCHAR', order_id:'VARCHAR', restaurant_id:'INTEGER', rider_id:'INTEGER', status:'VARCHAR',
              amount:'DOUBLE', event_ts:'VARCHAR', placed_ts:'VARCHAR', delivered_ts:'VARCHAR'}});
CREATE OR REPLACE TABLE raw.restaurants AS
SELECT restaurant_id::INTEGER AS restaurant_id, name, city FROM read_csv('{rest}', header=true);
"""

REFERENCE_SQL = {
    "silver.orders": """
        SELECT order_id, restaurant_id, rider_id, status, amount, placed_ts, delivered_ts,
               CAST(placed_ts AS DATE) AS order_date
        FROM raw.order_events
        QUALIFY ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY event_ts DESC, event_id DESC) = 1
    """,
    "gold.daily_city": """
        SELECT s.order_date, r.city,
               COUNT(*) AS orders,
               COUNT(*) FILTER (WHERE s.status = 'delivered') AS delivered,
               ROUND(SUM(s.amount) FILTER (WHERE s.status = 'delivered'), 2) AS revenue,
               ROUND(AVG(epoch(s.delivered_ts - s.placed_ts) / 60.0) FILTER (WHERE s.status = 'delivered'), 2)
                   AS avg_delivery_min
        FROM silver.orders s JOIN raw.restaurants r ON r.restaurant_id = s.restaurant_id
        GROUP BY ALL
    """,
    "gold.top_restaurants": """
        SELECT city, restaurant_id, name, revenue, rnk FROM (
          SELECT r.city, r.restaurant_id, r.name, ROUND(SUM(s.amount), 2) AS revenue,
                 ROW_NUMBER() OVER (PARTITION BY r.city ORDER BY SUM(s.amount) DESC, r.restaurant_id) AS rnk
          FROM silver.orders s JOIN raw.restaurants r ON r.restaurant_id = s.restaurant_id
          WHERE s.status = 'delivered'
          GROUP BY r.city, r.restaurant_id, r.name
        ) WHERE rnk <= 3
    """,
}

SORT_KEYS = {
    "silver.orders": ["order_id"],
    "gold.daily_city": ["order_date", "city"],
    "gold.top_restaurants": ["city", "rnk"],
}


def connect(data: Path = DATA) -> duckdb.DuckDBPyConnection:
    """An in-memory DuckDB with raw.order_events and raw.restaurants loaded from the generated files."""
    con = duckdb.connect()
    events = str(data / "raw" / "order_events" / "*" / "*.jsonl")
    rest = str(data / "raw" / "restaurants" / "restaurants.csv")
    con.execute(RAW_DDL.format(events=events, rest=rest))
    return con


def build_reference(con: duckdb.DuckDBPyConnection) -> dict:
    out = {}
    for name, sql in REFERENCE_SQL.items():
        con.execute(f"CREATE OR REPLACE TABLE {name} AS {sql}")
        out[name] = fetch(con, name)
    return out


def fetch(con, name: str):
    df = con.execute(f"SELECT * FROM {name}").df()
    return df.sort_values(SORT_KEYS[name]).reset_index(drop=True)


if __name__ == "__main__":
    c = connect()
    ref = build_reference(c)
    for k, v in ref.items():
        print(k, len(v), "rows")
    print(ref["gold.daily_city"].head(5).to_string(index=False))
