"""12 PySpark live-coding prompts that MNC data engineering rounds keep asking.

Each function is the answer you'd type in the round: DataFrame API, no UDFs
unless the prompt needs one. tests/test_pyspark_live.py runs them on small data
with hand-checked answers.
"""
from __future__ import annotations

from pyspark.sql import DataFrame, SparkSession, Window
from pyspark.sql import functions as F


def spark_session() -> SparkSession:
    return (SparkSession.builder.master("local[2]").appName("live-coding")
            .config("spark.ui.enabled", "false")
            .config("spark.sql.shuffle.partitions", "4")
            .config("spark.sql.session.timeZone", "UTC")
            .getOrCreate())


# 1. Keep the latest record per key (dedup by timestamp, tie -> higher ingest_id)
def latest_per_key(df: DataFrame, key: str, ts: str, tiebreak: str) -> DataFrame:
    w = Window.partitionBy(key).orderBy(F.col(ts).desc(), F.col(tiebreak).desc())
    return df.withColumn("_rn", F.row_number().over(w)).filter("_rn = 1").drop("_rn")


# 2. Second-highest order amount per city (dense: ties share a rank)
def second_highest(df: DataFrame) -> DataFrame:
    w = Window.partitionBy("city").orderBy(F.col("amount").desc())
    return (df.withColumn("r", F.dense_rank().over(w)).filter("r = 2")
              .select("city", "amount").distinct())


# 3. Running total of revenue per customer, ordered by time
def running_total(df: DataFrame) -> DataFrame:
    w = (Window.partitionBy("customer_id").orderBy("order_time")
         .rowsBetween(Window.unboundedPreceding, Window.currentRow))
    return df.withColumn("running_revenue", F.sum("amount").over(w))


# 4. Sessionize clicks with a 30-minute inactivity gap
def sessionize(df: DataFrame, gap_minutes: int = 30) -> DataFrame:
    w = Window.partitionBy("user_id").orderBy("ts")
    prev = F.lag("ts").over(w)
    new = (prev.isNull() | ((F.col("ts").cast("long") - prev.cast("long")) > gap_minutes * 60)).cast("int")
    return (df.withColumn("is_new", new)
              .withColumn("session_no", F.sum("is_new").over(w.rowsBetween(Window.unboundedPreceding, 0)))
              .withColumn("session_id", F.concat_ws("-", "user_id", "session_no"))
              .drop("is_new"))


# 5. Pivot: one row per city, one column per status, values = count
def status_pivot(df: DataFrame) -> DataFrame:
    return df.groupBy("city").pivot("status", ["delivered", "cancelled", "refunded"]).count().fillna(0)


# 6. Customers who ordered in every month present in the data
def ordered_every_month(df: DataFrame) -> DataFrame:
    m = df.withColumn("month", F.date_trunc("month", "order_time"))
    total = m.select("month").distinct().count()
    return (m.groupBy("customer_id").agg(F.countDistinct("month").alias("months"))
             .filter(F.col("months") == total).select("customer_id"))


# 7. Explode a nested array of items and total quantity per item
def item_totals(df: DataFrame) -> DataFrame:
    return (df.select(F.explode("items").alias("it"))
              .groupBy(F.col("it.sku").alias("sku")).agg(F.sum("it.qty").alias("qty")))


# 8. Join with a small dimension using a broadcast hint; keep orders with unknown restaurants
def enrich(orders: DataFrame, restaurants: DataFrame) -> DataFrame:
    return (orders.join(F.broadcast(restaurants), "restaurant_id", "left")
                  .withColumn("restaurant_name", F.coalesce("restaurant_name", F.lit("UNKNOWN"))))


# 9. Find rows in source missing from target and rows that changed (reconciliation)
def reconcile(source: DataFrame, target: DataFrame, key: str) -> dict[str, DataFrame]:
    cols = [c for c in source.columns if c != key]
    s = source.withColumn("_h", F.sha2(F.concat_ws("||", *[F.col(c).cast("string") for c in cols]), 256))
    t = target.withColumn("_h", F.sha2(F.concat_ws("||", *[F.col(c).cast("string") for c in cols]), 256))
    missing = s.join(t, key, "left_anti").select(key)
    extra = t.join(s, key, "left_anti").select(key)
    changed = (s.alias("s").join(t.alias("t"), key)
                .filter(F.col("s._h") != F.col("t._h")).select(key))
    return {"missing": missing, "extra": extra, "changed": changed}


# 10. 7-day rolling average of daily orders (calendar-based, via range window on epoch days)
def rolling_7d_avg(daily: DataFrame) -> DataFrame:
    d = daily.withColumn("dnum", F.datediff("day", F.lit("1970-01-01")))
    w = Window.orderBy("dnum").rangeBetween(-6, 0)
    return d.withColumn("avg_7d", F.round(F.avg("orders").over(w), 2)).drop("dnum")


# 11. SCD Type 2: apply a batch of changes to a dimension (pure DataFrame version)
def scd2(current: DataFrame, changes: DataFrame, load_date: str) -> DataFrame:
    """current: id, city, valid_from, valid_to (null = open), is_current
    changes: id, city. Returns the full new dimension."""
    open_rows = current.filter("is_current")
    closed_rows = current.filter("NOT is_current")
    j = open_rows.alias("c").join(changes.alias("n"), "id", "full")
    changed_ids = j.filter("c.city IS NOT NULL AND n.city IS NOT NULL AND c.city <> n.city").select("id")
    new_ids = j.filter("c.city IS NULL").select("id")
    to_close = (open_rows.join(changed_ids, "id")
                .withColumn("valid_to", F.lit(load_date).cast("date"))
                .withColumn("is_current", F.lit(False)))
    keep_open = open_rows.join(changed_ids, "id", "left_anti")
    inserts = (changes.join(changed_ids.unionByName(new_ids), "id")
               .withColumn("valid_from", F.lit(load_date).cast("date"))
               .withColumn("valid_to", F.lit(None).cast("date"))
               .withColumn("is_current", F.lit(True)))
    cols = ["id", "city", "valid_from", "valid_to", "is_current"]
    return (closed_rows.select(cols).unionByName(to_close.select(cols))
            .unionByName(keep_open.select(cols)).unionByName(inserts.select(cols)))


# 12. Top-N words in a log column (classic "word count" with a twist: ignore case and punctuation)
def top_words(df: DataFrame, n: int = 3) -> DataFrame:
    words = df.select(F.explode(F.split(F.lower(F.regexp_replace("msg", r"[^A-Za-z ]", "")), r"\s+")).alias("w"))
    return (words.filter(F.length("w") > 0).groupBy("w").count()
                 .orderBy(F.col("count").desc(), "w").limit(n))
