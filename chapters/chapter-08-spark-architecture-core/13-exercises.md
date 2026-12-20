# 13: Practice Exercises

> **25 exercises** in three groups. Solutions: [14-solutions.md](14-solutions.md#exercise-solutions). Numbers come from [project/results/](project/results/). 💻 = needs you to run code.

---

## A. Architecture & execution (A1–A10)

| # | Question |
|---|---|
| A1 | Draw the driver, three executors and the cluster manager. Mark which arrows carry (a) task code, (b) shuffle data, (c) the result of `count()`, (d) the request for resources. |
| A2 | A cluster has 8 workers × 16 cores, one executor per worker, 1 core reserved per worker for the OS. How many task slots? A stage has 600 tasks of ~30 s each. Estimate the stage time. |
| A3 | Which runs on the driver and which on executors: (a) `spark.read.parquet(...)` planning, (b) reading the Parquet bytes, (c) a Python UDF, (d) building the physical plan, (e) `df.collect()` holding the result, (f) a broadcast variable's value being used. |
| A4 | List 5 transformations and 5 actions. Then classify: `df.show()`, `df.cache()`, `df.write.saveAsTable()`, `df.explain()`, `df.repartition(10)`. |
| A5 | From lab 04: why did `collect()` run 2 jobs for a single query? |
| A6 | Classify each as narrow or wide: `filter`, `join` with a 5 MB table (default settings), `join` of two 500 GB tables, `coalesce(10)`, `repartition(10)`, `dropDuplicates(["order_id"])`, `withColumn`, `orderBy`, `union`. |
| A7 | From lab 05: query 2 shuffled 16 records, query 3 shuffled 400,000. Explain each number exactly. |
| A8 | A linear query reads 120 files, then does `groupBy`, then `orderBy`, with `spark.sql.shuffle.partitions = 200` and AQE off. How many stages and how many tasks in total (ignore the sampling job)? |
| A9 | From lab 06: name the four rewrites Catalyst made to the join query, and say which one saves the most work. |
| A10 | Client vs cluster mode: which would you use for (a) a nightly Airflow-triggered job on EMR, (b) debugging in a `pyspark` shell, (c) a notebook? Why? |

## B. RDDs & shared variables (B1–B8)

| # | Question |
|---|---|
| B1 | 💻 Write word count over `project/work/lab08_notes.txt` with RDDs and print the top 3 words. Then do it with DataFrames (`split`, `explode`, `groupBy`). |
| B2 | What's the difference between `map` and `flatMap`? Give an input where they return different counts. |
| B3 | From lab 09: by what factor did `groupByKey` shuffle more bytes than `reduceByKey`? Why are the "records shuffled" equal (576) for both? |
| B4 | 💻 Compute average order amount per restaurant with `aggregateByKey`. Check it against a DataFrame `avg`. |
| B5 | Why is `reduceByKey(lambda a, b: a - b)` wrong? What property must the function have? |
| B6 | You need to enrich 2 billion click events with a 50 MB country lookup. RDD or DataFrame? What mechanism avoids shuffling the clicks? |
| B7 | From lab 10: explain why `bad2` was 4,000. Give two ways to get a correct count. |
| B8 | What does `toDebugString()` show, and how do you spot a stage boundary in it? |

## C. Design & troubleshooting (C1–C7)

| # | Question |
|---|---|
| C1 | From the mini project: run 2 shuffled the fewest bytes but was slowest. Explain in three sentences. |
| C2 | Run 3 had 1,018 tasks. How many of those come from shuffle stages? (Hint: 5 shuffles × 200.) What else accounts for the rest? |
| C3 | A job on 2 TB of data runs with `spark.sql.shuffle.partitions = 200`, and each reduce task processes ~10 GB and spills to disk. What would you set it to, roughly, and what else could help? |
| C4 | A colleague's script has `SparkSession.builder.master("local[*]")` and runs "fine on the cluster" but uses only one machine. Explain and fix. |
| C5 | The driver dies with OOM at the end of a job that ends in `df.toPandas()`. Give three alternatives. |
| C6 | Your PySpark job on Databricks serverless fails at `spark.sparkContext.parallelize(...)`. Why, and how do you rewrite it? |
| C7 | Write a 5-line explanation, for a non-technical manager, of why adding more machines didn't make a job with one huge `groupByKey` faster. |

---

**Next:** [14: Solutions](14-solutions.md)
