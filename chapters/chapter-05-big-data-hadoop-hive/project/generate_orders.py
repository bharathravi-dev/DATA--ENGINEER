#!/usr/bin/env python3
"""Generate a bigger, made-up FoodRun orders dataset for Chapter 5.

The output is laid out the way Hive likes it: one folder per day
(a "partition"), each holding one CSV file with no header row.

    data/generated/order_date=2026-03-01/orders.csv
    data/generated/order_date=2026-03-02/orders.csv
    ...

Columns (same order as data/orders_sample.csv, minus order_date,
which lives in the folder name):

    order_id, order_time, city, restaurant_id, restaurant_name, cuisine,
    customer_id, status, payment_method, total_amount

Usage:
    python3 generate_orders.py                 # 100,000 orders over 7 days
    python3 generate_orders.py --orders 1000000 --days 30

The same arguments always produce the same files (fixed random seed),
so your answers can be compared with the notes.
"""
import argparse
import csv
import datetime as dt
import os
import random

# The six FoodRun restaurants from Chapter 1, plus their city and cuisine.
RESTAURANTS = [
    (1, "Biryani Junction", "Biryani", "Hyderabad"),
    (2, "Udupi Upahar", "South Indian", "Bangalore"),
    (3, "Punjab Dhaba", "North Indian", "Bangalore"),
    (4, "Slice Street", "Pizza", "Mumbai"),
    (5, "Chennai Tiffins", "South Indian", "Chennai"),
    (6, "Green Bowl", "Salads", "Mumbai"),
]
# Some restaurants are busier than others, so the data is a little uneven.
RESTAURANT_WEIGHTS = [20, 25, 15, 18, 12, 10]
PAYMENT_METHODS = ["UPI", "CARD", "CASH"]
PAYMENT_WEIGHTS = [60, 25, 15]


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--orders", type=int, default=100_000, help="total orders (default 100000)")
    parser.add_argument("--days", type=int, default=7, help="number of days (default 7)")
    parser.add_argument("--start", default="2026-03-01", help="first day, YYYY-MM-DD")
    parser.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "generated"))
    args = parser.parse_args()

    rng = random.Random(42)
    start = dt.date.fromisoformat(args.start)
    per_day = args.orders // args.days
    order_id = 1001
    total_rows = 0

    for day in range(args.days):
        date = start + dt.timedelta(days=day)
        folder = os.path.join(args.out, f"order_date={date.isoformat()}")
        os.makedirs(folder, exist_ok=True)
        # the last day takes any remainder so the total is exact
        n = per_day if day < args.days - 1 else args.orders - per_day * (args.days - 1)
        with open(os.path.join(folder, "orders.csv"), "w", newline="") as f:
            w = csv.writer(f)
            for _ in range(n):
                rid, rname, cuisine, city = rng.choices(RESTAURANTS, RESTAURANT_WEIGHTS)[0]
                seconds = rng.randint(7 * 3600, 23 * 3600)  # orders between 07:00 and 23:00
                order_time = f"{seconds // 3600:02d}:{seconds % 3600 // 60:02d}:{seconds % 60:02d}"
                status = "CANCELLED" if rng.random() < 0.07 else "DELIVERED"
                payment = rng.choices(PAYMENT_METHODS, PAYMENT_WEIGHTS)[0]
                amount = rng.randint(8, 120) * 10  # 80 to 1200 rupees
                w.writerow([order_id, order_time, city, rid, rname, cuisine,
                            rng.randint(1, 20_000), status, payment, amount])
                order_id += 1
        total_rows += n

    print(f"Wrote {total_rows:,} orders over {args.days} days into {args.out}")


if __name__ == "__main__":
    main()
