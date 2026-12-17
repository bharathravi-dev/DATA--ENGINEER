"""Lab for lessons 05-06: data skew. Detect it, then fix it with salting, AQE skew join, and broadcast."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pyspark.sql import functions as F

from common import *  # noqa: F401,F403

spark = get_spark("lab05", conf={"spark.sql.shuffle.partitions": "16", "spark.sql.autoBroadcastJoinThreshold": "-1"})
o = spark.read.parquet(write_once(orders_df(spark, skew=True), os.path.join(WORK, "orders_skewed")))
r = spark.read.parquet(write_once(restaurants_df(spark), os.path.join(WORK, "restaurants")))
# make the right side bigger per key, so the skewed key has real work on both sides
menu = r.crossJoin(spark.range(20).withColumnRenamed("id", "item_no")).withColumn("price", (F.col("item_no") * 10 + 100).cast("double"))

print("== 1. Detect: the key distribution ==")
top = o.groupBy("restaurant_id").count().orderBy(F.desc("count")).limit(3).collect()
total = o.count()
for row in top:
    print("    restaurant %4d: %9d orders (%.1f%%)" % (row[0], row[1], 100 * row[1] / total))

def q(df):
    # carry real order columns through the shuffle: a column holding only the key compresses to almost nothing
    return lambda: df.agg(F.count("*"), F.sum("price"), F.sum("total_amount"), F.max("order_id")).collect()

print("\n== 2. Skewed sort-merge join: one task does most of the work ==")
base = o.join(menu, "restaurant_id")
show(measure(spark, "skewed SMJ (AQE off)", q(base)))

print("\n== 3. Fix A: salting ==")
SALT = 16
o_s = o.withColumn("salt", (F.abs(F.xxhash64("order_id")) % SALT).cast("int"))
menu_s = menu.crossJoin(spark.range(SALT).withColumnRenamed("id", "salt").withColumn("salt", F.col("salt").cast("int")))
salted = o_s.join(menu_s, ["restaurant_id", "salt"])
show(measure(spark, "salted SMJ (16 salts)", q(salted)))

print("\n== 4. Fix B: AQE skew join (spark.sql.adaptive.skewJoin.enabled) ==")
spark.conf.set("spark.sql.adaptive.enabled", "true")
spark.conf.set("spark.sql.adaptive.coalescePartitions.enabled", "false")   # keep 16 partitions to compare fairly
# defaults only call a partition skewed above 256 MB (and 5x the median); our laptop data is small, so scale down:
spark.conf.set("spark.sql.adaptive.skewJoin.skewedPartitionThresholdInBytes", "1m")
spark.conf.set("spark.sql.adaptive.advisoryPartitionSizeInBytes", "512k")
show(measure(spark, "AQE skew join", q(o.join(menu, "restaurant_id"))))
df = o.join(menu, "restaurant_id"); df.agg(F.count("*")).collect()
spark.conf.set("spark.sql.adaptive.enabled", "false")

print("\n== 5. Fix C: broadcast the small side (no shuffle, so no skewed partition) ==")
show(measure(spark, "broadcast hash join", q(o.join(F.broadcast(menu), "restaurant_id"))))

print("\n== 6. Same answer every way? ==")
print("   ", q(base)()[0], q(salted)()[0])
spark.stop()
