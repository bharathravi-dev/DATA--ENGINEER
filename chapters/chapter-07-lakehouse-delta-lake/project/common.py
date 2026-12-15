"""Shared bits for every Chapter 7 script: paths, fake FoodRun orders, a Delta SparkSession.

FoodRun is a MADE-UP food-delivery app. The same seed always gives the same
orders, so your numbers match the ones in the lessons (file sizes can differ
by a few bytes between library versions).
"""
import datetime as dt
import os
import random
import shutil

PROJECT = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(PROJECT, "work")          # labs write here (git-ignored)
LAKE = os.path.join(PROJECT, "lake")          # the mini project writes here (git-ignored)
LANDING = os.path.join(PROJECT, "data", "landing")
RESTAURANTS_CSV = os.path.join(PROJECT, "data", "reference", "restaurants.csv")

# The same 6 restaurants as Chapter 6.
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


def make_orders(n, day=START, first_id=1, seed=7):
    """Return n FoodRun orders for one day as a list of plain dicts."""
    rng = random.Random(seed)
    rows = []
    for i in range(n):
        rid = rng.choices(list(RESTAURANTS), RESTAURANT_WEIGHTS)[0]
        _, city, (lo, hi) = RESTAURANTS[rid]
        ts = dt.datetime.combine(day, dt.time(8, 0)) + dt.timedelta(seconds=rng.randint(0, 15 * 3600))
        rows.append({
            "order_id": first_id + i,
            "order_ts": ts,
            "order_date": day,
            "city": city,
            "restaurant_id": rid,
            "customer_id": rng.randint(1, 5000),
            "status": rng.choices(STATUSES, STATUS_WEIGHTS)[0],
            "payment_method": rng.choices(PAYMENTS, PAYMENT_WEIGHTS)[0],
            "items": rng.randint(1, 6),
            "total_amount": rng.randint(lo, hi),
        })
    return rows


def make_many_days(days, per_day, seed=7):
    """Orders for several days in a row; order ids keep counting up."""
    rows = []
    for d in range(days):
        rows += make_orders(per_day, START + dt.timedelta(days=d), first_id=1 + d * per_day, seed=seed + d)
    return rows


ORDER_DDL = (
    "order_id BIGINT, order_ts TIMESTAMP, order_date DATE, city STRING, restaurant_id INT, "
    "customer_id INT, status STRING, payment_method STRING, items INT, total_amount INT"
)


def fresh_dir(*parts):
    """Delete and re-create a folder under work/, so every lab run starts clean."""
    path = os.path.join(WORK, *parts)
    shutil.rmtree(path, ignore_errors=True)
    os.makedirs(path)
    return path


def human(nbytes):
    for unit in ["B", "KB", "MB", "GB"]:
        if nbytes < 1024 or unit == "GB":
            return "%.1f %s" % (nbytes, unit) if unit != "B" else "%d B" % nbytes
        nbytes /= 1024.0


def folder_size(path):
    """Total bytes of the DATA files in a folder (skips _delta_log, .crc and _SUCCESS)."""
    total = 0
    for root, dirs, files in os.walk(path):
        dirs[:] = [d for d in dirs if not d.startswith("_")]
        for f in files:
            if not f.startswith((".", "_")):
                total += os.path.getsize(os.path.join(root, f))
    return total


def data_files(path):
    """Paths of the data files (parquet) in a table folder, relative to it."""
    out = []
    for root, dirs, files in os.walk(path):
        dirs[:] = [d for d in dirs if not d.startswith("_")]
        for f in files:
            if f.endswith(".parquet") and not f.startswith("."):
                out.append(os.path.relpath(os.path.join(root, f), path))
    return sorted(out)


def get_spark(app_name="chapter7"):
    """A local SparkSession with Delta Lake switched on.

    On Databricks you skip all of this: Delta is already built in, and every
    notebook already has a `spark`.
    """
    from delta import configure_spark_with_delta_pip
    from pyspark.sql import SparkSession

    builder = (
        SparkSession.builder.appName(app_name)
        .master("local[2]")
        # The two lines that turn on Delta Lake in open-source Spark:
        .config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension")
        .config("spark.sql.catalog.spark_catalog", "org.apache.spark.sql.delta.catalog.DeltaCatalog")
        .config("spark.sql.shuffle.partitions", "4")
        .config("spark.ui.enabled", "false")
        .config("spark.ui.showConsoleProgress", "false")
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.sql.warehouse.dir", os.path.join(WORK, "spark-warehouse"))
        .config("spark.driver.extraJavaOptions", "-Dderby.system.home=" + os.path.join(WORK, "derby"))
    )
    # Downloads the Delta jars from Maven the first time (about 6 MB), then caches them.
    spark = configure_spark_with_delta_pip(builder).getOrCreate()
    spark.sparkContext.setLogLevel("ERROR")
    return spark


def short_error(exc, limit=220):
    """First line of a Spark error, trimmed, so lab output stays readable."""
    import re

    lines = [l.strip() for l in str(exc).strip().splitlines() if l.strip()]
    # Prefer the line with Spark's error class, e.g. "[DELTA_...] ...".
    tagged = [l for l in lines if re.search(r"\[[A-Z][A-Z0-9_.]+\]", l)]
    text = (tagged or lines or [repr(exc)])[0]
    text = re.sub(r"^.*?(\[[A-Z][A-Z0-9_.]+\])", r"\1", text)
    return text if len(text) <= limit else text[:limit] + " ..."


def history(spark, path, metrics=()):
    """Print DESCRIBE HISTORY for a Delta table: version, operation and chosen metrics."""
    rows = spark.sql("DESCRIBE HISTORY delta.`%s`" % path).orderBy("version").collect()
    for r in rows:
        m = r["operationMetrics"] or {}
        shown = ", ".join("%s=%s" % (k, m[k]) for k in metrics if k in m)
        print("    v%-3d %-22s %s" % (r["version"], r["operation"], shown))
