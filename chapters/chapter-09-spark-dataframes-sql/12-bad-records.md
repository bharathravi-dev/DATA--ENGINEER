# 12: Reading Bad Records: PERMISSIVE, DROPMALFORMED, FAILFAST ⭐

> Real files contain garbage: text in number columns, missing fields, half-written JSON. Spark gives you three modes for what to do about it, and a column that captures the raw bad line. A pipeline should neither crash on one bad row nor silently drop thousands: it should **quarantine** them and count them.

## What you'll learn
- The three parse modes, on 5 rows with 3 kinds of damage
- `_corrupt_record` and why you must `cache()` before filtering on it
- Broken JSON, and ANSI mode casting (`try_cast`)
- `badRecordsPath` (Databricks) and the quarantine pattern

**Lab:** [project/labs/lab_12_bad_records.py](project/labs/lab_12_bad_records.py) · output in [results/labs/lab_12_bad_records.txt](project/results/labs/lab_12_bad_records.txt)

---

## 1. Three modes

The file:
```
order_id,restaurant_id,total_amount,status
1,2,250.0,DELIVERED
2,4,abc,DELIVERED              <- amount isn't a number
3,1,410.0                      <- missing a column
4,5,99.5,CANCELLED,extra       <- extra column
5,3,600.0,DELIVERED
```
Schema: `order_id INT, restaurant_id INT, total_amount DOUBLE, status STRING, _corrupt_record STRING`

```
PERMISSIVE     rows=5
     (1, 2, 250.0, 'DELIVERED', None)
     (2, 4, None, 'DELIVERED', '2,4,abc,DELIVERED')
     (3, 1, 410.0, None, '3,1,410.0')
     (4, 5, 99.5, 'CANCELLED', '4,5,99.5,CANCELLED,extra')
     (5, 3, 600.0, 'DELIVERED', None)
DROPMALFORMED  rows=2
FAILFAST       FAILED: [FAILED_READ_FILE.NO_HINT] Encountered error while reading file ...
```

| Mode | Bad row becomes | Use when |
|---|---|---|
| `PERMISSIVE` (default) | A row with NULLs where parsing failed, raw text in `_corrupt_record` (if that column is in the schema) | **Pipelines**: quarantine and count |
| `DROPMALFORMED` | Nothing (dropped) | Never in production: you lose data with no record of it |
| `FAILFAST` | An exception, job fails | Small, trusted files where any error must stop everything |

Note what PERMISSIVE did: the bad fields are NULL **but the good fields are kept** (row 2 still has `restaurant_id = 4`). Without `_corrupt_record` in your schema you'd see a NULL amount and never know the file said `abc`.

> Columns not in the schema count as malformed only if the row has *more* tokens than columns; row 3's missing column is filled with NULL and flagged. Which conditions flag a row differs a little between CSV and JSON ⚠️ VERIFY on your data.

## 2. Split good and bad (cache first!)

```python
df = spark.read.option("header", True).schema(schema).csv(path).cache()
good = df.filter("_corrupt_record IS NULL").drop("_corrupt_record")
bad  = df.filter("_corrupt_record IS NOT NULL")
# good: 2 | bad: 3
```

Why `cache()`? Spark doesn't allow a query on a raw CSV/JSON file that references **only** the internal corrupt-record column, because the column-pruning optimization would skip the parsing that fills it. Caching (or saving) the parsed result first avoids the error and also stops the file being parsed twice.

## 3. JSON
```
inferred columns: ['_corrupt_record', 'order_id', 'status']
|_corrupt_record           |order_id|status   |
|NULL                      |1       |DELIVERED|
|{"order_id": 2, "status": |NULL    |NULL     |
|NULL                      |3       |CANCELLED|
```
With an inferred schema, Spark adds `_corrupt_record` automatically when it finds a bad line. With a declared schema you add it yourself.

## 4. ANSI mode: bad casts fail now
```
cast('abc' as double) -> [CAST_INVALID_INPUT] The value 'abc' of the type "STRING" cannot be cast to "DOUBLE" ...
try_cast instead      -> [12.5, None]
spark.sql.ansi.enabled = true
```
**Spark 4.0 turned ANSI SQL mode on by default.** In Spark 3, `cast('abc' AS DOUBLE)` quietly returned NULL. Now it throws, as do integer overflow and divide-by-zero. That's safer, but code written for Spark 3 can start failing after an upgrade. Use the `try_` functions when NULL-on-failure is what you want: `try_cast`, `try_divide`, `try_to_timestamp`, `try_add`. Databricks has its own default per runtime ⚠️ VERIFY.

## 5. The quarantine pattern
```python
raw = read_with_corrupt_column(path).cache()
good, bad = split_bad(raw)                         # parse errors + rule violations (NULL key, bad status, negative amount)
bad.withColumn("source_file", F.input_file_name()) \
   .write.mode("append").json("s3://foodrun/quarantine/orders/")
assert bad.count() / raw.count() < 0.01, "more than 1% bad rows: stop and look"
```
- Keep the raw line, the reason, the source file and the load time.
- **Alert on a threshold**: 3 bad rows is normal, 30% means the source changed its format.
- The mini project implements this as `split_bad()` with tests.

On **Databricks**, `option("badRecordsPath", "/mnt/bad")` writes bad records and the exception for each to that path as JSON, automatically. It's Databricks-only (not in open-source Spark) ⚠️ VERIFY.

Auto Loader has `rescuedDataColumn` (`_rescued_data`), which captures fields that don't fit the schema instead of failing (Ch 12).

## Try it
1. Add a row with a quoted comma (`6,2,"1,200.0",DELIVERED`). What happens? Fix it with options.
2. Read the file in PERMISSIVE without `_corrupt_record` in the schema. Can you tell which rows were bad?
3. Write a function that returns `(good, bad, bad_ratio)` and raises if the ratio is above a threshold.

## Key takeaways
- PERMISSIVE + `_corrupt_record` in the schema = keep good data, see bad data. Cache before filtering on it.
- DROPMALFORMED loses data silently; FAILFAST stops on the first bad row.
- Spark 4.0 is ANSI by default: bad casts throw; use `try_*` functions.
- Quarantine bad rows with reason and source file, and alert on a ratio.

Next: [13: UDFs vs pandas UDFs vs built-ins](13-udfs-vs-pandas-udfs-vs-builtins.md)
