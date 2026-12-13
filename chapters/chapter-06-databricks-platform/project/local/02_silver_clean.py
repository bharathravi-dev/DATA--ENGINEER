"""Silver: clean, de-duplicate and enrich the bronze orders.

Rules (each bad row goes to the quarantine table with a reason, never silently lost):
    malformed_json      the line could not be parsed at all
    missing_order_id    order_id is null
    bad_amount          total_amount is 0 or less
    unknown_restaurant  restaurant_id is not in the restaurants list

Then: keep one row per order_id (the app sometimes sends an order twice),
pull tip_amount out of _rescued_data, and join restaurant name, cuisine and city.

This rebuilds silver from all of bronze each time ("full refresh"). With Delta
(Chapter 7) you would MERGE only the new rows instead.
"""
from pyspark.sql import Window
from pyspark.sql import functions as F

from common import BRONZE, QUARANTINE, RESTAURANTS_CSV, SILVER, get_spark


def main():
    spark = get_spark("foodrun-silver")
    bronze = spark.read.parquet(BRONZE)
    restaurants = spark.read.option("header", True).option("inferSchema", True).csv(RESTAURANTS_CSV)
    known_ids = restaurants.select("restaurant_id")

    is_malformed = F.col("order_ts").isNull() & F.col("_rescued_data").isNotNull()
    tagged = (
        bronze.join(known_ids.withColumn("_known", F.lit(True)), "restaurant_id", "left")
        .withColumn(
            "_reject_reason",
            F.when(is_malformed, "malformed_json")
             .when(F.col("order_id").isNull(), "missing_order_id")
             .when(F.col("total_amount") <= 0, "bad_amount")
             .when(F.col("_known").isNull(), "unknown_restaurant"),
        )
        .drop("_known")
    )

    rejects = tagged.where(F.col("_reject_reason").isNotNull())
    good = tagged.where(F.col("_reject_reason").isNull()).drop("_reject_reason")

    latest_first = Window.partitionBy("order_id").orderBy(F.col("_ingested_at").desc(), F.col("_source_file").desc())
    deduped = (
        good.withColumn("_rn", F.row_number().over(latest_first))
        .where("_rn = 1").drop("_rn")
    )

    silver = (
        deduped.join(restaurants, "restaurant_id", "inner")
        .select(
            "order_id",
            F.to_timestamp("order_ts").alias("order_ts"),
            F.to_date(F.to_timestamp("order_ts")).alias("order_date"),
            "restaurant_id", "restaurant_name", "cuisine", "city",
            "customer_id", "status", "payment_method", "total_amount",
            # The new field from batch 3 lives in _rescued_data until we promote it.
            F.coalesce(F.get_json_object("_rescued_data", "$.tip_amount").cast("int"), F.lit(0)).alias("tip_amount"),
            "_source_file",
        )
    )

    silver.write.mode("overwrite").partitionBy("order_date").parquet(SILVER)
    rejects.write.mode("overwrite").parquet(QUARANTINE)

    s = spark.read.parquet(SILVER)
    q = spark.read.parquet(QUARANTINE)
    print(f"bronze rows:      {bronze.count()}")
    print(f"good before dedup: {good.count()}")
    print(f"silver rows:      {s.count()}  (one per order_id: {s.select('order_id').distinct().count()})")
    print(f"quarantined rows: {q.count()}")
    for r in q.groupBy("_reject_reason").count().orderBy("_reject_reason").collect():
        print(f"  {r['_reject_reason']}: {r['count']}")
    print("tips by day (tip_amount came from _rescued_data):")
    for r in s.groupBy("order_date").agg(F.sum("tip_amount").alias("tips")).orderBy("order_date").collect():
        print(f"  {r['order_date']}: {r['tips']}")
    spark.stop()


if __name__ == "__main__":
    main()
