# 18: Interview Questions: Lakehouse, Delta Lake & File Formats

> **45 questions** with answers short enough to say out loud. Difficulty: 🟢 basic · 🟡 intermediate · 🔴 senior. The number in brackets is the lesson with the full explanation.

> **How to practise:** cover the answer, say yours in under a minute, then compare. For 🔴 questions, add one trade-off and one number from the labs or the [mini project](15-mini-project-foodrun-delta-lakehouse.md).

**Contents:** [File formats](#a-file-formats-q1q9) · [Delta basics & the log](#b-delta-basics--the-log-q10q20) · [DML & schema](#c-dml--schema-q21q29) · [Layout & maintenance](#d-layout--maintenance-q30q38) · [Architecture & formats](#e-architecture--formats-q39q45) · [Rapid-fire](#rapid-fire-round)

---

## A. File formats (Q1–Q9)

**Q1 🟢 Row vs columnar storage?** *(01)*
Row formats store all fields of a row together (CSV, JSON, Avro, OLTP databases): good for reading or writing whole rows. Columnar formats store each column together (Parquet, ORC): good for analytics that read a few columns of many rows, and they compress much better. In my lab, a `SUM` over one column read 9% of a Parquet file but all of a CSV file.

**Q2 🟢 Why is Parquet the default for analytics?** *(01, 03)*
Columnar layout (column pruning), strong compression via dictionary and RLE encoding, min/max statistics per row group for skipping, a self-describing schema, splittable files, and every engine reads it: Spark, Snowflake, BigQuery, DuckDB, pandas.

**Q3 🟡 When would you use Avro instead of Parquet?** *(02)*
For row-at-a-time writing and messaging: Kafka topics, CDC streams, data exchange where schema evolution rules matter. Avro is a compact binary row format with the schema in the header and works with Schema Registry. For analytics storage, convert to Parquet/Delta.

**Q4 🟡 ORC vs Parquet?** *(02)*
Both columnar with stats and good compression. ORC comes from Hive and is strong in Hive ACID and older Hadoop stacks. Parquet has the wider ecosystem (Spark, Delta, Iceberg, cloud warehouses). Size differences mostly come from the codec. Default to Parquet unless the platform already runs ORC.

**Q5 🟡 Explain the structure of a Parquet file.** *(03)*
Magic bytes, then row groups (horizontal slices, up to ~128 MB in Spark), each with one column chunk per column, each made of pages (~1 MB, the unit of encoding and compression). The footer at the end holds the schema, row group offsets and per-column-chunk stats (min, max, nulls). Readers read the footer first, then fetch only the needed column chunks.

**Q6 🟡 What is predicate pushdown? What makes it effective?** *(03, 10)*
The reader uses min/max stats (Parquet row groups, Delta files) to skip data that can't match a filter, before reading it. It only works when values are clustered: in my lab an unsorted file skipped 0 of 4 row groups for `total_amount > 1000`, the same data sorted skipped 3 of 4.

**Q7 🟢 Snappy vs GZIP vs ZSTD?** *(04)*
Snappy: very fast, larger files, long-time Spark default. GZIP: small but slow to write (about 6× slower than ZSTD in my lab). ZSTD: about GZIP's size at Snappy's speed, tunable levels. For new tables I'd use ZSTD at the default level.

**Q8 🟡 What does "splittable" mean and why does it matter?** *(02)*
Whether a reader can start in the middle of a file, so Spark can process one file with many tasks. Gzipped CSV/JSON isn't splittable: one 20 GB `.csv.gz` becomes one task. Parquet, ORC and Avro are splittable whatever the codec, because compression is per block.

**Q9 🟡 What is dictionary encoding?** *(03)*
Store each distinct value once in a dictionary page and replace values with small integer indexes, then bit-pack and run-length encode them. Great for low-cardinality columns: FoodRun's `city` column went from 2.3 MB to 49.7 KB. Writers fall back to plain encoding for high-cardinality columns.

---

## B. Delta basics & the log (Q10–Q20)

**Q10 🟢 What is Delta Lake?** *(05)*
An open table format: Parquet data files plus a transaction log (`_delta_log`) that records which files make up the table at each version. That gives ACID transactions, `UPDATE`/`DELETE`/`MERGE`, time travel, schema enforcement and scalable metadata on top of cloud object storage.

**Q11 🟡 What problems does a table format solve over plain Parquet?** *(05)*
No atomic writes (a crashed overwrite can leave an empty table, which my lab reproduced), no row-level updates, no concurrency control, no history, slow file listing, no schema enforcement. The log makes "files in the table" separate from "files on disk".

**Q12 🟡 What's inside `_delta_log`?** *(06)*
One JSON file per commit (zero-padded version numbers), `.crc` checksum files, Parquet checkpoint files (every 10 commits in OSS by default) and `_last_checkpoint`. Each commit has actions: `add`, `remove`, `metaData` (schema, partitioning, properties), `protocol` (required reader/writer features) and `commitInfo` (operation and metrics).

**Q13 🟡 How does a reader find the current version?** *(06)*
Read `_last_checkpoint`, load that checkpoint, replay the later JSON commits in order (add puts a file in the set, remove takes it out). The resulting set of files is the table.

**Q14 🔴 How does Delta handle concurrent writers?** *(06)*
Optimistic concurrency. Each writer reads a snapshot, writes new data files, then tries to create the next numbered log file atomically (put-if-absent). If another commit got there first, it checks whether that commit touched data it read. No overlap: retry at the next version. Overlap: throw a conflict exception such as `ConcurrentAppendException`. My lab showed a slow `UPDATE` failing after a quick `DELETE` on the same rows committed. Blind appends never conflict.

**Q15 🟡 How does Delta provide ACID?** *(06)*
Atomicity: a commit file is written in one step, uncommitted files are ignored. Consistency: schema and constraints are checked before commit. Isolation: snapshot reads, optimistic concurrency, WriteSerializable by default. Durability: everything lives in replicated cloud storage. Transactions are per table.

**Q16 🟢 What is time travel? Give the syntax.** *(07)*
Querying an earlier version: `SELECT * FROM t VERSION AS OF 3`, `TIMESTAMP AS OF '2026-03-01 10:00'`, or `.option("versionAsOf", 3)`. Uses: audit, debugging, reproducing a report, comparing versions, recovering data.

**Q17 🟡 How do you undo a bad write?** *(07)*
`DESCRIBE HISTORY` to find the bad version, then `RESTORE TABLE t TO VERSION AS OF <good>`. It's a new commit that points back at the old files, so no data is copied. Then rebuild downstream tables. In my project, revenue went from 39.7 M (bug) back to 397,159 with one command.

**Q18 🟡 What limits how far back you can time travel?** *(07, 10)*
`VACUUM` deletes data files removed more than `delta.deletedFileRetentionDuration` ago (7 days default), and log files expire after `delta.logRetentionDuration` (30 days). In practice ~7 days unless you raise retention. Time travel isn't a backup; use `DEEP CLONE` for that.

**Q19 🟡 Shallow clone vs deep clone?** *(07)*
Shallow clone copies only metadata and points at the source's files: instant, good for testing. Deep clone copies data files too: an independent copy for backups or moving between environments, and it can be refreshed incrementally.

**Q20 🔴 What happens to old files after an UPDATE?** *(06, 08, 10)*
They're marked with `remove` in the log but stay on disk, so older versions can still be read. `VACUUM` deletes them once they're older than the retention period. With deletion vectors, small deletes don't even remove files; they add a bitmap.

---

## C. DML & schema (Q21–Q29)

**Q21 🟡 How does UPDATE work on immutable files?** *(08)*
Copy-on-write: find files containing matching rows (using stats to skip others), write new files with the changes plus all unchanged rows from those files, commit remove-old/add-new. In my lab, updating 1 row copied 249 others. Cost scales with files touched.

**Q22 🟢 Write an upsert.** *(08)*
`MERGE INTO t USING s ON t.id = s.id WHEN MATCHED THEN UPDATE SET * WHEN NOT MATCHED THEN INSERT *`.

**Q23 🟡 What causes "multiple source rows matched" and how do you fix it?** *(08)*
Two source rows have the same key, so Delta can't decide which one should update the target row. De-duplicate the source first with `row_number()` over the key ordered by a timestamp, keep row 1 (or `QUALIFY` in SQL).

**Q24 🔴 How do you make a MERGE idempotent and safe for late data?** *(08, 15)*
De-duplicate the source deterministically and add a guard: `WHEN MATCHED AND s.event_ts > t.last_event_ts THEN UPDATE`. Re-running or replaying older events then changes nothing. My project's re-run produced zero updates.

**Q25 🔴 Implement SCD Type 2 with MERGE.** *(08)*
Union the staged rows with a second copy of the changed rows whose merge key is NULL. Matched current rows that changed get `is_current = false, valid_to = now`; the NULL-keyed copies never match, so they're inserted as the new current version. Compare with NULL-safe `<=>`. Lakeflow `AUTO CDC ... SCD TYPE 2` or dbt snapshots generate it.

**Q26 🟡 What does WHEN NOT MATCHED BY SOURCE do?** *(08)*
Acts on target rows with no match in the source: delete or update them (e.g. soft-delete). Only safe when the source is a complete snapshot, never with incremental feeds.

**Q27 🟢 Schema enforcement vs schema evolution?** *(09)*
Enforcement: writes with extra columns or incompatible types are rejected; missing columns become NULL. Evolution: deliberately changing the schema with `mergeSchema` (add columns), `overwriteSchema` (rewrite with a new schema), MERGE auto-merge, or `ALTER TABLE`.

**Q28 🔴 What's the trap with MERGE and new columns?** *(09)*
With auto-merge off, `UPDATE SET *` / `INSERT *` silently ignore new source columns: the `MERGE` succeeds and the data is dropped. Turn on `spark.databricks.delta.schema.autoMerge.enabled` (or `MERGE WITH SCHEMA EVOLUTION`) deliberately, and test schema changes.

**Q29 🟡 Why does renaming a column need column mapping?** *(09)*
Parquet files store column names. Column mapping gives columns stable ids/physical names, so the logical name in the log can change without rewriting files. It upgrades the table protocol, so old readers may be locked out.

---

## D. Layout & maintenance (Q30–Q38)

**Q30 🟢 What is the small-file problem?** *(10, 12)*
Too many tiny files: per-file overhead (footer reads, object-store requests, tasks, log entries) dominates. My over-partitioned table had 9,978 files of 2.9 KB, was 28× larger on disk and 33× slower to query than one file.

**Q31 🟢 OPTIMIZE vs VACUUM?** *(10)*
`OPTIMIZE` compacts small files into large ones (a new commit; data unchanged). `VACUUM` deletes files no current version needs and that are older than the retention. OPTIMIZE creates dead files; VACUUM removes them.

**Q32 🟡 What is Z-ordering?** *(10)*
`OPTIMIZE ... ZORDER BY (cols)` rewrites data along a Z-order curve so rows close in several columns land in the same files, narrowing per-file min/max ranges. In my lab, a `customer_id` lookup went from reading 8 of 8 files to 1 of 4. Best for 1–4 high-cardinality filter columns; not incremental.

**Q33 🟡 What is liquid clustering and why use it?** *(11)*
`CLUSTER BY (cols)` stores clustering keys in the table and clusters incrementally during `OPTIMIZE`. Keys can be changed with `ALTER TABLE` without rewriting, it handles high cardinality, and `CLUSTER BY AUTO` can choose keys. Databricks recommends it for new tables instead of partitioning plus Z-order. Can't be combined with partitioning.

**Q34 🟡 When should you partition a Delta table?** *(12)*
Large tables (roughly 1 TB+) with a low-cardinality column used in almost every filter, usually a date, with at least ~1 GB per partition. Never on ids. Otherwise use liquid clustering.

**Q35 🟢 What is partition pruning?** *(12)*
Skipping whole partition folders based on filters on partition columns. Shows up as `PartitionFilters` in the physical plan.

**Q36 🔴 Why can't OPTIMIZE fix an over-partitioned table?** *(12)*
OPTIMIZE compacts only within a partition. With 5,000 partitions there are at least 5,000 files no matter what. My lab: 9,956 files → 4,978, still one per customer. You must rewrite without that partition column.

**Q37 🟡 What are deletion vectors?** *(11)*
Bitmaps that mark rows as deleted instead of rewriting files. In my lab, deleting 1 row went from copying 99,999 rows to writing one tiny `.bin` file. Readers filter marked rows; `OPTIMIZE` or `REORG ... APPLY (PURGE)` rewrite later. Use PURGE + VACUUM for hard deletes (GDPR).

**Q38 🟡 What is Change Data Feed?** *(11)*
A table property (`delta.enableChangeDataFeed`) that records row-level changes with `_change_type` (insert, update_preimage, update_postimage, delete), `_commit_version` and `_commit_timestamp`. Read with `table_changes()` or `readChangeFeed`. Used for incremental downstream processing, audit and syncing other systems.

---

## E. Architecture & formats (Q39–Q45)

**Q39 🟢 Explain the medallion architecture.** *(13)*
Bronze: raw data as received plus load metadata, append-only, the replay point. Silver: cleaned, typed, deduplicated, one row per entity, bad rows quarantined. Gold: business-ready aggregates and marts with agreed definitions. Each layer has its own guarantees, owners and access.

**Q40 🟡 Why keep bronze if silver has everything?** *(13)*
Because silver logic will have bugs. Bronze lets you rebuild silver after a fix, answer "what did the source send?", and handle new requirements on old data.

**Q41 🔴 Delta vs Iceberg vs Hudi?** *(14)*
All give ACID, time travel, schema evolution and row-level changes over Parquet. Delta: log in the table folder, best on Databricks, liquid clustering, CDF. Iceberg: metadata tree with a catalog pointer, hidden partitioning and partition evolution, the broadest multi-engine support (Snowflake, BigQuery, Trino, Athena). Hudi: built for streaming upserts with merge-on-read and record keys. The real choice is about engines and catalog.

**Q42 🟡 What is hidden partitioning?** *(14)*
Iceberg partitions by a transform of a column (`day(order_ts)`, `bucket(16, id)`), so users filter on the natural column and Iceberg prunes automatically. You can also evolve the spec without rewriting data.

**Q43 🟡 Copy-on-write vs merge-on-read?** *(14)*
CoW rewrites data files on update: slower writes, fastest reads. MoR writes changes to separate delta/log or delete files and merges them at read time or in compaction: fast writes, slower reads until compacted. Hudi offers both; Iceberg uses delete files; Delta's deletion vectors are a MoR-style optimisation for deletes.

**Q44 🔴 What is Delta UniForm?** *(14)*
A Delta feature that also writes Iceberg (and Hudi) metadata for the same Parquet files, so Iceberg engines can read a Delta table without copying it. Good when Databricks writes and Snowflake or Trino read.

**Q45 🔴 How would you choose a table format for a new company platform?** *(14)*
List the engines that must read and write, choose the catalog that will be the source of truth, look at workloads (streaming upserts? multi-engine BI?), skills and vendor support, then write an ADR. If Databricks is primary: Delta with UniForm for outside readers. If several engines write: Iceberg with a REST catalog.

---

## Rapid-fire round

| Question | One-line answer |
|---|---|
| Default VACUUM retention? | 7 days |
| Default log retention? | 30 days |
| OSS checkpoint interval? | Every 10 commits |
| Command to see table versions? | `DESCRIBE HISTORY` |
| Command to see file count and size? | `DESCRIBE DETAIL` |
| Turn a Parquet folder into Delta? | `CONVERT TO DELTA parquet.\`/path\`` |
| Replace one partition atomically? | `replaceWhere` or `INSERT ... REPLACE WHERE` |
| Can you partition and liquid-cluster one table? | No |
| Default isolation level for writes? | WriteSerializable |
| The four CDF change types? | insert, update_preimage, update_postimage, delete |
| Codec that's small and fast? | ZSTD |
| Iceberg's VACUUM equivalent? | Expire snapshots + remove orphan files |
| Target file size for analytics? | ~128 MB to 1 GB |
| What does `dataChange=false` on OPTIMIZE mean? | Streaming readers ignore the commit; the data didn't change |

---

**Next:** [19: 2-Week Practice Plan & Completion Checklist](19-practice-plan-and-checklist.md)
