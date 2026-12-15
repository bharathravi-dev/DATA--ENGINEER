# Lakeflow Spark Declarative Pipeline for FoodRun (lesson 15).
#
# ⚠️ NOT RUN YET. Written from the Databricks docs (checked 2026-12-13), not run on a workspace.
#
# This is a pipeline SOURCE FILE, not a notebook you run cell by cell. Add it to a
# pipeline (Jobs & Pipelines -> Create -> ETL pipeline) and press Start.
# Set the pipeline configuration key `landing_path`, for example
#     landing_path = /Volumes/foodrun_dev/raw/landing/orders/
#
# Older code says `import dlt` and `@dlt.table`. That still works; this is the new name.
from pyspark import pipelines as dp
from pyspark.sql import functions as F

LANDING = spark.conf.get("landing_path")
RESTAURANTS = spark.conf.get("restaurants_path", "/Volumes/foodrun_dev/raw/reference/restaurants.csv")


@dp.table(comment="Raw FoodRun orders, loaded incrementally by Auto Loader.")
def bronze_orders():
    # No schemaLocation or checkpoint here: the pipeline manages both for you.
    return (
        spark.readStream.format("cloudFiles")
        .option("cloudFiles.format", "json")
        .option("cloudFiles.inferColumnTypes", "true")
        .option("cloudFiles.schemaEvolutionMode", "rescue")
        .load(LANDING)
        .select("*", F.col("_metadata.file_name").alias("_source_file"),
                F.current_timestamp().alias("_ingested_at"))
    )


@dp.materialized_view(comment="The six FoodRun restaurants.")
def restaurants():
    return spark.read.option("header", True).option("inferSchema", True).csv(RESTAURANTS)


@dp.table(comment="Clean, de-duplicated orders with restaurant details.")
@dp.expect_or_drop("valid_order_id", "order_id IS NOT NULL")
@dp.expect_or_drop("positive_amount", "total_amount > 0")
@dp.expect_or_drop("parsed_ok", "order_ts IS NOT NULL")
@dp.expect("known_status", "status IN ('DELIVERED', 'CANCELLED', 'OUT_FOR_DELIVERY')")
def silver_orders():
    orders = (
        spark.readStream.table("bronze_orders")
        .withColumn("order_ts", F.to_timestamp("order_ts"))
        .withWatermark("order_ts", "2 days")
        .dropDuplicatesWithinWatermark(["order_id"])
    )
    # tip_amount is a real column if Auto Loader saw it when it inferred the schema,
    # otherwise it sits in _rescued_data. Take whichever is there, else 0.
    from_rescued = F.get_json_object("_rescued_data", "$.tip_amount").cast("int")
    real_col = F.col("tip_amount").cast("int") if "tip_amount" in orders.columns else F.lit(None)
    orders = orders.withColumn("tip_amount", F.coalesce(real_col, from_rescued, F.lit(0)))
    # Inner join drops restaurant_id 99 (unknown restaurant).
    return orders.join(spark.read.table("restaurants"), "restaurant_id", "inner")


@dp.materialized_view(comment="Delivered orders and revenue per day and city.")
def gold_daily_city_revenue():
    return (
        spark.read.table("silver_orders")
        .where("status = 'DELIVERED'")
        .groupBy(F.to_date("order_ts").alias("order_date"), "city")
        .agg(F.count("*").alias("orders"),
             F.sum("total_amount").alias("revenue"),
             F.round(F.avg("total_amount"), 1).alias("avg_order"))
    )
