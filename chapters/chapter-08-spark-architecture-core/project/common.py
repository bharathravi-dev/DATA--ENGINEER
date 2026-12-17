"""Shared bits for Chapter 8: fake FoodRun orders, a local SparkSession, and a helper
that asks Spark's own monitoring REST API how much data each stage shuffled.

FoodRun is a MADE-UP food-delivery app. The same seed always gives the same orders.
"""
import datetime as dt
import json
import os
import random
import urllib.request

PROJECT = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(PROJECT, "work")

RESTAURANTS = {
    1: ("Biryani Junction", "Hyderabad", (250, 900)),
    2: ("Udupi Upahar", "Bangalore", (90, 400)),
    3: ("Punjab Dhaba", "Bangalore", (200, 800)),
    4: ("Slice Street", "Mumbai", (300, 1100)),
    5: ("Chennai Tiffins", "Chennai", (80, 350)),
    6: ("Green Bowl", "Mumbai", (220, 600)),
}
RESTAURANT_WEIGHTS = [20, 25, 15, 18, 12, 10]
STATUSES = ["DELIVERED", "CANCELLED", "OUT_FOR_DELIVERY"]
STATUS_WEIGHTS = [88, 8, 4]
PAYMENTS = ["UPI", "CARD", "CASH"]
PAYMENT_WEIGHTS = [60, 25, 15]
START = dt.date(2026, 3, 1)
ORDER_DDL = ("order_id BIGINT, order_ts TIMESTAMP, order_date DATE, city STRING, restaurant_id INT, "
             "customer_id INT, status STRING, payment_method STRING, items INT, total_amount INT")


def make_orders(n, day=START, first_id=1, seed=7):
    """n FoodRun orders for one day, as a list of tuples matching ORDER_DDL."""
    rng = random.Random(seed)
    rows = []
    for i in range(n):
        rid = rng.choices(list(RESTAURANTS), RESTAURANT_WEIGHTS)[0]
        _, city, (lo, hi) = RESTAURANTS[rid]
        ts = dt.datetime.combine(day, dt.time(8, 0)) + dt.timedelta(seconds=rng.randint(0, 15 * 3600))
        rows.append((first_id + i, ts, day, city, rid, rng.randint(1, 5000),
                     rng.choices(STATUSES, STATUS_WEIGHTS)[0], rng.choices(PAYMENTS, PAYMENT_WEIGHTS)[0],
                     rng.randint(1, 6), rng.randint(lo, hi)))
    return rows


def get_spark(app_name="chapter8", cores=4, ui=True, conf=None):
    """A local SparkSession. local[4] = 1 JVM playing driver AND 4 executor threads."""
    from pyspark.sql import SparkSession

    b = (SparkSession.builder.appName(app_name).master("local[%d]" % cores)
         .config("spark.ui.enabled", "true" if ui else "false")
         .config("spark.ui.showConsoleProgress", "false")
         .config("spark.sql.session.timeZone", "UTC")
         .config("spark.sql.adaptive.enabled", "false")   # AQE off so plans are easy to read (Ch 11 turns it on)
         .config("spark.sql.shuffle.partitions", "8"))
    for k, v in (conf or {}).items():
        b = b.config(k, v)
    spark = b.getOrCreate()
    spark.sparkContext.setLogLevel("ERROR")
    return spark


def ui_api(spark, path):
    """GET a path from Spark's monitoring REST API, e.g. 'stages' or 'jobs'."""
    sc = spark.sparkContext
    url = "%s/api/v1/applications/%s/%s" % (sc.uiWebUrl, sc.applicationId, path)
    with urllib.request.urlopen(url) as r:
        return json.loads(r.read())


def stage_summary(spark, since_stage=-1):
    """Completed stages after `since_stage`: id, tasks, shuffle read/write, input bytes."""
    rows = []
    for s in sorted(ui_api(spark, "stages?status=complete"), key=lambda s: s["stageId"]):
        if s["stageId"] > since_stage:
            rows.append({
                "stage": s["stageId"], "tasks": s["numTasks"], "name": s["name"].split(" at ")[0],
                "input": s.get("inputBytes", 0), "shuffle_write": s.get("shuffleWriteBytes", 0),
                "shuffle_read": s.get("shuffleReadBytes", 0),
                "shuffle_records_written": s.get("shuffleWriteRecords", 0),
            })
    return rows


def last_stage_id(spark):
    st = ui_api(spark, "stages")
    return max([s["stageId"] for s in st], default=-1)


def human(n):
    for unit in ["B", "KB", "MB", "GB"]:
        if n < 1024 or unit == "GB":
            return ("%d B" % n) if unit == "B" else "%.1f %s" % (n, unit)
        n /= 1024.0
