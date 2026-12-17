"""Lab 05: checkpoints and fault tolerance.

A Kafka -> Delta query is made to crash in its 3rd micro-batch (a deliberate failure after the data is written but
before the batch is committed in the checkpoint). On restart Spark re-runs that batch; the Delta sink recognises it
(by query id + batch id) and doesn't write it twice. Then: what's in a checkpoint, and what happens without one.
"""
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pyspark.sql import functions as F  # noqa: E402
from common import BOOTSTRAP, fresh, get_spark, recreate_topic, send  # noqa: E402

T = "foodrun.payments.lab14"
recreate_topic(T, partitions=3)
send(T, [{"payment_id": i, "amount": 100.0 + i} for i in range(1, 601)], key_field="payment_id")
spark = get_spark("ch14-lab05")
out, ck = fresh("lab05/payments", "lab05/ck")
schema = "payment_id INT, amount DOUBLE"


def stream():
    return (spark.readStream.format("kafka").option("kafka.bootstrap.servers", BOOTSTRAP).option("subscribe", T)
            .option("startingOffsets", "earliest").option("maxOffsetsPerTrigger", 150).load()
            .select(F.from_json(F.col("value").cast("string"), schema).alias("p"), "partition", "offset").select("p.*", "partition", "offset"))


crash = {"on": True}


def write_batch(df, batch_id):
    # idempotent Delta write: txnAppId + txnVersion make a re-run of the same batch a no-op
    (df.write.format("delta").mode("append").option("txnAppId", "lab05-payments").option("txnVersion", batch_id).save(out))
    if crash["on"] and batch_id == 2:
        raise RuntimeError("simulated crash after writing batch 2, before the checkpoint commit")


print("== 1. Run until the crash ==")
q = stream().writeStream.foreachBatch(write_batch).option("checkpointLocation", ck).trigger(processingTime="1 second").start()
try:
    q.awaitTermination(60)
except Exception as e:
    print(f"    query failed: {str(e).splitlines()[0][:110]}...")
rows_after_crash = spark.read.format("delta").load(out).count()
offs = sorted(p.name for p in (Path(ck) / "offsets").iterdir() if p.name.isdigit())
coms = sorted(p.name for p in (Path(ck) / "commits").iterdir() if p.name.isdigit())
print(f"    table rows: {rows_after_crash} | checkpoint offsets/ batches {offs} | commits/ batches {coms}")
print("    Batch 2 is in offsets/ (planned) but not in commits/ (not finished): it will be re-run.")

print("\n== 2. Restart with the same checkpoint ==")
crash["on"] = False
q = stream().writeStream.foreachBatch(write_batch).option("checkpointLocation", ck).trigger(availableNow=True).start()
q.awaitTermination()
t = spark.read.format("delta").load(out)
print(f"    table rows: {t.count()} | distinct payment_id: {t.select('payment_id').distinct().count()} | source records: 600")
print("    Batch 2 was re-run with the same offsets; txnVersion=2 was already committed for txnAppId, so Delta skipped")
print("    the duplicate write. Exactly-once = replayable source + checkpointed offsets + idempotent sink.")

print("\n== 3. What's inside the checkpoint ==")
last = sorted(int(p.name) for p in (Path(ck) / "offsets").iterdir() if p.name.isdigit())[-1]
lines = (Path(ck) / "offsets" / str(last)).read_text().splitlines()
print(f"    offsets/{last} line 1: {lines[0]}")
print(f"    offsets/{last} batch metadata keys: {sorted(json.loads(lines[1]).keys())}")
print(f"    offsets/{last} Kafka positions: {lines[-1]}")
print(f"    folders: {sorted(p.name for p in Path(ck).iterdir() if not p.name.startswith('.'))}  (state/ appears for stateful queries)")

print("\n== 4. Lose the checkpoint and the query starts over ==")
shutil.rmtree(ck)
q = stream().writeStream.format("delta").option("checkpointLocation", ck).trigger(availableNow=True).start(out)
q.awaitTermination()
t = spark.read.format("delta").load(out)
print(f"    table rows: {t.count()} for 600 payments -> duplicates. The checkpoint IS the job's memory: back it up with")
print("    the table, never share one between two queries, and keep it when you redeploy code.")
spark.stop()
