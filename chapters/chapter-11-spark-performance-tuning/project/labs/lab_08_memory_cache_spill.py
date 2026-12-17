"""Lab for lessons 08-09: cache vs persist, storage levels, spill, and an OOM-style failure (maxResultSize)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pyspark.sql import functions as F

from common import *  # noqa: F401,F403

from pyspark import StorageLevel  # noqa: E402

spark = get_spark("lab08", conf={"spark.driver.memory": "1g", "spark.sql.shuffle.partitions": "4",
                                 "spark.driver.maxResultSize": "8m"})
o = spark.read.parquet(write_once(orders_df(spark), os.path.join(WORK, "orders")))
print("driver/executor JVM max heap available for Spark:", human(ui_api(spark, "executors")[0]["maxMemory"]),
      "(unified memory = (heap - 300 MB) x spark.memory.fraction 0.6)")

print("\n== 1. cache() and persist(level): size and reuse speed ==")
q = lambda df: df.filter("total_amount > 500").groupBy("order_date").count().collect()  # noqa: E731
show(measure(spark, "no cache, run 1", lambda: q(o)))
show(measure(spark, "no cache, run 2", lambda: q(o)))
for level_name, level in [("MEMORY_AND_DISK (cache())", StorageLevel.MEMORY_AND_DISK), ("DISK_ONLY", StorageLevel.DISK_ONLY)]:
    d = o.persist(level)
    show(measure(spark, "%s, 1st (fills)" % level_name, lambda: q(d)))
    show(measure(spark, "%s, 2nd (reuses)" % level_name, lambda: q(d)))
    rdds = ui_api(spark, "storage/rdd")
    if rdds:
        x = rdds[0]
        print("        storage tab: %s | partitions cached %d/%d | memory %s | disk %s" % (
            x["storageLevel"], x["numCachedPartitions"], x["numPartitions"], human(x["memoryUsed"]), human(x["diskUsed"])))
    d.unpersist(blocking=True)

print("\n== 2. Spill: a wide sort with too little memory per task ==")
wide = o.withColumn("pad", F.repeat(F.lit("x"), 200))      # ~200 extra bytes per row
show(measure(spark, "sort 4M wide rows, 4 partitions", lambda: wide.orderBy("customer_id", "order_id")
                                                              .write.mode("overwrite").format("noop").save()))
spark.conf.set("spark.sql.shuffle.partitions", "64")
show(measure(spark, "same sort, 64 partitions", lambda: wide.orderBy("customer_id", "order_id")
                                                       .write.mode("overwrite").format("noop").save()))

print("\n== 3. Driver-side failure: collect() more than spark.driver.maxResultSize (8 MB here) ==")
try:
    o.select("order_id", "total_amount").limit(2_000_000).collect()
except Exception as e:  # noqa: BLE001
    import re
    m = re.search(r"Total size of serialized results[^\n]{0,120}", str(e))
    print("    FAILED:", m.group(0) if m else str(e).splitlines()[0][:150])
print("    fix: don't collect big results; write them, or aggregate first. (Raising maxResultSize just moves the OOM.)")
spark.stop()
