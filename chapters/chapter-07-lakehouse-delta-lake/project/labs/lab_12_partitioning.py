"""Lab for lesson 12: partitioning, partition pruning, and the small-files problem.

Prints:
  1. 30 days of orders partitioned by order_date: folders, files, and the
     PartitionFilters line Spark puts in the plan for WHERE order_date = ...
  2. the SAME data partitioned by customer_id (5,000 values): thousands of tiny files
  3. a city-level query on both layouts (timings are from this laptop; yours will differ)
  4. OPTIMIZE on the over-partitioned table: it only compacts INSIDE each folder
"""
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pyspark.sql import functions as F

from common import ORDER_DDL, data_files, folder_size, fresh_dir, get_spark, human, make_many_days

spark = get_spark("lab12")
root = fresh_dir("lab12")
df = spark.createDataFrame(make_many_days(30, 2000), ORDER_DDL)   # 60,000 orders, 1-30 March 2026
df.cache().count()


def layout(path):
    files = data_files(path)
    folders = {os.path.dirname(f) for f in files}
    return len(folders), len(files), human(folder_size(path) / max(len(files), 1))


def partition_filters(query_df):
    plan = query_df._jdf.queryExecution().executedPlan().toString()
    m = re.search(r"PartitionFilters: \[([^\]]*)\]", plan)
    return "[" + re.sub(r"#\d+", "", m.group(1)) + "]" if m else "(none)"


def timed(fn, repeat=3):
    best = None
    for _ in range(repeat):
        t = time.time()
        fn()
        best = min(best or 9e9, time.time() - t)
    return best


# ------------------------------------------------------------------ 1
print("== 1. PARTITIONED BY (order_date) ==")
by_date = os.path.join(root, "by_date")
df.write.format("delta").partitionBy("order_date").save(by_date)
folders, files, avg = layout(by_date)
print("    folders=%d files=%d average file=%s" % (folders, files, avg))
print("    first folders:", sorted(d for d in os.listdir(by_date) if not d.startswith("_"))[:3])
q = spark.read.format("delta").load(by_date).where("order_date = DATE'2026-03-15'")
print("    PartitionFilters:", partition_filters(q))
print("    rows=%d, files read rows from: %d of %d"
      % (q.count(), q.select(F.input_file_name()).distinct().count(), files))
q2 = spark.read.format("delta").load(by_date).where("city = 'Mumbai'")
print("    WHERE city = 'Mumbai' -> PartitionFilters:", partition_filters(q2), "(not a partition column)")

# ------------------------------------------------------------------ 2
print()
print("== 2. PARTITIONED BY (customer_id): too many partitions ==")
by_cust = os.path.join(root, "by_customer")
t = time.time()
df.write.format("delta").partitionBy("customer_id").save(by_cust)
print("    write took %.1f s" % (time.time() - t))
folders, files, avg = layout(by_cust)
print("    folders=%d files=%d average file=%s" % (folders, files, avg))
flat = os.path.join(root, "flat")
t = time.time()
df.coalesce(1).write.format("delta").save(flat)
print("    same data, not partitioned: write took %.1f s, files=%d, size=%s"
      % (time.time() - t, len(data_files(flat)), human(folder_size(flat))))
print("    total bytes: by_customer=%s vs flat=%s" % (human(folder_size(by_cust)), human(folder_size(flat))))

# ------------------------------------------------------------------ 3
print()
print("== 3. Revenue by city (best of 3 runs) ==")
for name, path in (("flat (1 file)", flat), ("by_date", by_date), ("by_customer", by_cust)):
    s = timed(lambda: spark.read.format("delta").load(path).groupBy("city").agg(F.sum("total_amount")).collect())
    print("    %-14s %.2f s" % (name, s))

# ------------------------------------------------------------------ 4
print()
print("== 4. OPTIMIZE the over-partitioned table ==")
m = spark.sql("OPTIMIZE delta.`%s`" % by_cust).first()["metrics"]
print("    numFilesRemoved=%s numFilesAdded=%s" % (m["numFilesRemoved"], m["numFilesAdded"]))
live = spark.read.format("delta").load(by_cust).inputFiles()
print("    files in the current version now: %d (still about one per customer)" % len(live))
