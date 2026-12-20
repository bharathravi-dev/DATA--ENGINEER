# 08: RDDs, Partitions and Lineage

> The **RDD** (Resilient Distributed Dataset) is Spark's original abstraction and still the engine underneath DataFrames. You'll rarely write RDD code at work, but the course covers it, interviews ask about it, and the ideas (partitions, lineage, recompute-on-failure) explain how all of Spark survives failures.

## What you'll learn
- What "resilient", "distributed" and "dataset" each mean
- Creating RDDs: `parallelize`, `textFile`, from a DataFrame
- Looking inside partitions with `glom()`
- Lineage (`toDebugString`) and how lost partitions are rebuilt
- Partitioners, and the five properties of an RDD

**Lab:** [project/labs/lab_08_rdd_basics.py](project/labs/lab_08_rdd_basics.py) · output in [results/labs/lab_08_rdd_basics.txt](project/results/labs/lab_08_rdd_basics.txt)

---

## 1. The name

| Word | Meaning |
|---|---|
| **Resilient** | If a partition is lost (executor died), Spark rebuilds it from its **lineage**: the steps that produced it |
| **Distributed** | Split into **partitions** spread across executors; one task per partition |
| **Dataset** | An immutable collection of objects (in PySpark: Python objects, pickled) |

RDDs are **immutable**: every transformation returns a new RDD. They're lazy, like DataFrames (lesson 04).

---

## 2. Creating RDDs and partitions

```python
sc = spark.sparkContext
rdd = sc.parallelize(range(1, 13), 4)          # from a local collection, 4 partitions
lines = sc.textFile("orders_notes.txt")         # one element per line
rows = spark.read.parquet("orders").rdd          # from a DataFrame: an RDD of Row objects
```

```
== 1. parallelize + glom ==
    partitions: 4
    partition 0: [1, 2, 3]
    partition 1: [4, 5, 6]
    partition 2: [7, 8, 9]
    partition 3: [10, 11, 12]
```

`glom()` turns each partition into a list so you can see the split. Never use it on real data: it collects everything to the driver.

```
== 3. textFile ==
    file size: 3.4 MB, partitions: 2 (minPartitions default = 2)
    textFile(path, 8) partitions: 8
```

For files, partitions follow **input splits**: roughly one per file block (128 MB on HDFS, a similar split size on cloud storage), with at least `minPartitions` (default 2). The 3.4 MB file gets 2 partitions by default, or 8 if you ask. DataFrame file reads use `spark.sql.files.maxPartitionBytes` (128 MB) instead (Ch 11).

---

## 3. Lineage

```python
pipeline = (lines.map(lambda l: l.split())
                 .filter(lambda p: int(p[1]) % 2 == 0)
                 .map(lambda p: (p[1][-1], 1))
                 .reduceByKey(lambda a, b: a + b))
print(pipeline.toDebugString().decode())
```

```
(2) PythonRDD[20] at RDD at PythonRDD.scala:57 []
 |  MapPartitionsRDD[19] at mapPartitions at PythonRDD.scala:169 []
 |  ShuffledRDD[18] at partitionBy at NativeMethodAccessorImpl.java:0 []
 +-(2) PairwiseRDD[17] at reduceByKey at .../lab_08_rdd_basics.py:54 []
    |  PythonRDD[16] at reduceByKey at .../lab_08_rdd_basics.py:54 []
    |  .../lab08_notes.txt MapPartitionsRDD[13] at textFile at NativeMethodAccessorImpl.java:0 []
    |  .../lab08_notes.txt HadoopRDD[12] at textFile at NativeMethodAccessorImpl.java:0 []
    result: [('0', 10000), ('2', 10000), ('4', 10000), ('6', 10000), ('8', 10000)]
```

Read it bottom-up. The `+-` indent marks a **shuffle boundary** (`ShuffledRDD`): the part below is stage 1, the part above is stage 2. The `(2)` is the number of partitions. PySpark adds `PythonRDD` / `PairwiseRDD` wrappers because Python functions run in separate Python worker processes next to each executor.

**How resilience works:** if the executor holding partition 1 of `ShuffledRDD[18]` dies, Spark looks at the lineage, re-fetches the shuffle outputs it needs (or re-runs the map tasks that produced them if those are lost too), and recomputes just that partition. No replication of data is needed. For very long lineages (iterative algorithms, streaming), **checkpointing** (`sc.setCheckpointDir(...)`, `rdd.checkpoint()`) saves an RDD to storage and cuts the lineage.

---

## 4. The five properties (interview detail)

Internally every RDD is defined by:
1. A list of **partitions**
2. A function to **compute** each partition
3. A list of **dependencies** on parent RDDs (narrow or wide)
4. Optionally, a **partitioner** for key-value RDDs (hash or range): which key goes to which partition
5. Optionally, **preferred locations** for each partition (e.g. the HDFS node that has the block: data locality)

Narrow vs wide (lesson 05) is literally property 3: a narrow dependency maps one parent partition to one child partition; a wide (shuffle) dependency maps many to many.

---

## Try it
1. Run the lab. Change `sc.parallelize(range(1, 13), 4)` to 5 partitions. How are 12 numbers split?
2. Read the lineage output and say how many stages the pipeline has and why.
3. Why doesn't Spark simply keep 3 copies of every partition in memory, like HDFS keeps 3 copies of every block?
4. What would `rdd.getNumPartitions()` be for `spark.read.parquet(path).rdd` on the mini project's 8-file Parquet folder? Check it.

Solutions: [14-solutions.md](14-solutions.md#08-rdds-and-partitions).

---

**Next:** [09: RDD Transformations, and reduceByKey vs groupByKey](09-rdd-transformations-reducebykey-vs-groupbykey.md)
