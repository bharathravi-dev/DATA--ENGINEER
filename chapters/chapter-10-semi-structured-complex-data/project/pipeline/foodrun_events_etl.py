"""FoodRun order events -> silver tables (Chapter 10 mini project).

landing JSON (nested) --explicit contract schema + _corrupt_record--> quarantine
                      --drift check: fields in the data that the contract doesn't know--> report
                      --> silver_orders      (one row per order: flattened structs, tags as MAP)
                      --> silver_order_items (one row per item: posexplode, addons kept as ARRAY)
                      --> gold_sku_daily     (qty and revenue per day and SKU)
Run: python pipeline/foodrun_events_etl.py
"""
import json
import os
import sys

from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F
from pyspark.sql.types import StructType

CONTRACT_DDL = ("""event_id STRING, event_type STRING, event_ts TIMESTAMP,
  `order` STRUCT<order_id: BIGINT,
                 customer: STRUCT<id: INT, city: STRING, address: STRUCT<pin: STRING, geo: STRUCT<lat: DOUBLE, lon: DOUBLE>>>,
                 restaurant: STRUCT<id: INT, name: STRING>,
                 items: ARRAY<STRUCT<sku: STRING, name: STRING, qty: INT, price: DOUBLE, addons: ARRAY<STRING>>>,
                 payment: STRUCT<method: STRING, coupon: STRING>>,
  tags MAP<STRING, STRING>,
  _corrupt_record STRING""")


def contract() -> StructType:
    """The agreed schema (needs an active SparkSession to parse the DDL)."""
    return StructType.fromDDL(CONTRACT_DDL)


def field_paths(schema, prefix=""):
    """All leaf paths of a schema, e.g. order.items[].sku. Maps count as leaves."""
    from pyspark.sql.types import ArrayType
    out = set()
    for f in schema.fields:
        name = prefix + f.name
        t = f.dataType
        if isinstance(t, ArrayType) and isinstance(t.elementType, StructType):
            out |= field_paths(t.elementType, name + "[].")
        elif isinstance(t, StructType):
            out |= field_paths(t, name + ".")
        else:
            out.add(name)
    return out


def drift_report(spark: SparkSession, path: str, partition_cols=("day",), sampling_ratio=0.2) -> dict:
    """Infer the schema of today's data (sampled) and compare with the contract."""
    inferred = spark.read.option("samplingRatio", sampling_ratio).json(path).schema
    have, want = field_paths(inferred), field_paths(contract())
    # tags is a MAP in the contract (any keys allowed); inference turns it into a struct, so skip it.
    # Partition folders (day=...) show up as a column too: skip them.
    skip = lambda p: p == "_corrupt_record" or p == "tags" or p.startswith("tags.") or p in partition_cols  # noqa: E731
    return {"new_fields": sorted(p for p in have - want if not skip(p)),
            "missing_fields": sorted(p for p in want - have if not skip(p))}


def read_events(spark: SparkSession, path: str) -> DataFrame:
    return (spark.read.schema(CONTRACT_DDL).option("mode", "PERMISSIVE")
            .option("columnNameOfCorruptRecord", "_corrupt_record").json(path))


def split_bad(raw: DataFrame):
    bad_cond = F.col("_corrupt_record").isNotNull() | F.col("order.order_id").isNull()
    return raw.filter(~bad_cond).drop("_corrupt_record"), raw.filter(bad_cond).select("_corrupt_record")


def silver_orders(ev: DataFrame) -> DataFrame:
    o = F.col("order")
    return ev.select(
        o["order_id"].alias("order_id"), "event_id", "event_ts",
        F.to_date("event_ts").alias("order_date"),
        o["customer"]["id"].alias("customer_id"), o["customer"]["city"].alias("city"),
        o["customer"]["address"]["pin"].alias("pin"),
        o["restaurant"]["id"].alias("restaurant_id"), o["restaurant"]["name"].alias("restaurant"),
        F.coalesce(o["payment"]["method"], F.lit("UNKNOWN")).alias("payment_method"),
        o["payment"]["coupon"].alias("coupon"),
        F.size(o["items"]).alias("n_items"),
        F.aggregate(o["items"], F.lit(0.0), lambda acc, x: acc + x["qty"] * x["price"]).alias("basket_total"),
        "tags")


def silver_order_items(ev: DataFrame) -> DataFrame:
    return (ev.select(F.col("order.order_id").alias("order_id"), F.to_date("event_ts").alias("order_date"),
                      F.posexplode("order.items").alias("line_no", "it"))
              .select("order_id", "order_date", (F.col("line_no") + 1).alias("line_no"),
                      "it.sku", "it.name", "it.qty", "it.price",
                      (F.col("it.qty") * F.col("it.price")).alias("line_total"), "it.addons"))


def gold_sku_daily(items: DataFrame) -> DataFrame:
    return (items.groupBy("order_date", "sku", "name")
                 .agg(F.sum("qty").alias("qty"), F.round(F.sum("line_total"), 2).alias("revenue"),
                      F.countDistinct("order_id").alias("orders"))
                 .orderBy("order_date", F.desc("revenue")))


def run(spark, landing, out):
    drift = drift_report(spark, landing)
    raw = read_events(spark, landing).cache()
    ev, bad = split_bad(raw)
    orders, items = silver_orders(ev), silver_order_items(ev)
    orders.write.mode("overwrite").partitionBy("order_date").parquet(os.path.join(out, "silver_orders"))
    items.write.mode("overwrite").partitionBy("order_date").parquet(os.path.join(out, "silver_order_items"))
    gold_sku_daily(items).write.mode("overwrite").parquet(os.path.join(out, "gold_sku_daily"))
    bad.write.mode("overwrite").text(os.path.join(out, "quarantine"))
    o = spark.read.parquet(os.path.join(out, "silver_orders"))
    i = spark.read.parquet(os.path.join(out, "silver_order_items"))
    stats = {"lines": raw.count(), "quarantined": bad.count(), "orders": o.count(),
             "orders_with_no_items": o.filter("n_items = 0").count(), "item_rows": i.count(),
             "basket_total_matches_items": round(o.agg(F.sum("basket_total")).first()[0], 2) ==
                                           round(i.agg(F.sum("line_total")).first()[0], 2),
             "drift": drift}
    with open(os.path.join(out, "_run_stats.json"), "w") as f:
        json.dump(stats, f, indent=2)
    return stats


def main():
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    landing, out = os.path.join(here, "landing", "events"), os.path.join(here, "output")
    spark = (SparkSession.builder.appName("foodrun-events").master("local[4]")
             .config("spark.ui.showConsoleProgress", "false").config("spark.sql.session.timeZone", "UTC")
             .config("spark.sql.shuffle.partitions", "4").getOrCreate())
    spark.sparkContext.setLogLevel("ERROR")
    print(json.dumps(run(spark, landing, out), indent=2))
    print("\nsilver_orders:")
    spark.read.parquet(os.path.join(out, "silver_orders")).orderBy("order_id").show(3, truncate=False)
    print("silver_order_items:")
    spark.read.parquet(os.path.join(out, "silver_order_items")).orderBy("order_id", "line_no").show(4, truncate=False)
    print("gold_sku_daily, top 5 on 2026-03-05:")
    spark.read.parquet(os.path.join(out, "gold_sku_daily")).filter("order_date = '2026-03-05'").orderBy(F.desc("revenue")).show(5)
    spark.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
