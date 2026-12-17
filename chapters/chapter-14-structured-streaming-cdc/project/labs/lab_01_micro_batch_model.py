"""Lab 01: the micro-batch model: an unbounded table, incremental queries, progress reports.

1. rate source -> memory sink, processingTime trigger: watch micro-batches tick
2. a folder of JSON files as a stream: each run picks up only NEW files (tracked in the checkpoint)
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pyspark.sql import functions as F  # noqa: E402
from common import WORK, fresh, get_spark  # noqa: E402

spark = get_spark("ch14-lab01")

print("== 1. rate source (10 rows/s) -> running count, every 2 seconds ==")
ck = fresh("lab01/ck_rate")
rate = spark.readStream.format("rate").option("rowsPerSecond", 10).load()          # columns: timestamp, value
q = (rate.withColumn("even", F.col("value") % 2 == 0).groupBy("even").count()
         .writeStream.format("memory").queryName("rate_counts").outputMode("complete")
         .option("checkpointLocation", ck).trigger(processingTime="2 seconds").start())
time.sleep(9)
for p in q.recentProgress:
    if p["numInputRows"] or p["batchId"] < 5:
        print(f"    batch {p['batchId']}: input rows {p['numInputRows']:3d}, input rate {p.get('inputRowsPerSecond', 0):6.1f}/s, "
              f"processed {p.get('processedRowsPerSecond', 0):7.1f}/s, batch duration {p['durationMs'].get('triggerExecution', 0)} ms")
print("    result table:", sorted((r.even, r["count"]) for r in spark.table("rate_counts").collect()))
q.stop()

print("\n== 2. A folder as a stream: only new files are processed ==")
inbox, ck2, out = fresh("lab01/inbox", "lab01/ck_files", "lab01/out_orders")
Path(inbox).mkdir(parents=True)
schema = "order_id INT, city STRING, amount DOUBLE, ts TIMESTAMP"


def drop_file(name, rows):
    tmp = Path(inbox) / f".{name}.tmp"
    tmp.write_text("\n".join(json.dumps(r) for r in rows))
    tmp.rename(Path(inbox) / name)          # atomic rename: the stream never sees a half-written file


def run_once():
    q = (spark.readStream.schema(schema).json(inbox)
            .writeStream.format("delta").option("checkpointLocation", ck2)
            .trigger(availableNow=True).start(out))
    q.awaitTermination()
    return q.lastProgress["numInputRows"] if q.lastProgress else 0


drop_file("orders-001.json", [{"order_id": i, "city": "Pune", "amount": 100.0 + i, "ts": "2026-03-01T10:00:00Z"} for i in range(1, 4)])
drop_file("orders-002.json", [{"order_id": i, "city": "Chennai", "amount": 200.0 + i, "ts": "2026-03-01T10:05:00Z"} for i in range(4, 6)])
print(f"    run 1 (2 files): processed {run_once()} rows -> table has {spark.read.format('delta').load(out).count()}")
print(f"    run 2 (no new files): processed {run_once()} rows")
drop_file("orders-003.json", [{"order_id": 6, "city": "Mumbai", "amount": 300.0, "ts": "2026-03-01T10:10:00Z"}])
print(f"    run 3 (1 new file): processed {run_once()} rows -> table has {spark.read.format('delta').load(out).count()}")
print(f"    checkpoint folders: {sorted(p.name for p in Path(ck2).iterdir() if p.is_dir())}")
print("    The same query code works for batch (spark.read) and streaming (spark.readStream): Spark runs it")
print("    incrementally over the 'unbounded table' and remembers what it has already processed in the checkpoint.")
spark.stop()
