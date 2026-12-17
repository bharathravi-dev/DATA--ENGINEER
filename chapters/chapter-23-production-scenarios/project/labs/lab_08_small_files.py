"""Lab 08 (scenario 8): the small-file problem. Three writers that create small files (over-partitioning,
frequent micro-batches, high-cardinality partitionBy), how to measure the damage, and the fixes: write-side
repartitioning, OPTIMIZE (bin-packing), optimized writes / auto compaction, and VACUUM for the old files."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pyspark.sql import functions as F  # noqa: E402

from common import fresh, get_spark, orders, timed, title  # noqa: E402

spark = get_spark("lab08")
base = fresh("lab08")
N = 2_000_000


def stats(path):
    files = [f for f in Path(path).rglob("*.parquet") if "_delta_log" not in f.parts]
    live = spark.sql(f"DESCRIBE DETAIL delta.`{path}`").select("numFiles", "sizeInBytes").first()
    return len(files), live.numFiles, live.sizeInBytes / max(1, live.numFiles) / 1e6


def scan(path):
    return timed(lambda: spark.read.format("delta").load(path).where("restaurant_id = 42").agg(F.sum("amount")).first())[1]


title("1. three ways to create small files")
df = orders(spark, N)
p1 = str(base / "overpartitioned")
df.repartition(1000).write.format("delta").save(p1)
p2 = str(base / "microbatches")
for i in range(30):                                                   # a stream writing every few seconds
    df.where(F.col("order_id") % 30 == i).coalesce(2).write.format("delta").mode("append").save(p2)
p3 = str(base / "by_customer")
df.where("order_id < 100000").withColumn("customer_bucket", F.col("customer_id") % 500) \
    .write.format("delta").partitionBy("customer_bucket").save(p3)               # 500 folders; real customer_id: 200k
for name, p in [("repartition(1000) before write", p1), ("30 micro-batch appends", p2), ("partitionBy(high-cardinality col)", p3)]:
    files, live, avg = stats(p)
    print(f"  {name:32s} {live:>6,} live files, avg {avg:6.2f} MB; scan {scan(p):.1f}s")
print("  Targets: files of ~128 MB-1 GB; partition columns with low cardinality (date, not customer_id).")

title("2. fix at the writer")
p4 = str(base / "well_written")
df.repartition(4).write.format("delta").save(p4)
files, live, avg = stats(p4)
print(f"  repartition(4) before write: {live} files, avg {avg:.1f} MB; scan {scan(p4):.1f}s")
print("  On Databricks: delta.autoOptimize.optimizeWrite / autoCompact table properties do this automatically.")

title("3. fix the existing table: OPTIMIZE (bin-packing), with Z-order/clustering for filters")
before = scan(p1)
spark.sql(f"OPTIMIZE delta.`{p1}` ZORDER BY (restaurant_id)")
files, live, avg = stats(p1)
print(f"  over-partitioned table after OPTIMIZE: {live} live file(s) (avg {avg:.1f} MB), {files:,} files still on disk; "
      f"scan {before:.1f}s -> {scan(p1):.1f}s")

title("4. VACUUM removes files no longer referenced (after the retention period)")
spark.conf.set("spark.databricks.delta.retentionDurationCheck.enabled", "false")   # lab only: default keeps 7 days
spark.sql(f"VACUUM delta.`{p1}` RETAIN 0 HOURS")
files, live, avg = stats(p1)
print(f"  after VACUUM: {files} data file(s) on disk")
print("  Never RETAIN 0 HOURS in production: readers and time travel need the old files. Default 7 days.")

title("5. prevention checklist")
for line in ["Size partitions so each write produces files near the target size (rows x bytes per row / target).",
             "Streams: longer trigger intervals, or auto compaction; compact daily for append-heavy tables.",
             "Partition by low-cardinality columns; use liquid clustering / Z-order for high-cardinality filters.",
             "Monitor numFiles and average file size per table (DESCRIBE DETAIL) and alert on regressions."]:
    print("  -", line)
spark.stop()
