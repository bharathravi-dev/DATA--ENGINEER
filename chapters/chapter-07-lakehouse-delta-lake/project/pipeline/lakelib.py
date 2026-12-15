"""Shared bits for the mini lakehouse: table paths, the silver schema and the gold update.

The gold update lives here (not in 03_gold_cdf.py) because 04_bad_write_and_restore.py
runs it too.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import LAKE, LANDING, get_spark, short_error  # noqa: E402,F401

BRONZE = os.path.join(LAKE, "bronze_events")
SILVER = os.path.join(LAKE, "silver_orders")
GOLD = os.path.join(LAKE, "gold_daily_city")
STATE_FILE = os.path.join(LAKE, "_state", "gold_last_silver_version.json")

EVENT_DDL = (
    "event_id STRING, order_id BIGINT, status STRING, event_ts STRING, order_ts STRING, "
    "order_date STRING, city STRING, restaurant_id INT, customer_id INT, total_amount INT"
)


def table_version(spark, path):
    return spark.sql("DESCRIBE HISTORY delta.`%s` LIMIT 1" % path).collect()[0]["version"]


def last_metrics(spark, path, keys):
    row = spark.sql("DESCRIBE HISTORY delta.`%s` LIMIT 1" % path).collect()[0]
    m = row["operationMetrics"] or {}
    return row["version"], row["operation"], ", ".join("%s=%s" % (k, m.get(k, "-")) for k in keys)


def read_state():
    if not os.path.exists(STATE_FILE):
        return None
    with open(STATE_FILE) as f:
        return json.load(f)["silver_version"]


def write_state(version):
    os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
    with open(STATE_FILE, "w") as f:
        json.dump({"silver_version": version}, f)


def gold_for_dates(spark, dates):
    """Rebuild gold rows for some order dates, from the CURRENT silver table."""
    from pyspark.sql import functions as F

    silver = spark.read.format("delta").load(SILVER)
    if dates is not None:
        silver = silver.filter(F.col("order_date").isin(dates))
    return (
        silver.groupBy("order_date", "city")
        .agg(
            F.count("*").alias("orders"),
            F.sum(F.when(F.col("status") == "DELIVERED", 1).otherwise(0)).alias("delivered"),
            F.sum(F.when(F.col("status") == "REFUNDED", 1).otherwise(0)).alias("refunded"),
            F.sum(F.when(F.col("status") == "DELIVERED", F.col("total_amount")).otherwise(0)).alias("revenue"),
        )
    )


def update_gold(spark):
    """Read silver's change data feed since last time; rebuild only the dates that changed."""
    from pyspark.sql import functions as F

    current = table_version(spark, SILVER)
    last = read_state()

    # 1. First run: build gold from all of silver.
    if last is None or not os.path.exists(GOLD):
        gold_for_dates(spark, None).write.format("delta").mode("overwrite").save(GOLD)
        write_state(current)
        print("    first run: built gold from all of silver (silver v%d)" % current)
        return

    # 2. Nothing new in silver since last time.
    if last >= current:
        print("    silver is still at v%d, already processed: nothing to do" % current)
        return

    # 3. Which order dates changed? Ask the change data feed.
    changes = (
        spark.read.format("delta")
        .option("readChangeFeed", "true")
        .option("startingVersion", last + 1)
        .load(SILVER)
    )
    counts = {r["_change_type"]: r["count"] for r in changes.groupBy("_change_type").count().collect()}
    dates = sorted(str(r["order_date"]) for r in changes.select("order_date").distinct().collect())
    print("    silver v%d -> v%d changes: %s" % (last + 1, current, dict(sorted(counts.items()))))
    if not dates:
        write_state(current)
        print("    no rows changed: gold untouched")
        return

    # 4. Rebuild just those dates and swap them in with replaceWhere.
    where = "order_date IN (%s)" % ", ".join("DATE'%s'" % d for d in dates)
    (
        gold_for_dates(spark, dates)
        .write.format("delta").mode("overwrite")
        .option("replaceWhere", where)
        .save(GOLD)
    )
    write_state(current)
    print("    rebuilt gold for %d date(s): %s" % (len(dates), ", ".join(dates)))


def show_gold(spark):
    from pyspark.sql import functions as F

    rows = (
        spark.read.format("delta").load(GOLD)
        .groupBy("order_date")
        .agg(F.sum("orders").alias("orders"), F.sum("delivered").alias("delivered"),
             F.sum("refunded").alias("refunded"), F.sum("revenue").alias("revenue"))
        .orderBy("order_date").collect()
    )
    print("    %-12s %7s %10s %9s %10s" % ("order_date", "orders", "delivered", "refunded", "revenue"))
    for r in rows:
        print("    %-12s %7d %10d %9d %10d" % (r["order_date"], r["orders"], r["delivered"], r["refunded"], r["revenue"]))
