# 11: Why DataFrames Are Preferred Over RDDs ⭐

> You now know how RDDs work. This lesson is the case for **not** using them in day-to-day code: the same query is faster as a DataFrame, easier to read, and gets every optimisation in lessons 05–06 for free. It also lists the few places RDDs still appear.

## What you'll learn
- The same query both ways, timed
- Five reasons DataFrames win
- Why Python makes the gap bigger
- When RDDs (or `mapPartitions`) are still the right tool
- What "Dataset" means (Scala/Java only)

**Lab:** [project/labs/lab_11_rdd_vs_dataframe.py](project/labs/lab_11_rdd_vs_dataframe.py) · output in [results/labs/lab_11_rdd_vs_dataframe.txt](project/results/labs/lab_11_rdd_vs_dataframe.txt)

---

## 1. Same question, two APIs

Delivered revenue per city, 1,000,000 orders (both inputs cached first):

```python
# RDD
rdd.filter(lambda r: r[6] == "DELIVERED").map(lambda r: (r[3], r[9])).reduceByKey(lambda a, b: a + b)
# DataFrame
df.filter(F.col("status") == "DELIVERED").groupBy("city").agg(F.sum("total_amount"))
```

```
== Delivered revenue per city, 1,000,000 orders ==
    same answer? True
      Bangalore     119900820
      Chennai        22697114
      Hyderabad     101647351
      Mumbai        146641104
    RDD + Python lambdas : 0.51 s
    DataFrame            : 0.21 s  (2.4x faster)
    cached in memory (Storage tab):
      ParallelCollectionRDD                                        20.7 MB
      Exchange RoundRobinPartitioning(8), REPARTITION_BY_NUM, [pla 29.2 MB
```

The DataFrame was **2.4× faster** even on cached, in-memory data on one laptop. The mini project (lesson 12) shows a bigger gap when reading from Parquet: **5.2 s vs 13.5 s**, because the RDD version must turn every row into a Python object.

An honest surprise: the cached DataFrame (29.2 MB) is **bigger** than the cached Python RDD (20.7 MB) here. Python RDDs cache **pickled, serialised** bytes; the DataFrame cache stores columnar batches with per-column overhead that pays off on wider, more repetitive data. Don't repeat "DataFrame caches are always smaller" in an interview; say "it depends, measure it in the Storage tab".

---

## 2. Five reasons DataFrames win

| # | Reason | RDD | DataFrame |
|---|---|---|---|
| 1 | **Optimizer** | Spark runs your lambdas exactly as written; it can't see inside them | Catalyst reorders, prunes columns, pushes filters into Parquet/Delta (lesson 06) |
| 2 | **Execution engine** | Generic JVM objects, or pickled Python objects | Tungsten binary rows + generated code; Photon on Databricks |
| 3 | **Python cost** | Every row is serialised to a Python worker and back | Built-in functions run in the JVM; Python never touches the rows |
| 4 | **Schema** | Spark doesn't know field names or types (`r[6]`?) | Named, typed columns; errors caught at analysis time |
| 5 | **Reach** | Not available over Spark Connect / Databricks serverless | Same API in Python, Scala, SQL, and over Spark Connect |

Readability matters too: `groupBy("city").agg(F.sum("total_amount"))` says what it does; `map(lambda r: (r[3], r[9]))` makes the reader count tuple positions.

---

## 3. When RDDs still show up

- **Legacy code** written before Spark 2.
- **Very custom partition-level logic**, e.g. calling an external API with one connection per partition. Even here, prefer `df.mapInPandas` / `df.foreachPartition` or `applyInPandas` (Ch 9) to raw RDDs.
- **Low-level control** of partitioning for specialised algorithms.
- **Unstructured text** that doesn't map to columns at all (rare now: read it as a `value` string column and use SQL functions).
- **Interviews**, which still ask about RDDs because they reveal whether you understand the engine.

---

## 4. Dataset? (Scala/Java)

In Scala and Java there's a third API, `Dataset[T]`: typed objects with compile-time checks, on top of the same engine. A `DataFrame` is just `Dataset[Row]`. Python has no compile-time types, so PySpark has only DataFrames. If an interviewer asks "RDD vs DataFrame vs Dataset", answer: RDD = low-level, no optimiser; DataFrame = untyped rows with schema, fully optimised; Dataset = typed (Scala/Java), optimised, with some cost when lambdas are used.

---

## Try it
1. Run the lab. Then replace the DataFrame filter with a Python UDF (`F.udf(lambda s: s == "DELIVERED", "boolean")`). How does its time compare with the RDD version now?
2. A teammate's PySpark job uses `.rdd.map(...)` to add a column `amount_with_tax`. Rewrite it with DataFrames.
3. Give one task where you'd still use `foreachPartition` or `mapInPandas`, and why.

Solutions: [14-solutions.md](14-solutions.md#11-why-dataframes).

---

**Next:** [12: Mini Project: The FoodRun Daily Report, Launched with spark-submit](12-mini-project-foodrun-spark-submit.md)
