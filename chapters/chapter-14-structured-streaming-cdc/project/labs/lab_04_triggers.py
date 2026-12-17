"""Lab 04: triggers: default (as fast as possible), processingTime, availableNow (and the deprecated once)."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import fresh, get_spark  # noqa: E402

spark = get_spark("ch14-lab04")
rate = spark.readStream.format("rate").option("rowsPerSecond", 50).load()


def run(label, **trigger):
    ck = fresh(f"lab04/ck_{label}")
    w = rate.writeStream.format("noop").option("checkpointLocation", ck)
    if trigger:
        w = w.trigger(**trigger)
    q = w.start()
    time.sleep(8)
    prog = [p for p in q.recentProgress if p["numInputRows"] > 0]
    q.stop()
    gaps = []
    for a, b in zip(prog, prog[1:]):
        gaps.append(round((time.mktime(time.strptime(b["timestamp"][:19], "%Y-%m-%dT%H:%M:%S")) -
                           time.mktime(time.strptime(a["timestamp"][:19], "%Y-%m-%dT%H:%M:%S"))), 1))
    rows = [p["numInputRows"] for p in prog]
    print(f"    {label:22s} batches in 8 s: {len(q.recentProgress):3d} | rows per batch {rows[:6]}{'...' if len(rows) > 6 else ''}")


print("== 1. Continuous-running triggers on a 50 rows/s source ==")
run("default (ASAP)")
run("processingTime=3s", processingTime="3 seconds")

print("\n== 2. availableNow: process everything available (in several batches if limits apply), then STOP ==")
inbox, ck, out = fresh("lab04/inbox", "lab04/ck_an", "lab04/out")
Path(inbox).mkdir(parents=True)
for i in range(6):
    (Path(inbox) / f"f{i}.json").write_text('{"x": %d}\n' % i)
t0 = time.time()
q = (spark.readStream.schema("x INT").option("maxFilesPerTrigger", 2).json(inbox)
     .writeStream.format("delta").option("checkpointLocation", ck).trigger(availableNow=True).start(out))
q.awaitTermination()
print(f"    6 files, maxFilesPerTrigger=2 -> {len(q.recentProgress)} batches {[p['numInputRows'] for p in q.recentProgress]}, "
      f"then the query ended by itself after {time.time() - t0:.1f}s")
print("    Use it for 'streaming as incremental batch': schedule the job hourly/daily, pay only while it runs,")
print("    keep exactly-once bookkeeping from the checkpoint. trigger(once=True) is the deprecated version (one big batch).")
spark.stop()
