# 01: Creating DataFrames and Defining Schemas

> A DataFrame is a table that Spark spreads across partitions: named, typed columns plus a lazy plan. Before you can transform one you need to create it, and the most important decision is the **schema**. Inferred schemas are fine for a notebook; production pipelines declare them.

## What you'll learn
- Four ways to create a DataFrame (Python rows, files, tables, `spark.range`)
- Three ways to write a schema: inferred, DDL string, `StructType`
- Why nullability and types matter, and what the lab shows about them
- `printSchema`, `show`, `columns`, `dtypes`, `count`

**Lab:** [project/labs/lab_01_create_and_select.py](project/labs/lab_01_create_and_select.py) · output in [results/labs/lab_01_create_and_select.txt](project/results/labs/lab_01_create_and_select.txt)

---

## 1. Where DataFrames come from

```python
# 1. From Python data (tests, small lookups)
df = spark.createDataFrame([(1, "Asha", 250.0)], "id INT, name STRING, amount DOUBLE")

# 2. From files (the normal case)
orders = spark.read.parquet("s3://foodrun/silver/orders/")
raw = spark.read.option("header", True).schema(ORDER_DDL).csv("landing/orders/")

# 3. From a table in the catalog (Hive metastore / Unity Catalog / Glue)
orders = spark.table("foodrun.silver.orders")
orders = spark.sql("SELECT * FROM foodrun.silver.orders WHERE order_date = '2026-03-03'")

# 4. A generated range (benchmarks, calendars)
ids = spark.range(1_000_000)            # one column: id BIGINT
```

All four give the same kind of object. Nothing is read until an action (`count`, `show`, `write`, `collect`) runs: Ch 8 lesson 04.

---

## 2. Three ways to write a schema

```python
rows = [(1, "Asha", 250.0), (2, "Ravi", None)]

# a) inferred: Spark looks at the Python values
spark.createDataFrame(rows, ["id", "name", "amount"])

# b) DDL string: short and readable. Use this by default.
spark.createDataFrame(rows, "id INT, name STRING, amount DOUBLE")

# c) StructType: verbose, but lets you set nullable=False and add metadata
from pyspark.sql.types import StructType, StructField, IntegerType, StringType, DoubleType
spark.createDataFrame(rows, StructType([
    StructField("id", IntegerType(), False),
    StructField("name", StringType(), True),
    StructField("amount", DoubleType(), True)]))
```

Real output (lab 01, section 1):

```
inferred    struct<id:bigint,name:string,amount:double> | id nullable: True
DDL string  struct<id:int,name:string,amount:double>    | id nullable: True
StructType  struct<id:int,name:string,amount:double>    | id nullable: False
```

Two things to notice:
1. **Inference picked `bigint`**, not `int`. Python ints become `LongType`. Harmless here, but when you union an inferred DataFrame with a table typed `INT` you get casts or errors.
2. **Only `StructType` can say "not nullable"**. A DDL string can say `id INT NOT NULL` in a `CREATE TABLE`, but for `createDataFrame` columns default to nullable. Nullability in Spark is a hint to the optimizer, not a constraint: Spark won't stop a file from containing NULLs in a "non-nullable" column. Real constraints live in the table format (Delta `NOT NULL` and `CHECK`, Ch 7 lesson 09) or in data-quality tests (Ch 20).

### Why declare schemas for files?
| Inference (`inferSchema=True`) | Declared schema |
|---|---|
| Reads the data **twice** (once to guess, once to load) | Reads once |
| Guesses change when the data changes (a column of `"001"` becomes int and loses the zeros) | Same types every run |
| Fine for exploration | Required for production and for bad-record handling (lesson 12) |

Parquet, Delta and Avro store the schema in the file, so there's nothing to infer. CSV and JSON don't.

### Common types
| DDL | Python type class | Notes |
|---|---|---|
| `INT`, `BIGINT` | `IntegerType`, `LongType` | IDs that may pass 2.1 billion must be `BIGINT` |
| `DOUBLE` | `DoubleType` | Fine for metrics. **Money in a ledger should be `DECIMAL(12,2)`** (no rounding drift) |
| `DECIMAL(p,s)` | `DecimalType(p, s)` | Exact |
| `STRING` | `StringType` | |
| `DATE`, `TIMESTAMP` | `DateType`, `TimestampType` | Timestamps are stored as UTC instants; lesson 06 |
| `BOOLEAN` | `BooleanType` | |
| `ARRAY<STRING>`, `MAP<STRING,INT>`, `STRUCT<a:INT>` | `ArrayType`, ... | Ch 10 |

---

## 3. Looking at a DataFrame

```python
orders.printSchema()          # tree of columns, types, nullability
orders.columns                # ['order_id', 'order_ts', ...]
orders.dtypes                 # [('order_id', 'bigint'), ...]
orders.show(3, truncate=False)
orders.count()                # an action: runs a job
```

The lab's orders DataFrame has 10,000 rows and 9 columns (`order_id`, `order_ts`, `restaurant_id`, `customer_id`, `status`, `payment_method`, `items`, `total_amount`, `coupon`). It's the same FoodRun data used through the chapter: 6 restaurants in 4 cities, 500 customers, 7 days from 1 March 2026.

> **`show()` vs `display()`**: `display(df)` is a Databricks notebook function (sortable grid, charts). `show()` works everywhere. **`toPandas()` and `collect()` pull every row to the driver**: fine for 10 rows, an out-of-memory crash for 100 million (Ch 8 lesson 02).

---

## Try it
1. Create the customers DataFrame with a `StructType` where `customer_id` is not nullable, and print the schema.
2. Read the lab's orders with `inferSchema` from a CSV you write yourself (`orders.write.csv(...)`). Which types come back different from `ORDER_DDL`?
3. Time `spark.read.option("inferSchema", True).csv(path).count()` vs the same with `.schema(ORDER_DDL)`. How many jobs does each run in the Spark UI?

## Key takeaways
- DataFrames come from Python data, files, tables or `spark.range`; all are lazy.
- Prefer a **DDL string** schema; use `StructType` when you need `nullable=False` or metadata.
- Inference reads twice, guesses, and guesses differently tomorrow. Declare schemas for CSV/JSON in pipelines.
- Nullability is a hint, not a constraint.

Next: [02: select, withColumn, filter](02-select-withcolumn-filter.md)
