"""Chapter 12 mini project: partner REST API + operational database -> Delta lakehouse, incrementally.

  ratings API (cursor pages, auth, rate limit) --> bronze.ratings (append, raw + metadata)
                                                --> silver.ratings (MERGE, latest per restaurant)
  orders DB (JDBC, parallel by order_id)        --> silver.orders  (MERGE on order_id, picks up status updates)
                                                --> gold.restaurant_daily (delivered revenue + current rating)

Incremental state lives in a small JSON file (state.json) and is saved only AFTER the writes succeed, so a
failed run is simply re-run. Each source re-reads a short overlap window behind its watermark and MERGE
removes the duplicates, so late-arriving rows aren't lost and re-runs don't double count.
"""
import datetime as dt
import json
import sqlite3
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pyspark.sql import functions as F, Window  # noqa: E402

from common import jdbc_url  # noqa: E402

RATINGS_SCHEMA = "restaurant_id INT, rating DOUBLE, review_count INT, tags ARRAY<STRING>, updated_at STRING"
TS_FMT = "%Y-%m-%dT%H:%M:%SZ"


# ---------------------------------------------------------------- state
def load_state(path):
    p = Path(path)
    return json.loads(p.read_text()) if p.exists() else {}


def save_state(path, state):
    p = Path(path)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=2, sort_keys=True))
    tmp.replace(p)          # atomic rename: never a half-written state file


def minus_seconds(ts, seconds, fmt=TS_FMT):
    return (dt.datetime.strptime(ts, fmt) - dt.timedelta(seconds=seconds)).strftime(fmt)


# ---------------------------------------------------------------- delta helpers
def merge_latest(spark, df, path, key, order_col):
    """Keep the newest row per key in df, then MERGE into the Delta table at path (create it on first run).
    Only overwrites a target row when the incoming row is newer, so replays and overlaps are harmless."""
    from delta.tables import DeltaTable

    w = Window.partitionBy(key).orderBy(F.col(order_col).desc())
    latest = df.withColumn("_rn", F.row_number().over(w)).filter("_rn = 1").drop("_rn")
    if not DeltaTable.isDeltaTable(spark, str(path)):
        latest.write.format("delta").save(str(path))
        return {"inserted": latest.count(), "updated": 0}
    t = DeltaTable.forPath(spark, str(path))
    (t.alias("t").merge(latest.alias("s"), f"t.{key} = s.{key}")
       .whenMatchedUpdateAll(condition=f"s.{order_col} > t.{order_col}")
       .whenNotMatchedInsertAll()
       .execute())
    m = t.history(1).select("operationMetrics").first()[0]
    return {"inserted": int(m.get("numTargetRowsInserted", 0)), "updated": int(m.get("numTargetRowsUpdated", 0))}


# ---------------------------------------------------------------- source 1: REST API
def ingest_ratings(spark, client, lake, state, overlap_s=600, run_id=None):
    since = state.get("ratings_watermark")
    query_from = minus_seconds(since, overlap_s) if since else None
    rows = [r for page in client.iter_ratings(updated_since=query_from, limit=200) for r in page]
    out = {"query_from": query_from, "fetched": len(rows), "api_requests": client.stats["requests"]}
    if not rows:
        return out | {"inserted": 0, "updated": 0}
    df = spark.createDataFrame([(r["restaurant_id"], float(r["rating"]), int(r["review_count"]), r["tags"], r["updated_at"]) for r in rows], RATINGS_SCHEMA)
    bronze = (df.withColumn("_ingested_at", F.current_timestamp())
                .withColumn("_run_id", F.lit(run_id or str(uuid.uuid4())))
                .withColumn("_source", F.lit("ratemyplate:/v1/ratings")))
    bronze.write.format("delta").mode("append").save(str(Path(lake) / "bronze" / "ratings"))
    silver = df.withColumn("updated_at", F.to_timestamp("updated_at", "yyyy-MM-dd'T'HH:mm:ss'Z'"))
    res = merge_latest(spark, silver, Path(lake) / "silver" / "ratings", "restaurant_id", "updated_at")
    state["ratings_watermark"] = max([since or ""] + [r["updated_at"] for r in rows])
    return out | res


# ---------------------------------------------------------------- source 2: JDBC
def jdbc_bounds(db_path, where):
    """Ask the database for min/max of the partition column for exactly the rows we will read."""
    con = sqlite3.connect(db_path)
    lo, hi, n = con.execute(f"SELECT min(order_id), max(order_id), count(*) FROM orders WHERE {where}").fetchone()
    con.close()
    return lo, hi, n


def read_orders_jdbc(spark, db_path, where="1=1", num_partitions=4):
    lo, hi, n = jdbc_bounds(db_path, where)
    if n == 0:
        return None, 0
    df = (spark.read.format("jdbc")
          .option("url", jdbc_url(db_path))
          .option("driver", "org.sqlite.JDBC")
          .option("dbtable", f"(SELECT * FROM orders WHERE {where}) AS src")   # the filter runs IN the database
          .option("partitionColumn", "order_id").option("lowerBound", lo).option("upperBound", hi + 1)
          .option("numPartitions", num_partitions)
          .option("fetchsize", 10_000)
          .load())
    # SQLite's JDBC driver reports TEXT columns as VARCHAR(0). df.dtypes still says "string", but Spark keeps
    # varchar(0) in the column metadata and Delta then rejects every value as "too long". Dropping the metadata
    # fixes it, and an explicit cast is what drops it (alias(metadata={}) does not). Always check JDBC types (Oracle NUMBER, SQL Server DATETIMEOFFSET, MySQL TINYINT(1)...).
    df = df.select(*[F.col(c).cast("string").alias(c) if t == "string" else F.col(c) for c, t in df.dtypes])
    return df, n


def ingest_orders(spark, db_path, lake, state, overlap_s=600, num_partitions=4):
    since = state.get("orders_watermark")
    where = f"updated_at > '{minus_seconds(since, overlap_s, '%Y-%m-%d %H:%M:%S')}'" if since else "1=1"
    df, n = read_orders_jdbc(spark, db_path, where, num_partitions)
    out = {"where": where, "fetched": n}
    if df is None:
        return out | {"inserted": 0, "updated": 0}
    df = (df.withColumn("created_at", F.to_timestamp("created_at"))
            .withColumn("updated_at", F.to_timestamp("updated_at"))
            .withColumn("order_date", F.to_date("created_at")))
    res = merge_latest(spark, df, Path(lake) / "silver" / "orders", "order_id", "updated_at")
    new_wm = df.agg(F.date_format(F.max("updated_at"), "yyyy-MM-dd HH:mm:ss")).first()[0]
    state["orders_watermark"] = max(since or "", new_wm)
    return out | res | {"partitions": df.rdd.getNumPartitions()}


# ---------------------------------------------------------------- gold
def build_gold(spark, lake):
    orders = spark.read.format("delta").load(str(Path(lake) / "silver" / "orders"))
    ratings = spark.read.format("delta").load(str(Path(lake) / "silver" / "ratings"))
    gold = (orders.filter("status = 'DELIVERED'")
            .groupBy("order_date", "restaurant_id")
            .agg(F.count("*").alias("delivered_orders"), F.round(F.sum("total_amount"), 2).alias("revenue"))
            .join(F.broadcast(ratings.select("restaurant_id", "rating", "review_count")), "restaurant_id", "left")
            .withColumn("rating_band", F.when(F.col("rating") >= 4.5, "top").when(F.col("rating") >= 3.5, "good")
                                         .when(F.col("rating").isNotNull(), "low").otherwise("unrated")))
    gold.write.format("delta").mode("overwrite").save(str(Path(lake) / "gold" / "restaurant_daily"))
    return gold


def run_once(spark, client, db_path, lake, state_path, run_id=None):
    state = load_state(state_path)
    r = ingest_ratings(spark, client, lake, state, run_id=run_id)
    o = ingest_orders(spark, db_path, lake, state)
    build_gold(spark, lake)
    save_state(state_path, state)       # only after every write succeeded
    return r, o, state


# ---------------------------------------------------------------- simulate the next day in the source DB
def simulate_orders_next_day(db_path, new_orders=50_000, status_changes=2_000, seed=99):
    import random
    from common import make_orders_db
    con = sqlite3.connect(db_path)
    top = con.execute("SELECT max(order_id) FROM orders").fetchone()[0]
    con.close()
    make_orders_db(db_path, n=new_orders, first_id=top + 1, start=dt.datetime(2026, 3, 2), seed=seed, append=True)
    rng = random.Random(seed)
    con = sqlite3.connect(db_path)
    ids = rng.sample(range(1, top + 1), status_changes)
    con.executemany("UPDATE orders SET status = 'REFUNDED', updated_at = ? WHERE order_id = ?",
                    [(f"2026-03-02 {rng.randint(0, 23):02d}:{rng.randint(0, 59):02d}:00", i) for i in ids])
    con.commit()
    con.close()
    return ids


if __name__ == "__main__":
    import shutil
    from api.mock_partner_api import PartnerAPI, TOKEN
    from api.client import Client
    from common import get_spark, make_orders_db, WORK

    base = WORK / "mini"
    shutil.rmtree(base, ignore_errors=True)
    base.mkdir(parents=True)
    lake, db, state_path = base / "lake", base / "foodrun_oltp.db", base / "state.json"
    make_orders_db(db, n=200_000)
    api = PartnerAPI(rate=10).start()           # a strict partner: 10 requests per second
    spark = get_spark("ch12-mini")

    def show(day, r, o):
        print(f"  ratings API : from {r['query_from']} -> fetched {r['fetched']:5d} in {r['api_requests']} requests | "
              f"silver inserted {r['inserted']}, updated {r['updated']}")
        print(f"  orders JDBC : {o['where']} -> fetched {o['fetched']:6d} | silver inserted {o['inserted']}, updated {o['updated']}"
              + (f" | {o['partitions']} JDBC partitions" if 'partitions' in o else ""))

    print("== Day 1: first (full) load ==")
    r, o, st = run_once(spark, Client(api.base_url, TOKEN), db, lake, state_path, run_id="day1")
    show(1, r, o)
    print(f"  state saved : {st}")

    print("\n== Day 2: partner changes 300 ratings + 50 new restaurants; app adds 50k orders, refunds 2k old ones ==")
    api.data.advance_day(changed=300, new=50)
    refunded = simulate_orders_next_day(db)
    r, o, st = run_once(spark, Client(api.base_url, TOKEN), db, lake, state_path, run_id="day2")
    show(2, r, o)

    print("\n== Day 2 again (re-run after a 'failure'): nothing new, nothing doubled ==")
    r, o, st = run_once(spark, Client(api.base_url, TOKEN), db, lake, state_path, run_id="day2-rerun")
    show(2, r, o)

    print("\n== Checks against the sources ==")
    so = spark.read.format("delta").load(str(lake / "silver" / "orders"))
    sr = spark.read.format("delta").load(str(lake / "silver" / "ratings"))
    con = sqlite3.connect(db)
    src_n, src_rev = con.execute("SELECT count(*), round(sum(total_amount), 2) FROM orders WHERE status='DELIVERED'").fetchone()
    con.close()
    gold = spark.read.format("delta").load(str(lake / "gold" / "restaurant_daily"))
    g = gold.agg(F.sum("delivered_orders"), F.round(F.sum("revenue"), 2)).first()
    print(f"  silver.orders rows {so.count()} (source 250000) | duplicates by order_id: {so.count() - so.select('order_id').distinct().count()}")
    print(f"  refunded orders now REFUNDED in silver: {so.filter(F.col('order_id').isin(refunded) & (F.col('status') == 'REFUNDED')).count()} of {len(refunded)}")
    print(f"  silver.ratings rows {sr.count()} (partner has {len(api.data.rows)}) | bronze.ratings rows (all raw pulls) "
          f"{spark.read.format('delta').load(str(lake / 'bronze' / 'ratings')).count()}")
    print(f"  gold delivered orders {g[0]} vs source {src_n} | revenue {g[1]} vs source {src_rev} | match: {g[0] == src_n and abs(g[1] - src_rev) < 0.05}")
    print("  gold sample:")
    for row in gold.orderBy(F.desc("revenue")).limit(3).collect():
        print(f"    {row.order_date} restaurant {row.restaurant_id:3d}: {row.delivered_orders} orders, revenue {row.revenue}, rating {row.rating} ({row.rating_band})")
    spark.stop()
    api.stop()
