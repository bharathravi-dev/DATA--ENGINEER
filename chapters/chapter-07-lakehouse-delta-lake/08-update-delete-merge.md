# 08: UPDATE, DELETE and MERGE ⭐⭐

> Changing rows in files that can't be edited is Delta's biggest trick. This lesson shows what `UPDATE`, `DELETE` and `MERGE` really do (they **rewrite whole files**), how to write the upsert every pipeline needs, how to delete rows the source no longer has, and the `MERGE` error everyone hits once.

## What you'll learn
- `UPDATE` and `DELETE`, and the metrics that show how much they rewrote
- `MERGE INTO` as an **upsert**: update what exists, insert what's new
- Conditional clauses: `WHEN MATCHED AND ...`, `WHEN NOT MATCHED BY SOURCE`
- The **multiple source rows** error and the `row_number()` fix
- How `MERGE` builds SCD Type 1 and Type 2 dimensions (Ch 4)
- Making `MERGE` fast and safe to re-run

**Lab:** [project/labs/lab_08_dml_merge.py](project/labs/lab_08_dml_merge.py) · output in [results/labs/lab_08_dml_merge.txt](project/results/labs/lab_08_dml_merge.txt)

---

## 1. UPDATE and DELETE rewrite files

The lab writes 1,000 orders as 4 files of ~250 rows each, then:

```sql
UPDATE orders SET status = 'REFUNDED' WHERE order_id = 7;
DELETE FROM orders WHERE status = 'CANCELLED';
```

```
    UPDATE 1 row   : numUpdatedRows=1, numCopiedRows=249, numRemovedFiles=1, numAddedFiles=1
    DELETE by value: numDeletedRows=69, numCopiedRows=931, numRemovedFiles=4, numAddedFiles=2
    rows now       : 931
```

- To change **1** row, Delta found the one file holding order 7, wrote a new file with that row changed **plus the other 249 rows copied**, and committed "remove old file, add new file". This is **copy-on-write**.
- The `DELETE` matched rows in all 4 files, so it rewrote all of them: 931 rows copied to delete 69.
- Rule: **the cost of a change is the size of the files it touches, not the number of rows it changes.** Two ways to cut it: data layout that keeps matching rows together (lessons 10–12), and **deletion vectors**, which mark rows as deleted without rewriting (lesson 11).

How does Delta find the files? It first uses the min/max stats in the log to skip files that can't match, then scans the rest to find the exact rows. A `WHERE order_id = 7` on a table sorted by `order_id` touches 1 file; on a random layout it may touch many.

---

## 2. MERGE: the upsert

Every pipeline that loads changes needs "update the rows I already have, insert the new ones". That's `MERGE`:

```sql
MERGE INTO orders AS t
USING changes AS s
ON t.order_id = s.order_id
WHEN MATCHED THEN UPDATE SET t.status = s.status
WHEN NOT MATCHED THEN INSERT *
```

The lab's source has 3 known orders with a new status and 2 brand-new orders:

```
    metrics: numSourceRows=5, numTargetRowsUpdated=3, numTargetRowsInserted=2, numTargetRowsDeleted=0,
             numTargetFilesRemoved=2, numTargetFilesAdded=1
+--------+----------------+
|order_id|          status|
+--------+----------------+
|       1|OUT_FOR_DELIVERY|
|       2|OUT_FOR_DELIVERY|
|       3|OUT_FOR_DELIVERY|
|    5001|       DELIVERED|
|    5002|       DELIVERED|
+--------+----------------+
```

Under the hood, `MERGE` is a **join** between the source and the target files that might match, followed by a rewrite of the target files that do match. So the usual join rules apply: a small source gets broadcast; a big source means a shuffle (Ch 11).

### The full grammar

```sql
MERGE INTO target t
USING source s
ON <join condition>
WHEN MATCHED [AND <cond>] THEN UPDATE SET ... | UPDATE SET * | DELETE
WHEN NOT MATCHED [BY TARGET] [AND <cond>] THEN INSERT ... | INSERT *
WHEN NOT MATCHED BY SOURCE [AND <cond>] THEN UPDATE SET ... | DELETE
```

- Clauses of the same kind are checked **in order**; the first whose condition is true wins.
- `UPDATE SET *` / `INSERT *` match columns by **name**.
- The Python API (`DeltaTable.forPath(...).merge(...)`) has the same clauses: `whenMatchedUpdate`, `whenMatchedUpdateAll`, `whenMatchedDelete`, `whenNotMatchedInsert(All)`, `whenNotMatchedBySourceUpdate/Delete`.

---

## 3. WHEN NOT MATCHED BY SOURCE: mirror a full list

When the source is the **complete** current list (all restaurants, all products), rows missing from it should go. The lab merges a "today's restaurants" list into a 4-row table:

```python
(DeltaTable.forPath(spark, rpath).alias("t")
    .merge(latest.alias("s"), "t.restaurant_id = s.restaurant_id")
    .whenMatchedUpdate(condition="t.name <> s.name", set={"name": "s.name"})
    .whenNotMatchedInsertAll()
    .whenNotMatchedBySourceDelete()
    .execute())
```

```
    updated=1 inserted=1 deleted=2
    table now: [(1, 'Biryani Junction'), (2, 'Udupi Upahar Express'), (5, 'Chennai Tiffins')]
```

- Restaurant 2 renamed → **updated**. Restaurant 1 unchanged → skipped thanks to `t.name <> s.name` (no pointless rewrite and no fake change in the Change Data Feed).
- Restaurant 5 new → **inserted**.
- Restaurants 3 and 4 missing from the source → **deleted**.

⚠️ Only use `NOT MATCHED BY SOURCE ... DELETE` when the source really is complete. On an incremental feed it would delete everything not in today's batch. A safer variant is a soft delete: `WHEN NOT MATCHED BY SOURCE THEN UPDATE SET is_active = false`.

---

## 4. The error everyone hits once

```
    MERGE FAILED: [DELTA_MULTIPLE_SOURCE_ROW_MATCHING_TARGET_ROW_IN_MERGE] Cannot perform Merge as multiple
                  source rows matched and attempted to modify the same
    after de-duplicating: {'order_id': 10, 'status': 'DELIVERED'}
```

The source had **two events for order 10** (OUT_FOR_DELIVERY at 12:00, DELIVERED at 12:40). Which should win? Delta refuses to guess. The fix is always the same: **reduce the source to one row per key before merging.**

```python
from pyspark.sql import Window, functions as F
w = Window.partitionBy("order_id").orderBy(F.col("event_ts").desc())
latest = src.withColumn("rn", F.row_number().over(w)).where("rn = 1").drop("rn")
```

In SQL: `QUALIFY row_number() OVER (PARTITION BY order_id ORDER BY event_ts DESC) = 1` (Ch 1 lesson 10). Ch 1 lesson 12 covers `MERGE` in plain SQL.

---

## 5. Safe to re-run: the idempotent MERGE

Pipelines fail and get re-run, and late data arrives out of order. A good `MERGE` gives the same result however many times it runs:

```sql
MERGE INTO silver.orders t
USING latest_events s
ON t.order_id = s.order_id
WHEN MATCHED AND s.event_ts > t.last_event_ts THEN UPDATE SET *   -- only move forward in time
WHEN NOT MATCHED THEN INSERT *
```

The `s.event_ts > t.last_event_ts` guard means an old or repeated event can never overwrite newer data. The mini project uses exactly this (lesson 15): re-running silver with no new data produced `numTargetRowsUpdated=0`.

---

## 6. SCD Type 1 and Type 2 with MERGE

From [Chapter 4 lesson 07](../chapter-04-data-modeling/07-slowly-changing-dimensions.md): **Type 1** overwrites (no history), **Type 2** keeps every version with `valid_from`, `valid_to`, `is_current`.

**Type 1** is the upsert from section 2.

**Type 2** needs one trick: a changed customer must both **close** the old row (update) **and** get a **new** row (insert), but one source row can only take one action in one `MERGE`. So you feed changed rows in twice, once with a `NULL` merge key:

```sql
MERGE INTO dim_customer t
USING (
  -- 1) every incoming row, keyed normally: closes the current row if it changed, inserts brand-new customers
  SELECT s.customer_id AS merge_key, s.* FROM staged_customers s
  UNION ALL
  -- 2) changed customers again, with a NULL key: they never match, so they get inserted as the new version
  SELECT NULL AS merge_key, s.*
  FROM staged_customers s
  JOIN dim_customer t ON s.customer_id = t.customer_id AND t.is_current
  WHERE s.city <> t.city OR s.phone <> t.phone
) src
ON t.customer_id = src.merge_key AND t.is_current
WHEN MATCHED AND (t.city <> src.city OR t.phone <> src.phone) THEN
  UPDATE SET is_current = false, valid_to = src.updated_at
WHEN NOT MATCHED THEN
  INSERT (customer_id, city, phone, valid_from, valid_to, is_current)
  VALUES (src.customer_id, src.city, src.phone, src.updated_at, NULL, true)
```

On Databricks, Lakeflow's `AUTO CDC ... STORED AS SCD TYPE 2` (Ch 6 lesson 15) and dbt snapshots (Ch 17) generate this for you. Know the hand-written version for interviews. Project 1 asks you to build one ([20-project-1-guide.md](20-project-1-guide.md)). Watch out for `NULL`s: `s.phone <> t.phone` is NULL (not true) when either side is NULL. Use `NOT (s.phone <=> t.phone)` to compare NULL-safely.

---

## 7. Making MERGE fast

| Problem | Fix |
|---|---|
| MERGE scans the whole target | Add a filter the target is laid out by to the `ON` clause, e.g. `AND t.order_date >= '2026-03-01'`, so files outside the range are skipped |
| Big source shuffles | De-duplicate and filter the source first; broadcast it if small |
| Rewrites huge files for few changes | Turn on **deletion vectors** (lesson 11); cluster by the merge key |
| Many small files after frequent merges | `OPTIMIZE` regularly, or optimized writes / auto compaction (lesson 10) |
| Pointless rewrites of unchanged rows | Add `AND (t.col1 <> s.col1 OR ...)` to `WHEN MATCHED` |

---

## Try it
1. Run the lab. Why did the `UPDATE` copy exactly 249 rows?
2. Write a `MERGE` for FoodRun ratings: source `new_ratings(order_id, rating, rated_at)`. Update the rating only if `rated_at` is newer; insert new ones; never delete.
3. Your incremental feed sends `op` = `I`, `U` or `D` per row (a CDC feed, Ch 14). Write one `MERGE` that inserts, updates and deletes accordingly.
4. A `MERGE` into a 2 TB `silver.orders` table takes 40 minutes although the source has 50,000 rows, all from the last 3 days. The table is clustered by `order_date`. What's the first thing you'd add?
5. Explain, in two sentences, why the SCD2 `MERGE` needs the `UNION ALL` with a `NULL` key.

Solutions: [17-solutions.md](17-solutions.md#08-update-delete-merge).

---

**Next:** [09: Schema Enforcement and Schema Evolution](09-schema-enforcement-and-evolution.md)
