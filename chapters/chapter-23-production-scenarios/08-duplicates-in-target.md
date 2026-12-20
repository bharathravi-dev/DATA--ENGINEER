# 08: Duplicate Records in the Target Table

> Duplicates have causes, and the cleanup is the easy part. The question tests whether you can find the cause from evidence and stop it, not just run a `DISTINCT`.

**Lab:** [project/labs/lab_07_duplicates_in_target.py](project/labs/lab_07_duplicates_in_target.py) · output [results/labs/lab_07_duplicates_in_target.txt](project/results/labs/lab_07_duplicates_in_target.txt)

---

## 1. The reproduction
FoodRun's silver orders gets 1,110 extra rows from three different causes. Grouping the duplicate rows by their audit columns tells them apart:
| `_batch` | Rows | Pattern | Cause |
|---|---|---|---|
| b1-retry | 1,000 | contiguous ids 9001–10000, one batch, 14 minutes later | a retried append (lesson 02) |
| enrich | 80 | only restaurant 7 | join fan-out: the restaurant dimension has 2 rows for that key |
| stream-redelivery | 30 | identical payloads, later ingest time | at-least-once delivery without dedup |
Cleanup keeps one row per `order_id` deterministically (`row_number()` ordered by `_ingested_at`, then `_batch`) in one atomic overwrite; time travel keeps the old version for audit. A later redelivery written with `MERGE ... WHEN NOT MATCHED INSERT` adds nothing.

## 2. The answer
- **Clarify:** duplicate by which key? Exact copies or different values for the same key? Since when?
- **Contain:** stop downstream aggregates (revenue is double-counted); tell consumers.
- **Diagnose:** group duplicates by audit columns (batch id, ingest time, source file), check `DESCRIBE HISTORY` around the first duplicate, check joins for non-unique keys (`groupBy(key).count() > 1` on each dimension).
- **Fix:** dedupe deterministically in one atomic write (or `MERGE` delete of extras); restate downstream tables.
- **Prevent:**
  - idempotent writes (MERGE / replaceWhere / txn ids) instead of plain append;
  - unique-key assertions on dimensions before joining (filter `is_current` on SCD2);
  - `dropDuplicatesWithinWatermark` or MERGE on event id in streams;
  - a uniqueness test on the business key after every load (dbt `unique`, GX, Ch 20 rules);
  - audit columns on every table, so the next investigation is quick.

## 3. Follow-ups
- *"Same key, different values?"* Not a duplicate, a conflict: decide which wins (latest by source timestamp/LSN), like CDC (Ch 22 lesson 05).
- *"Billions of rows, a few duplicates?"* `MERGE` that deletes only the extra rows found by a window query on the affected partitions, instead of rewriting everything.
- *"No audit columns exist."* Use table history and file names (`_metadata.file_path` in Spark) to trace rows to commits.

## Check yourself
1. How do the three causes look different in the data?
2. Why must dedup be deterministic?
3. Which test would have caught the join fan-out before it reached silver?

---

**Next:** [09: Handling the Small-File Problem](09-small-files.md)
