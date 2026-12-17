"""Lab 02: Kafka as a source, Delta and Kafka as sinks.

  topic foodrun.orders.lab14 (JSON) --readStream kafka--> bronze Delta (raw value + Kafka metadata)
                                    --from_json-------> silver Delta (typed columns)
                                    --to_json---------> topic foodrun.orders-big.lab14 (orders >= 1000)
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pyspark.sql import functions as F  # noqa: E402
from common import BOOTSTRAP, fresh, get_spark, recreate_topic, send  # noqa: E402

SRC, BIG = "foodrun.orders.lab14", "foodrun.orders-big.lab14"
recreate_topic(SRC, partitions=3)
recreate_topic(BIG, partitions=3)
orders = [{"order_id": i, "city": ["Pune", "Chennai", "Mumbai"][i % 3], "amount": float(200 + (i * 37) % 1200),
           "ts": f"2026-03-01T10:{i % 60:02d}:00Z"} for i in range(1, 301)]
send(SRC, orders, key_field="order_id")
send(SRC, [{"order_id": "oops"}])          # a record that won't match the schema
spark = get_spark("ch14-lab02")

raw = (spark.readStream.format("kafka")
       .option("kafka.bootstrap.servers", BOOTSTRAP)
       .option("subscribe", SRC)
       .option("startingOffsets", "earliest")      # only used the very first time; then the checkpoint decides
       .option("maxOffsetsPerTrigger", 100)         # rate limit: at most 100 records per micro-batch
       .load())
print("== 1. What the Kafka source gives you ==")
raw.printSchema()

bronze_path, bronze_ck = fresh("lab02/bronze_orders", "lab02/ck_bronze")
q = (raw.select(F.col("key").cast("string"), F.col("value").cast("string"), "topic", "partition", "offset",
                F.col("timestamp").alias("kafka_ts"), F.current_timestamp().alias("ingested_at"))
        .writeStream.format("delta").option("checkpointLocation", bronze_ck).trigger(availableNow=True).start(bronze_path))
q.awaitTermination()
batches = [p["numInputRows"] for p in q.recentProgress]
print(f"\n== 2. Bronze: raw records into Delta in {len(batches)} micro-batches {batches} (maxOffsetsPerTrigger=100) ==")
bronze = spark.read.format("delta").load(bronze_path)
print(f"    rows {bronze.count()}, per partition {sorted((r.partition, r['count']) for r in bronze.groupBy('partition').count().collect())}")

schema = "order_id INT, city STRING, amount DOUBLE, ts TIMESTAMP"
silver_path, silver_ck = fresh("lab02/silver_orders", "lab02/ck_silver")
parsed = (spark.readStream.format("delta").load(bronze_path)                     # Delta table as a streaming SOURCE
          .select(F.from_json("value", schema, {"mode": "PERMISSIVE"}).alias("o"), "value", "offset")
          .select("o.*", "value", "offset"))
q = (parsed.filter("order_id IS NOT NULL").drop("value")
           .writeStream.format("delta").option("checkpointLocation", silver_ck).trigger(availableNow=True).start(silver_path))
q.awaitTermination()
silver = spark.read.format("delta").load(silver_path)
print(f"\n== 3. Silver: parsed from the bronze Delta stream: {silver.count()} rows (the bad record has order_id NULL and was filtered) ==")
print(f"    {silver.orderBy('order_id').limit(2).collect()}")

print("\n== 4. Kafka as a sink: big orders to another topic (needs key/value columns) ==")
big_ck = fresh("lab02/ck_big")
q = (spark.readStream.format("delta").load(silver_path).filter("amount >= 1000")
         .select(F.col("order_id").cast("string").alias("key"), F.to_json(F.struct("order_id", "city", "amount")).alias("value"))
         .writeStream.format("kafka").option("kafka.bootstrap.servers", BOOTSTRAP).option("topic", BIG)
         .option("checkpointLocation", big_ck).trigger(availableNow=True).start())
q.awaitTermination()
back = spark.read.format("kafka").option("kafka.bootstrap.servers", BOOTSTRAP).option("subscribe", BIG).load()
print(f"    {back.count()} records in {BIG} (orders with amount >= 1000: {silver.filter('amount >= 1000').count()})")
print("    Kafka sink is at-least-once: a retried micro-batch can write duplicates. Delta sinks are exactly-once.")
spark.stop()
