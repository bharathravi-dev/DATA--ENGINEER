# 03: SparkSession vs SparkContext

> Two names you'll see in every Spark tutorial. **SparkContext** is the old, low-level connection to the cluster (RDDs). **SparkSession** (Spark 2.0+) is the single entry point for everything (DataFrames, SQL, configuration) and *contains* a SparkContext. Use SparkSession; know what SparkContext is for interviews.

## What you'll learn
- What each one is for and how they relate
- `getOrCreate()` and why there's one SparkContext per JVM
- `newSession()`: separate SQL state over one shared context (real lab output)
- What happens on Databricks and with Spark Connect

**Lab:** section 3 of [lab_02_architecture.py](project/labs/lab_02_architecture.py)

---

## 1. Side by side

| | SparkContext (`sc`) | SparkSession (`spark`) |
|---|---|---|
| Since | Spark 1.0 | Spark 2.0 (2016) |
| Purpose | Connection to the cluster; create RDDs, broadcast variables, accumulators | Unified entry point: DataFrames, SQL, catalog, config, streaming |
| How many | **One per JVM** (per driver) | Many allowed; all share the one SparkContext |
| Create | `spark.sparkContext` | `SparkSession.builder....getOrCreate()` |
| Before 2.0 you'd also need | `SQLContext`, `HiveContext`, `StreamingContext` | All folded into SparkSession |

```python
from pyspark.sql import SparkSession
spark = (SparkSession.builder
         .appName("foodrun")
         .master("local[4]")                     # leave out under spark-submit / Databricks
         .config("spark.sql.shuffle.partitions", "8")
         .getOrCreate())                         # returns the existing session if there is one
sc = spark.sparkContext                          # the context inside it
```

`getOrCreate()` matters: in a notebook or a test suite, calling the builder twice gives you the **same** session, so you don't accidentally start a second cluster connection.

---

## 2. Two sessions, one context

```
== 3. Two sessions, one context ==
    same SparkContext?     : True
    'nums' visible in s1?  : True
    'nums' visible in s2?  : False
    shuffle.partitions s1/s2: 8 / 3
```

`spark.newSession()` gives a new session with its **own** temp views, SQL config and current database, but the **same** SparkContext (same executors, same cached data). Notebook platforms use this to isolate users or notebooks on a shared cluster. Global temp views (`createGlobalTempView`, in the `global_temp` database) are visible across sessions of one application (Ch 9).

---

## 3. On Databricks and Spark Connect

- In a Databricks notebook, `spark` already exists. Don't build one; never call `spark.stop()`.
- With **Spark Connect** (Databricks serverless, Standard access mode, Databricks Connect), your Python process holds a *client* session. There's **no** `SparkContext` on the client, so `spark.sparkContext`, RDDs, `sc.broadcast` and accumulators aren't available. ⚠️ VERIFY the current limits in the Databricks docs for your compute type.
- Takeaway: write new code against `spark` and DataFrames; treat `sc` as legacy.

---

## Try it
1. In a Python shell, build a session, then call `SparkSession.builder.getOrCreate()` again. Are the two objects the same (`is`)? Change the `appName` in the second call. Does the app name change?
2. Why can't two SparkContexts run in the same driver process? *(Think about who owns the executors.)*
3. Give one real situation where `newSession()` is useful.

Solutions: [14-solutions.md](14-solutions.md#03-sparksession-vs-sparkcontext).

---

**Next:** [04: Lazy Evaluation, Transformations, Actions and the DAG](04-lazy-evaluation-and-the-dag.md)
