"""Lab 06 (scenario 6): executor and driver out-of-memory errors. Reproduce the common causes safely on a small
JVM and read the evidence: collecting to the driver, a skewed group with collect_list, and spill when memory is
tight. Then the fixes that remove the cause instead of just adding memory."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pyspark.sql import functions as F  # noqa: E402

from common import get_spark, orders, stage_metrics, title  # noqa: E402

spark = get_spark("lab06", cores=2, conf={"spark.driver.memory": "1g", "spark.driver.maxResultSize": "16m",
                                          "spark.sql.adaptive.enabled": "false", "spark.memory.fraction": "0.3"})
df = orders(spark, 3_000_000, skew=True)

title("1. driver OOM: collect() pulls the whole dataset into one JVM")
try:
    rows = df.collect()
    print(f"  collected {len(rows):,} rows (would be fatal at real sizes)")
except Exception as e:  # noqa: BLE001
    msg = str(e)
    key = "maxResultSize" if "maxResultSize" in msg else type(e).__name__
    line = next((ln for ln in msg.splitlines() if "maxResultSize" in ln), msg.splitlines()[0])
    print(f"  failed as expected ({key}): {line.strip()[:170]}")
print("  Fix: never collect big data. Aggregate in Spark and collect the small result, write to a table, or use")
print("  toLocalIterator()/limit for inspection. maxResultSize is the guard that turns a crash into a clear error.")

title("2. one huge group: collect_list per restaurant with 60% of rows on one key")
before = stage_metrics(spark)
try:
    big = df.groupBy("restaurant_id").agg(F.collect_list("order_id").alias("ids")).select(F.max(F.size("ids"))).first()[0]
    print(f"  survived on this JVM; largest list has {big:,} elements held in ONE task's memory")
except Exception as e:  # noqa: BLE001
    print(f"  failed: {str(e).splitlines()[0][:150]}")
after = stage_metrics(spark)
print(f"  spill during the job: memory {(after['memoryBytesSpilled'] - before['memoryBytesSpilled']) / 1e6:,.0f} MB, "
      f"disk {(after['diskBytesSpilled'] - before['diskBytesSpilled']) / 1e6:,.0f} MB")
print("  At production size the skewed task's array no longer fits: 'Container killed by YARN for exceeding memory")
print("  limits' / 'ExecutorLostFailure (... OOMKilled)' / java.lang.OutOfMemoryError: Java heap space.")

title("3. the fix: don't build giant per-key objects; aggregate what you need")
before = stage_metrics(spark)
res = df.groupBy("restaurant_id").agg(F.count("*").alias("orders"), F.approx_count_distinct("customer_id").alias("customers")) \
    .orderBy(F.desc("orders")).first()
after = stage_metrics(spark)
print(f"  restaurant {res.restaurant_id}: {res.orders:,} orders, ~{res.customers:,} customers; "
      f"spill {(after['memoryBytesSpilled'] - before['memoryBytesSpilled']) / 1e6:,.0f} MB")

title("4. spill: a wide sort with little memory per task")
before = stage_metrics(spark)
df.repartition(2).sortWithinPartitions("customer_id", "amount").write.format("noop").mode("overwrite").save()
after = stage_metrics(spark)
print(f"  sorting 3M rows in 2 tasks: memory spilled {(after['memoryBytesSpilled'] - before['memoryBytesSpilled']) / 1e6:,.0f} MB, "
      f"disk {(after['diskBytesSpilled'] - before['diskBytesSpilled']) / 1e6:,.0f} MB")
before = stage_metrics(spark)
df.repartition(32).sortWithinPartitions("customer_id", "amount").write.format("noop").mode("overwrite").save()
after = stage_metrics(spark)
print(f"  same sort in 32 tasks: memory spilled {(after['memoryBytesSpilled'] - before['memoryBytesSpilled']) / 1e6:,.0f} MB")
print("  Spill is the warning before OOM: more, smaller partitions (shuffle partitions / AQE), less data per row,")
print("  fewer cached DataFrames. Only then more memory per executor (or fewer cores per executor).")

title("5. checklist for an OOM ticket")
for line in ["Which JVM died? Driver (collect, toPandas, big broadcast, too many tasks/files to track) or executor?",
             "Which stage and task? One task (skew) or all tasks (partitions too big, memory too small)?",
             "Spill and GC time in the stage? Python UDF memory (container overhead, not heap)?",
             "What changed: data volume, a new join, a broadcast hint, a cache(), a library upgrade?",
             "Fix the cause (skew, collect, partition size), then tune memory/overhead as the last step."]:
    print("  -", line)
spark.stop()
