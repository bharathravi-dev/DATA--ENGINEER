"""The transformation every orchestrator in this lesson runs. Plain functions on DuckDB,
so the orchestrator code shows only orchestration: dependencies, retries, checks, metadata."""
from __future__ import annotations

import duckdb


def daily_city(orders_path: str) -> "duckdb.DuckDBPyRelation":
    return duckdb.sql(f"""
        SELECT CAST(placed_ts AS DATE) AS day, city, COUNT(*) AS orders, ROUND(SUM(amount), 2) AS revenue
        FROM '{orders_path}' WHERE status = 'delivered' GROUP BY ALL ORDER BY day, city""").df()


def top_restaurants(orders_path: str):
    return duckdb.sql(f"""
        SELECT city, restaurant_id, ROUND(SUM(amount), 2) AS revenue,
               ROW_NUMBER() OVER (PARTITION BY city ORDER BY SUM(amount) DESC, restaurant_id) AS rnk
        FROM '{orders_path}' WHERE status = 'delivered'
        GROUP BY city, restaurant_id QUALIFY rnk <= 3 ORDER BY city, rnk""").df()


def check_daily(df) -> list[str]:
    problems = []
    if df.empty:
        problems.append("daily_city is empty")
    if (df.revenue <= 0).any():
        problems.append("non-positive revenue")
    if df.duplicated(["day", "city"]).any():
        problems.append("duplicate day/city rows")
    return problems
