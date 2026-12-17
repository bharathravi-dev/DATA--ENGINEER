# 09: Spark SQL, Temp Views, and Mixing SQL with DataFrames

> Spark SQL and the DataFrame API are two front doors into the same engine. A query written either way produces the **same optimized plan**, and you can switch between them in one pipeline. Teams use both: SQL for readability and analysts, DataFrames for reusable Python functions and tests.

## What you'll learn
- `createOrReplaceTempView`, `spark.sql`, `spark.table`
- Temp views vs global temp views vs tables
- Proof that SQL and DataFrame plans are identical
- Parameterized SQL (no string formatting!)
- Spark SQL features that differ from other databases (`QUALIFY` isn't in Spark 4.0)

**Lab:** [project/labs/lab_09_spark_sql.py](project/labs/lab_09_spark_sql.py) · output in [results/labs/lab_09_spark_sql.txt](project/results/labs/lab_09_spark_sql.txt)

---

## 1. SQL on a DataFrame

```python
orders.createOrReplaceTempView("orders")
restaurants.createOrReplaceTempView("restaurants")

top = spark.sql("""
    SELECT city, name, revenue, rnk FROM (
        SELECT r.city, r.name, ROUND(SUM(o.total_amount)) AS revenue,
               RANK() OVER (PARTITION BY r.city ORDER BY SUM(o.total_amount) DESC) AS rnk
        FROM orders o JOIN restaurants r USING (restaurant_id)
        WHERE o.status = 'DELIVERED'
        GROUP BY r.city, r.name
    ) WHERE rnk = 1
    ORDER BY revenue DESC""")
```
```
|     city|            name|  revenue|rnk|
|   Mumbai|    Slice Street|1117211.0|  1|
|Hyderabad|Biryani Junction|1038278.0|  1|
|Bangalore|    Punjab Dhaba| 685681.0|  1|
|  Chennai| Chennai Tiffins| 234371.0|  1|
```

> **`QUALIFY` doesn't work in Apache Spark 4.0.** The first version of this lab used `QUALIFY rnk = 1` (as you would in Databricks SQL, Snowflake or BigQuery) and failed with `PARSE_SYNTAX_ERROR at or near 'rnk'`. The subquery above works everywhere. Databricks Runtime supports `QUALIFY` ⚠️ VERIFY for your runtime. Lesson: know which SQL dialect your engine speaks.

## 2. They're interchangeable

```python
big = top.filter(F.col("revenue") > 1_000_000)       # DataFrame method on a SQL result
big.createOrReplaceTempView("big_restaurants")       # and back to SQL
spark.sql("SELECT count(*) AS n FROM big_restaurants")   # n = 2
type(spark.table("orders"))                           # DataFrame
```

And the plans match:
```python
spark.sql("SELECT status, count(*) FROM orders GROUP BY status")
orders.groupBy("status").count()
# optimized plans identical (ignoring ids/aliases)? True
```

So there's **no performance reason** to prefer one. Choose by readability and testability:

| SQL is better for | DataFrames are better for |
|---|---|
| Long analytical queries, CTEs | Reusable functions (`def clean(df) -> df`) and unit tests |
| Sharing with analysts, dbt (Ch 17) | Building columns in loops (`[F.trim(c) for c in cols]`) |
| Window/aggregate-heavy logic | Conditional logic in Python, config-driven pipelines |
| Copying queries to/from the warehouse | IDE autocompletion and refactoring |

## 3. Temp views vs global temp views vs tables

```
new session sees temp view 'orders'?            False
new session sees global_temp.g_orders? count = 10000
```

| | Created by | Visible to | Lives until | Stores data? |
|---|---|---|---|---|
| **Temp view** | `df.createOrReplaceTempView("v")` | This SparkSession only | Session ends | No: it's a named query plan |
| **Global temp view** | `df.createOrReplaceGlobalTempView("v")` | All sessions in this Spark **application**, as `global_temp.v` | Application ends | No |
| **Table** (managed/external) | `df.write.saveAsTable("t")`, `CREATE TABLE` | Anyone with catalog access | Until dropped | Yes, files in storage |

A temp view **re-runs its query every time** it's used, like a SQL view. If you reuse an expensive view, `cache()` the DataFrame (or `CACHE TABLE v`).

On Databricks, each notebook gets its own SparkSession on a shared cluster, so global temp views are a way to pass data between notebooks on the same cluster. Unity Catalog doesn't support global temp views on some compute types ⚠️ VERIFY; persist a table instead.

## 4. Parameterized SQL

```python
# WRONG: string formatting = SQL injection and quoting bugs
spark.sql(f"SELECT * FROM orders WHERE status = '{user_input}'")

# RIGHT (Spark 3.4+): named parameters
spark.sql("SELECT count(*) AS n FROM orders WHERE total_amount > :min_amt AND status = :st",
          args={"min_amt": 800, "st": "DELIVERED"})          # n = 892
```

Spark 3.5+ can also take DataFrames as references: `spark.sql("SELECT * FROM {df} WHERE x > 1", df=my_df)`, which is handy in functions.

## 5. The catalog API
```python
spark.catalog.listTables()                 # tables and views in the current database
spark.catalog.tableExists("foodrun.silver.orders")
spark.catalog.dropTempView("orders")
spark.sql("SHOW TABLES IN foodrun.silver")
spark.sql("DESCRIBE EXTENDED foodrun.silver.orders")
```

## Try it
1. Rewrite lesson 07's "top 2 orders per restaurant" in SQL.
2. Create a temp view of delivered orders. Use it twice in one query. How many scans of the data are in `explain()`? Now `cache()` it.
3. Write a function `orders_above(spark, amount)` that uses parameterized SQL and returns a DataFrame.

## Key takeaways
- SQL and DataFrames compile to the same plan; mix freely.
- Temp view = session, global temp view = application, table = persistent. Views store no data.
- Use parameterized SQL, never f-strings.
- Spark SQL is its own dialect: `QUALIFY` failed on Spark 4.0.

Next: [10: Reading and writing data](10-read-write-save-modes-partitioning.md)
