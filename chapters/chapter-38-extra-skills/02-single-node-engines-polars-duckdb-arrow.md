# 02: Single-node engines: Polars, DuckDB and Arrow

> **Goal:** know when one machine is enough, write the same query in pandas, Polars and DuckDB, and measure it honestly. Lab: [project/engines/bench.py](project/engines/bench.py), [project/engines/arrow_interop.py](project/engines/arrow_interop.py).

## 1. Why this matters
- A laptop in 2026 has 8–16 cores and 16–64 GB of RAM. Most company tables are under 100 GB. Many "big data" jobs are not big.
- Polars and DuckDB are columnar, multi-threaded and vectorised. On one machine they are often 10–50× faster than pandas and start in milliseconds, while Spark needs seconds just to start the JVM.
- Interviewers now ask "would you use Spark for this?" They want to hear you choose on evidence, not on habit.

## 2. The three tools in one sentence each
| Tool | What it is | Think of it as |
|---|---|---|
| **pandas** | Eager, mostly single-threaded DataFrame library on NumPy | The one everyone knows; fine up to a few million rows |
| **Polars** | DataFrame library in Rust, lazy query optimizer, multi-threaded, can stream data bigger than RAM | "Spark-like API, no cluster" |
| **DuckDB** | In-process analytical SQL database (like SQLite, but for analytics); reads Parquet/CSV/JSON directly | "A warehouse inside your Python process" |
| **Apache Arrow** | A standard columnar memory format | The shared language that lets them pass data without copying |

## 3. The same query, four ways
Q1 = delivered orders per day and city (count, revenue, average delivery minutes). Q2 = top 3 restaurants per city (a window).

**Polars (lazy):**
```python
lf = pl.scan_parquet(path).filter(pl.col("status") == "delivered")   # nothing runs yet
q1 = (lf.group_by(pl.col("placed_ts").dt.date().alias("day"), "city")
        .agg(pl.len().alias("orders"), pl.col("amount").sum().alias("revenue"),
             pl.col("delivery_min").mean().alias("avg_min")))
q1.collect()                                                          # optimise, then run
```
`scan_parquet` + `collect` lets Polars push the filter and the column list into the Parquet reader (predicate and projection pushdown), exactly like Spark's Catalyst. `read_parquet` would load everything first.

**DuckDB (SQL straight on the file):**
```sql
SELECT CAST(placed_ts AS DATE) AS day, city, COUNT(*) AS orders, SUM(amount) AS revenue, AVG(delivery_min) AS avg_min
FROM 'data/orders_5000000.parquet' WHERE status = 'delivered' GROUP BY ALL;

SELECT city, restaurant_id, SUM(amount) AS amount,
       ROW_NUMBER() OVER (PARTITION BY city ORDER BY SUM(amount) DESC, restaurant_id) AS rnk
FROM 'data/orders_5000000.parquet' WHERE status = 'delivered'
GROUP BY city, restaurant_id QUALIFY rnk <= 3;
```
Gotcha we hit: DuckDB 1.5 rejects `QUALIFY` together with `GROUP BY ALL` in the second query. Spell out the `GROUP BY` columns.

pandas and PySpark versions are in [bench.py](project/engines/bench.py).

## 4. Measured results (this container: 4 cores, 15 GB RAM)
Each engine ran in its own subprocess. "First run" includes imports and, for Spark, starting the JVM. "Warm run" is the median of the next two runs. Before any time was written down, every engine's answers were compared by checksum: **all engines agreed at every size.**

| Rows | Engine | First run | Warm run | Peak memory |
|---:|---|---:|---:|---:|
| 1M | pandas | 1.33 s | 0.91 s | 556 MB |
| 1M | polars | 0.29 s | 0.06 s | 165 MB |
| 1M | duckdb | 0.33 s | 0.21 s | 72 MB |
| 1M | pyspark (local) | 10.18 s | 1.57 s | 1,175 MB |
| 5M | pandas | 4.61 s | 4.40 s | 1,837 MB |
| 5M | polars | 0.40 s | 0.24 s | 401 MB |
| 5M | duckdb | 0.42 s | 0.37 s | 96 MB |
| 5M | pyspark (local) | 10.70 s | 2.56 s | 1,771 MB |
| 20M | pandas | 18.36 s | 18.20 s | 6,434 MB |
| 20M | polars | 1.09 s | 0.95 s | 897 MB |
| 20M | duckdb | 1.05 s | 0.80 s | 118 MB |
| 20M | pyspark (local) | 13.86 s | 3.82 s | 3,011 MB |

This is [results/bench.md](project/results/bench.md) from `BIG=1 ./run_local.sh`. Your numbers will differ, and two runs on the same machine differ by 5–15%. The shape is what matters:
- **pandas grows linearly in time and memory.** At 20M rows it needed 6.4 GB for a 400 MB Parquet file, because it loads every column eagerly into NumPy arrays and builds intermediate copies.
- **Polars and DuckDB are about 17–23× faster than pandas** (warm) at 20M rows and use a fraction of the memory. DuckDB's memory stays almost flat because it streams the file through its operators.
- **Spark's fixed cost dominates small data.** Ten seconds of the first run is the JVM and session start. Its warm time grows slowly, which is why Spark wins once data no longer fits on one machine, not before.

### Measure memory correctly (a real bug we hit)
The first version used `resource.getrusage(...).ru_maxrss` in each child process. On Linux, max RSS is inherited across `exec`, so every child reported the parent's peak and the numbers were nonsense. The fix reads `VmHWM` ("high water mark") from `/proc/self/status`. For Spark, the JVM is a separate process, so its own `VmHWM` is added. On macOS `ru_maxrss` is in bytes, not KB. Lesson: when a benchmark result looks too neat, check how it was measured.

## 5. Arrow: moving data without copying it
[arrow_interop.py](project/engines/arrow_interop.py), 5M rows, real output:
```
read Parquet into Polars                             127 ms
DuckDB SQL over the Polars frame (no copy in)         94 ms
Polars -> Arrow table                                 88 ms
Arrow -> pandas (Arrow-backed dtypes)                1.1 ms
Arrow -> pandas (NumPy dtypes, copies)               143 ms
the old way: write CSV                               595 ms
the old way: read CSV back                          1483 ms
```
- DuckDB can query a Polars or pandas frame in place: `con.register("orders", df)` then plain SQL. (A bare `FROM df` also works through a "replacement scan", but only for a variable in the calling function's scope. It did not see a variable captured by a lambda, which is why the lab uses `register`.)
- `to_pandas(types_mapper=pd.ArrowDtype)` keeps Arrow memory: about 130× faster than converting to NumPy dtypes.
- Swapping data through CSV costs about 2 seconds and loses types (timestamps come back as strings unless you parse them). Inside one process, never use CSV as glue.

Arrow is also why Spark's `toPandas()` and pandas UDFs got fast (Chapter 11), and why Snowflake, BigQuery and Databricks clients can return results as Arrow.

## 6. Polars and DuckDB features you will use
| Need | Polars | DuckDB |
|---|---|---|
| Data larger than RAM | `collect(engine="streaming")` | Spills to disk automatically (`SET memory_limit='4GB'`) |
| Read from S3/GCS/Azure | `scan_parquet("s3://...")` | `INSTALL httpfs; LOAD httpfs;` then `FROM 's3://...'` |
| Lakehouse tables | `scan_delta`, `scan_iceberg` | `delta` and `iceberg` extensions |
| Many files | `scan_parquet("dir/**/*.parquet")` | `FROM 'dir/**/*.parquet'` (+ `hive_partitioning=true`) |
| SQL | `pl.SQLContext` or `pl.sql` | Native |
| Persist a database | n/a | `duckdb.connect("file.duckdb")` |

## 7. Limits (say these in interviews)
- One machine means one point of failure and one machine's disk and network. No automatic retry of a failed task on another node.
- Very large joins and sorts (several times RAM) still belong on a cluster.
- DuckDB allows one writer process per database file. It is not a shared multi-user warehouse; MotherDuck or a real warehouse is.
- Polars' API changed a lot before 1.0 (`groupby` → `group_by`, `with_row_count` → `with_row_index`). Old blog posts will not run. Check the version.

## 8. Check yourself
- Why is `scan_parquet(...).filter(...).collect()` faster than `read_parquet(...).filter(...)`?
- Spark took 10 s on 1M rows and Polars took 0.2 s. Does this mean Spark is slow? What would change at 2 TB?
- Name two ways to pass a Polars DataFrame to DuckDB without writing a file.

---

**Next:** [03: Choosing the engine (and when not to use Spark)](03-choosing-the-engine.md)
