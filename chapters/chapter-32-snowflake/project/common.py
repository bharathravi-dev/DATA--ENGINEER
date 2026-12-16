"""Shared helpers: a local Snowflake stand-in and the FoodRun sample data.

Labs run on **fakesnow**, which answers the real `snowflake.connector` API with
DuckDB underneath and translates Snowflake SQL (VARIANT paths, FLATTEN, QUALIFY,
MERGE, IFF, CLONE, stages + PUT + COPY INTO...). It cannot emulate warehouses,
credits, time travel, streams, tasks or policies: those labs either simulate the
idea in Python or ship SQL for a free trial account in snowflake_sql/.
"""
from __future__ import annotations

import contextlib
import json
import random
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data" / "out"
CITIES = ["Bengaluru", "Chennai", "Hyderabad", "Pune"]
CUISINES = ["Biryani", "North Indian", "South Indian", "Chinese", "Pizza"]


@contextlib.contextmanager
def snowflake():
    """Yield a cursor on a fresh in-memory 'account' with database FOODRUN, schema RAW."""
    import fakesnow
    import snowflake.connector
    with fakesnow.patch():
        con = snowflake.connector.connect()
        cur = con.cursor()
        for s in ["CREATE DATABASE foodrun", "USE DATABASE foodrun", "CREATE SCHEMA raw", "CREATE SCHEMA core",
                  "USE SCHEMA raw"]:
            cur.execute(s)
        try:
            yield cur
        finally:
            con.close()


def q(cur, sql: str):
    cur.execute(sql)
    return cur.fetchall() if cur.description else []


def show(cur, sql: str, title: str | None = None) -> list:
    rows = q(cur, sql)
    cols = [d[0] for d in cur.description] if cur.description else []
    if title:
        print(f"\n-- {title}")
    w = [max(len(str(c)), *(len(str(r[i])) for r in rows)) if rows else len(str(c)) for i, c in enumerate(cols)]
    print("  ".join(str(c).ljust(w[i]) for i, c in enumerate(cols)))
    for r in rows:
        print("  ".join(str(v).ljust(w[i]) for i, v in enumerate(r)))
    return rows


def make_data(days: int = 7, seed: int = 32) -> dict:
    """FoodRun order events as nested JSON (like an app or Kafka would send), plus customers CSV.
    About 1% duplicates (same order_id, same event) and a few late status updates."""
    rnd = random.Random(seed)
    DATA.mkdir(parents=True, exist_ok=True)
    with open(DATA / "customers.csv", "w") as fh:
        fh.write("customer_id,name,city,signup_date\n")
        for i in range(1, 301):
            fh.write(f"{i},Customer {i},{rnd.choice(CITIES)},2026-0{rnd.randint(6, 9)}-{rnd.randint(10, 28)}\n")
    events, oid = [], 0
    start = datetime(2026, 12, 1)
    for d in range(days):
        for _ in range(rnd.randint(90, 120)):
            oid += 1
            ts = start + timedelta(days=d, hours=rnd.choice([12, 13, 19, 20, 21]), minutes=rnd.randint(0, 59))
            items = [{"sku": f"{rnd.choice(CUISINES)[:3].upper()}-{rnd.randint(1, 9)}", "qty": rnd.randint(1, 3),
                      "price": round(rnd.uniform(80, 400), 2)} for _ in range(rnd.randint(1, 4))]
            base = {"order_id": oid, "customer": {"id": rnd.randint(1, 300), "device": rnd.choice(["android", "ios", "web"])},
                    "restaurant": {"id": rnd.randint(1, 40), "city": rnd.choice(CITIES), "cuisine": rnd.choice(CUISINES)},
                    "items": items}
            events.append({**base, "status": "placed", "event_ts": ts.isoformat()})
            final = "cancelled" if rnd.random() < 0.06 else "delivered"
            events.append({**base, "status": final, "event_ts": (ts + timedelta(minutes=rnd.randint(25, 70))).isoformat()})
            if final == "delivered" and rnd.random() < 0.03:
                events.append({**base, "status": "refunded", "event_ts": (ts + timedelta(days=1, hours=2)).isoformat()})
    events += rnd.sample(events, k=len(events) // 100)                 # duplicates from retries
    rnd.shuffle(events)
    with open(DATA / "order_events.json", "w") as fh:
        for e in events:
            fh.write(json.dumps(e) + "\n")
    return {"orders": oid, "events": len(events)}


if __name__ == "__main__":
    print(make_data())
