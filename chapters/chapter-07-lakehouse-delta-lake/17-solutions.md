# 17: Solutions

> ⚠️ Try first, then compare. Design questions have several good answers. What matters is that your numbers add up and you can explain the trade-off.
> Numbers come from the lab outputs in [project/results/labs/](project/results/labs/) and the mini project in [project/results/run_output.txt](project/results/run_output.txt) (open-source Spark 4.0, Delta 4.0, pyarrow 21, PyIceberg). Anything that differs on Databricks or wasn't confirmed in the docs is marked ⚠️ VERIFY.

**Contents:** [Try-it solutions (lessons 01–14, 21)](#try-it-solutions) · [Exercise solutions](#exercise-solutions)

---

# Try-it solutions

## 01 Row vs columnar storage
1. Sizes should be within a few percent; library versions change encodings slightly. Row counts and the `SUM` (88,857,371) must match exactly, because the data is generated from a fixed seed.
2. Somewhere between 5% and 40%. Columns differ a lot in size after encoding: in lesson 03, `order_id` is ~290 KB per row group and `city` ~12 KB. Two small columns might be 3% of the file; `order_id` + `order_ts` would be ~70%.
3. No. They always read whole rows by key, which is exactly what a row store (Postgres, a key-value store) is good at. Parquet would read 1 row from every column chunk and can't update in place.
4. CSV shows readable text. The Parquet file starts with `PAR1` and then binary (encoded, compressed pages). `grep` would only match strings that happen to survive uncompressed, so it's useless. Use `parquet-tools`, DuckDB (`SELECT * FROM 'file.parquet' LIMIT 5`) or pyarrow.

## 02 CSV, JSON, Avro, ORC, Parquet
1. The ten keys (`order_id`, `order_ts`, `order_date`, `city`, `restaurant_id`, `customer_id`, `status`, `payment_method`, `items`, `total_amount`) are 99 characters, plus quotes, colons and spaces ≈ 140 bytes per row. 140 × 200,000 = 28 MB. The gap is 43.1 − 16.6 = 26.5 MB, so key names explain almost all of it.
2. gzip isn't splittable, so the whole 20 GB file is one split and one task. Fixes: ask the vendor for many smaller files (e.g. 100 × 200 MB) or a splittable format (Parquet, uncompressed or bzip2 CSV); or land it once, decompress/repartition it into bronze Delta, and run everything else from bronze.
3. ```json
   {"type": "record", "name": "RiderLocation", "namespace": "foodrun.riders", "fields": [
     {"name": "rider_id", "type": "long"},
     {"name": "lat", "type": "double"},
     {"name": "lon", "type": "double"},
     {"name": "ts", "type": {"type": "long", "logicalType": "timestamp-millis"}},
     {"name": "battery_pct", "type": ["null", "int"], "default": null}
   ]}
   ```
   The union with `null` first and `"default": null` lets older events without the field be read with the new schema.
4. New tables: Parquet inside Delta (or Iceberg, if Trino must keep reading natively; Trino reads both). Old ORC tables: leave them until there's a reason to touch them, then migrate table by table (`CONVERT TO DELTA` works for Parquet; ORC needs a rewrite: `CREATE TABLE ... AS SELECT`).

## 03 Parquet internals
1. The lab passes `row_group_size=50_000`. With 10,000 you get 20 row groups; the footer grows roughly in proportion to row groups × columns (each column chunk has its own metadata and stats), so expect ~20–25 KB instead of 5.5 KB.
2. In time order, every row group contains customers from 1 to ~5,000, so min ≈ 1 and max ≈ 5,000 for all of them. 4321 falls inside every range, so nothing is skipped.
3. `order_ts` ranges: sort (or cluster) by `order_ts`; FoodRun data already arrives roughly in time order. `customer_id`: sort by `customer_id`. Both at once: you can't fully sort by two columns; use Z-order or liquid clustering, which gives each some skipping.
4. "The file is a set of separate boxes, one per column. Shrinking the city box 47 times doesn't shrink the order-number box, which is the biggest one."

## 04 Compression
1. Typically 65–75%. The ratio depends on the data, not the machine; times depend on the machine.
2. 4 TB × (1 − 0.70) = 1.2 TB saved = 1,200 GB × $0.023 × 12 ≈ **$330 a year**. Small for one table, real across a whole lake, and reads get faster too.
3. Parquet files are immutable; the codec is chosen when a file is written. Only files written after the change use ZSTD. `OPTIMIZE` (which rewrites small files) or a full rewrite (`INSERT OVERWRITE` / `CREATE OR REPLACE TABLE ... AS SELECT`) converts old data.
4. Use ZSTD at the default level. Gold tables are read constantly, so decompression speed matters more than the last 2–3% of size. "Maximum" (ZSTD 19) would slow every refresh for almost no gain.

## 05 Why table formats exist
1. Compare `ls *.parquet` with the `add` paths minus `remove` paths in `_delta_log/*.json`. The 2 files not referenced by any `add` (or added and later removed) are the failed job's leftovers.
2. On HDFS a directory rename is a single atomic metadata operation in the NameNode. On S3 there are no real directories: a "rename" is copy every object + delete every object, which takes time and can fail halfway, so readers can see a half-renamed folder.
3. (a) find which files contain customer 42, (b) write new versions of those files without those rows, (c) switch readers from old files to new files atomically, and (d) stop concurrent writers from interfering. A plain folder can do (a) and (b) but not (c) or (d).

## 06 The transaction log
1. The `stats` field is a JSON string inside the JSON. For the two `add` actions in v2 you'll see `numRecords` 882 and 168 and the min/max `order_id` of each file.
2. ```python
   import glob, json, os
   live = set()
   for f in sorted(glob.glob("work/lab06/orders/_delta_log/*.json")):
       for line in open(f):
           a = json.loads(line)
           if "add" in a: live.add(a["add"]["path"])
           if "remove" in a: live.discard(a["remove"]["path"])
   print(len(live), sorted(live))
   ```
   It prints 2 files, matching `DESCRIBE DETAIL`'s `numFiles`.
3. Put the partition column in the `MERGE` condition: `ON t.order_id = s.order_id AND t.city = 'Mumbai'` (or `t.city = s.city` with a literal filter). Delta's conflict check then knows each job read only its own partition, so the two commits don't conflict.
4. Delta coordinates through the storage itself: creating the next numbered log file is atomic and fails if it exists. Hive ACID kept transaction state and locks in the metastore database, so it needed that service to be up and consistent.

## 07 Time travel and RESTORE
1. Take v2's `timestamp` from `DESCRIBE HISTORY` and query `SELECT ... TIMESTAMP AS OF '<that timestamp>'`. Any timestamp from v2's commit time up to just before v3's commit returns v2.
2. ```sql
   DESCRIBE HISTORY silver.orders;              -- find the DELETE, e.g. v42; the good version is 41
   SELECT count(*) FROM silver.orders VERSION AS OF 41;                    -- (a) see what was lost
   RESTORE TABLE silver.orders TO VERSION AS OF 41;                        -- (b) get it back
   ```
   Then rebuild anything downstream that ran in the last 20 minutes.
3. Probably not: `VACUUM` with 7-day retention deleted the data files of versions older than ~7 days. You should have taken a month-end snapshot: `CREATE TABLE audit.orders_2026_10 DEEP CLONE silver.orders` (or a gold "as-of" table), or set longer retention on this table.
4. No. Once a `VACUUM` runs more than 7 days (the retention) after the `RESTORE` removed v4's files, they're deleted and v4 can't be read. After 30 days the log entries go too.

## 08 UPDATE, DELETE, MERGE
1. Order 7 sat in a file of 250 rows (1,000 rows written as 4 files). Copy-on-write rewrote the file: 1 updated + 249 copied.
2. ```sql
   MERGE INTO silver.ratings t
   USING new_ratings s ON t.order_id = s.order_id
   WHEN MATCHED AND s.rated_at > t.rated_at THEN UPDATE SET rating = s.rating, rated_at = s.rated_at
   WHEN NOT MATCHED THEN INSERT (order_id, rating, rated_at) VALUES (s.order_id, s.rating, s.rated_at)
   ```
   De-duplicate `new_ratings` to one row per `order_id` first.
3. ```sql
   MERGE INTO silver.orders t
   USING (SELECT * FROM cdc QUALIFY row_number() OVER (PARTITION BY order_id ORDER BY change_ts DESC) = 1) s
   ON t.order_id = s.order_id
   WHEN MATCHED AND s.op = 'D' THEN DELETE
   WHEN MATCHED AND s.op IN ('I','U') THEN UPDATE SET *
   WHEN NOT MATCHED AND s.op IN ('I','U') THEN INSERT *
   ```
   (Exclude the `op` and `change_ts` columns from `SET *` or keep them in the table on purpose.)
4. Add the clustering column to the join: `ON t.order_id = s.order_id AND t.order_date >= current_date() - INTERVAL 3 DAYS` (or the min date in the source). Delta then skips all files outside the last 3 days instead of joining against 2 TB.
5. A changed customer needs two actions (close the old row, insert a new one) but one source row can only trigger one clause. Duplicating it with a `NULL` key makes the copy never match, so it falls into `WHEN NOT MATCHED ... INSERT`.

## 09 Schema enforcement and evolution
1. `[DELTA_FAILED_TO_MERGE_FIELDS] Failed to merge fields 'order_id' and 'order_id'` (or a similar schema mismatch error). The table is unchanged.
2. Bronze: `.option("mergeSchema", "true")` on the append (or Auto Loader `addNewColumns`). Silver: an explicit `ALTER TABLE silver.orders ADD COLUMNS (tip_amount INT)` plus the transformation, in a reviewed change. Silver needs the review because downstream users depend on its schema.
3. `delivery_partner` is in bronze but **silently missing** from silver for three weeks (dropped by `SET *` / `INSERT *`). Recover: add the column (`ALTER TABLE ... ADD COLUMNS` or turn on auto-merge), then backfill by re-running the `MERGE` for the last three weeks of bronze with an `UPDATE SET delivery_partner = s.delivery_partner` clause.
4. Adding a column at the end only changes the log's schema; old files lack it and readers fill NULL. Dropping (or renaming) means the logical schema no longer matches the names inside old files; without column mapping, readers would mis-match or resurrect columns.

## 10 OPTIMIZE, ZORDER, VACUUM
1. 49 files (everything not used by the current version), because by then all of them were removed more than 7 days earlier. Exactly how many depends on what else was written in those 8 days.
2. Short term: run `OPTIMIZE` (and later `VACUUM`). Long term: turn on auto compaction / optimized writes, lengthen the trigger interval, and schedule (or let predictive optimization run) maintenance.
3. Keep `order_date` as the partition (or move to liquid clustering on `order_date, customer_id, restaurant_id`). If staying with Z-order: `ZORDER BY (customer_id, restaurant_id)`. Don't Z-order by the partition column.
4. (a) Any query or stream reading an older snapshot (started before the last commit) fails with file-not-found. (b) Time travel and `RESTORE` stop working beyond the current version, so the next bad write can't be undone. Also: concurrent writers that read old files can fail.

## 11 Liquid clustering, CDF, deletion vectors
1. `update_preimage` 2, `update_postimage` 2, `insert` 3, `delete` 1.
2. ```sql
   SELECT * FROM table_changes('silver.orders', current_timestamp() - INTERVAL 24 HOURS);
   ```
   (Timestamps must be within the table's history and retention.)
3. `DELETE FROM silver.orders WHERE customer_id = 4321;` → `REORG TABLE silver.orders APPLY (PURGE);` (rewrites files that had DVs) → `VACUUM silver.orders;` after the retention period (`delta.deletedFileRetentionDuration`, default 7 days) has passed. Also: CDF files under `_change_data` hold the deleted rows until vacuumed, and bronze/gold need the same treatment.
4. Pros: change keys without rewriting; works for high-cardinality columns; incremental clustering (cheaper than nightly Z-order); `CLUSTER BY AUTO` can pick keys. Risk: liquid clustering adds table features that older readers (other engines, old Spark) can't read; check every consumer first.

## 12 Partitioning
1. 3 folders (`2026-03-10`, `-11`, `-12`), visible as a range in `PartitionFilters`.
2. 200 GB/day × 730 days ≈ 146 TB. Partition by `event_date` (200 GB per partition, well above 1 GB) and liquid-cluster or Z-order by `city`. Don't partition by `city` too: 730 × 40 = 29,200 partitions of ~5 GB on average, but small cities would make small files and it adds little over clustering.
3. 820 GB / 412,000 ≈ **2 MB per file**. Run `OPTIMIZE` (with `WHERE` on recent partitions first if it's huge), turn on auto compaction, and fix the writer that creates tiny files (probably a frequent streaming trigger).
4. ```python
   (today_df.write.format("delta").mode("overwrite")
       .option("replaceWhere", "order_date = current_date()")
       .saveAsTable("gold.daily_city_revenue"))
   ```
   or `INSERT INTO gold.daily_city_revenue REPLACE WHERE order_date = current_date() SELECT ...`.

## 13 Medallion architecture
1. Bronze: `bronze.rider_pings` (append, Auto Loader or Kafka). Silver: `silver.rider_pings_clean` (dedupe, drop impossible coordinates, `MERGE` or append with dedup), `silver.riders` (SCD2 from the HR CSV). Gold: `gold.rider_shift_summary` (per rider per shift: km, deliveries; overwrite by date), `gold.city_rider_supply_hourly` (riders online per city per hour).
2. Read access to silver (or a gold reconciliation table) with the business definitions applied, plus `DESCRIBE HISTORY` and lineage. Bronze has duplicates, broken records and possibly unmasked PII; they'd compute different numbers and lose trust in gold.
3. Fix the silver code, then re-run silver for the affected week **from bronze** (`replaceWhere` on the week, or a `MERGE` from bronze), then rebuild gold for those dates. Bronze makes it possible: it still has the raw Mumbai events.
4. "One row per (order_date, city) for every city with orders that day. `revenue` = sum of `total_amount` of orders whose latest status is DELIVERED, in INR, excluding refunds. Refreshed by 06:00 IST daily; late events for the previous 7 days are reflected on the next run."

## 14 Iceberg, Hudi, choosing a format
1. The newest `metadata.json` is `00002-...`. `current-snapshot-id` is 7374537932783564538; `snapshots` has two entries, each with a `manifest-list` path.
2. In Delta, the table folder contains everything (the log) and a commit is "create the next log file". In Iceberg, the folder can contain many `metadata.json` files and only the catalog knows which is current; committing means atomically swapping the catalog's pointer.
3. Example: "Store gold as Iceberg-readable. Option 1: keep Delta on Databricks with UniForm so Snowflake and Trino read the Iceberg metadata. Option 2: Iceberg tables in a shared REST catalog (Unity Catalog or Polaris) that all three engines use. Pick by who writes: if only Databricks writes, UniForm is simplest."
4. The partition value is derived from `order_ts` by the table itself; users filter on `order_ts` as they naturally would, and Iceberg maps that filter onto partitions. There's no separate column to forget.

## 21 Iceberg v3
1. The `.puffin` file sits under `foodrun/orders_v3/data/` and the `-deletes.parquet` file under `foodrun/orders_v2/data/`. Same DELETE, different note: v3 writes a deletion vector into a Puffin file, v2 writes a Parquet file of `(file_path, position)` rows.
2. Order 3 keeps `_row_id=2` (IDs never change on update). Its `_last_updated_sequence_number` becomes 4, the next commit's sequence number. After running, "rows changed after sequence 1" returns `[2, 3]`.
3. "Not yet for `orders`. Once the table is v3 (and especially once a deletion vector or VARIANT column is written), Trino can't read it and we can't downgrade. First check: which Trino version we run and whether an upgrade gives v3 reads; then list every other reader and writer. Meanwhile, try v3 on a copy, or on a table only Spark uses." ⚠️ VERIFY your Trino version's v3 support.
4. One deletion vector per data file means a reader opens exactly one small bitmap to know which rows of that file are gone. Without the rule (v2), a reader may have to find and merge many delete files written by many commits, which gets slower with every DELETE until someone compacts.

---

# Exercise solutions

## A. File formats

**A1.** Parquet = 2.6 MB. CSV 638%, JSON 1,658%, Avro 304%, Avro + deflate 104%, ORC 69%. Only **ORC** is smaller, mostly because it used **ZSTD** while Parquet used Snappy (lesson 04: ZSTD ≈ 70% of Snappy). Parquet with ZSTD would be close to ORC.

**A2.** About 3/40 = 7.5% of the Parquet file (plus the footer), but it depends on those columns' encoded sizes. CSV: 100% of the file. "Roughly" because columns compress very differently (lesson 03: `order_id` vs `city`).

**A3.** (a) Avro (or Protobuf) with Schema Registry. (b) Delta/Iceberg (Parquet). (c) CSV. (d) JSON lines in landing, then Delta in bronze. (e) ORC (keep it until migration).

**A4.** 2.3 MB ≈ 2,355 KB; 2,355 / 49.7 ≈ **47×**. `order_id` has 200,000 distinct values, so the dictionary would be as big as the data; writers fall back to plain encoding.

**A5.** **1 row group** (2 at most). 4,504 of 200,000 rows (2.25%) are above 1,000. With 8 row groups of 25,000 rows sorted by amount, the last group holds the top 12.5% of amounts, which contains all 2.25%. The others have max ≤ 1,000 and are skipped.

**A6.** 3.370 / 0.161 ≈ **21×** slower; size 7.2 vs 7.4 MB ≈ **2.7%** smaller. No: a table rewritten every 10 minutes would pay the write cost 144 times a day for nearly nothing.

**A7.** One way:
```python
import pyarrow as pa, pyarrow.parquet as pq, sys
sys.path.insert(0, "project"); from common import make_orders
rows = sorted(make_orders(100_000), key=lambda r: r["customer_id"])
t = pa.Table.from_pylist([{k: v for k, v in r.items() if k not in ("order_ts", "order_date")} for r in rows])
pq.write_table(t, "/tmp/a7.parquet", row_group_size=10_000)
md = pq.ParquetFile("/tmp/a7.parquet").metadata
col = t.schema.get_field_index("customer_id")
skip = sum(1 for i in range(md.num_row_groups)
           if md.row_group(i).column(col).statistics.max < 100 or md.row_group(i).column(col).statistics.min > 200)
print(md.num_row_groups, "row groups, can skip", skip)
```
Expected: 10 row groups, each covering ~500 customer ids, so **9 of 10 skipped** (ids 100–200 are all in the first group).

## B. Delta internals

**B1.** `commitInfo` (v0, v1, v2), `metaData` (v0), `protocol` (v0), `add` (v0, v1, v2), `remove` (v2).

**B2.** The two files added in v0 (`part-00000-88e1050c…`, `part-00001-7f565712…`) and the one added in v1 (`part-00000-423fe292…`). All three were removed by **v2**, the `DELETE`.

**B3.** `00000000000000000020.checkpoint.parquet` (checkpoints at 10, 20). A reader loads it, then replays `...021.json` through `...027.json`.

**B4.** Two appends never conflict. Append + `DELETE WHERE order_date = '2026-03-01'`: under the default **WriteSerializable** isolation, a blind append doesn't conflict with a delete, so both commit; rows appended for 1 March after the delete started will survive it. Under **Serializable** isolation the delete could fail with `ConcurrentAppendException`.

**B5.** The `DELETE` in v3 removed all 186 Chennai orders, and 14 of the 113 refunded orders were Chennai orders. 113 − 14 = 99.

**B6.** `numCopiedRows` ≈ **0**, `numDeletionVectorsAdded` = **4** (one per touched file; the cancelled orders were spread over all 4 files). No data files removed or added.

**B7.**
```sql
MERGE INTO dim_restaurant t
USING (SELECT * FROM staged_restaurants
       QUALIFY row_number() OVER (PARTITION BY restaurant_id ORDER BY updated_at DESC) = 1) s
ON t.restaurant_id = s.restaurant_id
WHEN MATCHED AND (NOT (t.name <=> s.name) OR NOT (t.city <=> s.city)) THEN
  UPDATE SET name = s.name, city = s.city, updated_at = s.updated_at
WHEN NOT MATCHED THEN INSERT *
```

**B8.** The `rating` column was silently dropped: matched rows weren't given ratings and inserted rows lost them. Spot it with a data test comparing source and target columns (or a schema check in CI), row-count/null-rate monitoring on new columns, or by turning on auto-merge / `WITH SCHEMA EVOLUTION` deliberately.

**B9.** `insert` 1,000, `update_preimage` 58, `update_postimage` 58. Every updated row produces exactly one "before" and one "after" row, so the two counts are always equal.

## C. Layout & maintenance

**C1.** 28.1 MB / 9,978 ≈ **2.9 KB** per file. 128 MB / 2.9 KB ≈ **45,000×** smaller than the target.

**C2.** 6 TB / 20 GB per day ≈ 300 days of data. Option A (recommended on Databricks): no partitions, **liquid clustering on (`event_date`, `restaurant_id`)**. Option B: partition by `event_date` (20 GB per partition, comfortably above 1 GB) and Z-order or cluster by `restaurant_id`. Never partition by `restaurant_id`: 60,000 folders × 300 days = 18 million tiny partitions.

**C3.** Seven days after the `OPTIMIZE` commit that removed them. The 2-hour query is safe: it only needs files for 2 hours, well within 7 days. Trouble only starts if someone shortens retention below the longest query or stream.

**C4.** `count(*)` was answered from `numRecords` in the log's `add` stats, so no data file was opened. `SUM` needs the actual values in files that `VACUUM` deleted.

**C5.** Z-order is not incremental (each run rewrites the data), its columns aren't stored with the table (easy to drift), and it works poorly with partitions plus many columns. Liquid clustering is incremental, stored in the table, changeable with `ALTER TABLE`, and can be chosen automatically.

**C6.** 7 days (25–31 March) → about 7–8 files read (one or two per folder). `PartitionFilters: [isnotnull(order_date), (order_date >= 2026-03-25)]`.

**C7.** 7 × 86,400 / 10 = 60,480 micro-batches × 4 = **241,920 files**. Fix: auto compaction / optimized writes on the table, a longer trigger interval, and scheduled `OPTIMIZE` (or predictive optimization).

## D. Design & troubleshooting

**D1.** "Yesterday's numbers changed because 39 orders were delivered after midnight and 19 were refunded today; they belong to yesterday's orders. Our dashboard reports by order date, so it now shows the true figures. If you need a frozen 'as reported' number, we can publish a daily snapshot alongside the live one."

**D2.** (1) Add a disjoint condition to each `MERGE` (e.g. the backfill only touches `order_date < '2026-01-01'` and says so in its `ON` clause) and cluster/partition by that column so the conflict checker sees no overlap. (2) Serialise them: run the backfill in the job's schedule after the nightly merge, or add retries with backoff. Deletion vectors / row-level concurrency also help.

**D3.** Store the max `_ingested_at` (or bronze version) silver processed in `lake/_state/`; read only bronze rows after it; `if new.isEmpty(): print("no new bronze rows: silver unchanged"); exit`. Step 2 then prints that line and silver history has no v2 entry for the re-run. (Your exact output depends on your code.)

**D4.** (1) Pause the gold job. (2) `DESCRIBE HISTORY silver.orders` → find the `UPDATE` at 10:05 (say v120). (3) `RESTORE TABLE silver.orders TO VERSION AS OF 119`. (4) Rebuild gold for affected dates (all dates, since there was no `WHERE`); with the mini project's CDF logic this happens automatically on the next run. (5) Check counts by city vs version 119. (6) Post-mortem: who ran it, and add guardrails (no ad-hoc writes on prod, grants, CI).

**D5.** Bronze, silver, gold: `DELETE ... WHERE customer_id = 4321` in each (gold may need recomputation if aggregated). Silver: `REORG TABLE silver.orders APPLY (PURGE)` to rewrite files with deletion vectors. Then `VACUUM` each table once the removed files are older than the retention (default 7 days) so old versions and `_change_data` files are gone. Keep retention ≤ ~23 days so everything is physically gone within 30. Record the request and completion for audit (Ch 20).

**D6.** **UniForm:** one Delta table, Databricks writes natively, Snowflake reads the Iceberg metadata; simple if Databricks is the only writer; some Delta features must be off and metadata generation is async (⚠️ VERIFY current limits). **Iceberg + REST catalog:** truly engine-neutral, any engine can write; needs a catalog all engines trust (Unity Catalog's Iceberg REST endpoint, Polaris), and you may lose some Databricks-only Delta optimisations. Choose UniForm when Databricks owns writes; Iceberg when several engines write.

**D7.** *Context:* FoodRun's tables are in a mix of Parquet folders and Delta tables, some partitioned by high-cardinality columns, with nightly Z-order jobs. *Decision:* all new tables are Unity Catalog managed Delta tables with liquid clustering (`CLUSTER BY` up to 4 query columns, or `AUTO`), no partitioning unless a table exceeds ~1 TB and needs folder-level deletes. Deletion vectors on; predictive optimization runs maintenance. *Consequences:* fewer small files and no Z-order jobs; engines that don't support these table features (some old Spark/Trino versions) can't read new tables, so external consumers use UniForm or Delta Sharing; existing tables migrate opportunistically.

---

**Next:** [18: Interview Questions: Lakehouse, Delta Lake & File Formats](18-interview-questions.md)
