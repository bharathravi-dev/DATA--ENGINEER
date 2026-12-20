# 11: Liquid Clustering, Change Data Feed and Deletion Vectors ⭐

> Three newer Delta features that interviewers now expect you to know. **Liquid clustering** replaces partitioning and Z-order for most tables. **Change Data Feed** tells downstream jobs exactly which rows changed. **Deletion vectors** make `DELETE`, `UPDATE` and `MERGE` mark rows instead of rewriting files. The lab tries all three.

## What you'll learn
- `CLUSTER BY`, how `OPTIMIZE` clusters incrementally, and changing keys later
- Why you can't partition and liquid-cluster the same table
- Turning on **CDF**, reading `table_changes`, and the four `_change_type` values
- How **deletion vectors** turn a 99,999-row rewrite into a tiny `.bin` file, and `REORG ... APPLY (PURGE)`
- Table features and what they mean for old readers

**Lab:** [project/labs/lab_11_modern_delta.py](project/labs/lab_11_modern_delta.py) · output in [results/labs/lab_11_modern_delta.txt](project/results/labs/lab_11_modern_delta.txt)

---

## 1. Liquid clustering

```sql
CREATE TABLE orders (...) CLUSTER BY (city);
OPTIMIZE orders;                                  -- clusters the data
ALTER TABLE orders CLUSTER BY (city, order_date); -- change the keys any time
ALTER TABLE orders CLUSTER BY NONE;               -- turn it off
```

```
== 1. Liquid clustering ==
    clusteringColumns: ['city'] | numFiles before OPTIMIZE: 8
    numFiles after OPTIMIZE: 1
    table features: ['appendOnly', 'clustering', 'domainMetadata', 'invariants']
    after ALTER ... CLUSTER BY (city, order_date): ['city', 'order_date']
    PARTITIONED BY + CLUSTER BY -> Operation not allowed: Clustering and partitioning cannot both be specified. ...
```

| | Partitioning (lesson 12) | Z-order (lesson 10) | **Liquid clustering** |
|---|---|---|---|
| Layout | One folder per value | Rows sorted by a curve inside files | Rows grouped by a curve, tracked in the log |
| Change the columns | Rewrite the whole table | Pick new columns at each `OPTIMIZE` | `ALTER TABLE ... CLUSTER BY`; new data uses new keys, old data re-clustered over time |
| Incremental | — | No, rewrites everything each time | **Yes**: only unclustered or poorly clustered files get rewritten |
| High-cardinality keys | Disaster (lesson 12) | Fine | Fine |
| Stored with the table | Yes | No | Yes (`clusteringColumns` in `DESCRIBE DETAIL`) |

**When to use it:** Databricks recommends liquid clustering for **all new Delta tables**, including ones you'd have partitioned before. Pick up to 4 keys you filter on. On Databricks with predictive optimization, **`CLUSTER BY AUTO`** lets the platform choose the keys from your query history (⚠️ VERIFY availability on your runtime). Still consider partitioning for very large tables where you need to drop or overwrite whole date ranges cheaply, or where other engines expect partition folders.

Small-table note: in the lab, `OPTIMIZE` packed 8 files into 1 because the table is tiny. On a real table you'd see many files, each covering a narrow range of `city`.

---

## 2. Change Data Feed (CDF)

Downstream jobs need to know **what changed** in a table since they last looked. Re-reading the whole table and diffing it (lesson 07) is slow. CDF records row-level changes as they happen.

```sql
ALTER TABLE orders SET TBLPROPERTIES (delta.enableChangeDataFeed = true);
-- or at creation: TBLPROPERTIES (delta.enableChangeDataFeed = true)

SELECT * FROM table_changes('orders', 2);        -- changes from version 2 onwards
SELECT * FROM table_changes('orders', 2, 5);     -- versions 2..5
```
```python
spark.read.format("delta").option("readChangeFeed", "true").option("startingVersion", 2).load(path)
spark.readStream.format("delta").option("readChangeFeed", "true").table("orders")   # as a stream
```

The lab inserts 10 orders (v1), updates one (v2) and deletes one (v3):

```
    extra columns: ['_change_type', '_commit_version', '_commit_timestamp']
+---------------+----------------+-----+
|_commit_version|_change_type    |count|
+---------------+----------------+-----+
|1              |insert          |10   |
|2              |update_postimage|1    |
|2              |update_preimage |1    |
|3              |delete          |1    |
+---------------+----------------+-----+
    the UPDATE as two rows (old image, new image):
|       3|DELIVERED| update_preimage|
|       3| REFUNDED|update_postimage|
    _change_data folder: ['cdc-00000-452dc1a8-....parquet', 'cdc-00000-b01353a0-....parquet']
    reading from version 2 only: 3 change rows
```

| `_change_type` | Meaning |
|---|---|
| `insert` | A new row |
| `update_preimage` | The row **before** an update |
| `update_postimage` | The row **after** an update |
| `delete` | A deleted row (its last values) |

How it's stored: for inserts and whole-file deletes, Delta can work out the changes from the `add`/`remove` actions alone. For updates and merges it writes extra files into a `_change_data/` folder. Those are cleaned up by `VACUUM` like data files, so **CDF history is limited by retention too**.

Typical uses:
- **Incremental gold:** rebuild only the dates or keys that changed (the mini project does this, lesson 15).
- **Feeding other systems:** push changes to a search index, a cache or Kafka.
- **Audit:** who changed what, row by row.
- **Streaming silver → gold** with `readChangeFeed` as a stream (Ch 14).

Gotcha seen in the mini project: `RESTORE` writes its change as a big `delete` + `insert` of every affected row (3,000 + 3,000), not as "undo these 1,000 updates". Downstream logic must handle that.

---

## 3. Deletion vectors

Lesson 08 showed that deleting 1 row rewrites a whole file. **Deletion vectors (DVs)** store "rows 41, 977 and 1,203 of file X are deleted" in a small bitmap file instead. Readers skip those rows. The file is rewritten later, in bulk, by `OPTIMIZE` or `REORG`.

```
== 3. Deletion vectors ==
    deletion vectors false: numDeletedRows=1 numCopiedRows=99999 numRemovedFiles=1 numAddedFiles=1 numDeletionVectorsAdded=0
        rows now: 99999 | parquet files: 2 | .bin files: []
    deletion vectors true : numDeletedRows=1 numCopiedRows=0 numRemovedFiles=0 numAddedFiles=0 numDeletionVectorsAdded=1
        rows now: 99999 | parquet files: 1 | .bin files: ['deletion_vector_8eeee04f-....bin']
    REORG ... APPLY (PURGE): numRemovedFiles=1 numAddedFiles=1 numDeletionVectorsRemoved=1
        rows now: 99999 | order 42 present: 0
```

- **Without DVs:** delete 1 row = copy 99,999 rows into a new file.
- **With DVs:** delete 1 row = write one tiny `.bin` file. **0 rows copied.**
- `REORG TABLE orders APPLY (PURGE)` physically rewrites files to drop soft-deleted rows. You need that (followed by `VACUUM`) when data **must really be gone**, for example a GDPR "right to be forgotten" request (Ch 20). Until then, the deleted rows are still inside the Parquet file.

```sql
ALTER TABLE orders SET TBLPROPERTIES ('delta.enableDeletionVectors' = true);
REORG TABLE orders APPLY (PURGE);
```

DVs speed up writes and make reads slightly more work (merge the bitmap while scanning). For tables with frequent small updates (CDC targets, SCD dimensions) they are a big win. On Databricks they are on by default for new tables (⚠️ VERIFY for your workspace settings). They also enable **row-level concurrency** (fewer write conflicts, lesson 06).

---

## 4. Table features and old readers

Each of these features adds a **table feature** to the log's `protocol` action (the lab printed `['appendOnly', 'clustering', 'domainMetadata', 'invariants']`). A reader or writer that doesn't understand a feature **refuses the table** rather than misreading it. So turning on liquid clustering, DVs or column mapping can lock out older Spark versions, older Trino connectors or other tools. Before enabling a feature on a shared table, check every engine that reads it. Some features can be dropped later with `ALTER TABLE ... DROP FEATURE` (⚠️ VERIFY which).

---

## Try it
1. Run the lab. Which `_change_type` rows would a `MERGE` produce that updates 2 rows, inserts 3 and deletes 1?
2. Write the SQL to read only the changes made to `silver.orders` in the last 24 hours. *(Hint: `table_changes` also takes timestamps.)*
3. A customer asks to be deleted. Silver has DVs on. List the commands that make the data really disappear from storage, in order, and which retention setting decides when.
4. Your team partitions every table by `ingest_date` and Z-orders nightly. Write three bullet points for a proposal to move new tables to liquid clustering, and one risk.

Solutions: [17-solutions.md](17-solutions.md#11-liquid-clustering-cdf-deletion-vectors).

---

**Next:** [12: Partitioning and the Small-File Problem ⭐ 🎓](12-partitioning-and-small-files.md)
