# 07: Time Travel and RESTORE ⭐

> Because the log remembers every version, you can **read the table as it was** at any earlier version or time, compare two versions, and **undo** a bad write in one command. This lesson uses a real history of four commits, then plants a bug and fixes it with `RESTORE`.

## What you'll learn
- `DESCRIBE HISTORY` and what its columns tell you
- Reading old data: `VERSION AS OF`, `TIMESTAMP AS OF`, and the DataFrame options
- Comparing two versions to see exactly what changed
- `RESTORE TABLE ... TO VERSION AS OF`, and why the bad version is still readable afterwards
- The limits: `VACUUM` and log retention

**Lab:** [project/labs/lab_07_time_travel.py](project/labs/lab_07_time_travel.py) · output in [results/labs/lab_07_time_travel.txt](project/results/labs/lab_07_time_travel.txt)

---

## 1. DESCRIBE HISTORY

```sql
DESCRIBE HISTORY delta.`/path/to/orders`;        -- or: DESCRIBE HISTORY foodrun.silver.orders
```

```
    v0   WRITE                  numOutputRows=1000
    v1   WRITE                  numOutputRows=500
    v2   UPDATE                 numUpdatedRows=113
    v3   DELETE                 numDeletedRows=186
```

Each row comes from a commit's `commitInfo` action. The useful columns: `version`, `timestamp`, `userName` (on Databricks), `operation`, `operationParameters` (e.g. the `WHERE` of a delete), `operationMetrics` (rows and files touched), `job` and `notebook` (on Databricks: which job did it). When numbers look wrong on a dashboard, **`DESCRIBE HISTORY` is the first place to look.**

---

## 2. Reading old versions

```sql
SELECT * FROM delta.`/path/orders` VERSION AS OF 1;
SELECT * FROM foodrun.silver.orders TIMESTAMP AS OF '2026-12-13 09:56:51';
SELECT * FROM foodrun.silver.orders@v1;            -- shorthand, Databricks/Spark SQL
```

```python
spark.read.format("delta").option("versionAsOf", 1).load(path)
spark.read.format("delta").option("timestampAsOf", "2026-12-13 09:56:51").load(path)
```

Real output:

```
    versionAsOf 0   : rows=1000  revenue=443286   refunded=0
    versionAsOf 1   : rows=1500  revenue=664870   refunded=0
    versionAsOf 2   : rows=1500  revenue=664870   refunded=113
    versionAsOf 3   : rows=1314  revenue=623410   refunded=99
    SQL VERSION AS OF 1 : rows=1500  revenue=664870   refunded=0
    timestampAsOf '2026-12-13 09:56:51.778' (the time of v1):
                        rows=1500  revenue=664870   refunded=0
    timestampAsOf 2020-01-01 (before the table existed):
      The provided timestamp (2020-01-01 05:30:00.0) is before the earliest version available to this
```

- `TIMESTAMP AS OF t` gives you **the latest version committed at or before `t`**.
- A timestamp before the first commit is an error, not an empty table.
- Notice v3 has 99 refunded orders, not 113: the `DELETE` removed 14 refunded orders along with the rest of the 186.

---

## 3. What changed between two versions?

Time travel plus `EXCEPT` (or `exceptAll`) gives a quick diff:

```python
v1 = spark.read.format("delta").option("versionAsOf", 1).load(path)
v3 = spark.read.format("delta").option("versionAsOf", 3).load(path)
gone  = v1.exceptAll(v3)     # rows in v1, not in v3
added = v3.exceptAll(v1)     # rows in v3, not in v1
```

```
    rows in v1 but not in v3 : 285
    rows in v3 but not in v1 : 99
    removed by city          : {'Bangalore': 37, 'Hyderabad': 24, 'Chennai': 186, 'Mumbai': 38}
```

Why 285 and 99? Between v1 and v3, an `UPDATE` changed 113 rows to `REFUNDED` and a `DELETE` removed 186 (all Chennai). A changed row counts as "gone" (old value) and "added" (new value). So: 186 deleted + 99 updated-and-still-there = 285 gone, and the 99 new versions are "added". The other 14 updated rows were then deleted too. For a proper row-level change log, use **Change Data Feed** (lesson 11) instead of a diff.

---

## 4. Undoing a bad write: RESTORE

The lab runs a buggy job (amounts × 100), then restores:

```sql
RESTORE TABLE delta.`/path/orders` TO VERSION AS OF 3;
-- or TO TIMESTAMP AS OF '...'
```

```
    after the bug (v4)       : rows=1314  revenue=62341000 refunded=99
    RESTORE metrics          : {'table_size_after_restore': 35345, 'num_of_files_after_restore': 2,
                                'num_removed_files': 2, 'num_restored_files': 2, ...}
    after RESTORE            : rows=1314  revenue=623410   refunded=99
    history now:
    v0   WRITE
    v1   WRITE
    v2   UPDATE
    v3   DELETE
    v4   UPDATE
    v5   RESTORE
    the bug is still readable: rows=1314  revenue=62341000 refunded=99
```

Key points:
- **RESTORE is a new commit (v5), not a rewind.** It writes "remove the bad files, add back the good ones". History only grows.
- **No data is copied.** The old files are still on disk (no `VACUUM` yet), so the commit just points at them again. RESTORE on a 10 TB table takes seconds.
- **The bad version is still readable** with `VERSION AS OF 4`, which helps the post-mortem.
- **Downstream tables don't fix themselves.** If gold was built from the buggy silver, rebuild gold too. The mini project shows this with Change Data Feed (lesson 15, step 5).

---

## 5. How far back can you go?

Two settings limit time travel:

| Setting | Default | What it removes |
|---|---|---|
| `delta.logRetentionDuration` | 30 days | Old **commit JSON files** (cleaned up at checkpoints) |
| `delta.deletedFileRetentionDuration` | 7 days | How old a removed **data file** must be before `VACUUM` may delete it |

Time travel to version N needs both the log entries **and** the data files for N. After a `VACUUM` with the default 7-day retention, you can reliably go back about 7 days, even if the log goes back 30. Lesson 10 shows a time-travel query failing after `VACUUM`.

**Time travel is not a backup.** It lives in the same storage account as the table. Deleting the folder or a long `VACUUM` removes it. For real disaster recovery, use `DEEP CLONE` to another location or cross-region storage replication (Ch 26).

### Clones, while we're here

| Command | What it does | Use for |
|---|---|---|
| `CREATE TABLE t_dev SHALLOW CLONE t` | New table whose log points at `t`'s existing files. Instant, no copy | Testing a risky change on prod-sized data |
| `CREATE TABLE t_bak DEEP CLONE t` | Copies the data files and metadata. Can be re-run incrementally | Backups, moving a table between environments |

Shallow clone is available on Databricks and in open-source Delta for Delta-to-Delta clones; ⚠️ VERIFY the exact open-source support for your Delta version.

---

## Try it
1. Run the lab. Using the `timestamp` column of `DESCRIBE HISTORY`, write a `TIMESTAMP AS OF` query that returns version 2.
2. Someone ran `DELETE FROM silver.orders` (no `WHERE`) 20 minutes ago. Write the two SQL statements to (a) see what was lost and (b) get it back.
3. Your auditors ask for the table "as it was at month-end", six weeks ago. The table has default settings and a weekly `VACUUM`. Can you answer from time travel? What should you have set up instead?
4. After `RESTORE`, is `VERSION AS OF 4` still readable forever? What could make it disappear?

Solutions: [17-solutions.md](17-solutions.md#07-time-travel-and-restore).

---

**Next:** [08: UPDATE, DELETE and MERGE](08-update-delete-merge.md)
