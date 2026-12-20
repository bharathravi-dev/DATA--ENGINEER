# 02: Great Expectations

> Great Expectations (GX) is the most widely known open-source data quality framework in Python. You describe what good data looks like as an *expectation suite*, validate batches against it, and act on the results. This lesson builds a suite for FoodRun's daily orders with GX Core 1.x and validates four days.

## What you'll learn
- GX Core 1.x concepts: context, data source, asset, batch definition, suite, validation definition, checkpoint
- Common expectations and the `mostly` parameter
- Reading results; actions; Data Docs
- When GX fits and when it doesn't

**Lab:** [project/labs/lab_02_great_expectations.py](project/labs/lab_02_great_expectations.py) · output [results/labs/lab_02_great_expectations.txt](project/results/labs/lab_02_great_expectations.txt) · suite [project/checks/gx_orders_daily_suite.json](project/checks/gx_orders_daily_suite.json)

Tested with great_expectations 1.25.0. The 1.x API is very different from 0.x (no more `great_expectations init` / `DataContext` YAML + `RuntimeBatchRequest`); many blog posts and course materials still show 0.x. ⚠️ VERIFY against the current docs if your version differs.

---

## 1. Concepts
```
Context ─ Data Source (pandas, spark, postgres, databricks_sql, snowflake ...)
            └─ Data Asset (a table, a query, a dataframe)
                 └─ Batch Definition (whole table, or one batch per day/month)
Expectation Suite (the rules)          Validation Definition = batch definition + suite
Checkpoint = one or more validation definitions + actions (notify, update Data Docs, your own)
```
```python
import great_expectations as gx
import great_expectations.expectations as gxe

ctx = gx.get_context(mode="ephemeral")              # or "file" (a gx/ folder in git) / GX Cloud
asset = ctx.data_sources.add_pandas("foodrun").add_dataframe_asset("orders_daily")
batch_def = asset.add_batch_definition_whole_dataframe("one_day")

suite = ctx.suites.add(gx.ExpectationSuite(name="orders_daily"))
suite.add_expectation(gxe.ExpectColumnValuesToBeUnique(column="order_id"))
...
vd = ctx.validation_definitions.add(gx.ValidationDefinition(name="orders_daily_vd", data=batch_def, suite=suite))
result = vd.run(batch_parameters={"dataframe": df})
```

## 2. The suite
| Expectation | Dimension |
|---|---|
| `ExpectTableColumnsToMatchOrderedList([...])` | schema |
| `ExpectTableRowCountToBeBetween(800, 2500)` | volume |
| `ExpectColumnValuesToNotBeNull("order_id")` | completeness |
| `ExpectColumnValuesToBeUnique("order_id")` | uniqueness |
| `ExpectColumnValuesToNotBeNull("city", mostly=0.99)` | completeness, tolerating 1% |
| `ExpectColumnValuesToBeBetween("amount", 0.01, 20000)` | validity |
| `ExpectColumnValuesToBeInSet("status", [...])` | validity |
| `ExpectColumnPairValuesAToBeGreaterThanB("delivered_at", "ordered_at", or_equal=True, mostly=0.99)` | consistency |

**`mostly`** is the most useful parameter in GX: the expectation passes if at least that fraction of rows comply. Use it for known, tolerable noise (a few missing cities), never for keys.

The suite serializes to JSON ([checks/gx_orders_daily_suite.json](project/checks/gx_orders_daily_suite.json)), so it lives in git and changes go through review like code.

## 3. Results on four days
```
2026-03-02: success=True  8/8 passed
2026-03-03: success=False  7/8 passed
  FAIL expect_column_values_to_be_between amount: unexpected 111 (9.49%), sample [-503.59, -842.66, -1073.06]
2026-03-04: success=False  7/8 passed
  FAIL expect_column_values_to_be_unique order_id: unexpected 300 (22.61%), sample [1039906, 1039907, 1039909]
2026-03-06: success=False  7/8 passed
  FAIL expect_table_row_count_to_be_between : observed 490
```
- Results carry counts, percentages and samples, which is what you need for triage.
- Uniqueness reports **300** unexpected values for 150 duplicated orders: GX counts every row whose value is not unique (both copies).
- The fixed row-count range catches 2026-03-06 here, but static ranges need constant tuning (a sale doubles volume; a new city adds 20%). Lesson 10 replaces them with a baseline.

## 4. Checkpoints and actions
```python
cp = ctx.checkpoints.add(gx.Checkpoint(name="orders_daily_cp", validation_definitions=[vd],
                                       actions=[...], result_format={"result_format": "SUMMARY"}))
result = cp.run(batch_parameters={"dataframe": df})
if not result.success:
    raise RuntimeError("orders_daily failed quality checks")    # Airflow marks the task failed
```
Actions: `UpdateDataDocsAction` (static HTML report of every validation, often published to S3/ADLS as a website), `SlackNotificationAction`, `MicrosoftTeamsNotificationAction`, `EmailAction`, or a custom action that writes results to a table. In Airflow, run the checkpoint as a task between load and publish (Ch 16).

## 5. Running on Spark and warehouses
Change the data source; the suite stays the same:
```python
ctx.data_sources.add_spark("lake").add_dataframe_asset("orders")          # pass a Spark DataFrame
ctx.data_sources.add_databricks_sql("dbx", connection_string=...)          # SQL pushed down to the warehouse
ctx.data_sources.add_postgres("pg", connection_string=...).add_table_asset("orders", table_name="orders")
```
On SQL sources GX compiles expectations to SQL and runs them in the database, so data doesn't leave the warehouse.

## 6. When to use GX
Good fit: Python-centric pipelines (Airflow + pandas/Spark), many datasets with similar rules, teams that want reports (Data Docs) and a big library of ready expectations.
Less good: SQL/dbt-centric teams (dbt tests or Soda read more naturally), very simple needs (a few SQL asserts), or streaming (check micro-batches with simpler code). GX has a learning curve and its API changed a lot between versions, so pin it.

## 7. Interview answer
> "In GX I define an expectation suite per dataset in code or JSON, kept in git: schema, row count, not-null with a `mostly` tolerance where noise is acceptable, uniqueness on keys, ranges and sets, and cross-column rules. A checkpoint validates each new batch and runs actions like Data Docs and Slack alerts; in Airflow it's a task between load and publish, so a failure stops the bad batch. On FoodRun the suite flagged the negative-amount deploy, the duplicate load and the volume drop, each with counts and sample values for triage."

---

**Next:** [03: Soda Checks (SodaCL)](03-soda-checks.md)
