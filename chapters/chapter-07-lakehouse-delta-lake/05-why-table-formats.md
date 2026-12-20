# 05: Why Table Formats Exist

> Parquet files are great, but a **folder** of Parquet files is not a table. It can't be updated, a crashed job can leave it empty or half-written, two jobs writing at once corrupt it, and there's no history. **Table formats** (Delta Lake, Apache Iceberg, Apache Hudi) fix this by adding a small **log of metadata** next to the files. This lab breaks a plain Parquet folder on purpose, then does the same thing to a Delta table.

## What you'll learn
- The five problems of a plain Parquet "table"
- What happened in the lab when an overwrite crashed halfway
- Why `UPDATE` doesn't work on plain Parquet and does on Delta
- The core idea of every table format: **the log decides which files are the table**

**Lab:** [project/labs/lab_05_why_table_formats.py](project/labs/lab_05_why_table_formats.py) · output in [results/labs/lab_05_why_table_formats.txt](project/results/labs/lab_05_why_table_formats.txt)

---

## 1. Five problems with a folder of files

In Chapter 5, a Hive table was just "all the files in this folder". That breaks as soon as you need more than append-only loads:

| Problem | What goes wrong |
|---|---|
| **No atomic writes** | A job writes 10 files and dies after 6. Readers now see 6 new files mixed with old ones |
| **Overwrite = delete then write** | `mode("overwrite")` deletes the old files first. If the job then fails, the table is **empty** |
| **No updates or deletes** | Files can't be edited. To fix one row you rewrite the whole folder by hand |
| **No concurrency control** | Two jobs writing at once can both "win" and leave a mess |
| **No history** | Yesterday's version is gone. No audit, no undo |
| **Slow listing** | On S3, listing 100,000 files to find "the table" takes minutes |

---

## 2. The crashing overwrite

The lab writes 1,000 good orders, then runs an overwrite job that throws an error at row 900. Real output:

```
== 1. PARQUET: write 1,000 good orders, then a crashing overwrite ==
    rows before          : 1000
    overwrite FAILED     : [USER_RAISED_EXCEPTION] bug in row 900 SQLSTATE: P0001
    reading after crash  : ERROR [UNABLE_TO_INFER_SCHEMA] Unable to infer schema for Parquet. It must be specified manually.
    parquet files on disk: 0

== 1. DELTA: write 1,000 good orders, then a crashing overwrite ==
    rows before          : 1000
    overwrite FAILED     : [TASK_WRITE_FAILED] Task failed while writing rows to file:...
    rows after the crash : 1000
    parquet files on disk: 6
    files the log uses   : 4 (the rest are leftovers of the failed job)
```

- **Plain Parquet:** the overwrite deleted the old files, then crashed. **0 files left; the table is gone.** In production this is the "why is the dashboard empty?" call at 7 a.m.
- **Delta:** the failed job did write some files (6 on disk), but it never **committed** them to the log. Readers ask the log which files make up the table, the log still lists the old 4, and **all 1,000 rows are still there**. The 2 leftover files are garbage that `VACUUM` cleans up later (lesson 10).

---

## 3. UPDATE

```
== 2. UPDATE orders SET status = 'REFUNDED' WHERE order_id = 1 ==
    parquet: ERROR UPDATE TABLE is not supported temporarily.
    delta  : worked -> {'order_id': 1, 'status': 'REFUNDED'}
```

Spark refuses `UPDATE` on a plain Parquet table: it has no way to change a file safely. Delta does it by writing a **new** file that contains the changed row (plus the unchanged rows from the same old file), then committing a log entry that says "remove the old file, add the new one". Lesson 08 shows exactly what each command rewrites.

---

## 4. The core idea

```
              plain Parquet                                Delta table
   ┌────────────────────────────────┐        ┌────────────────────────────────────────┐
   │ orders/                        │        │ orders/                                │
   │   part-0001.parquet            │        │   _delta_log/                          │
   │   part-0002.parquet            │        │     00000000000000000000.json  ◄─ v0   │
   │   part-0003.parquet  (half     │        │     00000000000000000001.json  ◄─ v1   │
   │                       written?)│        │   part-0001.parquet  (in the table)    │
   │                                │        │   part-0002.parquet  (in the table)    │
   │  table = every file you see    │        │   part-0003.parquet  (NOT committed)   │
   └────────────────────────────────┘        │                                        │
                                             │  table = the files the LOG says        │
                                             └────────────────────────────────────────┘
```

**A table format separates "files on disk" from "files in the table".** The data is still ordinary Parquet. The log is a list of changes ("add file A", "remove file B") written as one small file per commit. Writing that one log file is **atomic**: it either exists or it doesn't. Everything else follows from that:

| Feature | How the log gives it |
|---|---|
| Atomic commits | A job's files count only after its log entry is written |
| Safe overwrite | Overwrite = "remove all old files, add new ones" in **one** commit |
| UPDATE / DELETE / MERGE | Write new files, then commit "remove old, add new" |
| Concurrency | Two writers can't both create log entry number 7 (lesson 06) |
| Time travel | Replay the log up to version N (lesson 07) |
| Fast planning | The log lists files and their min/max, so no folder listing and lots of skipping |
| Schema enforcement | The schema lives in the log and is checked on every write (lesson 09) |

Delta, Iceberg and Hudi all work this way. They differ in **how** the log is organised (lesson 14).

---

## 5. What a table format does *not* do

- It doesn't make Parquet files smaller or faster on its own. Layout still matters (lessons 10–12).
- It doesn't run queries. Spark, Trino, Databricks SQL, Snowflake, DuckDB and others read the format.
- It doesn't replace a catalog. Unity Catalog, Glue or Hive Metastore still map `foodrun.silver.orders` to a folder (Ch 6 lesson 10).

---

## Try it
1. Run the lab and look in `project/work/lab05/delta_orders/`. Which Parquet files are on disk but not in the log? *(Hint: lesson 06 shows how to read the log.)*
2. A colleague says: "We'll just write to a temp folder and rename it when done. Same thing as Delta." Why does that work on HDFS but not on S3? *(Hint: is a folder rename atomic on object storage?)*
3. List three things that would have to happen for a plain Parquet table to support a safe `DELETE WHERE customer_id = 42`.

Solutions: [17-solutions.md](17-solutions.md#05-why-table-formats-exist).

---

**Next:** [06: The Transaction Log and ACID](06-transaction-log-and-acid.md)
