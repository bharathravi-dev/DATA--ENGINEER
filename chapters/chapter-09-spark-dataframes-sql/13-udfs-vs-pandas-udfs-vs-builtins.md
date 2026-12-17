# 13: UDFs vs pandas UDFs vs Built-in Functions ⭐

> When there's no built-in function for what you need, you can write a Python function and register it as a UDF. It works, and it's often the slowest line in the job. This lesson measures why, shows the vectorized alternative (pandas UDFs), and gives the order to try things in.

## What you'll learn
- How a Python UDF executes (and why it's slow)
- pandas UDFs: Arrow batches and vectorized code
- A timed comparison on 2,000,000 rows, and what the plans show
- The decision order: built-in → SQL expression → pandas UDF → Python UDF

**Lab:** [project/labs/lab_13_udfs.py](project/labs/lab_13_udfs.py) · output in [results/labs/lab_13_udfs.txt](project/results/labs/lab_13_udfs.txt)

---

## 1. Three ways to add 5% GST

```python
# built-in: runs inside the JVM, code-generated
df.select(F.round(F.col("amount") * 1.05, 2))

# Python UDF: called once per row in a Python worker
@F.udf("double")
def gst_py(x):
    return round(x * 1.05, 2) if x is not None else None

# pandas UDF: called once per BATCH (default 10,000 rows) with a pandas Series
@F.pandas_udf("double")
def gst_pd(s: pd.Series) -> pd.Series:
    return (s * 1.05).round(2)
```

## 2. Measured

```
== Add 5% GST to 2,000,000 amounts, then sum (best of 3) ==
    built-in: round(amount * 1.05, 2)    0.25 s  (1.0x the built-in)
    pandas UDF (Arrow, vectorized)       0.35 s  (1.4x the built-in)
    Python UDF (row at a time)           0.88 s  (3.6x the built-in)
```
(An earlier run gave 0.29 / 0.30 / 0.95 s; the order never changed.)

```
== Plans ==
    built-in   Project <- InMemoryTableScan ...
    pandas UDF Project <- ArrowEvalPython <- InMemoryTableScan ...
    Python UDF Project <- BatchEvalPython <- InMemoryTableScan ...
== Same answer? ==
    1048950000.0 1048950000.0 1048950000.0
```

3.6× on a trivial function in `local` mode, where the Python worker is on the same machine. On a cluster with wider rows and real logic, 5–20× is common. The gap comes from:

```
Built-in:   JVM row ──► generated Java code ──► JVM row            (no copying)

Python UDF: JVM row ──serialize(pickle)──► Python worker ──call f(x) once per row──► pickle ──► JVM
pandas UDF: JVM rows ──Arrow columnar batch──► Python worker ──f(Series) once per batch──► Arrow ──► JVM
```

1. **Serialization**: every row crosses the JVM↔Python boundary. Arrow (pandas UDFs) moves columns in bulk with near-zero conversion cost; pickle (Python UDFs) is per row.
2. **Per-row Python calls**: millions of interpreter calls vs a few hundred vectorized NumPy operations.
3. **The optimizer can't see inside**: a UDF is a black box. No predicate pushdown through it, no constant folding, no whole-stage codegen across it. A filter on a UDF result can't be pushed into the Parquet scan.

Spark 3.5+ can also use Arrow for plain Python UDFs (`useArrow=True` or `spark.sql.execution.pythonUDF.arrow.enabled`), which narrows the gap for simple types ⚠️ VERIFY the speed-up on your version.

## 3. The decision order
1. **A built-in function.** `pyspark.sql.functions` has 400+ (string, regex, date, JSON, arrays, maps, `transform`/`filter`/`aggregate` higher-order functions, `try_*`). Search the docs before writing a UDF; most "I needed a UDF" cases have a built-in.
2. **A SQL expression** (`F.expr("...")`): same speed as built-ins.
3. **A pandas UDF** when you need Python libraries (a tokenizer, a geospatial library, an ML model) or vectorized maths.
4. **A Python UDF** only for small data or logic that can't be vectorized.

Example: "mask the phone number" looks like UDF territory, but it's `F.concat(F.lit("XXXXXX"), F.substring("phone", -4, 4))` or `F.regexp_replace("phone", r"\d(?=\d{4})", "X")`.

## 4. pandas UDF flavours
| Type hints | Kind | Use |
|---|---|---|
| `Series -> Series` | Scalar | Column in, column out (like above) |
| `Iterator[Series] -> Iterator[Series]` | Scalar iterator | Load a model **once** per task, then score many batches |
| `Series -> scalar` | Grouped aggregate | Custom aggregate in `groupBy().agg()` |
| `df.groupBy(k).applyInPandas(f, schema)` | Grouped map | Run a pandas function per group (per-restaurant forecast) |
| `df.mapInPandas(f, schema)` | Map | Arbitrary batch → batch transforms |

`applyInPandas` loads **a whole group** into one Python worker's memory. One huge group (a skewed key, Ch 11) = an out-of-memory worker.

## 5. UDF hygiene
- Declare the return type exactly. A UDF returning `int` declared as `"double"` gives NULLs, not an error.
- Handle `None` yourself (Python UDFs receive `None` for NULL).
- Don't call external APIs from a UDF per row: thousands of tasks × millions of rows = an accidental DDoS on your own service.
- UDFs are non-deterministic to the optimizer only if you say so (`.asNondeterministic()`); otherwise Spark may call them more than once per row.

## Try it
1. Write the phone mask as a Python UDF and as built-ins. Time both on 2 million rows.
2. Filter on a UDF result and on a built-in result reading Parquet. Compare `PushedFilters` in `explain()`.
3. Write an `Iterator[pd.Series]` pandas UDF that "loads a model" (sleep 1 s) once per task. How many times does it sleep with 4 partitions?

## Key takeaways
- Built-ins run in the JVM with codegen; Python UDFs pay per-row serialization and calls.
- Measured: Python UDF 3.6×, pandas UDF 1.4× the built-in time on 2M rows, locally.
- UDFs are black boxes to Catalyst: no pushdown.
- Order: built-in → `expr` → pandas UDF → Python UDF.

Next: [14: Testing PySpark code](14-testing-pyspark-code.md)
