# 06: Silver: CDC to Current State, SCD2, Dedupe and Quarantine

> Silver is where correctness is won or lost. Each table is fed incrementally from bronze and written with a MERGE that is safe to replay, safe against out-of-order changes, and honest about bad records.

**Code:** [project/pipeline/silver.py](project/pipeline/silver.py). Tests: [project/tests/test_silver.py](project/tests/test_silver.py).

---

## 1. The pattern for every silver table
```python
(spark.readStream.format("delta").load("lake/bronze/kafka_raw")     # Delta as a streaming source
      .where("topic = 'foodrun.public.orders'")
      .writeStream.foreachBatch(merge_orders)                         # MERGE per micro-batch
      .option("checkpointLocation", "lake/_checkpoints/silver_orders")
      .trigger(availableNow=True).start())
```
Each silver table has its own checkpoint, so it only processes bronze rows it hasn't seen. `foreachBatch` can run a batch twice after a failure, so **every merge must be idempotent**.

## 2. Orders: CDC → current state
1. **Parse** the Debezium envelope; for deletes take `before`, otherwise `after`; keep `op` and `lsn`.
2. **Latest per key**: `row_number() over (partition by order_id order by lsn desc)`. Two changes to one order in a batch (placed → delivered) collapse to the newest.
3. **MERGE with an LSN guard**:
```python
(target.alias("t").merge(src.alias("s"), "t.order_id = s.order_id")
   .whenMatchedDelete(condition="s._op = 'd' AND s._lsn > t._lsn")
   .whenMatchedUpdate(condition="s._op != 'd' AND s._lsn > t._lsn", set=...)
   .whenNotMatchedInsert(condition="s._op != 'd'", values=...)
   .execute())
```
`s._lsn > t._lsn` is what makes it safe: a replayed or late, older change can't overwrite newer data. The unit test feeds the same batch twice plus a stale change and expects one correct row.

4. **Business day**: `order_date = to_date(from_utc_timestamp(placed_at, 'Asia/Kolkata'))`. An order at 20:00 UTC on Dec 1 is Dec 2 in India (tested).

## 3. Customers: SCD type 2
City is tracked with history; name and email are overwritten (type 1). The **staged MERGE** pattern:
```
staged = latest change per customer (merge_key = customer_id)          → closes the current row
       ∪ same rows again with merge_key = NULL, only if city changed   → can't match, so INSERT the new version
MERGE target t USING staged s ON t.customer_id = s.merge_key AND t.is_current
  WHEN MATCHED AND s._lsn > t._lsn AND s.city <> t.city THEN UPDATE SET is_current = false, valid_to = s.updated_at
  WHEN MATCHED AND s._lsn > t._lsn AND s.city =  t.city THEN UPDATE SET name, email   (type 1)
  WHEN NOT MATCHED THEN INSERT new version (valid_from = updated_at, valid_to = NULL, is_current = true)
```
After 7 days: 600 customers, 630 rows (5 moves a day × 6 days after the first). The dbt test `one_current_row_per_customer` checks one current row each and no overlapping ranges.

**Known limit:** several moves of one customer inside one batch collapse to the last (ADR 0003). For daily reporting that's fine; for per-change history, process versions in LSN order.

## 4. Events: parse, quarantine, dedupe
```python
reason = (when(all fields null, "unparseable_json")
          .when(e.event_id is null, "missing_event_id")
          .when(e.user_id is null,  "missing_user_id")
          .when(to_timestamp(e.event_ts) is null, "bad_event_ts"))
good → dropDuplicates(["event_id"]) → MERGE insert-if-new on (event_id, event_date)   # dedupe across batches too
bad  → append to silver/events_quarantine with the raw value and the reason
```
Day 1: 2,497 messages → 2,446 events + 27 quarantined (24 missing `user_id`, 3 garbage) + 24 duplicates dropped. Quarantine keeps bad data **visible and replayable** instead of silently dropped; the quality gate alerts if the rate passes 3%.

## 5. Ratings
`stars` outside 1–5 → `ratings_quarantine`; duplicates from the API overlap → newest `ingested_at` per `rating_id` wins, then MERGE.

## 6. Proving it: the replay drill
Delete the `silver_orders` checkpoint, so silver re-reads **every** order change in bronze:
```
warehouse now: 1127 orders, ₹647,496.71
silver ok  orders_changes=2291
warehouse after replay: 1127 orders, ₹647,496.71   identical: True
```

## Check yourself
1. Without the `_lsn > t._lsn` guard, what can a replay do?
2. Why does the SCD2 MERGE need each changed row twice?
3. Why quarantine instead of dropping bad events?

---

**Next:** [07: The Warehouse with dbt](07-warehouse-with-dbt.md)
