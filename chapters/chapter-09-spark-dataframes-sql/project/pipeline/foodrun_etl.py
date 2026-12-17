"""FoodRun daily ETL (Chapter 9 mini project).

landing CSV --(explicit schema, PERMISSIVE)--> quarantine bad rows
            --(dedupe: latest updated_at per order_id)--> clean orders (Parquet, partitioned by order_date)
            --(join restaurants, aggregate)--> city_daily + top_restaurants (Parquet)

Every step is a small pure function DataFrame -> DataFrame so it can be unit-tested (tests/).
Run:  python pipeline/foodrun_etl.py --landing landing --out output
"""
import argparse
import json
import os
import sys

from pyspark.sql import DataFrame, SparkSession, Window
from pyspark.sql import functions as F

RAW_DDL = ("order_id BIGINT, order_ts TIMESTAMP, restaurant_id INT, customer_id INT, status STRING, "
           "payment_method STRING, items INT, total_amount DOUBLE, coupon STRING, updated_at TIMESTAMP, "
           "_corrupt_record STRING")
VALID_STATUS = ["DELIVERED", "CANCELLED", "OUT_FOR_DELIVERY"]


def read_raw(spark: SparkSession, path: str) -> DataFrame:
    return (spark.read.option("header", True).option("mode", "PERMISSIVE")
            .option("columnNameOfCorruptRecord", "_corrupt_record")
            .option("timestampFormat", "yyyy-MM-dd HH:mm:ss")
            .schema(RAW_DDL).csv(path)
            .withColumn("source_file", F.input_file_name()))


def split_bad(raw: DataFrame):
    """Return (good, bad). Bad = unparseable rows, or rows missing a key field."""
    problem = (F.when(F.col("_corrupt_record").isNotNull(), F.lit("unparseable"))
                .when(F.col("order_id").isNull(), F.lit("missing order_id"))
                .when(F.col("order_ts").isNull(), F.lit("missing order_ts"))
                .when(~F.col("status").isin(VALID_STATUS), F.lit("bad status"))
                .when(F.col("total_amount") < 0, F.lit("negative amount")))
    tagged = raw.withColumn("problem", problem)
    good = tagged.filter(F.col("problem").isNull()).drop("problem", "_corrupt_record")
    bad = tagged.filter(F.col("problem").isNotNull()).select("problem", "_corrupt_record", "order_id", "source_file")
    return good, bad


def latest_per_order(df: DataFrame) -> DataFrame:
    """Keep one row per order_id: the newest updated_at (ties broken by status for determinism)."""
    w = Window.partitionBy("order_id").orderBy(F.col("updated_at").desc(), F.col("status"))
    return df.withColumn("_rn", F.row_number().over(w)).filter("_rn = 1").drop("_rn")


def clean(df: DataFrame) -> DataFrame:
    return (df.withColumn("payment_method", F.coalesce("payment_method", F.lit("UNKNOWN")))
              .withColumn("order_date", F.to_date("order_ts"))
              .withColumn("order_hour", F.hour("order_ts"))
              .drop("source_file"))


def enrich(orders: DataFrame, restaurants: DataFrame) -> DataFrame:
    return orders.join(F.broadcast(restaurants.select("restaurant_id", "city", F.col("name").alias("restaurant"))),
                       "restaurant_id", "left")


def city_daily(enriched: DataFrame) -> DataFrame:
    return (enriched.groupBy("order_date", "city")
            .agg(F.count("*").alias("orders"),
                 F.sum(F.when(F.col("status") == "DELIVERED", 1).otherwise(0)).alias("delivered"),
                 F.round(F.sum(F.when(F.col("status") == "DELIVERED", F.col("total_amount"))), 2).alias("revenue"),
                 F.round(100 * F.avg((F.col("status") == "CANCELLED").cast("int")), 1).alias("cancel_pct"),
                 F.countDistinct("customer_id").alias("customers"))
            .orderBy("order_date", "city"))


def top_restaurants(enriched: DataFrame, n: int = 1) -> DataFrame:
    by = (enriched.filter(F.col("status") == "DELIVERED")
          .groupBy("city", "restaurant").agg(F.round(F.sum("total_amount"), 2).alias("revenue")))
    # Order by revenue ONLY: adding restaurant as a tie-breaker would make rank() split ties (1, 2).
    w = Window.partitionBy("city").orderBy(F.col("revenue").desc())
    return by.withColumn("rank", F.rank().over(w)).filter(F.col("rank") <= n).orderBy("city", "rank")


def run(spark: SparkSession, landing: str, out: str) -> dict:
    raw = read_raw(spark, os.path.join(landing, "orders")).cache()   # cache: _corrupt_record needs it
    good, bad = split_bad(raw)
    deduped = latest_per_order(good)
    orders = clean(deduped).cache()
    restaurants = spark.read.option("header", True).schema(
        "restaurant_id INT, name STRING, city STRING, cuisine STRING").csv(os.path.join(landing, "restaurants.csv"))
    enriched = enrich(orders, restaurants)

    orders.write.mode("overwrite").partitionBy("order_date").parquet(os.path.join(out, "orders"))
    bad.write.mode("overwrite").json(os.path.join(out, "quarantine"))
    city_daily(enriched).write.mode("overwrite").parquet(os.path.join(out, "city_daily"))
    top_restaurants(enriched).write.mode("overwrite").parquet(os.path.join(out, "top_restaurants"))

    stats = {"raw_rows": raw.count(), "quarantined": bad.count(), "good_rows": good.count(),
             "clean_orders": orders.count(), "unmatched_restaurants": enriched.filter("city IS NULL").count()}
    with open(os.path.join(out, "_run_stats.json"), "w") as f:
        json.dump(stats, f, indent=2)
    return stats


def main(argv=None):
    ap = argparse.ArgumentParser()
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    ap.add_argument("--landing", default=os.path.join(here, "landing"))
    ap.add_argument("--out", default=os.path.join(here, "output"))
    args = ap.parse_args(argv)
    spark = (SparkSession.builder.appName("foodrun-etl").master("local[4]")
             .config("spark.ui.showConsoleProgress", "false")
             .config("spark.sql.session.timeZone", "UTC")
             .config("spark.sql.shuffle.partitions", "4").getOrCreate())
    spark.sparkContext.setLogLevel("ERROR")
    stats = run(spark, args.landing, args.out)
    print(json.dumps(stats, indent=2))
    print("\ncity_daily (first 8 rows):")
    spark.read.parquet(os.path.join(args.out, "city_daily")).orderBy("order_date", "city").show(8)
    print("top restaurant per city:")
    spark.read.parquet(os.path.join(args.out, "top_restaurants")).orderBy("city").show()
    print("quarantine reasons:")
    spark.read.json(os.path.join(args.out, "quarantine")).groupBy("problem").count().orderBy("problem").show(truncate=False)
    spark.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
