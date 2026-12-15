"""Silver: one row per order, with its LATEST status, kept up to date with MERGE.

1. drop duplicate events (same event_id),
2. keep the latest event per order (row_number over event_ts),
3. MERGE into silver: update only when the incoming event is newer.
Step 3's condition makes the job safe to re-run. Silver has the change data
feed switched on, so gold can ask "what changed?".
"""
import os

from delta.tables import DeltaTable
from lakelib import BRONZE, SILVER, get_spark, last_metrics
from pyspark.sql import Window
from pyspark.sql import functions as F

spark = get_spark("silver")

# 1. Create silver once, with the change data feed on from version 0.
if not os.path.exists(os.path.join(SILVER, "_delta_log")):
    spark.sql("""
        CREATE TABLE delta.`%s` (
          order_id BIGINT, order_date DATE, order_ts TIMESTAMP, city STRING,
          restaurant_id INT, customer_id INT, total_amount INT, status STRING,
          last_event_ts TIMESTAMP, last_event_id STRING
        ) USING DELTA
        TBLPROPERTIES (delta.enableChangeDataFeed = true)
    """ % SILVER)
    print("    created silver with delta.enableChangeDataFeed = true")

# 2. Clean the bronze events.
bronze = spark.read.format("delta").load(BRONZE)
events = bronze.dropDuplicates(["event_id"])
print("    bronze events: %d, after dropping duplicate event_ids: %d" % (bronze.count(), events.count()))

latest = (
    events
    .withColumn("rn", F.row_number().over(Window.partitionBy("order_id").orderBy(F.col("event_ts").desc())))
    .filter("rn = 1")
    .select(
        "order_id",
        F.to_date("order_date").alias("order_date"),
        F.to_timestamp("order_ts").alias("order_ts"),
        "city", "restaurant_id", "customer_id", "total_amount", "status",
        F.to_timestamp("event_ts").alias("last_event_ts"),
        F.col("event_id").alias("last_event_id"),
    )
)
print("    orders (latest event each): %d" % latest.count())

# 3. MERGE: insert new orders, update an order only if this event is NEWER.
(
    DeltaTable.forPath(spark, SILVER).alias("t")
    .merge(latest.alias("s"), "t.order_id = s.order_id")
    .whenMatchedUpdateAll(condition="s.last_event_ts > t.last_event_ts")
    .whenNotMatchedInsertAll()
    .execute()
)
version, op, metrics = last_metrics(
    spark, SILVER, ["numTargetRowsInserted", "numTargetRowsUpdated", "numTargetRowsCopied"])
print("    silver v%d %s: %s" % (version, op, metrics))

counts = {r["status"]: r["count"] for r in spark.read.format("delta").load(SILVER).groupBy("status").count().collect()}
print("    silver by status: %s" % dict(sorted(counts.items())))
