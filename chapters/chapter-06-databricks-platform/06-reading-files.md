# 06: Reading files: CSV, JSON and Parquet

> Every pipeline starts by reading files someone else wrote. Some lines will be broken, columns appear and disappear, and numbers come in as text. This lesson shows how Spark reads the three most common formats, and what it does with a **bad line**. Every output below is real: it was run with PySpark 4.0.5 on the FoodRun files from this chapter's project.

## What you'll learn
- `spark.read` for CSV, JSON and Parquet, and the SQL `read_files()` function
- **Schema inference** versus an **explicit schema**, and why production uses the second
- The three read modes for bad lines: `PERMISSIVE`, `DROPMALFORMED`, `FAILFAST`
- How to find out **which file** each row came from (`_metadata`)

---

## 1. The three formats in one table

| | CSV | JSON (one object per line) | Parquet |
|---|---|---|---|
| Human readable | Yes | Yes | No (binary) |
| Has a schema inside | No (just a header) | Partly (field names, guessed types) | **Yes**, exact types |
| Storage layout | Row by row | Row by row | **Column by column**, compressed |
| Reading 2 of 50 columns | Reads everything | Reads everything | Reads only those 2 |
| Typical source | Spreadsheets, old systems | APIs, app events | Other data pipelines |

Chapter 7 goes deep into Parquet and Delta. For now: **CSV and JSON arrive at the door; Parquet (and Delta, which is built on it) is what you store.**

A FoodRun order is one JSON object per line (often called **JSON Lines** or NDJSON):

```json
{"order_id": 100655, "order_ts": "2026-03-01T21:38:12", "restaurant_id": 4, "customer_id": 47, "status": "DELIVERED", "payment_method": "UPI", "total_amount": 745}
```

---

## 2. Reading each format

```python
# JSON Lines: Spark reads one object per line by default
orders = spark.read.json("/Volumes/foodrun_dev/raw/landing/orders/")

# CSV: say there is a header, otherwise row 1 becomes data
restaurants = (spark.read
    .option("header", "true")
    .option("inferSchema", "true")
    .csv("/Volumes/foodrun_dev/raw/reference/restaurants.csv"))

# Parquet: the schema is inside the file, no options needed
silver = spark.read.parquet("/path/to/silver/orders/")
```

Point Spark at a **folder** and it reads every file inside. That is how the six FoodRun files (two per day) become one DataFrame.

Useful options:

| Format | Option | What it does |
|---|---|---|
| CSV | `header` | First line is column names |
| CSV | `sep` | Separator, e.g. `"\|"` or `"\t"` |
| CSV | `inferSchema` | Guess types (needs an extra pass over the data) |
| JSON | `multiLine` | One JSON document spread over many lines (e.g. a pretty-printed API response) |
| Both | `mode` | What to do with bad lines (section 4) |

### The same thing in SQL: `read_files()`

On Databricks you can query files without creating a table first:

```sql
SELECT *
FROM read_files('/Volumes/foodrun_dev/raw/landing/orders/', format => 'json')
LIMIT 10;
```

This is in the project's [02_copy_into.sql](project/databricks/02_copy_into.sql). It's perfect for a first look at a new source (⚠️ NOT RUN YET on Databricks; `read_files` is Databricks SQL, not open-source Spark).

---

## 3. Schema inference versus an explicit schema

**Inference** means Spark reads the data and guesses types. Here is the real result of `spark.read.json()` on `orders_2026-03-01_part1.json`:

```
root
 |-- _corrupt_record: string (nullable = true)
 |-- customer_id: long (nullable = true)
 |-- order_id: long (nullable = true)
 |-- order_ts: string (nullable = true)
 |-- payment_method: string (nullable = true)
 |-- restaurant_id: long (nullable = true)
 |-- status: string (nullable = true)
 |-- total_amount: long (nullable = true)
```

Three things to notice:

1. **Columns are in alphabetical order**, not file order.
2. Whole numbers became `long`, and `order_ts` stayed a `string`. Spark did not make it a timestamp.
3. There is an extra `_corrupt_record` column. One line in the file is broken (section 4).

An **explicit schema** means you tell Spark the types:

```python
schema = """order_id BIGINT, order_ts STRING, restaurant_id INT, customer_id INT,
            status STRING, payment_method STRING, total_amount INT"""
orders = spark.read.schema(schema).json("/Volumes/foodrun_dev/raw/landing/orders/")
```

| | Inference | Explicit schema |
|---|---|---|
| Speed | Extra pass over the data | No extra pass |
| Types | Guessed; can change from day to day | Fixed, what you decided |
| New columns | Appear automatically | **Silently ignored** |
| Good for | Exploring a new source | Production pipelines |

That last row is a trap. The day-3 FoodRun files have a new `tip_amount` field. Read with the explicit schema above, the real output was only the seven listed columns:

```
['order_id', 'order_ts', 'restaurant_id', 'customer_id', 'status', 'payment_method', 'total_amount']
```

No error, no warning: **the tips were dropped.** Inferring over all six files instead gave a `tip_amount` column. Lesson 08 shows how Auto Loader solves this properly with a **rescued data** column. The local project does the same trick by hand in [01_bronze_ingest.py](project/local/01_bronze_ingest.py).

---

## 4. Bad lines: the three read modes

Each FoodRun batch has one line cut off in the middle, like this (real):

```
{"order_id": 109200, "order_ts": "2026-0
```

The `mode` option decides what happens. Real results on `orders_2026-03-01_part1.json` (506 lines):

| Mode | Result | When to use |
|---|---|---|
| `PERMISSIVE` (default) | **506 rows.** The broken line becomes a row of nulls with the raw text in `_corrupt_record` | Bronze layers: keep everything, sort it out later |
| `DROPMALFORMED` | **505 rows.** The broken line disappears | Rarely. You lose data and don't know it |
| `FAILFAST` | **Error**, no rows | Sources that must be perfect (e.g. a finance file) |

The broken row in PERMISSIVE mode looked like this:

```
+--------+----------------------------------------+
|order_id|_corrupt_record                         |
+--------+----------------------------------------+
|NULL    |{"order_id": 109200, "order_ts": "2026-0|
+--------+----------------------------------------+
```

And FAILFAST failed straight away, during schema inference, with this message (first line, real):

```
[MALFORMED_RECORD_IN_PARSING.WITHOUT_SUGGESTION] Malformed records are detected in record parsing: _corrupt_record.
Parse Mode: FAILFAST. To process malformed records as null result, try setting the option 'mode' as 'PERMISSIVE'. SQLSTATE: 22023
```

Rule of thumb: **bronze reads PERMISSIVE and keeps the bad line; silver moves bad rows to a quarantine table with a reason.** That is exactly what the local project does: 3 malformed lines across the 6 files ended up in quarantine with the reason `malformed_json`.

> Tip: with an explicit schema, add `_corrupt_record STRING` to the schema yourself if you want to keep the broken text. (⚠️ VERIFY: in Spark, `columnNameOfCorruptRecord` controls the name.)

---

## 5. Which file did this row come from?

When one bad file arrives among hundreds, you need to know its name. Every file-based read has a hidden `_metadata` column:

```python
from pyspark.sql import functions as F

(spark.read.json("/Volumes/foodrun_dev/raw/landing/orders/")
    .select(F.col("_metadata.file_name").alias("file"))
    .groupBy("file").count().orderBy("file")
    .show(truncate=False))
```

Real result on the six local files:

```
+----------------------------+-----+
|file                        |count|
+----------------------------+-----+
|orders_2026-03-01_part1.json|506  |
|orders_2026-03-01_part2.json|507  |
|orders_2026-03-02_part1.json|506  |
|orders_2026-03-02_part2.json|507  |
|orders_2026-03-03_part1.json|506  |
|orders_2026-03-03_part2.json|507  |
+----------------------------+-----+
```

`_metadata` also has `file_path`, `file_size` and `file_modification_time`. The bronze notebook [01_autoloader_bronze.py](project/databricks/01_autoloader_bronze.py) saves `_metadata.file_name` as `_source_file` on every row. **Always store where a row came from in bronze.** It is the first thing you'll need when debugging.

### Try it
On your laptop (PySpark installed, Java 17):
```bash
cd project
python3 generate_orders.py --batch 1
python3 - <<'EOF'
import sys; sys.path.insert(0, "local")
from common import get_spark, LANDING
spark = get_spark("try")
df = spark.read.json(LANDING)
df.printSchema()
print(df.where("_corrupt_record IS NOT NULL").count())
EOF
```
Then:
1. Read the same files with `mode` set to `DROPMALFORMED` and to `FAILFAST`. Compare with the table above.
2. Read `data/reference/restaurants.csv` **without** `header`. What are the column names, and how many rows are there?
3. Write the orders to Parquet (`df.write.parquet("/tmp/orders_pq")`), read them back and print the schema. Are the types the same?

---

## Summary

- **CSV/JSON** arrive; **Parquet/Delta** is what you store.
- `spark.read.<format>(folder)` reads every file; `read_files()` does the same in Databricks SQL.
- **Inference** is for exploring; **explicit schemas** are for production, but they silently drop new columns.
- `PERMISSIVE` keeps broken lines in `_corrupt_record`; `DROPMALFORMED` hides them; `FAILFAST` stops.
- Save `_metadata.file_name` on every bronze row.

**Next:** [07: COPY INTO](07-copy-into.md)
