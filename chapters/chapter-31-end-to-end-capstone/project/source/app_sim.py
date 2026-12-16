"""Pretends to be the FoodRun app writing to Postgres, one business day at a time.

    python source/app_sim.py --day 2026-12-01            # seed reference data if empty, then write that day

Each day it: places orders (Asia/Kolkata business day), finishes most of them,
refunds a few orders from the *previous* day (late-arriving updates), moves a
few customers to another city (SCD2 in the warehouse) and inserts then deletes
a test order (CDC deletes). Seeded by the day, so reruns produce the same data.
"""
from __future__ import annotations

import argparse
import os
import random
from datetime import date, datetime, timedelta, timezone

import psycopg

IST = timezone(timedelta(hours=5, minutes=30))
CITIES = ["Bengaluru", "Chennai", "Hyderabad", "Pune"]
CUISINES = ["Biryani", "North Indian", "South Indian", "Chinese", "Pizza"]
DSN = os.environ.get("FOODRUN_PG_DSN", "postgresql://foodrun:foodrun@localhost:5433/foodrun")


def seed_reference(cur) -> None:
    cur.execute("SELECT count(*) FROM restaurants")
    if cur.fetchone()[0]:
        return
    rnd = random.Random(1)
    start = datetime(2026, 6, 1, tzinfo=IST)
    cur.executemany("INSERT INTO restaurants VALUES (%s, %s, %s, %s, %s)",
                    [(i, f"Restaurant {i:02d}", CITIES[i % 4], CUISINES[i % 5], start) for i in range(1, 41)])
    rows = []
    for i in range(1, 601):
        created = start + timedelta(days=rnd.randint(0, 150))
        rows.append((i, f"Customer {i}", f"customer{i}@example.com", rnd.choice(CITIES), created, created))
    cur.executemany("INSERT INTO customers VALUES (%s, %s, %s, %s, %s, %s)", rows)
    print("seeded 40 restaurants, 600 customers")


def write_day(cur, day: date) -> dict:
    rnd = random.Random(day.toordinal())
    base = datetime(day.year, day.month, day.day, tzinfo=IST)
    cur.execute("SELECT coalesce(max(order_id), 0) FROM orders WHERE order_id < 900000000")
    next_id = cur.fetchone()[0] + 1
    n = rnd.randint(140, 180)
    placed = []
    for k in range(n):
        ts = base + timedelta(hours=rnd.choice([9, 12, 13, 13, 14, 19, 20, 20, 21, 22]), minutes=rnd.randint(0, 59),
                              seconds=rnd.randint(0, 59))
        cid, rid = rnd.randint(1, 600), rnd.randint(1, 40)
        amount = round(rnd.uniform(150, 1100), 2)
        placed.append((next_id + k, cid, rid, amount, "placed", ts, ts))
    cur.executemany("INSERT INTO orders VALUES (%s, %s, %s, %s, %s, %s, %s)", placed)
    # finish them: 93% delivered, 7% cancelled (a second change event per order)
    for oid, *_rest, ts, _ in placed:
        status = "cancelled" if rnd.random() < 0.07 else "delivered"
        cur.execute("UPDATE orders SET status = %s, updated_at = %s WHERE order_id = %s",
                    (status, ts + timedelta(minutes=rnd.randint(20, 75)), oid))
    # late-arriving change: refund ~3% of yesterday's delivered orders
    cur.execute("""SELECT order_id FROM orders WHERE status = 'delivered'
                   AND placed_at >= %s AND placed_at < %s ORDER BY order_id""", (base - timedelta(days=1), base))
    yday = [r[0] for r in cur.fetchall()]
    refunds = rnd.sample(yday, k=max(1, len(yday) * 3 // 100)) if yday else []
    for oid in refunds:
        cur.execute("UPDATE orders SET status = 'refunded', updated_at = %s WHERE order_id = %s",
                    (base + timedelta(hours=11), oid))
    # customers moving city (tracked as SCD2 later)
    movers = rnd.sample(range(1, 601), k=5)
    for cid in movers:
        cur.execute("SELECT city FROM customers WHERE customer_id = %s", (cid,))
        old_city = cur.fetchone()[0]
        new_city = rnd.choice([c for c in CITIES if c != old_city])
        cur.execute("UPDATE customers SET city = %s, updated_at = %s WHERE customer_id = %s",
                    (new_city, base + timedelta(hours=10), cid))
    # a QA engineer's test order, inserted and deleted the same day
    test_id = 900000000 + day.toordinal()
    cur.execute("INSERT INTO orders VALUES (%s, 1, 1, 1.00, 'placed', %s, %s) ON CONFLICT DO NOTHING",
                (test_id, base + timedelta(hours=8), base + timedelta(hours=8)))
    cur.execute("DELETE FROM orders WHERE order_id = %s", (test_id,))
    return {"day": str(day), "orders": n, "refunds_of_previous_day": len(refunds), "customers_moved": len(movers)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--day", required=True, type=date.fromisoformat)
    args = ap.parse_args()
    with psycopg.connect(DSN) as con, con.cursor() as cur:
        seed_reference(cur)
        cur.execute("SELECT count(*) FROM orders WHERE placed_at >= %s AND placed_at < %s",
                    (datetime(args.day.year, args.day.month, args.day.day, tzinfo=IST),
                     datetime(args.day.year, args.day.month, args.day.day, tzinfo=IST) + timedelta(days=1)))
        if cur.fetchone()[0]:
            print(f"{args.day}: already written, skipping (rerun-safe)")
            return
        print(write_day(cur, args.day))


if __name__ == "__main__":
    main()
