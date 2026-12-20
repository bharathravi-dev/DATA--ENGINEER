# 03: Soda Checks (SodaCL)

> Soda expresses data quality checks in a short YAML language, SodaCL, and runs them as SQL against your warehouse or lake. It reads more like a list of rules than code, which makes it popular with SQL-first and analytics-engineering teams. This lesson runs FoodRun's checks with Soda Core on DuckDB.

## What you'll learn
- SodaCL: metrics with thresholds, warn vs fail, schema, failed rows, reference and freshness checks
- Running a scan and reading its exit code
- Soda Core vs Soda Cloud; how Soda compares with GX and dbt tests

**Lab:** [project/labs/lab_03_soda_checks.py](project/labs/lab_03_soda_checks.py) · output [results/labs/lab_03_soda_checks.txt](project/results/labs/lab_03_soda_checks.txt) · checks [project/checks/soda/orders.yml](project/checks/soda/orders.yml)

Tested with soda-core 3.5.6 and soda-core-duckdb (it needs `setuptools` on Python 3.12+ because it still imports `distutils`). Soda has been releasing a new major version with a different "data contracts" syntax ⚠️ VERIFY which one your team uses; the ideas below carry over.

---

## 1. The checks file
```yaml
checks for orders_day:
  - row_count between 800 and 2500
  - schema:
      fail:
        when required column missing: [order_id, customer_id, city, amount, status, ordered_at]
        when wrong column type: {order_id: bigint, amount: double}
      warn:
        when forbidden column present: [email, phone]        # PII must not reach this table
  - missing_percent(city):
      warn: when > 0.5%
      fail: when > 2%
  - duplicate_count(order_id) = 0
  - invalid_count(status) = 0:
      valid values: [delivered, cancelled, refunded]
  - min(amount) > 0
  - failed rows:
      name: delivered before ordered
      fail condition: delivered_at < ordered_at
      warn: when > 0
      fail: when > 20
  - values in (customer_id) must exist in customers (customer_id):
      name: customer exists
  - freshness(ordered_at) < 1d
```
- A check is a **metric** (`row_count`, `missing_percent`, `duplicate_count`, `invalid_count`, `min`, `avg`, `percentile`...) plus a **threshold**.
- **warn / fail levels** let one check say "look at this" before it says "stop". That fixes the small-day noise problem from lesson 01.
- **Schema checks** catch the most common breakage: an upstream team renames or drops a column. The forbidden-column rule is a cheap PII guard.
- **Failed rows** checks take any SQL condition and keep sample rows for triage.
- **Reference checks** test referential integrity across tables.
- **Freshness** compares the newest timestamp with `${NOW}` (the scan time, or a variable you pass). The value is reported in milliseconds.

## 2. Running a scan
```python
from soda.scan import Scan
s = Scan()
s.set_data_source_name("foodrun")
s.add_duckdb_connection(con, "foodrun")             # or a configuration.yml with Postgres/Snowflake/Databricks/Spark
s.add_variables({"NOW": "2026-03-03T23:59:59"})
s.add_sodacl_yaml_str(checks)
exit_code = s.execute()                              # 0 pass, 1 warn, 2 fail, 3 error
```
CLI equivalent: `soda scan -d foodrun -c configuration.yml checks/soda/orders.yml`. Use the exit code in Airflow/CI to stop the pipeline on 2, and log or notify on 1.

## 3. Results
```
2026-03-03
  pass  row_count between 800 and 2500  (value 1170)
  warn  delivered before ordered  (value 4)
  fail  customer exists  (value 5)
  warn  missing_percent(city) warn when > 0.5% fail when > 2%  (value 0.68)
  fail  min(amount) > 0  (value -1388.99)
2026-03-04
  fail  duplicate_count(order_id) = 0  (value 150)
```
Two lessons from the output:
- **Severity is a design decision.** "Delivered before ordered" warns at 1–4 rows a day and only fails above 20, because a few clock-skewed devices are normal. City nulls warn on 2026-03-03 (0.68%) without stopping anything.
- **A check that fails every day is broken one way or another.** "customer exists" fails daily on 3–6 orphan rows. Either it's a real upstream problem to fix (customers created after their first order: a late-arriving dimension, Ch 4) or the check should warn until it's fixed. Checks that always fail train people to ignore failures.

Note that `duplicate_count` reports 150 (the number of duplicated values) where GX reported 300 (rows involved). Know what your tool counts.

## 4. Soda Core vs Soda Cloud
- **Soda Core** (open source): SodaCL, scans, exit codes. Everything in this lab.
- **Soda Cloud** (commercial): check history, anomaly detection (`anomaly detection for row_count`) and distribution checks that learn from history, alert routing, incident management, a UI for non-engineers to write checks. ⚠️ VERIFY current packaging and pricing.

## 5. GX vs Soda vs dbt tests vs platform features
| | Great Expectations | Soda | dbt tests (Ch 17) | Platform-native |
|---|---|---|---|---|
| Rules written in | Python / JSON | YAML (SodaCL) | YAML + SQL | SQL / UI |
| Runs | In Python on pandas/Spark/SQL | SQL in the warehouse | SQL as part of `dbt build` | In the platform |
| Best for | Python pipelines, rich reports | SQL-first teams, many tables | Models built by dbt | Teams already on that platform |
| Examples | | | `unique`, `not_null`, `accepted_values`, `relationships`, dbt-expectations, unit tests | DLT/Lakeflow expectations, Lakehouse Monitoring, Glue Data Quality (DQDL), Dataplex data quality |

Pick one primary tool per layer and don't triple-check the same rule. A common split: dbt tests on dbt models, Soda or GX on ingestion and non-dbt tables, a monitoring tool on top for anomalies.

## 6. Interview answer
> "Soda lets me write checks as YAML that compile to SQL in the warehouse: row counts, schema rules including forbidden PII columns, missing and duplicate counts, valid values, failed-rows conditions with samples, referential and freshness checks. Each has warn and fail levels, and the scan's exit code decides whether the pipeline stops. I tune severities so a failing check always means action; a check that fails every day either points at a real upstream fix or gets downgraded until it's fixed."

---

**Next:** [04: dbt Tests, DLT Expectations and the Quarantine Pattern](04-dbt-tests-dlt-expectations-quarantine.md)
