# 12: Applying CDC to Delta (`MERGE`, `APPLY CHANGES` / `AUTO CDC`) ⭐⭐

> The payoff: a Delta table that mirrors the source table, kept current by a stream of Debezium events, correct even when one batch has several changes for a row, when events are re-delivered, and when rows are deleted. Then Delta's change data feed passes the changes on to gold.

## What you'll learn
- The CDC MERGE: latest change per key, ordered by LSN, deletes, guards against stale events
- Handling tombstones and the first batch
- Delta Change Data Feed (CDF) for downstream jobs
- The declarative version in Databricks pipelines (`APPLY CHANGES` / `AUTO CDC`)
- SCD type 1 vs type 2 from CDC

**Lab:** [project/labs/lab_12_applying_cdc_to_delta.py](project/labs/lab_12_applying_cdc_to_delta.py) · output in [results/labs/lab_12_applying_cdc_to_delta.txt](project/results/labs/lab_12_applying_cdc_to_delta.txt) · code `apply_cdc_batch` in [project/pipeline/cdc.py](project/pipeline/cdc.py)

---

## 1. The MERGE
```python
def apply_cdc_batch(spark, batch_df, target_path):
    ch = (batch_df.filter("value IS NOT NULL")                          # skip tombstones
          .select(F.from_json(F.col("value").cast("string"), DEBEZIUM_SCHEMA).alias("e")).select("e.*")
          .select("op", F.col("source.lsn").alias("lsn"),
                  F.coalesce("after.restaurant_id", "before.restaurant_id").alias("restaurant_id"),
                  "after.name", "after.city", "after.rating", "after.updated_at"))
    latest = ch.withColumn("rn", F.row_number().over(
                 Window.partitionBy("restaurant_id").orderBy(F.desc("lsn")))).filter("rn = 1").drop("rn")
    if not DeltaTable.isDeltaTable(spark, target_path):                 # first batch creates the table
        latest.filter("op != 'd'").drop("op").write.format("delta") \
              .option("delta.enableChangeDataFeed", "true").save(target_path)
        return
    (DeltaTable.forPath(spark, target_path).alias("t")
       .merge(latest.alias("s"), "t.restaurant_id = s.restaurant_id")
       .whenMatchedDelete(condition="s.op = 'd' AND s.lsn > t.lsn")
       .whenMatchedUpdate(condition="s.op != 'd' AND s.lsn > t.lsn", set={...})
       .whenNotMatchedInsert(condition="s.op != 'd'", values={...})
       .execute())

stream.writeStream.foreachBatch(lambda df, bid: apply_cdc_batch(spark, df, path)).option("checkpointLocation", ck)...
```
Four rules: skip tombstones; keep the **highest LSN per key** in the batch; only apply a change **newer than the row's LSN** (store the LSN in the target); never insert a delete.

## 2. Lab
```
round 1: inserts, two updates to restaurant 1, a delete, in ONE micro-batch
    lsn=6, restaurant_id=1, ... rating=4.6
    lsn=2, restaurant_id=2, ... city=Chennai
    lsn=3, restaurant_id=3, ... city=Mumbai
    after round 1: delta has 3 rows, source has 3; equal = True
round 2: update, delete, re-insert, plus a STALE duplicate of an old event
    re-sent stale event: lsn 5 restaurant 1 rating 4.3
    after round 2: delta has 3 rows, source has 3; equal = True
    restaurant 1 kept rating 4.6
```
Restaurant 4 was inserted and deleted in the same batch: its latest change is the delete, so it never appears. The stale LSN 5 event lost to the stored LSN 6.

**Known gap:** a stale *update* that arrives after its row was deleted would re-insert it (the target no longer has the row's LSN). Fixes: soft deletes (keep the row with `is_deleted=true` and its LSN), or keep a small table of deleted keys and LSNs. Databricks' `APPLY CHANGES` keeps tombstones internally for exactly this reason.

## 3. Change Data Feed: pass changes downstream
```
_commit_version=0, _change_type=insert,           restaurant_id=1, city=Pune,      rating=4.6
_commit_version=1, _change_type=update_preimage,  restaurant_id=2, city=Chennai,   rating=4.4
_commit_version=1, _change_type=update_postimage, restaurant_id=2, city=Bengaluru, rating=4.5
_commit_version=1, _change_type=delete,           restaurant_id=3, city=Mumbai,    rating=3.9
_commit_version=1, _change_type=insert,           restaurant_id=5, city=Delhi,     rating=4.2
```
With `delta.enableChangeDataFeed=true`, gold jobs read `spark.readStream.format("delta").option("readChangeFeed", "true")` and process only changed rows instead of rescanning silver: CDC all the way through the medallion.

## 4. The declarative version (Databricks) ⚠️ NOT RUN
Databricks pipelines (formerly Delta Live Tables, now Lakeflow Declarative Pipelines; the core was open-sourced as Spark Declarative Pipelines) do all of the above in a few lines. `APPLY CHANGES` was renamed `AUTO CDC` in 2025 ⚠️ VERIFY current syntax in the docs.
```sql
CREATE OR REFRESH STREAMING TABLE dim_restaurants;

CREATE FLOW restaurants_cdc AS AUTO CDC INTO dim_restaurants
FROM stream(cdc_restaurants_parsed)
KEYS (restaurant_id)
APPLY AS DELETE WHEN op = 'd'
SEQUENCE BY lsn
COLUMNS * EXCEPT (op, lsn)
STORED AS SCD TYPE 1;          -- or SCD TYPE 2 for full history (__START_AT / __END_AT columns)
```
```python
import dlt
from pyspark.sql.functions import expr
dlt.create_streaming_table("dim_restaurants")
dlt.apply_changes(target="dim_restaurants", source="cdc_restaurants_parsed", keys=["restaurant_id"],
                  sequence_by="lsn", apply_as_deletes=expr("op = 'd'"),
                  except_column_list=["op", "lsn"], stored_as_scd_type=1)
```
It handles out-of-order events, multiple changes per key and deletes for you.

## 5. SCD type 1 or 2 from CDC
- **Type 1** (this lesson): current state only.
- **Type 2**: every change becomes a version row with valid_from/valid_to. With CDC you have the exact change sequence, so type 2 is a MERGE that closes the current row and inserts a new one (Ch 4 L07 for the pattern) or `STORED AS SCD TYPE 2`.

## 6. Interview answer
> "I stream the Debezium topic with foreachBatch. Each batch: drop tombstones, keep the latest change per key by LSN, then MERGE: delete when op is d, update only if the LSN is newer than the stored one, insert otherwise. That handles re-delivery and out-of-order events. I enable change data feed on the table so downstream jobs process only changes. On Databricks, APPLY CHANGES or AUTO CDC does the same declaratively, including SCD type 2."

---

**Next:** [13: Mini Project: FoodRun Real-time Revenue with CDC](13-mini-project-realtime-revenue.md)
