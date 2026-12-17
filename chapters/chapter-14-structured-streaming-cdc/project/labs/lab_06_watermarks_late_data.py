"""Lab 06: event time, watermarks and late data, made deterministic.

Events go to Kafka in three rounds; after each round the query runs with trigger(availableNow) on the same
checkpoint, so the watermark carries over exactly as it would in a long-running job.
  window: 10-minute tumbling on event time; watermark: 5 minutes; output mode: append (final windows only)
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pyspark.sql import functions as F  # noqa: E402
from common import BOOTSTRAP, fresh, get_spark, recreate_topic, send  # noqa: E402

T = "foodrun.order-times.lab14"
recreate_topic(T, partitions=1)              # 1 partition keeps the walkthrough easy to follow
spark = get_spark("ch14-lab06")
ck, out = fresh("lab06/ck", "lab06/windows")
schema = "order_id INT, city STRING, amount DOUBLE, event_time TIMESTAMP"


def ev(oid, hhmm, amount=100.0):
    return {"order_id": oid, "city": "Pune", "amount": amount, "event_time": f"2026-03-01T{hhmm}:00Z"}


def run(label):
    q = (spark.readStream.format("kafka").option("kafka.bootstrap.servers", BOOTSTRAP).option("subscribe", T)
         .option("startingOffsets", "earliest").load()
         .select(F.from_json(F.col("value").cast("string"), schema).alias("e")).select("e.*")
         .withWatermark("event_time", "5 minutes")
         .groupBy(F.window("event_time", "10 minutes"))
         .agg(F.count("*").alias("orders"), F.sum("amount").alias("revenue"))
         .select(F.date_format("window.start", "HH:mm").alias("win_start"), F.date_format("window.end", "HH:mm").alias("win_end"), "orders", "revenue")
         .writeStream.format("delta").outputMode("append").option("checkpointLocation", ck)
         .trigger(availableNow=True).start(out))
    q.awaitTermination()
    wm = [p["eventTime"].get("watermark") for p in q.recentProgress if p.get("eventTime")]
    dropped = sum(p["stateOperators"][0].get("numRowsDroppedByWatermark", 0) for p in q.recentProgress if p.get("stateOperators"))
    table = sorted((r.win_start, r.win_end, r.orders, r.revenue) for r in spark.read.format("delta").load(out).collect()) \
        if Path(out, "_delta_log").exists() else []
    print(f"  {label}")
    print(f"    watermark after run: {wm[-1][11:16] if wm else '-'} | late rows dropped this run: {dropped}")
    print(f"    final windows written so far: {table}")


print("== Round 1: events at 10:01, 10:04, 10:12 ==")
send(T, [ev(1, "10:01"), ev(2, "10:04"), ev(3, "10:12")])
run("after round 1")
print("    max event time 10:12 -> watermark 10:07. Window 10:00-10:10 isn't final yet (watermark < 10:10): nothing written.")

print("\n== Round 2: events at 10:16, and 10:08 (late but within the watermark), and 10:22 ==")
send(T, [ev(4, "10:16"), ev(5, "10:08", 50.0), ev(6, "10:22")])
run("after round 2")
print("    10:08 >= watermark 10:07, so it still counted in 10:00-10:10. Max now 10:22 -> watermark 10:17:")
print("    10:00-10:10 is closed and written (3 orders). 10:10-10:20 stays open.")

print("\n== Round 3: an event at 10:03 (too late: watermark is 10:17) and one at 10:31 ==")
send(T, [ev(7, "10:03", 999.0), ev(8, "10:31")])
run("after round 3")
print("    10:03's window closed long ago: the event is dropped, not added. Max 10:31 -> watermark 10:26 closes 10:10-10:20.")
print("\n    Watermark = max event time seen - delay. It decides (1) when a window is final (append mode) and (2) when")
print("    state can be deleted. Bigger delay = more late data accepted, more state and later results.")
spark.stop()
