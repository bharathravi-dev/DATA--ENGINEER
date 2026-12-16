"""Lab 04: a Fabric Lakehouse notebook, run locally with Spark 4 + Delta Lake.

A Fabric Lakehouse stores tables as Delta in OneLake (Tables/) next to raw files (Files/).
Notebooks are Spark. Here data/lakehouse/ plays OneLake.

1. Bronze: raw JSON files -> Delta table with ingestion metadata
2. Silver: typed orders + exploded items; MERGE a late refund feed (rerun-safe)
3. Gold: daily sales by city, checked against Python
4. Table maintenance: many small appends -> OPTIMIZE (+ Z-ORDER), history, time travel, VACUUM dry run
5. Schema evolution: a new column arrives (mergeSchema)
"""
from __future__ import annotations

import shutil
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import LAKE, OUT, ist_date, make_orders, spark, write_orders  # noqa: E402


def files_in(path: Path) -> int:
    return len([p for p in path.glob("*.parquet")])


def main() -> dict:
    orders = make_orders()
    src = write_orders(orders)
    shutil.rmtree(LAKE, ignore_errors=True)
    s = spark()
    T = LAKE / "Tables"
    res = {}

    # 1. bronze
    from pyspark.sql import functions as F
    raw = s.read.json(str(src))
    bronze = raw.withColumn("_ingested_at", F.current_timestamp()).withColumn("_source_file", F.input_file_name())
    bronze.write.format("delta").mode("overwrite").save(str(T / "bronze_orders"))
    print(f"1) bronze_orders: {s.read.format('delta').load(str(T / 'bronze_orders')).count()} rows")

    # 2. silver
    b = s.read.format("delta").load(str(T / "bronze_orders"))
    silver = (b.select("order_id", "customer_id", "city", "status", F.col("amount").cast("decimal(12,2)").alias("amount"),
                       F.to_timestamp("placed_at").alias("placed_at"))
                .withColumn("order_date", F.to_date(F.from_utc_timestamp("placed_at", "Asia/Kolkata")))
                .dropDuplicates(["order_id"]))
    silver.write.format("delta").mode("overwrite").partitionBy("order_date").save(str(T / "silver_orders"))
    items = b.select("order_id", F.explode("items").alias("i")).select("order_id", "i.sku", "i.qty", "i.price")
    items.write.format("delta").mode("overwrite").save(str(T / "silver_order_items"))
    print(f"2) silver_orders: {silver.count()} rows (partitioned by order_date); "
          f"silver_order_items: {s.read.format('delta').load(str(T / 'silver_order_items')).count()} rows")

    from delta.tables import DeltaTable
    delivered = [o["order_id"] for o in orders if o["status"] == "delivered"]
    refunds = s.createDataFrame([(oid, "refunded") for oid in delivered[:6]], "order_id long, status string")
    tgt = DeltaTable.forPath(s, str(T / "silver_orders"))
    for run in (1, 2):
        v0 = tgt.history(1).collect()[0].version
        (tgt.alias("t").merge(refunds.alias("r"), "t.order_id = r.order_id")
            .whenMatchedUpdate(condition="t.status <> r.status", set={"status": "r.status"}).execute())
        h = tgt.history(1).collect()[0]
        updated = int(h.operationMetrics.get("numTargetRowsUpdated", 0)) if h.version > v0 else 0
        refunded_now = tgt.toDF().where("status = 'refunded'").count()
        print(f"   MERGE refunds run {run}: rows updated {updated}, table version {v0} -> {h.version}, "
              f"refunded rows {refunded_now}")
        res[f"merge{run}"] = updated

    # 3. gold
    gold = (s.read.format("delta").load(str(T / "silver_orders")).where("status = 'delivered'")
              .groupBy("order_date", "city").agg(F.count("*").alias("orders"), F.sum("amount").alias("revenue")))
    gold.write.format("delta").mode("overwrite").save(str(T / "gold_daily_city"))
    g = {(str(r.order_date), r.city): (r.orders, float(r.revenue)) for r in s.read.format("delta").load(str(T / "gold_daily_city")).collect()}
    exp = defaultdict(lambda: [0, 0.0])
    refunded = set(delivered[:6])
    for o in orders:
        if o["status"] == "delivered" and o["order_id"] not in refunded:
            k = (ist_date(o["placed_at"]), o["city"])
            exp[k][0] += 1
            exp[k][1] += o["amount"]
    ok = g.keys() == exp.keys() and all(g[k][0] == exp[k][0] and abs(g[k][1] - exp[k][1]) < 0.01 for k in exp)
    print(f"3) gold_daily_city: {len(g)} rows, ₹{sum(v[1] for v in g.values()):,.2f}; matches Python: {ok}")
    res["gold_ok"] = ok

    # 4. maintenance
    small = T / "events_small"
    for k in range(40):     # a streaming job writing every few seconds makes many small files
        s.createDataFrame([(k * 100 + j, ["Bengaluru", "Chennai", "Hyderabad", "Pune"][j % 4], j * 1.5) for j in range(100)],
                          "event_id long, city string, value double").write.format("delta").mode("append").save(str(small))
    before = files_in(small)
    dt = DeltaTable.forPath(s, str(small))
    dt.optimize().executeZOrderBy("city")
    snapshot_files = s.read.format("delta").load(str(small)).inputFiles()
    print(f"4) events_small: {before} parquet files after 40 appends; after OPTIMIZE ZORDER BY (city): "
          f"{len(snapshot_files)} file(s) in the current version")
    hist = dt.history().select("version", "operation").orderBy("version", ascending=False).limit(3).collect()
    print("   history: " + ", ".join(f"v{h.version} {h.operation}" for h in hist))
    v5 = s.read.format("delta").option("versionAsOf", 5).load(str(small)).count()
    print(f"   time travel: version 5 had {v5} rows; current has {s.read.format('delta').load(str(small)).count()}")
    dry = s.sql(f"VACUUM delta.`{small}` RETAIN 168 HOURS DRY RUN").count()
    print(f"   VACUUM ... RETAIN 168 HOURS DRY RUN: {dry} files would be deleted now (old files are kept 7 days "
          "so time travel and running readers still work)")
    res.update(before=before, after=len(snapshot_files), v5=v5)

    # 5. schema evolution
    new = s.createDataFrame([(999001, "Pune", 12.5, 20.0)], "event_id long, city string, value double, tip double")
    try:
        new.write.format("delta").mode("append").save(str(small))
        evo = "accepted without mergeSchema (unexpected)"
    except Exception as e:  # noqa: BLE001
        evo = f"refused: {type(e).__name__} (schema mismatch)"
    new.write.format("delta").mode("append").option("mergeSchema", "true").save(str(small))
    cols = s.read.format("delta").load(str(small)).columns
    print(f"5) append with a new column: {evo}; with mergeSchema=true: columns now {cols}")
    res["cols"] = cols
    s.stop()
    return res


if __name__ == "__main__":
    main()
