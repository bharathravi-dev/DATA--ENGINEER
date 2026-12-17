"""Shared bits for Chapter 10: nested FoodRun order events and a local SparkSession.

FoodRun is a MADE-UP food-delivery app. The order app sends one JSON event per order, nested like a real API:
{
  "event_id": "e-000001", "event_type": "order_placed", "event_ts": "2026-03-01T12:03:50Z",
  "order": {"order_id": 1, "customer": {"id": 275, "city": "Mumbai", "address": {"pin": "400001", "geo": {"lat": 19.07, "lon": 72.87}}},
            "restaurant": {"id": 4, "name": "Slice Street"},
            "items": [{"sku": "PZ-MARG", "name": "Margherita", "qty": 2, "price": 299.0, "addons": ["cheese"]}, ...],
            "payment": {"method": "UPI", "coupon": null}},
  "tags": {"app_version": "5.2.1", "platform": "android"}          # a map: keys vary per event
}
"""
import datetime as dt
import json
import os
import random

PROJECT = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(PROJECT, "work")

RESTAURANTS = {1: ("Biryani Junction", "Hyderabad"), 2: ("Udupi Upahar", "Bangalore"), 3: ("Punjab Dhaba", "Bangalore"),
               4: ("Slice Street", "Mumbai"), 5: ("Chennai Tiffins", "Chennai"), 6: ("Green Bowl", "Mumbai")}
MENU = {
    1: [("BR-CHK", "Chicken Biryani", 320.0), ("BR-VEG", "Veg Biryani", 250.0), ("BR-RAITA", "Raita", 60.0)],
    2: [("UD-DOSA", "Masala Dosa", 90.0), ("UD-IDLI", "Idli Vada", 70.0), ("UD-COFFEE", "Filter Coffee", 40.0)],
    3: [("PD-BUTTER", "Butter Chicken", 340.0), ("PD-NAAN", "Butter Naan", 50.0), ("PD-LASSI", "Lassi", 80.0)],
    4: [("PZ-MARG", "Margherita", 299.0), ("PZ-FARM", "Farmhouse", 399.0), ("PZ-COKE", "Coke", 60.0)],
    5: [("CT-POORI", "Poori Masala", 80.0), ("CT-PONGAL", "Pongal", 70.0), ("CT-COFFEE", "Filter Coffee", 35.0)],
    6: [("GB-CAESAR", "Caesar Salad", 260.0), ("GB-BOWL", "Quinoa Bowl", 320.0), ("GB-JUICE", "Green Juice", 140.0)],
}
PINS = {"Hyderabad": ("500001", 17.38, 78.48), "Bangalore": ("560001", 12.97, 77.59),
        "Mumbai": ("400001", 19.07, 72.87), "Chennai": ("600001", 13.08, 80.27)}
ADDONS = ["extra_cheese", "no_onion", "extra_spicy", "less_oil"]


def make_events(n=5000, seed=10):
    """n order events as Python dicts (nested). Same seed -> same data -> same numbers as the lessons."""
    rng = random.Random(seed)
    start = dt.datetime(2026, 3, 1, 8, 0)
    events = []
    for i in range(1, n + 1):
        rid = rng.choice(list(RESTAURANTS))
        rname, city = RESTAURANTS[rid]
        pin, lat, lon = PINS[city]
        items = []
        for sku, name, price in rng.sample(MENU[rid], rng.randint(1, 3)):
            items.append({"sku": sku, "name": name, "qty": rng.randint(1, 3), "price": price,
                          "addons": rng.sample(ADDONS, rng.choice([0, 0, 0, 1, 2]))})
        tags = {"app_version": rng.choice(["5.1.0", "5.2.1", "5.3.0"]), "platform": rng.choice(["android", "ios", "web"])}
        if rng.random() < 0.2:
            tags["experiment"] = rng.choice(["free_delivery", "new_checkout"])
        ev = {
            "event_id": "e-%06d" % i,
            "event_type": "order_placed",
            "event_ts": (start + dt.timedelta(seconds=rng.randint(0, 7 * 24 * 3600))).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "order": {
                "order_id": i,
                "customer": {"id": rng.randint(1, 500), "city": city,
                             "address": {"pin": pin, "geo": {"lat": lat, "lon": lon}}},
                "restaurant": {"id": rid, "name": rname},
                "items": items,
                "payment": {"method": rng.choice(["UPI", "UPI", "CARD", "CASH"]),
                            "coupon": rng.choice([None, None, None, None, "FOODRUN10"])},
            },
            "tags": tags,
        }
        events.append(ev)
    return events


def write_jsonl(events, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        for e in events:
            f.write(json.dumps(e) + "\n")
    return path


def get_spark(app_name="chapter10", conf=None):
    from pyspark.sql import SparkSession
    b = (SparkSession.builder.appName(app_name).master("local[4]")
         .config("spark.ui.enabled", "false")
         .config("spark.ui.showConsoleProgress", "false")
         .config("spark.sql.session.timeZone", "UTC")
         .config("spark.sql.shuffle.partitions", "4")
         .config("spark.sql.warehouse.dir", os.path.join(WORK, "spark-warehouse")))
    for k, v in (conf or {}).items():
        b = b.config(k, v)
    spark = b.getOrCreate()
    spark.sparkContext.setLogLevel("ERROR")
    return spark


def events_path():
    """Write the standard 5,000 events once and return the path."""
    p = os.path.join(WORK, "events", "events.jsonl")
    if not os.path.exists(p):
        write_jsonl(make_events(), p)
    return p


def short_error(exc, limit=160):
    s = str(exc).strip().splitlines()[0]
    return s if len(s) <= limit else s[:limit] + " ..."
