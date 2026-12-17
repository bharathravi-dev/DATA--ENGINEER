# 05: union and unionByName

> Stacking DataFrames looks trivial and causes silent data corruption more often than joins do. `union` matches columns **by position**, not by name.

## What you'll learn
- `union` vs `unionByName` vs `unionByName(allowMissingColumns=True)`
- Why `union` keeps duplicates (it's SQL `UNION ALL`)
- Unioning many DataFrames, and a schema check to put before it

**Lab:** [project/labs/lab_04_joins_unions.py](project/labs/lab_04_joins_unions.py) (section 4)

---

## 1. Position vs name

```python
a = spark.createDataFrame([(1, "UPI")], "order_id INT, payment STRING")
b = spark.createDataFrame([("CARD", 2)], "payment STRING, order_id INT")   # same columns, other order

a.union(b)
# [CAST_INVALID_INPUT] The value 'UPI' of the type "STRING" cannot be cast to "BIGINT" ...
a.unionByName(b)          # [(1, 'UPI'), (2, 'CARD')]
```

Here `union` failed loudly, but only because the types clashed and ANSI mode (on by default in Spark 4, lesson 12) refused the cast. **If both columns had been strings**, `union` would have succeeded and silently put payment methods in the ID column. With ANSI off (Spark 3 default) the cast gives NULL instead of an error, which is worse.

Rule: **use `unionByName` unless you've just built both sides with the same `select`.**

## 2. Missing columns

```python
c = spark.createDataFrame([(3, "CASH", "WELCOME50")], "order_id INT, payment STRING, coupon STRING")
a.unionByName(c, allowMissingColumns=True)   # [(1, 'UPI', None), (3, 'CASH', 'WELCOME50')]
```

Useful when last month's files lack a column that was added this month. Missing columns become NULL.

## 3. Duplicates

```
union keeps duplicates   : 2 rows; .distinct() -> 1
```

`union` = SQL `UNION ALL`. For SQL `UNION` (distinct), add `.distinct()`, which costs a shuffle. In SQL, prefer `UNION ALL` unless you need dedup.

## 4. Many DataFrames

```python
from functools import reduce
daily = [spark.read.parquet(f"landing/2026-03-0{d}") for d in range(1, 8)]
week = reduce(lambda x, y: x.unionByName(y, allowMissingColumns=True), daily)
```

Fine for tens. For hundreds, read them in one call (`spark.read.parquet(*paths)` or a glob), which builds one scan instead of a deep union plan.

A cheap guard before unioning data from different sources:
```python
def check_same_columns(*dfs):
    cols = [set(d.columns) for d in dfs]
    assert all(c == cols[0] for c in cols), [sorted(c ^ cols[0]) for c in cols]
```

## Try it
1. Union two DataFrames whose columns are both strings but in swapped order with `union`. Look at the result.
2. Turn ANSI off (`spark.conf.set("spark.sql.ansi.enabled", "false")`) and redo section 1. What do you get?

## Key takeaways
- `union` is by position, `unionByName` by name. Default to `unionByName`.
- `allowMissingColumns=True` fills gaps with NULL.
- `union` keeps duplicates (UNION ALL).

Next: [06: NULLs, dates and times](06-nulls-dates-and-times.md)
