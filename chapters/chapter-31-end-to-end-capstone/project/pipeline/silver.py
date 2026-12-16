"""Silver: clean, deduplicated, current-state tables built incrementally from bronze.

Every silver table is fed by a Delta *streaming read* of bronze with
trigger(availableNow=True) and foreachBatch -> MERGE. Each run processes only new
bronze rows (tracked by its own checkpoint), and every MERGE is idempotent, so a
rerun or a replayed batch can't double-count.

  orders        CDC -> current state (type 1); deletes applied; out-of-order safe via LSN
  restaurants   CDC -> current state (type 1)
  customers     CDC -> SCD type 2 on city (history kept), name/email type 1
  events        JSON parsed, invalid -> events_quarantine, duplicates dropped by event_id
  ratings       API records, stars outside 1-5 -> ratings_quarantine, deduped by rating_id
"""
from __future__ import annotations

from delta.tables import DeltaTable
from pyspark.sql import DataFrame, Window
from pyspark.sql import functions as F
from pyspark.sql import types as T

from pipeline.common import BRONZE, CFG, CHECKPOINTS, SILVER, delta_exists

TZ = CFG["business_timezone"]

ORDER_COLS = T.StructType([
    T.StructField("order_id", T.LongType()), T.StructField("customer_id", T.IntegerType()),
    T.StructField("restaurant_id", T.IntegerType()), T.StructField("amount", T.StringType()),
    T.StructField("status", T.StringType()), T.StructField("placed_at", T.StringType()),
    T.StructField("updated_at", T.StringType())])
CUSTOMER_COLS = T.StructType([
    T.StructField("customer_id", T.IntegerType()), T.StructField("name", T.StringType()),
    T.StructField("email", T.StringType()), T.StructField("city", T.StringType()),
    T.StructField("created_at", T.StringType()), T.StructField("updated_at", T.StringType())])
RESTAURANT_COLS = T.StructType([
    T.StructField("restaurant_id", T.IntegerType()), T.StructField("name", T.StringType()),
    T.StructField("city", T.StringType()), T.StructField("cuisine", T.StringType()),
    T.StructField("updated_at", T.StringType())])
EVENT_SCHEMA = T.StructType([
    T.StructField("event_id", T.StringType()), T.StructField("user_id", T.IntegerType()),
    T.StructField("session_id", T.StringType()), T.StructField("event_name", T.StringType()),
    T.StructField("event_ts", T.StringType()), T.StructField("platform", T.StringType()),
    T.StructField("order_id", T.LongType())])


def envelope(cols: T.StructType) -> T.StructType:
    return T.StructType([T.StructField("before", cols), T.StructField("after", cols),
                         T.StructField("op", T.StringType()), T.StructField("ts_ms", T.LongType()),
                         T.StructField("source", T.StructType([T.StructField("lsn", T.LongType())]))])


# ------------------------------------------------------------------ pure transforms (unit-tested)
def parse_cdc(batch: DataFrame, cols: T.StructType, key: str) -> DataFrame:
    """Debezium JSON -> one row per change: the row image, op, lsn. Deletes use the before image."""
    e = batch.select(F.from_json("value", envelope(cols)).alias("e")).where("e IS NOT NULL")
    img = F.when(F.col("e.op") == "d", F.col("e.before")).otherwise(F.col("e.after"))
    return (e.select(img.alias("r"), F.col("e.op").alias("_op"), F.col("e.source.lsn").alias("_lsn"),
                     F.col("e.ts_ms").alias("_ts_ms"))
            .select("r.*", "_op", "_lsn", "_ts_ms").where(F.col(key).isNotNull()))


def latest_per_key(df: DataFrame, key: str) -> DataFrame:
    """Keep only the newest change per key. LSN orders changes in the source database."""
    w = Window.partitionBy(key).orderBy(F.col("_lsn").desc(), F.col("_ts_ms").desc())
    return df.withColumn("_rn", F.row_number().over(w)).where("_rn = 1").drop("_rn")


def typed_orders(df: DataFrame) -> DataFrame:
    return (df.withColumn("amount", F.col("amount").cast("decimal(10,2)"))
              .withColumn("placed_at", F.to_timestamp("placed_at"))
              .withColumn("updated_at", F.to_timestamp("updated_at"))
              .withColumn("order_date", F.to_date(F.from_utc_timestamp("placed_at", TZ))))


def split_events(batch: DataFrame) -> tuple[DataFrame, DataFrame]:
    """Parse clickstream JSON; return (valid, quarantine-with-reason)."""
    p = batch.select("value", "offset", "partition", F.from_json("value", EVENT_SCHEMA).alias("e"))
    reason = (F.when(F.col("e").isNull() | (F.col("e.event_id").isNull() & F.col("e.user_id").isNull()
                                     & F.col("e.event_name").isNull()), "unparseable_json")
               .when(F.col("e.event_id").isNull(), "missing_event_id")
               .when(F.col("e.user_id").isNull(), "missing_user_id")
               .when(F.to_timestamp("e.event_ts").isNull(), "bad_event_ts"))
    p = p.withColumn("reason", reason)
    bad = p.where("reason IS NOT NULL").select(
        F.col("value").alias("raw_value"), "reason", "partition", "offset",
        F.current_timestamp().alias("quarantined_at"))
    ts = F.to_timestamp("event_ts")
    good = (p.where("reason IS NULL").select("e.*")
            .withColumn("event_ts", ts)
            .withColumn("event_date", F.to_date(F.from_utc_timestamp(ts, TZ)))
            .dropDuplicates(["event_id"]))
    return good, bad


def split_ratings(df: DataFrame) -> tuple[DataFrame, DataFrame]:
    ok = F.col("stars").between(1, 5) & F.col("order_id").isNotNull()
    good = (df.where(ok).withColumn("rated_at", F.to_timestamp("rated_at"))
              .withColumn("_rn", F.row_number().over(Window.partitionBy("rating_id").orderBy(F.col("ingested_at").desc())))
              .where("_rn = 1").drop("_rn", "ingested_at", "batch_id"))
    bad = df.where(~ok).withColumn("reason", F.lit("stars_out_of_range"))
    return good, bad


# ------------------------------------------------------------------ merges
def _ensure(spark, path, df: DataFrame, partition_by: list[str] | None = None) -> DeltaTable:
    if not delta_exists(path):
        w = df.limit(0).write.format("delta")
        if partition_by:
            w = w.partitionBy(*partition_by)
        w.save(str(path))
    return DeltaTable.forPath(spark, str(path))


def merge_type1(spark, changes: DataFrame, path, key: str) -> None:
    """Apply the newest change per key; ignore anything older than what's stored (replays, reordering)."""
    src = latest_per_key(changes, key)
    tgt = _ensure(spark, path, src.drop("_op"))
    data_cols = [c for c in src.columns if c != "_op"]
    (tgt.alias("t").merge(src.alias("s"), f"t.{key} = s.{key}")
        .whenMatchedDelete(condition="s._op = 'd' AND s._lsn > t._lsn")
        .whenMatchedUpdate(condition="s._op != 'd' AND s._lsn > t._lsn", set={c: f"s.{c}" for c in data_cols})
        .whenNotMatchedInsert(condition="s._op != 'd'", values={c: f"s.{c}" for c in data_cols})
        .execute())


def merge_scd2(spark, changes: DataFrame, path) -> None:
    """Customers: a city change closes the current row and opens a new one (SCD type 2).
    Name/email changes update the current row in place (type 1). Classic staged-MERGE pattern."""
    u = (latest_per_key(changes.where("_op != 'd'"), "customer_id")
         .withColumn("updated_at", F.to_timestamp("updated_at"))
         .withColumn("created_at", F.to_timestamp("created_at")))
    empty = (u.select("customer_id", "name", "email", "city",
                      F.col("updated_at").alias("valid_from"), F.lit(None).cast("timestamp").alias("valid_to"),
                      F.lit(True).alias("is_current"), "created_at", "_lsn"))
    tgt = _ensure(spark, path, empty)
    cur = tgt.toDF().where("is_current")
    new_versions = (u.alias("u").join(cur.alias("t"), "customer_id")
                    .where("u.city <> t.city AND u._lsn > t._lsn").select("u.*")
                    .withColumn("merge_key", F.lit(None).cast("int")))
    staged = u.withColumn("merge_key", F.col("customer_id")).unionByName(new_versions)
    (tgt.alias("t").merge(staged.alias("s"), "t.customer_id = s.merge_key AND t.is_current")
        .whenMatchedUpdate(condition="s._lsn > t._lsn AND s.city <> t.city",
                           set={"is_current": "false", "valid_to": "s.updated_at"})
        .whenMatchedUpdate(condition="s._lsn > t._lsn AND s.city = t.city",
                           set={"name": "s.name", "email": "s.email", "_lsn": "s._lsn"})
        .whenNotMatchedInsert(values={
            "customer_id": "s.customer_id", "name": "s.name", "email": "s.email", "city": "s.city",
            "valid_from": "CASE WHEN s.merge_key IS NULL THEN s.updated_at ELSE s.created_at END",
            "valid_to": "NULL", "is_current": "true", "created_at": "s.created_at", "_lsn": "s._lsn"})
        .execute())


def merge_insert_new(spark, df: DataFrame, path, key: str, partition_col: str | None = None) -> None:
    tgt = _ensure(spark, path, df, [partition_col] if partition_col else None)
    cond = f"t.{key} = s.{key}" + (f" AND t.{partition_col} = s.{partition_col}" if partition_col else "")
    tgt.alias("t").merge(df.alias("s"), cond).whenNotMatchedInsertAll().execute()


def append(df: DataFrame, path) -> None:
    df.write.format("delta").mode("append").save(str(path))


# ------------------------------------------------------------------ streaming drivers
def _stream(spark, source_path, name: str, where: str | None, fn) -> int:
    counts = {"rows": 0}

    def each(batch: DataFrame, _batch_id: int) -> None:
        batch = batch.persist()
        counts["rows"] += batch.count()
        fn(batch)
        batch.unpersist()

    src = spark.readStream.format("delta").load(str(source_path))
    if where:
        src = src.where(where)
    q = (src.writeStream.foreachBatch(each).option("checkpointLocation", str(CHECKPOINTS / f"silver_{name}"))
         .trigger(availableNow=True).start())
    q.awaitTermination()
    return counts["rows"]


def run(spark) -> dict:
    kr = BRONZE / "kafka_raw"
    m = {}
    m["orders_changes"] = _stream(spark, kr, "orders", "topic = 'foodrun.public.orders'",
                                  lambda b: merge_type1(spark, typed_orders(parse_cdc(b, ORDER_COLS, "order_id")),
                                                        SILVER / "orders", "order_id"))
    m["restaurant_changes"] = _stream(spark, kr, "restaurants", "topic = 'foodrun.public.restaurants'",
                                      lambda b: merge_type1(spark, parse_cdc(b, RESTAURANT_COLS, "restaurant_id")
                                                            .withColumn("updated_at", F.to_timestamp("updated_at")),
                                                            SILVER / "restaurants", "restaurant_id"))
    m["customer_changes"] = _stream(spark, kr, "customers", "topic = 'foodrun.public.customers'",
                                    lambda b: merge_scd2(spark, parse_cdc(b, CUSTOMER_COLS, "customer_id"),
                                                         SILVER / "customers_scd2"))

    def events(b):
        good, bad = split_events(b)
        merge_insert_new(spark, good, SILVER / "events", "event_id", "event_date")
        append(bad, SILVER / "events_quarantine")
    m["event_messages"] = _stream(spark, kr, "events", "topic = 'app.events'", events)

    if delta_exists(BRONZE / "ratings_raw"):
        def ratings(b):
            good, bad = split_ratings(b)
            tgt = _ensure(spark, SILVER / "ratings", good)
            (tgt.alias("t").merge(good.alias("s"), "t.rating_id = s.rating_id")
                .whenMatchedUpdateAll().whenNotMatchedInsertAll().execute())
            append(bad, SILVER / "ratings_quarantine")
        m["rating_records"] = _stream(spark, BRONZE / "ratings_raw", "ratings", None, ratings)
    return m
