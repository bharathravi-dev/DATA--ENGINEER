"""Shared helpers for the Chapter 33 labs.

- Emulators: Pub/Sub and Bigtable run in Google's official emulator image (Docker),
  Cloud Storage in gcp-storage-emulator (Python). See emulators.sh.
- BigQuery has no official emulator. Labs write **real BigQuery SQL** and run it on
  DuckDB through sqlglot (`bq()` below), printing the translation when asked, so
  you see both dialects. Real-BigQuery versions are in gcp_real/ (not run here).
- make_data(): 7 days of FoodRun orders as nested JSON (an order with an items array).

    python common.py        # writes data/out/orders.jsonl and prints a summary
"""
from __future__ import annotations

import json
import os
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

import duckdb
import sqlglot

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "data" / "out"
PROJECT = "foodrun-local"
os.environ.setdefault("PUBSUB_EMULATOR_HOST", "localhost:8085")
os.environ.setdefault("BIGTABLE_EMULATOR_HOST", "localhost:8086")
os.environ.setdefault("STORAGE_EMULATOR_HOST", "http://localhost:9023")

CITIES = ["Bengaluru", "Chennai", "Hyderabad", "Pune"]
MENU = {"masala dosa": 90.0, "idli": 50.0, "chicken biryani": 260.0, "veg biryani": 210.0,
        "paneer tikka": 220.0, "margherita pizza": 299.0, "filter coffee": 40.0, "gulab jamun": 60.0}
IST = timezone(timedelta(hours=5, minutes=30))


def make_data(days: int = 7, seed: int = 33) -> list[dict]:
    """Orders placed Dec 1..days, IST evenings mostly. Each has 1-4 items."""
    rnd = random.Random(seed)
    orders, oid = [], 1000
    for d in range(days):
        day = datetime(2026, 12, 1 + d, tzinfo=IST)
        for _ in range(rnd.randint(130, 170)):
            oid += 1
            placed = day + timedelta(hours=rnd.choice([12, 13, 19, 20, 21, 22]), minutes=rnd.randint(0, 59))
            skus = rnd.sample(list(MENU), rnd.randint(1, 4))
            items = [{"sku": s, "qty": rnd.randint(1, 3), "price": MENU[s]} for s in skus]
            status = rnd.choices(["delivered", "cancelled"], [93, 7])[0]
            orders.append({"order_id": oid, "customer_id": rnd.randint(1, 600), "city": rnd.choice(CITIES),
                           "platform": rnd.choices(["android", "ios", "web"], [55, 30, 15])[0],
                           "status": status, "placed_at": placed.astimezone(timezone.utc).isoformat(),
                           "items": items})
    return orders


def write_data(orders: list[dict]) -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    p = OUT / "orders.jsonl"
    p.write_text("".join(json.dumps(o) + "\n" for o in orders))
    return p


def order_total(o: dict) -> float:
    return round(sum(i["qty"] * i["price"] for i in o["items"]), 2)


# ---------- BigQuery SQL on DuckDB ----------
def to_duckdb(sql: str) -> list[str]:
    return [s for s in sqlglot.transpile(sql, read="bigquery", write="duckdb") if s.strip()]


def bq(con: duckdb.DuckDBPyConnection, sql: str, show_translation: bool = False):
    """Run BigQuery-dialect SQL on DuckDB. Returns rows of the last statement."""
    rows = None
    for stmt in to_duckdb(sql):
        if show_translation:
            print("    duckdb> " + stmt)
        cur = con.execute(stmt)
        try:
            rows = cur.fetchall()
        except duckdb.Error:
            rows = None
    return rows


def bq_df(con, sql: str):
    stmts = to_duckdb(sql)
    for s in stmts[:-1]:
        con.execute(s)
    return con.execute(stmts[-1]).df()


def load_orders(con, path: Path | None = None) -> None:
    """Load the JSON lines into a table `orders` with BigQuery-like types (items = ARRAY<STRUCT>)."""
    path = path or OUT / "orders.jsonl"
    con.execute(f"""CREATE OR REPLACE TABLE orders AS
        SELECT order_id::BIGINT order_id, customer_id::BIGINT customer_id, city, platform, status,
               placed_at::TIMESTAMPTZ placed_at,
               items::STRUCT(sku VARCHAR, qty BIGINT, price DOUBLE)[] items
        FROM read_json('{path}', columns={{order_id:'BIGINT', customer_id:'BIGINT', city:'VARCHAR',
             platform:'VARCHAR', status:'VARCHAR', placed_at:'VARCHAR',
             items:'STRUCT(sku VARCHAR, qty BIGINT, price DOUBLE)[]'}})""")


if __name__ == "__main__":
    orders = make_data()
    p = write_data(orders)
    gross = sum(order_total(o) for o in orders)
    print(f"wrote {len(orders)} orders ({sum(len(o['items']) for o in orders)} items) to {p.relative_to(ROOT)}")
    print(f"gross item value ₹{gross:,.2f}; delivered {sum(o['status'] == 'delivered' for o in orders)}")
