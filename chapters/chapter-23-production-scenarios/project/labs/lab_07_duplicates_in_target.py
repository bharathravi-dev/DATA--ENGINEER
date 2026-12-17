"""Lab 07 (scenario 7): duplicate records in the target table. Three different root causes produce duplicates
in FoodRun's silver orders: a retried append, a join fan-out on a non-unique key, and redelivered events.
Find them, classify the cause from the evidence, clean the table, and stop it happening again."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from delta.tables import DeltaTable  # noqa: E402
from pyspark.sql import Window  # noqa: E402
from pyspark.sql import functions as F  # noqa: E402

from common import fresh, get_spark, title  # noqa: E402

spark = get_spark("lab07")
base = fresh("lab07")
silver = str(base / "silver_orders")
o = (spark.range(1, 10_001).withColumnRenamed("id", "order_id")
     .withColumn("restaurant_id", (F.col("order_id") % 50 + 1).cast("int"))
     .withColumn("amount", (F.col("order_id") % 700 + 100).cast("double"))
     .withColumn("_ingested_at", F.lit("2026-03-05 02:00:00").cast("timestamp"))
     .withColumn("_batch", F.lit("b1")))
o.write.format("delta").save(silver)

# cause 1: the 03-05 batch for orders 9001-10000 was appended twice (retry after a timeout that actually succeeded)
o.where("order_id > 9000").withColumn("_batch", F.lit("b1-retry")) \
    .withColumn("_ingested_at", F.lit("2026-03-05 02:14:00").cast("timestamp")).write.format("delta").mode("append").save(silver)
# cause 2: an enrichment join to a restaurant table that has two rows for restaurant 7 (an SCD2 row without a filter)
rest = spark.createDataFrame([(r, "Pune") for r in range(1, 51)] + [(7, "Pune-old")], "restaurant_id INT, city STRING")
enriched = o.where("order_id <= 2000").join(rest, "restaurant_id").drop("city").withColumn("_batch", F.lit("enrich"))
enriched.where("restaurant_id = 7").write.format("delta").mode("append").save(silver)
# cause 3: the event stream redelivered 30 events after a consumer restart (same payload, later ingest time)
o.where("order_id BETWEEN 5000 AND 5029").withColumn("_batch", F.lit("stream-redelivery")) \
    .withColumn("_ingested_at", F.lit("2026-03-05 03:30:00").cast("timestamp")).write.format("delta").mode("append").save(silver)

t = spark.read.format("delta").load(silver)
title("1. detect: uniqueness check on the business key")
n, d = t.count(), t.select("order_id").distinct().count()
print(f"  {n:,} rows, {d:,} distinct order_ids -> {n - d:,} extra rows")

title("2. classify: what do the duplicate groups have in common?")
dups = t.join(t.groupBy("order_id").count().where("count > 1").select("order_id"), "order_id")
dups.groupBy("_batch").agg(F.count("*").alias("rows"), F.min("order_id").alias("min_id"), F.max("order_id").alias("max_id"),
                           F.countDistinct("restaurant_id").alias("restaurants")).orderBy("_batch").show(truncate=False)
print("  b1-retry: one contiguous id range, one batch, ingested 14 minutes later -> a retried append (scenario 1)")
print("  enrich: only restaurant 7 -> a join fan-out: the dimension has 2 rows for that key")
print("  stream-redelivery: 30 ids, identical payload, later ingest time -> at-least-once delivery without dedup")
print("  Evidence lives in audit columns (_batch, _ingested_at, source file) and DESCRIBE HISTORY. Add them everywhere.")

title("3. clean: keep one row per key, deterministically, in one atomic commit")
w = Window.partitionBy("order_id").orderBy(F.col("_ingested_at").asc(), F.col("_batch").asc())
clean = t.withColumn("rn", F.row_number().over(w)).where("rn = 1").drop("rn")
clean.write.format("delta").mode("overwrite").save(silver)
t = spark.read.format("delta").load(silver)
print(f"  after: {t.count():,} rows, {t.select('order_id').distinct().count():,} distinct; time travel keeps the old version for audit")
assert t.count() == 10_000

title("4. prevent: make the writes idempotent and test the key")
again = o.where("order_id BETWEEN 5000 AND 5029").withColumn("_batch", F.lit("stream-redelivery-2"))
(DeltaTable.forPath(spark, silver).alias("t").merge(again.alias("s"), "t.order_id = s.order_id")
 .whenNotMatchedInsertAll().execute())
print(f"  redelivered again, written with MERGE (insert if not exists): {spark.read.format('delta').load(silver).count():,} rows")
print("  - Retried batches: MERGE or replaceWhere instead of append; or idempotent append with txnAppId/txnVersion.")
print("  - Joins: assert dimension keys are unique (or filter is_current) before joining; test row counts before/after.")
print("  - Streams: dropDuplicatesWithinWatermark / MERGE on event id in foreachBatch.")
print("  - Always: a uniqueness test on the business key after every load (dbt unique, GX, Ch 20 rules).")
spark.stop()
