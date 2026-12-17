"""Shared bits for Chapter 9: FoodRun data and a local SparkSession.

FoodRun is a MADE-UP food-delivery app. Same seed -> same data -> same numbers as the lessons.
"""
import datetime as dt
import os
import random

PROJECT = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(PROJECT, "work")

RESTAURANTS = [
    (1, "Biryani Junction", "Hyderabad", "Biryani"),
    (2, "Udupi Upahar", "Bangalore", "South Indian"),
    (3, "Punjab Dhaba", "Bangalore", "North Indian"),
    (4, "Slice Street", "Mumbai", "Pizza"),
    (5, "Chennai Tiffins", "Chennai", "South Indian"),
    (6, "Green Bowl", "Mumbai", "Salads"),
]
PRICE = {1: (250, 900), 2: (90, 400), 3: (200, 800), 4: (300, 1100), 5: (80, 350), 6: (220, 600)}
REST_DDL = "restaurant_id INT, name STRING, city STRING, cuisine STRING"
ORDER_DDL = ("order_id BIGINT, order_ts TIMESTAMP, restaurant_id INT, customer_id INT, "
             "status STRING, payment_method STRING, items INT, total_amount DOUBLE, coupon STRING")
CUSTOMER_DDL = "customer_id INT, name STRING, city STRING, signup_date DATE, phone STRING"
START = dt.date(2026, 3, 1)


def make_orders(n=10_000, days=7, seed=7):
    """FoodRun orders over `days` days. ~3% have no coupon field filled, a few have NULL payment."""
    rng = random.Random(seed)
    rows = []
    for i in range(n):
        rid = rng.choices([1, 2, 3, 4, 5, 6], [20, 25, 15, 18, 12, 10])[0]
        lo, hi = PRICE[rid]
        day = START + dt.timedelta(days=rng.randrange(days))
        ts = dt.datetime.combine(day, dt.time(8, 0)) + dt.timedelta(seconds=rng.randint(0, 15 * 3600))
        pay = rng.choices(["UPI", "CARD", "CASH", None], [58, 25, 15, 2])[0]
        coupon = rng.choices([None, "WELCOME50", "FOODRUN10"], [85, 5, 10])[0]
        rows.append((1 + i, ts, rid, rng.randint(1, 500),
                     rng.choices(["DELIVERED", "CANCELLED", "OUT_FOR_DELIVERY"], [88, 8, 4])[0],
                     pay, rng.randint(1, 6), float(rng.randint(lo, hi)), coupon))
    return rows


def make_customers(n=500, seed=11):
    rng = random.Random(seed)
    first = ["Asha", "Ravi", "Meena", "Arjun", "Priya", "Karthik", "Divya", "Imran", "Neha", "Suresh"]
    cities = ["Bangalore", "Mumbai", "Hyderabad", "Chennai"]
    rows = []
    for c in range(1, n + 1):
        phone = None if rng.random() < 0.05 else "9%09d" % rng.randint(0, 999_999_999)
        rows.append((c, "%s %d" % (rng.choice(first), c), rng.choice(cities),
                     dt.date(2025, 1, 1) + dt.timedelta(days=rng.randrange(420)), phone))
    return rows


def get_spark(app_name="chapter9", conf=None):
    from pyspark.sql import SparkSession
    b = (SparkSession.builder.appName(app_name).master("local[4]")
         .config("spark.ui.enabled", "false")
         .config("spark.ui.showConsoleProgress", "false")
         .config("spark.sql.session.timeZone", "UTC")
         .config("spark.sql.shuffle.partitions", "4")
         .config("spark.sql.warehouse.dir", os.path.join(WORK, "spark-warehouse"))
         .config("spark.driver.extraJavaOptions", "-Dderby.system.home=" + os.path.join(WORK, "derby")))
    for k, v in (conf or {}).items():
        b = b.config(k, v)
    spark = b.getOrCreate()
    spark.sparkContext.setLogLevel("ERROR")
    return spark


def frames(spark):
    """orders, customers, restaurants DataFrames."""
    return (spark.createDataFrame(make_orders(), ORDER_DDL),
            spark.createDataFrame(make_customers(), CUSTOMER_DDL),
            spark.createDataFrame(RESTAURANTS, REST_DDL))


def short_error(exc, limit=200):
    import re
    lines = [l.strip() for l in str(exc).strip().splitlines() if l.strip()]
    tagged = [l for l in lines if re.search(r"\[[A-Z][A-Z0-9_.]+\]", l)]
    text = (tagged or lines or [repr(exc)])[0]
    return text if len(text) <= limit else text[:limit] + " ..."
