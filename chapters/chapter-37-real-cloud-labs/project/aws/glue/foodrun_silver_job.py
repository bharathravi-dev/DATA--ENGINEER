"""Glue 5.1 job (Spark 3.5.6, Python 3.11): raw JSON in S3 -> silver.orders Parquet in S3.

Runs two ways with the same transform code:
  * on AWS Glue, started by the Step Functions state machine (aws/stepfunctions/), with
    --RAW_PATH s3://.../raw  --SILVER_PATH s3://.../silver/orders  --RUN_DATE 2026-12-07
  * locally, with plain PySpark, so you can test it before paying for a single DPU:
        python aws/glue/foodrun_silver_job.py --RAW_PATH data/raw --SILVER_PATH data/out/silver/orders --local

Why Glue for silver and Athena for gold: the dedup is a wide shuffle over every event,
which is a Spark job's job. Gold is small aggregates that Athena scans for cents.

Cost guard rails used in the Terraform (aws/terraform/glue.tf): G.1X workers, 2 workers,
Flex execution class, a 15 minute timeout and job bookmarks off (we rebuild silver each run).
"""
from __future__ import annotations

import argparse
import sys

from pyspark.sql import DataFrame, SparkSession, Window
from pyspark.sql import functions as F
from pyspark.sql.types import (DecimalType, IntegerType, StringType, StructField, StructType)

EVENT_SCHEMA = StructType([
    StructField("event_id", StringType()),
    StructField("order_id", StringType()),
    StructField("restaurant_id", IntegerType()),
    StructField("rider_id", IntegerType()),
    StructField("status", StringType()),
    StructField("amount", DecimalType(10, 2)),
    StructField("event_ts", StringType()),
    StructField("placed_ts", StringType()),
    StructField("delivered_ts", StringType()),
])
VALID_STATUS = ["placed", "picked_up", "delivered", "cancelled"]


def read_events(spark: SparkSession, raw_path: str) -> DataFrame:
    # an explicit schema: never let Spark infer types on a production landing zone
    df = spark.read.schema(EVENT_SCHEMA).json(f"{raw_path}/order_events/")
    for c in ["event_ts", "placed_ts", "delivered_ts"]:
        df = df.withColumn(c, F.to_timestamp(c, "yyyy-MM-dd HH:mm:ss"))
    return df


def to_silver(events: DataFrame) -> tuple[DataFrame, DataFrame]:
    """Returns (silver orders, rejected rows). Same rules as common/reference.py."""
    bad = events.filter(~F.col("status").isin(VALID_STATUS) | (F.col("amount") <= 0) | F.col("order_id").isNull())
    good = events.subtract(bad)
    w = Window.partitionBy("order_id").orderBy(F.col("event_ts").desc(), F.col("event_id").desc())
    silver = (good.withColumn("rn", F.row_number().over(w))
                  .filter("rn = 1")
                  .select("order_id", "restaurant_id", "rider_id", "status", "amount",
                          "placed_ts", "delivered_ts", F.to_date("placed_ts").alias("order_date")))
    return silver, bad


def main(argv: list[str]) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--RAW_PATH", required=True)
    ap.add_argument("--SILVER_PATH", required=True)
    ap.add_argument("--REJECT_PATH")
    ap.add_argument("--RUN_DATE", default="")
    ap.add_argument("--local", action="store_true")
    a, _ = ap.parse_known_args(argv)  # Glue adds its own --JOB_NAME etc.

    if a.local:
        spark = (SparkSession.builder.master("local[2]").appName("foodrun-silver")
                 .config("spark.sql.shuffle.partitions", "8").config("spark.ui.enabled", "false")
                 .config("spark.sql.session.timeZone", "UTC").getOrCreate())
        job = None
    else:  # pragma: no cover - only on AWS Glue
        from awsglue.context import GlueContext
        from awsglue.job import Job
        from awsglue.utils import getResolvedOptions
        from pyspark.context import SparkContext
        opts = getResolvedOptions(argv, ["JOB_NAME"])
        glue = GlueContext(SparkContext.getOrCreate())
        spark = glue.spark_session
        job = Job(glue)
        job.init(opts["JOB_NAME"], opts)

    events = read_events(spark, a.RAW_PATH)
    silver, bad = to_silver(events)
    # partitioned by business date; overwrite is safe because we rebuild from all raw data.
    # At real scale you would switch to dynamic partition overwrite for the last N days only.
    silver.repartition("order_date").write.mode("overwrite").partitionBy("order_date").parquet(a.SILVER_PATH)
    n_bad = bad.count()
    if a.REJECT_PATH and n_bad:
        bad.write.mode("overwrite").json(a.REJECT_PATH)
    n = spark.read.parquet(a.SILVER_PATH).count()
    print(f"silver rows={n} rejected={n_bad} run_date={a.RUN_DATE or 'all'}")
    if job:  # pragma: no cover
        job.commit()
    else:
        spark.stop()


if __name__ == "__main__":
    main(sys.argv[1:])
