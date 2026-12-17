"""Postgres I/O. The upsert makes reruns idempotent: running the same day twice gives the same table."""

import psycopg

DDL = """
CREATE TABLE IF NOT EXISTS daily_city_revenue (
    order_date date NOT NULL,
    city       text NOT NULL,
    orders     integer NOT NULL,
    revenue    numeric(14, 2) NOT NULL,
    loaded_at  timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (order_date, city)
)"""

UPSERT = """
INSERT INTO daily_city_revenue (order_date, city, orders, revenue) VALUES (%s, %s, %s, %s)
ON CONFLICT (order_date, city) DO UPDATE SET orders = EXCLUDED.orders, revenue = EXCLUDED.revenue, loaded_at = now()"""


def load(dsn: str, rows: dict) -> int:
    with psycopg.connect(dsn) as con, con.cursor() as cur:
        cur.execute(DDL)
        cur.executemany(UPSERT, [(d, c, n, r) for (d, c), (n, r) in sorted(rows.items())])
    return len(rows)


def fetch(dsn: str) -> list[tuple]:
    with psycopg.connect(dsn) as con:
        sql = "SELECT order_date::text, city, orders, revenue FROM daily_city_revenue ORDER BY 1, 2"
        return con.execute(sql).fetchall()
