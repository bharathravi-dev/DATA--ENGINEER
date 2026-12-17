"""Lab 05 (scenario 5): a job that took 20 minutes now takes 2 hours. Reproduce the two usual causes on a
laptop: data skew (one restaurant got 60% of orders after a promotion) and small files (an upstream change
writes thousands of tiny files). Diagnose with task-level metrics, not guesses; fix each and measure."""
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pyspark.sql import functions as F  # noqa: E402

from common import fresh, get_spark, orders, timed, title  # noqa: E402

spark = get_spark("lab05", conf={"spark.sql.adaptive.enabled": "false", "spark.sql.autoBroadcastJoinThreshold": "-1",
                                 "spark.sql.shuffle.partitions": "16"})
base = fresh("lab05")
N = 6_000_000
rest = spark.range(1, 1001).withColumnRenamed("id", "restaurant_id").withColumn("city", F.lit("Pune"))


def job(df):
    return (df.join(rest, "restaurant_id").groupBy("city", "order_date")
            .agg(F.sum("amount").alias("revenue"), F.countDistinct("customer_id").alias("customers")).count())


def rows_per_task(df):
    """Rows in each shuffle partition of the join: what each task has to process (the Spark UI's task view)."""
    sizes = sorted(r["count"] for r in df.join(rest, "restaurant_id").groupBy(F.spark_partition_id()).count().collect())
    return sizes


def describe(label, secs, sizes=None):
    extra = ""
    if sizes:
        extra = (f"   join tasks: n={len(sizes)}, median {statistics.median(sizes):,.0f} rows, max {sizes[-1]:,} rows "
                 f"(max/median {sizes[-1] / max(1, statistics.median(sizes)):.0f}x)")
    print(f"  {label:32s} {secs:5.1f}s{extra}")


title("1. baseline (last month): uniform restaurants")
orders(spark, N).write.format("delta").save(str(base / "uniform"))
uniform = spark.read.format("delta").load(str(base / "uniform"))
job(uniform)                                                                # warm-up (JIT, caches)
_, t = timed(lambda: job(uniform))
describe("uniform", t, rows_per_task(uniform))

title("2. this month: 60% of orders on restaurant 1 (a promotion)")
orders(spark, N, skew=True).write.format("delta").save(str(base / "skewed"))
skewed = spark.read.format("delta").load(str(base / "skewed"))
_, t = timed(lambda: job(skewed))
describe("skewed", t, rows_per_task(skewed))
top = skewed.groupBy("restaurant_id").count().orderBy(F.desc("count")).first()
print(f"  diagnosis: one task does most of the work; the key: restaurant {top.restaurant_id} has {top['count']:,} of {N:,} rows")
print("  On 4 laptop cores the wall-clock gap is small. On a cluster, 199 tasks finish in seconds and the one skewed")
print("  task runs for an hour: the job takes as long as its slowest task. Look at max vs median task time per stage.")

title("3. fixes for skew")
spark.conf.set("spark.sql.adaptive.enabled", "true")
spark.conf.set("spark.sql.adaptive.skewJoin.enabled", "true")
spark.conf.set("spark.sql.adaptive.advisoryPartitionSizeInBytes", "4m")
_, t = timed(lambda: job(skewed))
describe("AQE skew join on", t)
spark.conf.set("spark.sql.adaptive.enabled", "false")
spark.conf.set("spark.sql.autoBroadcastJoinThreshold", str(10 * 1024 * 1024))
_, t = timed(lambda: job(skewed))
describe("broadcast the small dimension", t)
print("  Broadcasting the 1,000-row dimension removes the skewed shuffle join entirely; AQE splits skewed partitions")
print("  when both sides are big. Salting is the manual fallback (Ch 11).")

title("4. the other usual suspect: small files")
spark.conf.set("spark.sql.autoBroadcastJoinThreshold", "-1")
orders(spark, N).repartition(3000).write.format("delta").save(str(base / "tiny"))
nfiles = len(list((base / "tiny").glob("*.parquet")))
_, t_tiny = timed(lambda: spark.read.format("delta").load(str(base / "tiny")).agg(F.sum("amount")).first())
spark.sql(f"OPTIMIZE delta.`{base / 'tiny'}`")
_, t_opt = timed(lambda: spark.read.format("delta").load(str(base / "tiny")).agg(F.sum("amount")).first())
print(f"  {nfiles} tiny files: {t_tiny:.1f}s to scan; after OPTIMIZE: {t_opt:.1f}s")
print("  Diagnose in the Spark UI: number of tasks in the scan stage and 'files read' in the SQL tab; fix at the writer")
print("  (repartition/coalesce, optimized writes, auto-compaction) and with OPTIMIZE.")

title("5. the method")
print("  Compare with a good run: input size, row counts, number of files, tasks per stage, task time distribution,")
print("  spill, shuffle size, and what changed (data volume, code deploy, cluster config, upstream writer).")
spark.stop()
