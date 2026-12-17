"""Stand-in for an ingestion tool (Fivetran / Airbyte / ADF copy): loads FoodRun's operational data into the
`raw` schema of the DuckDB "warehouse", the way those tools land source tables untouched, plus a _loaded_at column.

  python ingest.py day1      first sync: customers, restaurants, orders 2026-03-01..03-03
  python ingest.py day2      next sync: new orders 03-04..03-05, some old orders refunded (updated), restaurant 5
                             moves city, a new restaurant, a customer changes email
  python ingest.py bad       inject bad data (negative amount, unknown status, orphan customer) to make tests fail
"""
import os
import random
import sys
from datetime import datetime, timedelta
from pathlib import Path

import duckdb

HERE = Path(__file__).resolve().parent
DB = Path(os.environ.get("FOODRUN_DUCKDB", HERE / "work" / "foodrun.duckdb"))
CITIES = ["Pune", "Chennai", "Mumbai", "Delhi", "Bengaluru"]
PAY = ["upi", "card", "cash", "wallet"]


def connect():
    DB.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(DB))
    con.execute("CREATE SCHEMA IF NOT EXISTS raw")
    return con


def orders_for(rng, day, n, first_id, n_customers, n_restaurants):
    out = []
    for i in range(n):
        t = day + timedelta(seconds=rng.randrange(86400))
        status = rng.choices(["delivered", "cancelled", "placed"], [0.9, 0.07, 0.03])[0]
        out.append((first_id + i, rng.randint(1, n_customers), rng.randint(1, n_restaurants), t,
                    rng.randint(8000, 150000), status, rng.choice(PAY), t + timedelta(minutes=40)))
    return out


def day1(con):
    rng = random.Random(17)
    for t in ["customers", "restaurants", "orders"]:
        con.execute(f"DROP TABLE IF EXISTS raw.{t}")
    con.execute("CREATE TABLE raw.customers (id INT, full_name VARCHAR, email VARCHAR, city VARCHAR, created_at TIMESTAMP, _loaded_at TIMESTAMP)")
    con.execute("CREATE TABLE raw.restaurants (id INT, name VARCHAR, city VARCHAR, cuisine VARCHAR, updated_at TIMESTAMP, _loaded_at TIMESTAMP)")
    con.execute("""CREATE TABLE raw.orders (id INT, customer_id INT, restaurant_id INT, ordered_at TIMESTAMP, amount_cents INT,
                   status VARCHAR, payment_method VARCHAR, updated_at TIMESTAMP, _loaded_at TIMESTAMP)""")
    now = datetime(2026, 3, 4, 1, 0)
    con.executemany("INSERT INTO raw.customers VALUES (?,?,?,?,?,?)",
                    [(i, f"Customer {i}", f"c{i}@example.com", rng.choice(CITIES), datetime(2025, 1, 1) + timedelta(days=i % 400), now)
                     for i in range(1, 501)])
    con.executemany("INSERT INTO raw.restaurants VALUES (?,?,?,?,?,?)",
                    [(i, f"Restaurant {i}", CITIES[i % 5], rng.choice(["south indian", "north indian", "pizza", "chinese", "biryani"]),
                      datetime(2026, 1, 1), now) for i in range(1, 31)])
    rows, oid = [], 1
    for d in range(3):
        o = orders_for(rng, datetime(2026, 3, 1) + timedelta(days=d), 1000, oid, 500, 30)
        rows += o
        oid += len(o)
    con.executemany("INSERT INTO raw.orders VALUES (?,?,?,?,?,?,?,?,?)", [r + (now,) for r in rows])
    return len(rows)


def day2(con):
    rng = random.Random(18)
    now = datetime(2026, 3, 6, 1, 0)
    first = con.execute("SELECT max(id) + 1 FROM raw.orders").fetchone()[0]
    rows = []
    for d in range(2):
        o = orders_for(rng, datetime(2026, 3, 4) + timedelta(days=d), 1000, first + len(rows), 500, 31)
        rows += o
    con.executemany("INSERT INTO raw.orders VALUES (?,?,?,?,?,?,?,?,?)", [r + (now,) for r in rows])
    # a connector syncing in "update" mode: changed source rows are replaced in place with a new updated_at
    con.execute("""UPDATE raw.orders SET status = 'refunded', updated_at = TIMESTAMP '2026-03-05 18:00:00', _loaded_at = ?
                   WHERE id IN (SELECT id FROM raw.orders WHERE status = 'delivered' AND ordered_at < '2026-03-02' ORDER BY id LIMIT 25)""", [now])
    con.execute("UPDATE raw.restaurants SET city = 'Hyderabad', updated_at = TIMESTAMP '2026-03-05 09:00:00', _loaded_at = ? WHERE id = 5", [now])
    con.execute("INSERT INTO raw.restaurants VALUES (31, 'Restaurant 31', 'Pune', 'pizza', TIMESTAMP '2026-03-04 08:00:00', ?)", [now])
    con.execute("UPDATE raw.customers SET email = 'c7.new@example.com', _loaded_at = ? WHERE id = 7", [now])
    return len(rows)


def bad(con):
    now = datetime(2026, 3, 6, 2, 0)
    con.executemany("INSERT INTO raw.orders VALUES (?,?,?,?,?,?,?,?,?)", [
        (900001, 1, 1, datetime(2026, 3, 5, 12), -500, "delivered", "upi", datetime(2026, 3, 5, 12), now),
        (900002, 2, 1, datetime(2026, 3, 5, 13), 12000, "lost_in_space", "card", datetime(2026, 3, 5, 13), now),
        (900003, 99999, 1, datetime(2026, 3, 5, 14), 12000, "delivered", "card", datetime(2026, 3, 5, 14), now)])


if __name__ == "__main__":
    step = sys.argv[1] if len(sys.argv) > 1 else "day1"
    con = connect()
    n = {"day1": day1, "day2": day2, "bad": bad}[step](con)
    counts = {t: con.execute(f"SELECT count(*) FROM raw.{t}").fetchone()[0] for t in ["customers", "restaurants", "orders"]}
    print(f"ingest {step}: {counts}")
    con.close()
