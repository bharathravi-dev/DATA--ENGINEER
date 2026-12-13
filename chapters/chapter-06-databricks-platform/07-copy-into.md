# 07: COPY INTO

> New files land in your volume every day. You want to load **only the new ones**, and if you run the load twice by mistake, nothing should be loaded twice. `COPY INTO` is a single SQL command that does exactly that. It is the simplest way to build a bronze table, and it needs no Python.

## What you'll learn
- What **idempotent** means and why loads must be idempotent
- The `COPY INTO` syntax, line by line
- How `COPY INTO` remembers which files it has loaded
- Schema options: `inferSchema` and `mergeSchema`
- When to use `COPY INTO` and when to move to Auto Loader

---

## 1. The problem: "did I already load this file?"

The simplest load is "read the folder, append to the table":

```python
spark.read.json(landing).write.mode("append").saveAsTable("bronze.orders")
```

Run it on day 1: 1,013 rows. Day 2's files arrive and you run it again: it reads **all** files, days 1 and 2, so day 1 is now in the table twice. A job that retries after a failure does the same.

You need a load that is **idempotent**: running it once or five times gives the same table. Like pressing a lift button: pressing it again doesn't call a second lift.

| Approach | Remembers loaded files? | Safe to rerun? |
|---|---|---|
| `spark.read` + append | No | ❌ duplicates |
| `spark.read` + overwrite | No | ✅ but reloads everything every time |
| `read_files()` in a query | No | Only for looking, not loading |
| **`COPY INTO`** | **Yes** | ✅ loads only new files |
| **Auto Loader** (lesson 08) | **Yes** | ✅ loads only new files |

---

## 2. The command

From the project's [02_copy_into.sql](project/databricks/02_copy_into.sql) (⚠️ NOT RUN YET on a workspace; written from the docs):

```sql
-- An empty Delta table with no columns yet. COPY INTO adds them (mergeSchema).
CREATE TABLE IF NOT EXISTS foodrun_dev.bronze.orders_copy;

COPY INTO foodrun_dev.bronze.orders_copy                 -- 1. target table
FROM '/Volumes/foodrun_dev/raw/landing/orders/'          -- 2. source folder
FILEFORMAT = JSON                                        -- 3. CSV, JSON, PARQUET, AVRO, ORC, TEXT, BINARYFILE
FORMAT_OPTIONS ('inferSchema' = 'true',                  -- 4. how to READ the files
                'mergeSchema' = 'true')
COPY_OPTIONS ('mergeSchema' = 'true');                   -- 5. how to WRITE: add new columns to the table
```

| Part | Meaning |
|---|---|
| `FORMAT_OPTIONS` | Reader options, the same ones as `spark.read` (`header`, `sep`, `inferSchema`, `mode` ...) |
| `FORMAT_OPTIONS ('mergeSchema')` | Combine the schemas of all the files being read |
| `COPY_OPTIONS ('mergeSchema')` | Allow new columns to be added to the target table |
| `COPY_OPTIONS ('force' = 'true')` | Ignore the memory and reload every file (use with care) |

You can also choose files:

```sql
COPY INTO foodrun_dev.bronze.orders_copy
FROM '/Volumes/foodrun_dev/raw/landing/orders/'
FILEFORMAT = JSON
PATTERN = 'orders_2026-03-0[1-2]*.json';     -- only days 1 and 2
```

(`FILES = ('a.json', 'b.json')` names files one by one.)

---

## 3. How it remembers

`COPY INTO` stores the list of files it has loaded **in the target Delta table's metadata**. Each run:

```
1. List files in the source folder
2. Remove the ones already recorded for this table
3. Load the rest in one transaction
4. Record them as loaded
```

So running the same command again right away loads **0 files**. The notebook runs it twice on purpose so you can see this. The result of each run is a small table with counts such as `num_affected_rows` and `num_inserted_rows` (⚠️ VERIFY the exact column names on your workspace).

Expected numbers once all three batches are uploaded (the same files as the local run in lesson 08):

| Run | Files loaded | Rows added |
|---|---|---|
| 1st | 6 | 3,039 (⚠️ VERIFY: depends on how broken lines are kept) |
| 2nd | 0 | 0 |

Two things to know:

- The memory is **by file path**. If someone re-uploads a changed file with the **same name**, it is skipped (unless `force`). (⚠️ VERIFY whether a changed modification time counts.)
- The memory belongs to the **target table**. Load the same folder into a different table and every file is "new" again.

---

## 4. Schema: inference and new columns

With `inferSchema` and `mergeSchema` on, day 3's new `tip_amount` field simply becomes a **new column** in `orders_copy`, empty (`NULL`) for days 1 and 2.

That is fine for bronze. But be aware of what it means:

- A typo in the source app (`tip_amout`) also becomes a new column, silently.
- If a field changes type (an amount sent as `"20"` instead of `20`), the load can fail or change the column's type (⚠️ VERIFY the exact behaviour).

Auto Loader gives you more control here (`schemaEvolutionMode`, `_rescued_data`, lesson 08).

For a **fixed** schema, create the table with columns first and leave out `mergeSchema`:

```sql
CREATE TABLE IF NOT EXISTS foodrun_dev.bronze.orders_fixed (
  order_id BIGINT, order_ts STRING, restaurant_id INT, customer_id INT,
  status STRING, payment_method STRING, total_amount INT
);
```

---

## 5. COPY INTO or Auto Loader?

| | COPY INTO | Auto Loader |
|---|---|---|
| Language | SQL only | Python (or SQL inside Lakeflow pipelines) |
| Style | A batch command you schedule | A stream (often run as `availableNow` batches) |
| Remembers files in | The target table | A **checkpoint** folder |
| Scale | Fine for thousands of files | Built for millions of files |
| Schema evolution control | `mergeSchema` on or off | Several modes + rescued data column |
| Best for | Simple loads, SQL teams, one-off backfills | The default for production file ingestion |

Databricks' own advice is roughly: **COPY INTO for thousands of files, Auto Loader for more, and Auto Loader as the default.** (⚠️ VERIFY current wording in the docs.)

### Try it (Free Edition)
1. Upload batch 1 only (two files). Run the `COPY INTO` cell. Write down the counts.
2. Run it again. You should see 0 rows inserted.
3. Upload batches 2 and 3. Run it again. Check `DESCRIBE TABLE foodrun_dev.bronze.orders_copy`: is `tip_amount` there?
4. Run `SELECT count(*) FROM foodrun_dev.bronze.orders_copy WHERE order_id IS NULL`. Do the broken lines show up as null rows? Write down what you see; this is one of the chapter's ⚠️ VERIFY points.
5. Run `DESCRIBE HISTORY foodrun_dev.bronze.orders_copy`. Each `COPY INTO` is a version (Chapter 7 explains this).

---

## Summary

- A load must be **idempotent**: rerunning it must not duplicate data.
- `COPY INTO table FROM folder FILEFORMAT = ...` loads only files it has not loaded before.
- It remembers files **by path, in the target table**; `force` reloads everything.
- `mergeSchema` lets new fields become new columns, including typos.
- Use COPY INTO for simple SQL loads; use Auto Loader as the production default.

**Next:** [08: Auto Loader](08-auto-loader.md)
