# 07: PySpark Live Coding

> Many data engineering loops (GCCs, services firms, data-heavy product teams) have a round where you write PySpark in a shared editor, often without running it. They check that you know the DataFrame API well, pick window functions over UDFs, and think about shuffles and skew.

**Code:** [project/pyspark_live/live_coding.py](project/pyspark_live/live_coding.py) has 12 answers. [project/tests/test_pyspark_live.py](project/tests/test_pyspark_live.py) checks each one on small hand-made data (12 tests, about 20 seconds).

---

## 1. The 12 prompts
| # | Prompt | Core tool | Follow-up they ask |
|---|---|---|---|
| 1 | Latest record per key | `row_number()` over a window, `desc` ordering, tie-breaker | Why not `dropDuplicates`? (it keeps an arbitrary row) |
| 2 | Second-highest amount per city | `dense_rank()` | rank vs dense_rank vs row_number with ties |
| 3 | Running total per customer | `sum().over(rowsBetween(unboundedPreceding, currentRow))` | rows vs range frames |
| 4 | Sessionize with a 30-minute gap | `lag`, gap flag, cumulative `sum` | Streaming version? (session windows, Ch 14) |
| 5 | Pivot statuses to columns | `groupBy().pivot(col, values)` | Why pass the values list? (skips a job that finds them) |
| 6 | Customers who ordered every month | `countDistinct` vs total months | Scale: avoid `collect` |
| 7 | Explode nested items | `explode`, struct fields | `explode_outer` for empty arrays |
| 8 | Enrich with a small dimension | `broadcast()` hint, left join, `coalesce` | When does broadcast hurt? (big "small" table, driver memory) |
| 9 | Reconcile source vs target | `left_anti` joins, row hash with `sha2` | Null-safe comparison, column order |
| 10 | Calendar 7-day rolling average | `rangeBetween(-6, 0)` on a day number | Why `range`, not `rows`, when days are missing |
| 11 | SCD Type 2 batch | full join, close changed rows, insert new versions | Delta `MERGE` version (Ch 7 lesson 08) |
| 12 | Top words in logs | `split`, `explode`, `regexp_replace`, `orderBy().limit()` | Ties and determinism |

## 2. The answer pattern for windows
```python
from pyspark.sql import Window, functions as F

w = Window.partitionBy("customer_id").orderBy(F.col("order_time").desc(), F.col("ingest_id").desc())
latest = (df.withColumn("rn", F.row_number().over(w))
            .filter("rn = 1").drop("rn"))
```
Say: "The window shuffles by `customer_id`. If one customer has millions of rows, that partition is skewed; I'd check it in the Spark UI and salt the key if needed (Ch 11)."

## 3. Rows vs range frames (prompt 10)
```python
d = daily.withColumn("dnum", F.datediff("day", F.lit("1970-01-01")))
w = Window.orderBy("dnum").rangeBetween(-6, 0)       # the last 7 *calendar* days
```
`rowsBetween(-6, 0)` means the last 7 *rows*. If a day is missing, it reaches back 8+ days. In the test, Jan 9's average is 21.0, because Jan 1 and 2 fall outside its calendar window. A rows frame would wrongly include them.

**Also mention:** a window with no `partitionBy` moves all data into one partition. That's fine for a small daily table, a problem for raw events.

## 4. What interviewers mark you down for
| Mistake | Better |
|---|---|
| A Python UDF for something built-in | `F.when`, `F.regexp_extract`, higher-order functions (Ch 10) |
| `collect()` or `toPandas()` on big data | Keep it distributed; aggregate first |
| `dropDuplicates()` when "latest" matters | `row_number` with explicit ordering |
| No tie-breaker | Add a second sort key, so the result is the same every run |
| `count()` called repeatedly for logic | One aggregation, or cache once |
| Ignoring nulls in join keys | Null keys never match; filter or `eqNullSafe` |

## 5. Writing without running
You often can't run the code. So:
1. Write the input schema as a comment first.
2. Build the transformation in small named steps (`dedup`, `daily`, `final`).
3. Walk through 3 sample rows by hand at the end.
4. Name the shuffles: "groupBy and the window each shuffle by key."

## 6. Practise
```bash
cd project && source .venv/bin/activate
python -m pytest -q tests/test_pyspark_live.py          # all green
```
Then delete a function's body and rewrite it from the prompt in under 10 minutes. The test tells you if it's right.

## Check yourself
1. Why is `dropDuplicates` wrong for "latest record per key"?
2. When do you need `rangeBetween` instead of `rowsBetween`?
3. Name two ways a broadcast join can go wrong.

---

**Next:** [08: Take-Home Assignments](08-take-home-assignments.md)
