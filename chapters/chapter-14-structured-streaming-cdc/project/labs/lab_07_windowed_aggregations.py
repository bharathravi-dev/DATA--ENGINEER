"""Lab 07: tumbling, sliding and session windows on a stream (same events for all three)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pyspark.sql import functions as F  # noqa: E402
from common import BOOTSTRAP, fresh, get_spark, recreate_topic, send  # noqa: E402

T = "foodrun.app-events.lab14"
recreate_topic(T, partitions=3)
# customer c1 browses 10:00-10:07, comes back 10:30; c2 is active 10:05-10:18 with small gaps
events = [("c1", "10:00"), ("c1", "10:03"), ("c1", "10:07"), ("c1", "10:30"), ("c1", "10:33"),
          ("c2", "10:05"), ("c2", "10:09"), ("c2", "10:14"), ("c2", "10:18")]
events.append(("clock", "11:30"))   # a later event that moves the watermark past every session (see below)
send(T, [{"customer_id": c, "event_time": f"2026-03-01T{t}:00Z"} for c, t in events], key_field="customer_id")
spark = get_spark("ch14-lab07")
schema = "customer_id STRING, event_time TIMESTAMP"
src = (spark.readStream.format("kafka").option("kafka.bootstrap.servers", BOOTSTRAP).option("subscribe", T)
       .option("startingOffsets", "earliest").load()
       .select(F.from_json(F.col("value").cast("string"), schema).alias("e")).select("e.*")
       .withWatermark("event_time", "15 minutes"))


def run(name, window_col, mode="update"):
    ck = fresh(f"lab07/ck_{name}")
    q = (src.groupBy(window_col.alias("w"), "customer_id").count()
         .select(F.date_format("w.start", "HH:mm").alias("start"), F.date_format("w.end", "HH:mm").alias("end"), "customer_id", "count")
         .writeStream.format("memory").queryName(name).outputMode(mode).option("checkpointLocation", ck)
         .trigger(availableNow=True).start())
    q.awaitTermination()
    rows = sorted((r.customer_id, r.start, r.end, r["count"]) for r in spark.table(name).collect())
    print(f"== {name} ==")
    for r in rows:
        if r[0] != "clock":
            print(f"    {r[0]} [{r[1]}-{r[2]}) events={r[3]}")


run("tumbling_10min", F.window("event_time", "10 minutes"))
print("    Fixed, non-overlapping buckets: every event in exactly one window. Use for per-period metrics.\n")
run("sliding_10min_every_5", F.window("event_time", "10 minutes", "5 minutes"))
print("    Overlapping windows: each event counts in (length / slide) = 2 windows. Use for moving averages.\n")
run("session_gap_10min", F.session_window("event_time", "10 minutes"), mode="append")
print("    A session ends after 10 minutes of inactivity: c1 has two sessions (10:00-10:17 and 10:30-10:43),")
print("    c2 one long one. Window length depends on the data. Use for user sessions, rider shifts, device bursts.")
print("    Session windows need append mode in Spark 4.0: a session is emitted once the watermark passes its end,")
print("    which is why the lab sends a 'clock' event at 11:30 (watermark 11:15). In production time moves on by itself.")
spark.stop()
