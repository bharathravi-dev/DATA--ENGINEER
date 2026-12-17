# 02: select, withColumn, filter, drop, alias

> Ninety percent of DataFrame code is five methods: `select`, `withColumn`, `filter`, `drop` and `alias`. Each returns a **new** DataFrame (DataFrames are immutable) and adds a step to the plan. This lesson shows the idioms, the `Column` object behind them, and the mistakes that bite.

## What you'll learn
- Column expressions: `F.col`, `F.lit`, operators, `F.when`
- The five core methods, chained
- `selectExpr` and `F.expr` for SQL snippets
- Why a long chain of `withColumn` can hurt, and the fix

**Lab:** [project/labs/lab_01_create_and_select.py](project/labs/lab_01_create_and_select.py) (sections 3–4)

---

## 1. Columns are objects

```python
from pyspark.sql import functions as F     # the standard import; always alias as F

F.col("total_amount")                       # a reference to a column
F.col("total_amount") * 1.05                # an expression (nothing is computed yet)
F.lit("DELIVERED")                          # a constant
F.col("status") == "DELIVERED"              # a boolean expression
(F.col("a") > 1) & (F.col("b") < 5)         # AND: use & | ~ and PARENTHESES
```

> **Gotcha:** Python's `and`/`or`/`not` don't work on columns. Use `&`, `|`, `~`, and wrap each comparison in parentheses, because `&` binds tighter than `==`.

You may also see `df.total_amount` or `df["total_amount"]`. They work, but they tie the expression to one DataFrame; `F.col("x")` is resolved by name in whatever DataFrame it's used in, so it's easier to reuse. You need the `df["x"]` form when two joined DataFrames have the same column name (lesson 04).

---

## 2. The five methods

From the lab (section 3):

```python
out = (orders
       .filter((F.col("status") == "DELIVERED") & (F.col("total_amount") >= 500))   # keep rows
       .withColumn("gst", F.round(F.col("total_amount") * 0.05, 2))                 # add a column
       .withColumn("order_date", F.to_date("order_ts"))
       .withColumn("size", F.when(F.col("items") >= 4, "large")                     # CASE WHEN
                            .when(F.col("items") >= 2, "medium")
                            .otherwise("small"))
       .select("order_id", "order_date", F.col("total_amount").alias("amount"), "gst", "size")
       .orderBy("order_id"))
```

```
+--------+----------+------+-----+------+
|order_id|order_date|amount|  gst|  size|
+--------+----------+------+-----+------+
|       6|2026-03-05| 664.0| 33.2| large|
|       9|2026-03-04| 598.0| 29.9|medium|
...
delivered orders >= 500: 3257
```

| Method | SQL equivalent | Notes |
|---|---|---|
| `filter(cond)` / `where(cond)` | `WHERE` | Same thing; also accepts a SQL string: `filter("status = 'DELIVERED'")` |
| `withColumn(name, expr)` | `SELECT *, expr AS name` | Replaces the column if `name` exists |
| `withColumns({...})` | | Add several at once (Spark 3.3+) |
| `withColumnRenamed(old, new)` / `withColumnsRenamed({...})` | `AS` | |
| `select(*cols)` | `SELECT` | Columns, names or expressions |
| `drop(*names)` | `SELECT * EXCEPT` | Silently ignores names that don't exist |
| `col.alias(name)` | `AS` | |
| `orderBy` / `sort` | `ORDER BY` | A wide transformation: global sort, shuffle (Ch 8 lesson 05) |
| `limit(n)` | `LIMIT` | |

The column order you `select` is the order you get, so `select` at the end of a chain is also how you shape the output.

---

## 3. SQL snippets inside DataFrame code

```python
orders.selectExpr("order_id", "total_amount * 1.05 AS with_tax", "upper(status) AS s")
orders.withColumn("is_big", F.expr("total_amount > 500 AND items >= 3"))
orders.filter("payment_method IN ('UPI', 'CARD')")
```

Same plan as the `F.` version (Catalyst doesn't care, lesson 09). Use whichever reads better. SQL strings are handy for functions you'd otherwise look up; `F.` functions are checked by your editor and refactor more safely.

---

## 4. The long `withColumn` chain problem

Each `withColumn` adds a projection to the **logical plan**. Fifty in a loop:

```python
for c in many_columns:            # 200 columns
    df = df.withColumn(c, F.trim(c))
```

builds a 200-level plan. Catalyst collapses adjacent projections, but analysing that deep plan can take seconds to minutes on the driver, and in extreme cases throws `StackOverflowError`. The fix is one `select`:

```python
df = df.select([F.trim(c).alias(c) if c in many_columns else F.col(c) for c in df.columns])
# or Spark 3.3+:
df = df.withColumns({c: F.trim(c) for c in many_columns})
```

---

## 5. Things that look the same but aren't

| Looks like | Difference |
|---|---|
| `F.col("x") == None` vs `F.col("x").isNull()` | `== None` is **always NULL**, so the filter returns nothing. Use `isNull()` (lesson 06) |
| `df.count()` vs `F.count("x")` | The first is an action on the whole DataFrame; the second is an aggregate expression that ignores NULLs (lesson 03) |
| `F.lit(1)` vs `1` | Most methods accept plain Python values and wrap them, but `withColumn("one", 1)` fails: it needs a Column, so use `F.lit(1)` |
| `distinct()` vs `dropDuplicates()` | Same with no arguments; only `dropDuplicates(["cols"])` takes a subset (lesson 08) |

---

## Try it
1. Add a column `peak` that is true when the order hour is 12–14 or 19–21. Count peak orders.
2. Rewrite section 2's chain using one `select` with no `withColumn`.
3. Use `explain()` on both versions. Are the physical plans the same?

## Key takeaways
- Everything is a `Column` expression; combine with `& | ~` and parentheses.
- `filter`, `withColumn`, `select`, `drop`, `alias` cover most code; each returns a new DataFrame.
- `selectExpr`/`expr` give you SQL inside the API with the same plan.
- Replace long `withColumn` loops with one `select` or `withColumns`.

Next: [03: groupBy, agg and pivot](03-groupby-agg-pivot.md)
