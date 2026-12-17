"""Lab for lesson 03: repartition vs coalesce, spark.sql.shuffle.partitions, and input partition size."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pyspark.sql import functions as F

from common import *  # noqa: F401,F403

spark = get_spark("lab03")
opath = write_once(orders_df(spark), os.path.join(WORK, "orders"))
o = spark.read.parquet(opath)
print("orders parquet on disk: %s in %d files" % (human(sum(os.path.getsize(os.path.join(opath, f)) for f in os.listdir(opath) if f.endswith(".parquet"))),
      len([f for f in os.listdir(opath) if f.endswith(".parquet")])))

print("\n== 1. Input partitions are decided by file size (spark.sql.files.maxPartitionBytes) ==")
for mb in ["128m", "8m", "1m"]:
    spark.conf.set("spark.sql.files.maxPartitionBytes", mb)
    print("    maxPartitionBytes=%-5s -> %d input partitions" % (mb, spark.read.parquet(opath).rdd.getNumPartitions()))
spark.conf.unset("spark.sql.files.maxPartitionBytes")

print("\n== 2. repartition vs coalesce (from 200 shuffle partitions down to 8) ==")
g = o.groupBy("customer_id").agg(F.sum("total_amount").alias("spend"))       # 200 partitions after the shuffle
show(measure(spark, "repartition(8) then write", lambda: g.repartition(8).write.mode("overwrite").parquet(os.path.join(WORK, "rp"))))
show(measure(spark, "coalesce(8) then write", lambda: g.coalesce(8).write.mode("overwrite").parquet(os.path.join(WORK, "co"))))
print("    files written: repartition %d, coalesce %d" % (len([f for f in os.listdir(os.path.join(WORK, "rp")) if f.endswith(".parquet")]),
                                                         len([f for f in os.listdir(os.path.join(WORK, "co")) if f.endswith(".parquet")])))
show(measure(spark, "coalesce(1) (one task does it all)", lambda: g.coalesce(1).write.mode("overwrite").parquet(os.path.join(WORK, "c1"))))
show(measure(spark, "repartition(1)", lambda: g.repartition(1).write.mode("overwrite").parquet(os.path.join(WORK, "r1"))))

print("\n== 3. spark.sql.shuffle.partitions for a 200,000-key aggregation + sort ==")
q = lambda: o.groupBy("customer_id").agg(F.sum("total_amount").alias("s")).orderBy(F.desc("s")).limit(10).collect()  # noqa: E731
for n in ["2000", "200", "16", "4"]:
    spark.conf.set("spark.sql.shuffle.partitions", n)
    show(measure(spark, "shuffle.partitions=%s" % n, q))
spark.conf.set("spark.sql.shuffle.partitions", "200")
spark.conf.set("spark.sql.adaptive.enabled", "true")
show(measure(spark, "200 + AQE coalescing", q))
spark.stop()
