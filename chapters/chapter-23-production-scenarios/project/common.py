"""Shared helpers for Chapter 23: a local Spark session with Delta Lake, FoodRun data generators, timing,
and stage metrics from Spark's REST API. FoodRun is a made-up food-delivery app; data is deterministic."""
import json
import os
import shutil
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORK = HERE / "work"


def title(s):
    print(f"\n== {s} ==", flush=True)


def fresh(name):
    p = WORK / name
    shutil.rmtree(p, ignore_errors=True)
    p.mkdir(parents=True)
    return p


def get_spark(app="chapter23", cores=4, conf=None):
    from delta import configure_spark_with_delta_pip
    from pyspark.sql import SparkSession
    b = (SparkSession.builder.appName(app).master(f"local[{cores}]")
         .config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension")
         .config("spark.sql.catalog.spark_catalog", "org.apache.spark.sql.delta.catalog.DeltaCatalog")
         .config("spark.ui.showConsoleProgress", "false")
         .config("spark.sql.session.timeZone", "UTC")
         .config("spark.sql.shuffle.partitions", "8")
         .config("spark.sql.warehouse.dir", str(WORK / "spark-warehouse"))
         .config("spark.driver.extraJavaOptions", "-Dderby.system.home=" + str(WORK)))
    for k, v in (conf or {}).items():
        b = b.config(k, v)
    spark = configure_spark_with_delta_pip(b).getOrCreate()
    spark.sparkContext.setLogLevel("ERROR")
    return spark


def orders(spark, n, start="2026-03-01", days=28, skew=False, seed=0):
    """n FoodRun orders over `days` days. skew=True puts 60% of orders on restaurant 1."""
    from pyspark.sql import functions as F
    h = F.abs(F.xxhash64("order_id", F.lit(seed)))
    rid = F.when(h % 100 < 60, F.lit(1)).otherwise(h % 1000 + 1) if skew else h % 1000 + 1
    return (spark.range(n).withColumnRenamed("id", "order_id")
            .withColumn("restaurant_id", rid.cast("int"))
            .withColumn("customer_id", (F.abs(F.xxhash64("order_id", F.lit(7))) % 200_000 + 1).cast("int"))
            .withColumn("order_date", F.date_add(F.lit(start).cast("date"), (F.col("order_id") % days).cast("int")))
            .withColumn("amount", (F.abs(F.xxhash64("order_id", F.lit(3))) % 900 + 80).cast("double")))


def timed(fn):
    t = time.time()
    out = fn()
    return out, time.time() - t


def stage_metrics(spark):
    """Sum of task metrics for all completed stages of this app, from the Spark UI REST API."""
    ui = spark.sparkContext.uiWebUrl
    app = spark.sparkContext.applicationId
    with urllib.request.urlopen(f"{ui}/api/v1/applications/{app}/stages?status=complete") as r:
        stages = json.load(r)
    keys = ["memoryBytesSpilled", "diskBytesSpilled", "shuffleReadBytes", "shuffleWriteBytes", "numTasks"]
    return {k: sum(s.get(k, 0) for s in stages) for k in keys}


os.environ.setdefault("PYSPARK_PYTHON", os.sys.executable)
