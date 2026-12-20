# 09: RDD Transformations, and reduceByKey vs groupByKey ⭐

> The core RDD operations (`map`, `flatMap`, `filter`, and the key-value ones like `reduceByKey`) plus the most famous Spark interview question: **why is `reduceByKey` better than `groupByKey`?** The lab answers it with real shuffle sizes: 2.5 MB vs 281.6 KB for the same result.

## What you'll learn
- `map` vs `flatMap` vs `filter` vs `mapPartitions`
- Pair RDDs: `reduceByKey`, `groupByKey`, `aggregateByKey`, `combineByKey`, `join`
- Map-side combine, and why it shrinks the shuffle
- The real numbers, and how the DataFrame `groupBy` compares

**Lab:** [project/labs/lab_09_reducebykey_vs_groupbykey.py](project/labs/lab_09_reducebykey_vs_groupbykey.py) (plus section 2 of lab 08) · output in [results/labs/lab_09_reducebykey_vs_groupbykey.txt](project/results/labs/lab_09_reducebykey_vs_groupbykey.txt)

---

## 1. The basic transformations

From lab 08:

```
    map(len)             : [20, 13, 8, 29]
    filter('onion')      : ['extra spicy no onion', 'no onion']
    flatMap(split) count : 14 words from 4 notes
    word counts          : [('extra', 2), ('no', 2), ('onion', 2), ('at', 1), ('bell', 1)]
```

| Operation | In → out | Example |
|---|---|---|
| `map(f)` | 1 element → exactly 1 | `notes.map(len)` |
| `flatMap(f)` | 1 element → 0..n (f returns a list) | `notes.flatMap(lambda s: s.split())` |
| `filter(f)` | keep elements where f is true | `notes.filter(lambda s: "onion" in s)` |
| `mapPartitions(f)` | a whole partition (iterator) → iterator | open one DB connection per partition, not per row |
| `distinct()` | wide: removes duplicates | |
| `union(other)` | narrow: concatenates partitions | |

The classic **word count** is `flatMap(split) → map(w → (w, 1)) → reduceByKey(+)`. It's the "hello world" of Spark and of MapReduce (Ch 5 lesson 06).

---

## 2. Pair RDDs

An RDD of 2-tuples `(key, value)` gets extra, key-aware operations:

| Operation | What it does | Shuffle? |
|---|---|---|
| `reduceByKey(f)` | Combine values per key with an associative function (`+`, `max`) | Yes, **with map-side combine** |
| `groupByKey()` | Collect all values per key into an iterable | Yes, **no combine**: every value moves |
| `aggregateByKey(zero, seqOp, combOp)` | Like reduce but the result type can differ (e.g. (sum, count) for an average) | Yes, with combine |
| `combineByKey(...)` | The general form the others are built on | Yes |
| `mapValues(f)` | Change values, keep keys (and the partitioner) | No |
| `join`, `leftOuterJoin`, `cogroup` | Join two pair RDDs by key | Yes (unless co-partitioned) |
| `sortByKey()` | Global sort by key | Yes (range partitioning) |
| `countByKey()` | Action: dict of counts on the driver | — |

---

## 3. reduceByKey vs groupByKey

```
groupByKey: every (customer, amount) pair crosses the network
  task 0: (7, 120) (7, 300) (9, 80) (7, 45) ──────► all 4 pairs shuffled ──► reducer: 7 → [120, 300, 45] → sum
reduceByKey: each task adds up its own pairs first (map-side combine)
  task 0: (7, 120) (7, 300) (9, 80) (7, 45) ─► (7, 465) (9, 80) ─► 2 pairs shuffled ─► reducer: 465 + ... 
```

`reduceByKey` applies your function **inside each map task first** (a "combiner" in MapReduce terms), so each task sends **at most one value per key** across the network. `groupByKey` sends every single value, then builds a list per key in memory on the reducer, which can also cause **OOM** for a hot key with millions of values.

The lab: total spend per customer, 1,000,000 orders, 5,000 customers, 8 partitions:

```
== Total spend per customer: 1,000,000 orders, 5,000 customers, 8 partitions ==
    groupByKey().mapValues(sum)        shuffle write=2.5 MB    records shuffled=576   time=0.93 s  customers=5000 top=(2757, 116845)
    reduceByKey(add)                   shuffle write=281.6 KB  records shuffled=576   time=0.60 s  customers=5000 top=(2757, 116845)
    DataFrame groupBy().sum()          shuffle write=380.4 KB  records shuffled=40000 time=0.37 s  customers=5000 top=(2757, 116845)
```

- Same answer from all three (customer 2757 spent 116,845).
- **`groupByKey` shuffled 9× more bytes** (2.5 MB vs 281.6 KB). With reduceByKey each of 8 tasks sends ≤ 5,000 partial sums (≤ 40,000 values); with groupByKey all 1,000,000 amounts move.
- "records shuffled = 576" for both RDD versions isn't the number of pairs: PySpark pickles pairs into **batches** before handing them to the JVM, so Spark counts batches. Compare bytes, not records, for Python RDDs.
- The **DataFrame** version shuffled 40,000 records (8 tasks × 5,000 customers, exactly the partial sums) and was fastest: its partial aggregation runs in Tungsten's generated JVM code, not in Python.

**Interview answer:** "`reduceByKey` combines values on the map side before the shuffle, so it moves at most one record per key per partition; `groupByKey` shuffles every value and holds them all in memory per key. Use `reduceByKey`/`aggregateByKey` for aggregations, `groupByKey` only if you truly need all values together. With DataFrames, `groupBy().agg()` does partial aggregation automatically."

---

## Try it
1. Run the lab. Then change the key from `customer_id` (5,000 keys) to `city` (4 keys). How do the shuffle sizes change for each method, and why?
2. Compute the **average** order amount per city with `aggregateByKey` (zero value `(0, 0)`).
3. Why is `reduceByKey(lambda a, b: a - b)` a bug?
4. When is `groupByKey` the right tool?

Solutions: [14-solutions.md](14-solutions.md#09-reducebykey-vs-groupbykey).

---

**Next:** [10: Broadcast Variables and Accumulators](10-broadcast-variables-and-accumulators.md)
