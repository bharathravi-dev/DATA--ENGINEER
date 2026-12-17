"""Lab 09: foreachBatch + MERGE: upserting a stream into a Delta table (and keeping it idempotent).

Order status events arrive several per order; the silver table must hold ONE row per order with the latest status.
Plain append can't do that; foreachBatch lets each micro-batch run a normal batch MERGE.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from delta.tables import DeltaTable  # noqa: E402
from pyspark.sql import Window, functions as F  # noqa: E402
from common import BOOTSTRAP, fresh, get_spark, recreate_topic, send  # noqa: E402

T = "foodrun.order-status.lab14"
recreate_topic(T, partitions=3)
spark = get_spark("ch14-lab09")
silver, ck = fresh("lab09/silver_orders", "lab09/ck")
spark.sql(f"CREATE TABLE delta.`{silver}` (order_id INT, status STRING, seq INT, updated_at TIMESTAMP, city STRING) USING delta")
schema = "order_id INT, status STRING, seq INT, updated_at TIMESTAMP, city STRING"


def upsert(batch_df, batch_id):
    latest = (batch_df.withColumn("rn", F.row_number().over(Window.partitionBy("order_id").orderBy(F.desc("seq"))))
              .filter("rn = 1").drop("rn"))                      # 1. one row per key in the batch
    (DeltaTable.forPath(spark, silver).alias("t")
       .merge(latest.alias("s"), "t.order_id = s.order_id")
       .whenMatchedUpdateAll(condition="s.seq > t.seq")           # 2. never go back in time
       .whenNotMatchedInsertAll()
       .execute())
    m = DeltaTable.forPath(spark, silver).history(1).select("operationMetrics").first()[0]
    log.append((batch_id, batch_df.count(), int(m.get("numTargetRowsInserted", 0)), int(m.get("numTargetRowsUpdated", 0))))


def run():
    q = (spark.readStream.format("kafka").option("kafka.bootstrap.servers", BOOTSTRAP).option("subscribe", T)
         .option("startingOffsets", "earliest").load()
         .select(F.from_json(F.col("value").cast("string"), schema).alias("e")).select("e.*")
         .writeStream.foreachBatch(upsert).option("checkpointLocation", ck).trigger(availableNow=True).start())
    q.awaitTermination()


def ev(oid, seq, status, t):
    return {"order_id": oid, "seq": seq, "status": status, "updated_at": f"2026-03-01T{t}:00Z", "city": "Pune"}


log = []
send(T, [ev(1, 1, "CREATED", "10:00"), ev(2, 1, "CREATED", "10:01"), ev(1, 2, "ACCEPTED", "10:02"), ev(3, 1, "CREATED", "10:03")], key_field="order_id")
run()
send(T, [ev(1, 3, "DELIVERED", "10:30"), ev(2, 2, "CANCELLED", "10:10"), ev(1, 2, "ACCEPTED", "10:02")], key_field="order_id")   # last one is a replayed old event
run()
print("== micro-batches: (batch id, input events, rows inserted, rows updated) ==")
for row in log:
    print(f"    {row}")
print("\n== silver table: one row per order, latest status ==")
for r in spark.read.format("delta").load(silver).orderBy("order_id").collect():
    print(f"    order {r.order_id}: {r.status:10s} seq {r.seq}")
print("\n    The replayed old ACCEPTED event for order 1 didn't overwrite DELIVERED (seq check).")
print("    Idempotency: if a batch is retried after a crash, the same MERGE runs again with the same data and changes")
print("    nothing. For non-idempotent writes inside foreachBatch use txnAppId/txnVersion (lab 05) or batch_id bookkeeping.")
spark.stop()
