"""Bronze: pick up NEW order files from the landing folder, exactly once.

This is a laptop stand-in for Databricks Auto Loader (lesson 08):

    Auto Loader (Databricks)                 This script (open-source Spark)
    ------------------------------------     -----------------------------------------
    spark.readStream.format("cloudFiles")    spark.readStream.format("text")
    checkpointLocation remembers files       checkpointLocation remembers files (same!)
    trigger(availableNow=True)               trigger(availableNow=True)          (same!)
    _rescued_data column                     built by hand below from unknown JSON keys
    writes a Delta table                     writes Parquet (no Delta installed locally)

Run it as often as you like: files it has already seen are skipped, because
the checkpoint folder remembers them.
"""
import os

from pyspark.sql import functions as F

from common import BRONZE, CHECKPOINT, LANDING, get_spark

# The columns we EXPECT. Anything else the app sends ends up in _rescued_data.
SCHEMA = (
    "order_id BIGINT, order_ts STRING, restaurant_id INT, customer_id INT, "
    "status STRING, payment_method STRING, total_amount INT"
)
KNOWN = ["order_id", "order_ts", "restaurant_id", "customer_id",
         "status", "payment_method", "total_amount"]


def count_bronze(spark):
    return spark.read.parquet(BRONZE).count() if os.path.exists(BRONZE) else 0


def main():
    spark = get_spark("foodrun-bronze")
    before = count_bronze(spark)

    raw = (
        spark.readStream.format("text")       # read each line as a plain string called `value`
        .option("maxFilesPerTrigger", 2)      # at most 2 files per micro-batch
        .load(LANDING)
    )

    as_map = F.from_json("value", "map<string,string>")   # every key, whatever it is
    parsed = F.from_json("value", SCHEMA)                 # only the keys we know
    extra = F.map_filter(as_map, lambda k, v: ~F.array_contains(F.array(*[F.lit(c) for c in KNOWN]), k))

    bronze = (
        raw.select(
            parsed.alias("o"),
            # Unknown keys go here as JSON. A line that is not valid JSON at all
            # is kept whole, so nothing is ever thrown away in bronze.
            F.when(as_map.isNull(), F.col("value"))
             .when(F.size(extra) > 0, F.to_json(extra))
             .alias("_rescued_data"),
            F.col("_metadata.file_name").alias("_source_file"),
            F.current_timestamp().alias("_ingested_at"),
        )
        .select("o.*", "_rescued_data", "_source_file", "_ingested_at")
    )

    query = (
        bronze.writeStream.format("parquet")
        .option("checkpointLocation", CHECKPOINT)
        .outputMode("append")
        .trigger(availableNow=True)           # process everything new, then stop
        .start(BRONZE)
    )
    query.awaitTermination()

    after = count_bronze(spark)
    batches = [p for p in query.recentProgress if p["numInputRows"] > 0]
    print(f"micro-batches with data this run: {len(batches)}")
    for p in batches:
        print(f"  batch {p['batchId']}: {p['numInputRows']} rows")
    print(f"bronze rows: before={before}  added={after - before}  now={after}")

    files = (spark.read.parquet(BRONZE).groupBy("_source_file")
             .agg(F.count("*").alias("rows"), F.count("_rescued_data").alias("rescued"))
             .orderBy("_source_file"))
    print("rows per source file in bronze (rescued = rows with something in _rescued_data):")
    for r in files.collect():
        print(f"  {r['_source_file']}: rows={r['rows']}  rescued={r['rescued']}")
    example = (spark.read.parquet(BRONZE).where("order_id IS NOT NULL AND _rescued_data LIKE '%tip_amount%'")
               .select("order_id", "_rescued_data").orderBy("order_id").limit(2).collect())
    for r in example:
        print(f"  example: order_id={r['order_id']}  _rescued_data={r['_rescued_data']}")
    spark.stop()


if __name__ == "__main__":
    main()
