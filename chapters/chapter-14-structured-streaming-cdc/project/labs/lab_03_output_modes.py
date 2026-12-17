"""Lab 03: output modes append, update and complete on the same aggregation, batch by batch."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pyspark.sql import functions as F  # noqa: E402
from common import fresh, get_spark  # noqa: E402

spark = get_spark("ch14-lab03")
inbox = fresh("lab03/inbox")
Path(inbox).mkdir(parents=True)
schema = "order_id INT, city STRING, amount DOUBLE"
batches = [[(1, "Pune", 100.0), (2, "Chennai", 200.0)], [(3, "Pune", 50.0)], [(4, "Mumbai", 70.0), (5, "Pune", 30.0)]]


def by_city(df):
    return df.groupBy("city").agg(F.count("*").alias("orders"), F.sum("amount").alias("revenue"))


print("== For each mode: what the sink receives after each micro-batch ==")
for mode in ["complete", "update", "append"]:
    ck = fresh(f"lab03/ck_{mode}")
    for f in Path(inbox).glob("*.csv"):
        f.unlink()
    received = []

    def capture(df, batch_id):
        received.append((batch_id, sorted(tuple(r) for r in df.collect())))

    stream = spark.readStream.schema(schema).csv(inbox)
    try:
        for i, rows in enumerate(batches):
            (Path(inbox) / f"b{i}.csv").write_text("\n".join(",".join(map(str, r)) for r in rows))
            q = (by_city(stream).writeStream.outputMode(mode).foreachBatch(capture)
                 .option("checkpointLocation", ck).trigger(availableNow=True).start())
            q.awaitTermination()
        print(f"  {mode}:")
        for bid, rows in received:
            print(f"    batch {bid}: {rows}")
    except Exception as e:
        print(f"  {mode}: REJECTED -> {type(e).__name__}: {str(e).splitlines()[0][:150]}")

print("\n  complete = whole result table every time (small aggregates only; needs all state).")
print("  update   = only rows that changed in this batch (upsert them into the sink: foreachBatch + MERGE).")
print("  append   = only final rows that will never change: for aggregations that needs a watermark (lesson 06).")
spark.stop()
