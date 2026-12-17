"""The application run by lab 03 through spark-submit. Not a lab by itself (run_labs.sh skips it)."""
import argparse
import datetime as dt
import sys

from pyspark.sql import SparkSession, functions as F

p = argparse.ArgumentParser()
p.add_argument("--run-date", required=True)
p.add_argument("--rows", type=int, default=100_000)
args = p.parse_args()
try:
    run_date = dt.date.fromisoformat(args.run_date)
except ValueError:
    print(f"bad --run-date {args.run_date!r}", file=sys.stderr)
    sys.exit(2)

spark = SparkSession.builder.getOrCreate()      # settings come from spark-submit, not from code
spark.sparkContext.setLogLevel("ERROR")
conf = spark.sparkContext.getConf()
for k in ["spark.app.name", "spark.master", "spark.driver.memory", "spark.executor.memory", "spark.sql.shuffle.partitions", "spark.sql.adaptive.enabled", "spark.submit.pyFiles"]:
    v = conf.get(k, "(not set)")
    if k == "spark.submit.pyFiles":
        v = ", ".join(x.rsplit("/", 1)[-1] for x in v.split(","))
    print(f"{k:32s} = {v}")

from submit_helpers import gst  # noqa: E402  (available because of --py-files)
gst_udf = F.udf(gst, "double")
df = spark.range(args.rows).select((F.col("id") % 7).alias("city_id"), (F.col("id") % 1000 + 100).cast("double").alias("amount"))
res = df.groupBy("city_id").agg(F.round(F.sum("amount"), 2).alias("revenue")).withColumn("revenue_gst", gst_udf("revenue")).orderBy("city_id")
print(f"run_date={run_date} rows={args.rows} cities={res.count()} first={res.first().asDict()}")
print(f"default parallelism={spark.sparkContext.defaultParallelism}")
spark.stop()
