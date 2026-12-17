"""Shared helpers for Chapter 12 labs and the mini project.

get_spark() starts local Spark with Delta Lake and the SQLite JDBC driver
(downloaded once from Maven Central by spark.jars.packages).
"""
import os
import sqlite3
import random
import datetime as dt
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORK = HERE / "work"
SQLITE_JDBC = "org.xerial:sqlite-jdbc:3.46.1.3"


def get_spark(app_name="ch12", cores=4, conf=None):
    from pyspark.sql import SparkSession
    from delta import configure_spark_with_delta_pip

    os.environ.setdefault("PYARROW_IGNORE_TIMEZONE", "1")
    b = (
        SparkSession.builder.master(f"local[{cores}]")
        .appName(app_name)
        .config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension")
        .config("spark.sql.catalog.spark_catalog", "org.apache.spark.sql.delta.catalog.DeltaCatalog")
        .config("spark.sql.shuffle.partitions", "8")
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.ui.showConsoleProgress", "false")
    )
    for k, v in (conf or {}).items():
        b = b.config(k, v)
    spark = configure_spark_with_delta_pip(b, extra_packages=[SQLITE_JDBC]).getOrCreate()
    spark.sparkContext.setLogLevel("ERROR")
    return spark


def jdbc_url(db_path):
    return f"jdbc:sqlite:{db_path}"


CITIES = ["Bengaluru", "Chennai", "Hyderabad", "Mumbai", "Pune", "Delhi", "Kochi"]
STATUSES = ["DELIVERED"] * 8 + ["CANCELLED", "REFUNDED"]


def make_orders_db(db_path, n=200_000, first_id=1, start=dt.datetime(2026, 3, 1), seed=7, append=False):
    """Create (or append to) a SQLite 'operational' orders table, like an app's OLTP database.

    order_id is dense and increasing (good for partitionColumn); restaurant_id 1..500.
    """
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists() and not append:
        db_path.unlink()
    rng = random.Random(seed)
    con = sqlite3.connect(db_path)
    con.execute(
        """CREATE TABLE IF NOT EXISTS orders (
             order_id INTEGER PRIMARY KEY, customer_id INTEGER, restaurant_id INTEGER,
             city TEXT, status TEXT, total_amount REAL, created_at TEXT, updated_at TEXT)"""
    )
    rows = []
    for i in range(first_id, first_id + n):
        ts = start + dt.timedelta(seconds=rng.randint(0, 86_399))
        rows.append((i, rng.randint(1, 50_000), rng.randint(1, 500), rng.choice(CITIES), rng.choice(STATUSES),
                     round(rng.uniform(80, 1500), 2), ts.isoformat(sep=" "), ts.isoformat(sep=" ")))
    con.executemany("INSERT INTO orders VALUES (?,?,?,?,?,?,?,?)", rows)
    con.commit()
    con.close()
    return db_path


def human(n):
    n = float(n or 0)
    for unit in ["B", "KB", "MB", "GB", "TB"]:
        if abs(n) < 1024 or unit == "TB":
            return f"{n:.1f} {unit}" if unit != "B" else f"{int(n)} B"
        n /= 1024
