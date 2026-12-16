"""A small FoodRun gold-layer warehouse in DuckDB, used by text-to-SQL, MCP and the mini project."""
from __future__ import annotations

import random
from datetime import datetime, timedelta

from common import CITIES

CUISINES = ["North Indian", "South Indian", "Chinese", "Pizza", "Biryani", "Street Food"]

SCHEMA = {
    "cities": {"city": "VARCHAR", "region": "VARCHAR"},
    "restaurants": {"restaurant_id": "INT", "name": "VARCHAR", "city": "VARCHAR", "cuisine": "VARCHAR"},
    "customers": {"customer_id": "INT", "city": "VARCHAR", "signup_date": "DATE", "phone": "VARCHAR",
                  "email": "VARCHAR"},
    "orders": {"order_id": "INT", "customer_id": "INT", "restaurant_id": "INT", "ordered_at": "TIMESTAMP",
               "status": "VARCHAR", "amount": "DOUBLE", "delivery_minutes": "INT"},
}
PII_COLUMNS = {("customers", "phone"), ("customers", "email")}
DESCRIPTIONS = {
    "orders": "One row per order placed on FoodRun. amount is in INR. delivery_minutes is NULL unless delivered.",
    "restaurants": "Restaurants listed on FoodRun.",
    "customers": "Customers. phone and email are PII and are never returned to agents.",
    "cities": "Cities FoodRun operates in.",
}


def build_warehouse(con, n_orders: int = 6000, seed: int = 36) -> None:
    rnd = random.Random(seed)
    region = {"Bengaluru": "South", "Chennai": "South", "Hyderabad": "South", "Mumbai": "West", "Pune": "West",
              "Delhi": "North"}
    con.execute("CREATE OR REPLACE TABLE cities (city VARCHAR PRIMARY KEY, region VARCHAR)")
    con.executemany("INSERT INTO cities VALUES (?, ?)", [(c, region[c]) for c in CITIES])
    con.execute("CREATE OR REPLACE TABLE restaurants (restaurant_id INT PRIMARY KEY, name VARCHAR, city VARCHAR, "
                "cuisine VARCHAR)")
    names = ["Spice", "Tandoor", "Dosa", "Wok", "Slice", "Dum", "Chaat", "Curry", "Masala", "Grill"]
    rests = []
    for i in range(1, 37):
        city = CITIES[(i - 1) % len(CITIES)]
        rests.append((i, f"{names[i % 10]} {['House', 'Point', 'Corner', 'Express'][i % 4]} {city[:3]}", city,
                      CUISINES[i % len(CUISINES)]))
    con.executemany("INSERT INTO restaurants VALUES (?,?,?,?)", rests)
    con.execute("CREATE OR REPLACE TABLE customers (customer_id INT PRIMARY KEY, city VARCHAR, signup_date DATE, "
                "phone VARCHAR, email VARCHAR)")
    custs = [(i, rnd.choice(CITIES), (datetime(2025, 1, 1) + timedelta(days=rnd.randint(0, 690))).date(),
              f"9{rnd.randint(100000000, 999999999)}", f"cust{i}@example.com") for i in range(1, 801)]
    con.executemany("INSERT INTO customers VALUES (?,?,?,?,?)", custs)
    con.execute("CREATE OR REPLACE TABLE orders (order_id INT PRIMARY KEY, customer_id INT, restaurant_id INT, "
                "ordered_at TIMESTAMP, status VARCHAR, amount DOUBLE, delivery_minutes INT)")
    rows, start = [], datetime(2026, 12, 1)
    for i in range(1, n_orders + 1):
        r = rnd.choice(rests)
        ts = start + timedelta(minutes=rnd.randint(0, 7 * 24 * 60 - 1))
        status = rnd.choices(["delivered", "cancelled", "refunded"], [0.9, 0.07, 0.03])[0]
        mins = round(rnd.triangular(18, 75, 30)) if status != "cancelled" else None
        rows.append((i, rnd.randint(1, 800), r[0], ts, status, round(rnd.uniform(150, 1400), 2), mins))
    con.executemany("INSERT INTO orders VALUES (?,?,?,?,?,?,?)", rows)
