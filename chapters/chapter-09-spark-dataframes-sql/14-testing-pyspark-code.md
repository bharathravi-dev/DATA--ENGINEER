# 14: Testing PySpark Code

> You tested Python with pytest in Ch 2 lesson 16. PySpark code is testable the same way **if** you write it as small functions that take and return DataFrames. This lesson shows the structure, the fixture, and Spark's built-in assertion helpers, using the mini project's real test suite (7 tests, 11 seconds).

## What you'll learn
- Why "DataFrame in, DataFrame out" functions make Spark testable
- A session-scoped `spark` fixture
- `assertDataFrameEqual` and `assertSchemaEqual` (Spark 3.5+)
- What to test, and a real bug the tests caught

**Code:** [project/tests/](project/tests/) · [project/pipeline/foodrun_etl.py](project/pipeline/foodrun_etl.py)

---

## 1. Structure the code for tests

Hard to test:
```python
spark = SparkSession.builder.getOrCreate()
df = spark.read.csv("s3://...")            # I/O mixed with logic
df = df.filter(...).withColumn(...)        # at module level
df.write.parquet("s3://...")
```

Easy to test:
```python
def latest_per_order(df: DataFrame) -> DataFrame: ...
def clean(df: DataFrame) -> DataFrame: ...
def city_daily(enriched: DataFrame) -> DataFrame: ...

def run(spark, landing, out):              # the only function that does I/O
    raw = read_raw(spark, landing)
    ...
```

Each transform is pure: build a 3-row input in the test, call the function, check the output. I/O stays in `run()`, which you test once end-to-end on a temp folder.

## 2. The fixture

```python
# tests/conftest.py
@pytest.fixture(scope="session")
def spark():
    s = (SparkSession.builder.master("local[2]").appName("ch9-tests")
         .config("spark.ui.enabled", "false")
         .config("spark.sql.shuffle.partitions", "2")      # 200 tiny tasks per shuffle would slow tests
         .config("spark.sql.session.timeZone", "UTC")      # same results on every laptop and CI runner
         .getOrCreate())
    yield s
    s.stop()
```
`scope="session"` starts Spark **once** for the whole run (≈3–5 s), not per test.

## 3. Assertions

```python
from pyspark.testing import assertDataFrameEqual, assertSchemaEqual

def test_latest_per_order_keeps_newest_update(spark):
    df = orders_df(spark, [
        (1, ..., "DELIVERED", ..., T(2026, 3, 1, 12, 40)),
        (1, ..., "CANCELLED", ..., T(2026, 3, 1, 14, 40)),   # newer
        (2, ..., "DELIVERED", ..., T(2026, 3, 1, 13, 40)),
        (2, ..., "DELIVERED", ..., T(2026, 3, 1, 13, 40)),   # exact duplicate
    ])
    out = etl.latest_per_order(df).select("order_id", "status")
    assertDataFrameEqual(out, spark.createDataFrame([(1, "CANCELLED"), (2, "DELIVERED")], "order_id BIGINT, status STRING"))
```

- `assertDataFrameEqual(actual, expected)` ignores row order by default (`checkRowOrder=False`), compares schemas, and prints a readable diff. It also accepts a list of `Row`s as `expected`. Floats get a tolerance (`rtol`, `atol`).
- `assertSchemaEqual(actual.schema, expected.schema)` for column names, types and nesting.
- Plain `assert` on `collect()` results is fine for single values.

> **Environment gotcha found while building this:** in PySpark 4.0.5, `assertDataFrameEqual` imports pandas-on-Spark, which fails with **pandas 3.x** (`cannot import name 'DateOffset'`). The project's `requirements.txt` pins `pandas>=2,<3`. Newer PySpark releases may fix this ⚠️ VERIFY before removing the pin.

## 4. What to test
| Test | Example in the project |
|---|---|
| The business rule | Latest `updated_at` wins; ties share a rank |
| Edge cases | NULL payment → `UNKNOWN`; order at 23:30 gets the right `order_date` |
| Rejections | NULL key, bad status, negative amount go to quarantine with the right reason |
| Joins don't drop or multiply rows | `enrich` keeps orders with an unknown restaurant (left join) |
| Schema | `assertSchemaEqual` on the enriched output |
| Parsing | A real CSV in `tmp_path` with a malformed line is quarantined as `unparseable` |

## 5. The bug the tests caught
The first `top_restaurants` used `Window.partitionBy("city").orderBy(desc("revenue"), "restaurant")` with `rank()`. The tie test failed:

```
[DIFFERENT_ROWS] Results do not match: ( 50.00000 % )
*** actual ***          *** expected ***
Row(restaurant='A', rank=1)    Row(restaurant='A', rank=1)
! None                         ! Row(restaurant='B', rank=1)
```

The `restaurant` tie-breaker made A and B rank 1 and 2 (lesson 07). On the real data no two restaurants tie, so the full run looked fine; only the 4-row test exposed it. That's the point of testing with hand-made edge cases.

## 6. Running
```bash
cd project
python -m pytest -q tests          # 7 passed in ~11 s
```
In CI (Ch 19) the same command runs on every pull request; GitHub Actions runners have Java, so `pip install -r requirements.txt` is all it needs ⚠️ NOT RUN in CI here.

## Try it
1. Add a test that `clean()` never changes the row count.
2. Add a test for `split_bad` with an order whose `order_ts` is NULL.
3. Break `latest_per_order` (sort ascending) and watch which test fails and how readable the diff is.

## Key takeaways
- Write transforms as DataFrame → DataFrame functions; keep I/O in one place.
- One session-scoped Spark fixture with few shuffle partitions and a fixed time zone.
- `assertDataFrameEqual` / `assertSchemaEqual` give readable diffs.
- Small hand-made inputs catch bugs real data hides.

Next: [15: Mini project: FoodRun ETL](15-mini-project-foodrun-etl.md)
