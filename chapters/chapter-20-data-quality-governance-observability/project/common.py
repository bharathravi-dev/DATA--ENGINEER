"""Shared helpers for Chapter 20: FoodRun sample data with realistic quality problems, paths, DuckDB.

generate() writes, under work/:
  customers.parquet        2,000 customers with PII (name, email, phone)
  restaurants.parquet      120 restaurants
  orders/order_date=YYYY-MM-DD/part-0.parquet   35 days of orders (2026-02-01 .. 2026-03-07)
  arrivals.csv             when each day's file landed (for freshness)
Known problems are injected on purpose (see PROBLEMS) so every lab has something to find.
"""
import csv
import random
from datetime import date, datetime, timedelta
from pathlib import Path

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

HERE = Path(__file__).resolve().parent
WORK = HERE / "work"
RESULTS = HERE / "results"
START = date(2026, 2, 1)
DAYS = 35
CITIES = ["Bengaluru", "Delhi", "Hyderabad", "Mumbai", "Pune", "Chennai"]
STATUSES = ["delivered"] * 17 + ["cancelled", "refunded"]
FIRST = ["Aarav", "Diya", "Ishaan", "Kavya", "Rohan", "Sneha", "Vikram", "Ananya", "Arjun", "Meera"]
LAST = ["Sharma", "Iyer", "Reddy", "Khan", "Patel", "Nair", "Gupta", "Das", "Rao", "Singh"]

# Problems injected on purpose, by day (index from START) or globally.
PROBLEMS = {
    "null_city_rate": 0.004,          # completeness: city missing on ~0.4% of rows every day
    "negative_amount_day": 30,        # accuracy: a bad deploy writes negative amounts on 2026-03-03
    "duplicate_day": 31,              # uniqueness: a retried load duplicates 150 rows on 2026-03-04
    "volume_drop_day": 33,            # volume: an upstream outage loses ~60% of 2026-03-06's orders
    "late_day": 34,                   # timeliness: 2026-03-07 lands at 09:40 instead of ~02:30
    "orphan_customer_rate": 0.002,    # consistency: customer_id not in customers
    "delivered_before_ordered": 0.003,  # consistency: delivered_at earlier than ordered_at
}


def day(i):
    return START + timedelta(days=i)


def generate(force=False):
    """Create the sample data once (deterministic: seed 20)."""
    if (WORK / "arrivals.csv").exists() and not force:
        return
    rnd = random.Random(20)
    WORK.mkdir(exist_ok=True)
    customers = []
    for cid in range(1, 2001):
        f, last = rnd.choice(FIRST), rnd.choice(LAST)
        customers.append({
            "customer_id": cid, "name": f"{f} {last}",
            "email": f"{f.lower()}.{last.lower()}{cid}@example.com",
            "phone": f"+91 9{rnd.randint(100000000, 999999999)}",
            "city": rnd.choice(CITIES), "signup_date": day(-rnd.randint(1, 700)),
        })
    pq.write_table(pa.Table.from_pylist(customers), WORK / "customers.parquet")
    restaurants = [{"restaurant_id": r, "name": f"Restaurant {r}", "city": CITIES[r % len(CITIES)]} for r in range(1, 121)]
    pq.write_table(pa.Table.from_pylist(restaurants), WORK / "restaurants.parquet")

    arrivals, oid = [], 1_000_000
    for i in range(DAYS):
        d = day(i)
        weekend = d.weekday() >= 5
        n = int(rnd.gauss(1500 if weekend else 1200, 40))
        if i == PROBLEMS["volume_drop_day"]:
            n = int(n * 0.4)
        rows = []
        for _ in range(n):
            oid += 1
            ordered = datetime(d.year, d.month, d.day, rnd.choice([12, 13, 19, 20, 21, rnd.randint(9, 23)]), rnd.randint(0, 59), rnd.randint(0, 59))
            delivered = ordered + timedelta(minutes=rnd.randint(18, 55))
            r = rnd.randint(1, 120)
            row = {"order_id": oid, "customer_id": rnd.randint(1, 2000), "restaurant_id": r,
                   "city": restaurants[r - 1]["city"], "amount": round(rnd.uniform(120, 1400), 2),
                   "status": rnd.choice(STATUSES), "ordered_at": ordered, "delivered_at": delivered}
            if rnd.random() < PROBLEMS["null_city_rate"]:
                row["city"] = None
            if rnd.random() < PROBLEMS["orphan_customer_rate"]:
                row["customer_id"] = rnd.randint(5000, 6000)
            if rnd.random() < PROBLEMS["delivered_before_ordered"]:
                row["delivered_at"] = ordered - timedelta(minutes=rnd.randint(5, 60))
            if row["status"] != "delivered":
                row["delivered_at"] = None
            if i == PROBLEMS["negative_amount_day"] and rnd.random() < 0.08:
                row["amount"] = -row["amount"]
            rows.append(row)
        if i == PROBLEMS["duplicate_day"]:
            rows += rnd.sample(rows, 150)
        out = WORK / "orders" / f"order_date={d}"
        out.mkdir(parents=True, exist_ok=True)
        schema = pa.schema([("order_id", pa.int64()), ("customer_id", pa.int64()), ("restaurant_id", pa.int64()),
                            ("city", pa.string()), ("amount", pa.float64()), ("status", pa.string()),
                            ("ordered_at", pa.timestamp("us")), ("delivered_at", pa.timestamp("us"))])
        pq.write_table(pa.Table.from_pylist(rows, schema=schema), out / "part-0.parquet")
        landed = datetime(d.year, d.month, d.day) + timedelta(days=1, hours=2, minutes=rnd.randint(15, 45))
        if i == PROBLEMS["late_day"]:
            landed = datetime(d.year, d.month, d.day) + timedelta(days=1, hours=9, minutes=40)
        arrivals.append({"order_date": str(d), "landed_at": landed.isoformat(sep=" "), "rows": len(rows)})
    with open(WORK / "arrivals.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["order_date", "landed_at", "rows"])
        w.writeheader()
        w.writerows(arrivals)


def con():
    """A DuckDB connection with views over the sample data."""
    generate()
    c = duckdb.connect()
    c.execute(f"CREATE VIEW orders AS SELECT * FROM read_parquet('{WORK}/orders/*/*.parquet', hive_partitioning=true)")
    c.execute(f"CREATE VIEW customers AS SELECT * FROM read_parquet('{WORK}/customers.parquet')")
    c.execute(f"CREATE VIEW restaurants AS SELECT * FROM read_parquet('{WORK}/restaurants.parquet')")
    c.execute(f"CREATE VIEW arrivals AS SELECT order_date::DATE AS order_date, landed_at::TIMESTAMP AS landed_at, rows "
              f"FROM read_csv_auto('{WORK}/arrivals.csv')")
    return c


def orders_df(d):
    """One day's orders as a pandas DataFrame."""
    generate()
    return pq.read_table(WORK / "orders" / f"order_date={d}" / "part-0.parquet").to_pandas()


def title(s):
    print(f"\n== {s} ==")
