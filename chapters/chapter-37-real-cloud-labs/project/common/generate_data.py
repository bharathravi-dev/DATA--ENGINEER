"""Generate the FoodRun raw data that every cloud lab in Chapter 37 loads.

The same files go to S3, ADLS Gen2, GCS, a Databricks volume and a Snowflake stage,
so the five pipelines can be compared row for row.

Layout (Hive-style partitions by arrival date, which is what landing zones look like):

    data/raw/order_events/dt=2026-12-01/part-000.jsonl   one JSON object per line
    data/raw/restaurants/restaurants.csv                 small dimension, CSV with header

Real-world mess on purpose:
  * every order has 2-4 events (placed, picked_up, delivered or cancelled)
  * about 1% of events are exact duplicates (at-least-once delivery)
  * about 3% of events arrive one day late, so they land in the next dt= folder
    even though the order was placed the day before

Usage:  python common/generate_data.py [--days 7] [--orders-per-day 3000] [--out data]
"""
from __future__ import annotations

import argparse
import csv
import json
import random
from datetime import datetime, timedelta
from pathlib import Path

CITIES = ["Bengaluru", "Chennai", "Hyderabad", "Mumbai", "Pune"]
START = datetime(2026, 12, 1)


def restaurants(n: int = 50) -> list[dict]:
    rng = random.Random(7)
    kinds = ["Biryani House", "Dosa Corner", "Pizza Point", "Tandoor Hub", "Bowl Co", "Chaat Stop", "Curry Leaf"]
    return [
        {"restaurant_id": i, "name": f"{rng.choice(kinds)} {i}", "city": CITIES[(i - 1) % len(CITIES)]}
        for i in range(1, n + 1)
    ]


def fmt(ts: datetime) -> str:
    return ts.strftime("%Y-%m-%d %H:%M:%S")


def order_events(days: int, orders_per_day: int, seed: int = 37) -> list[dict]:
    rng = random.Random(seed)
    rests = restaurants()
    events: list[dict] = []
    eid = 0
    for d in range(days):
        day = START + timedelta(days=d)
        for k in range(orders_per_day):
            oid = f"o-{d:02d}-{k:05d}"
            r = rng.choice(rests)
            # busier at lunch and dinner
            hour = rng.choice([12, 13, 13, 14, 19, 20, 20, 21, 21, 22, 9, 16])
            placed = day + timedelta(hours=hour, minutes=rng.randint(0, 59), seconds=rng.randint(0, 59))
            amount = round(rng.uniform(120, 1400), 2)
            rider = rng.randint(1, 80)
            evs = [("placed", placed, None)]
            if rng.random() < 0.08:
                evs.append(("cancelled", placed + timedelta(minutes=rng.randint(1, 15)), None))
            else:
                pick = placed + timedelta(minutes=rng.randint(8, 25), seconds=rng.randint(0, 59))
                # Bengaluru traffic is a little worse
                extra = 6 if r["city"] == "Bengaluru" else 0
                deliv = pick + timedelta(minutes=rng.randint(10, 35) + extra, seconds=rng.randint(0, 59))
                evs.append(("picked_up", pick, None))
                if rng.random() > 0.01:  # 1% still in flight at extract time
                    evs.append(("delivered", deliv, deliv))
            for status, ts, delivered_ts in evs:
                eid += 1
                ev = {
                    "event_id": f"e-{eid:07d}",
                    "order_id": oid,
                    "restaurant_id": r["restaurant_id"],
                    "rider_id": rider,
                    "status": status,
                    "amount": amount,
                    "event_ts": fmt(ts),
                    "placed_ts": fmt(placed),
                    "delivered_ts": fmt(delivered_ts) if delivered_ts else None,
                }
                arrival = ts + (timedelta(days=1) if rng.random() < 0.03 else timedelta(0))
                ev["_dt"] = arrival.strftime("%Y-%m-%d")
                events.append(ev)
                if rng.random() < 0.01:
                    events.append(dict(ev))  # exact duplicate
    return events


def write(out: Path, days: int, orders_per_day: int) -> dict:
    evs = order_events(days, orders_per_day)
    by_dt: dict[str, list[dict]] = {}
    for e in evs:
        by_dt.setdefault(e.pop("_dt"), []).append(e)
    base = out / "raw" / "order_events"
    for dt, rows in sorted(by_dt.items()):
        p = base / f"dt={dt}"
        p.mkdir(parents=True, exist_ok=True)
        with open(p / "part-000.jsonl", "w") as f:
            for row in rows:
                f.write(json.dumps(row) + "\n")
    rp = out / "raw" / "restaurants"
    rp.mkdir(parents=True, exist_ok=True)
    with open(rp / "restaurants.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["restaurant_id", "name", "city"])
        w.writeheader()
        w.writerows(restaurants())
    size = sum(f.stat().st_size for f in (out / "raw").rglob("*") if f.is_file())
    return {"events": len(evs), "partitions": len(by_dt), "orders": days * orders_per_day, "bytes": size}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--orders-per-day", type=int, default=3000)
    ap.add_argument("--out", default=str(Path(__file__).resolve().parent.parent / "data"))
    a = ap.parse_args()
    stats = write(Path(a.out), a.days, a.orders_per_day)
    print(f"wrote {stats['events']:,} events for {stats['orders']:,} orders into {stats['partitions']} dt= partitions "
          f"({stats['bytes'] / 1e6:.1f} MB) under {a.out}/raw")
