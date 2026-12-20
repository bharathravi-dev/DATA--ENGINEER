# 10: Exercises

> Exercises 1–6 run locally and are checked by [project/solutions/solutions.py](project/solutions/solutions.py). Exercises 7–10 need a real account (NOT RUN here) and are graded by the evidence you capture.

## Local (checked by code)

**Exercise 1: a new gold table, written once, checked everywhere** *(lessons 04, 09)*
Write `gold.rider_on_time` in BigQuery SQL: per rider, the number of delivered orders and the share delivered within 45 minutes of placing (3 decimals). Write the same logic as a DuckDB reference, transpile your BigQuery version with `check_sql.to_duckdb`, and show both agree for all 80 riders. Which rider is worst?

**Exercise 2: fix the four mistakes** *(lesson 03)*
[fixtures/common_mistakes_tsql.sql](project/fixtures/common_mistakes_tsql.sql) has four bugs. Fix them so `python tools/check_sql.py --platform fabric --file <your file>` reports MATCH on all three tables. For each bug, write one sentence on how it would show up in a dashboard.

**Exercise 3: what partitions and Parquet are worth** *(lessons 02, 07)*
50 analysts each run 20 Athena queries a day, 22 working days a month, on 200 GB of JSON. Compute the monthly cost (a) scanning everything, (b) with a `dt` partition filter reading one day of a year, (c) also with Parquet (about 4x smaller) and reading 3 of 10 columns.

**Exercise 4: an analyst role** *(lessons 01, 02)*
Write a least-privilege IAM policy for an analyst who may run Athena queries in the `foodrun-lab` workgroup, read the `foodrun_gold` catalog and `gold/` data, and write their own query results, but never read `raw/` or `silver/`. It must pass `tools/lint_iam.py`.

**Exercise 5: what TARGET_LAG really costs** *(lesson 06)*
Five dynamic-table refreshes took 8, 12, 9, 15 and 10 seconds. With an XSMALL warehouse (1 credit/hour), a 60-second minimum per resume, `AUTO_SUSPEND = 60` and $3 per credit, compute the monthly cost for a lag of 1 day, 1 hour and 1 minute.

**Exercise 6: partitions and late data** *(lessons 02, 04)*
(a) Write a function that returns the S3 prefixes Athena's partition projection reads for `dt BETWEEN '2026-12-03' AND '2026-12-05'`. (b) Show the `dt` filter survives transpiling from Athena to BigQuery, Snowflake and Databricks. (c) Count the events that landed in a later `dt=` folder than their event date.

## On a real account (NOT RUN here)

**Exercise 7: AWS end to end** *(lesson 02)*
Budget, deploy, upload, tables, run, verify, destroy, audit. Capture all seven pieces of evidence from lesson 08. Record the Glue job's billed duration and the day's cost from Cost Explorer.

**Exercise 8: break it on purpose** *(lessons 02, 08)*
Remove `"${aws_s3_bucket.lake.arn}/code/*"` from the Glue role's `ReadRawAndCode` statement, apply, and run. Record the exact error, where you found it (Step Functions → Glue run → CloudWatch logs), and the fix. Write it as a STAR story.

**Exercise 9: Free Edition plus expectations** *(lesson 05)*
Deploy the bundle, then upload one extra JSON file containing an event with `status = "teleported"`. Run the job. Find the dropped-row count for `valid_status` in the pipeline's event log.

**Exercise 10: the bill** *(lesson 07)*
After any real run, find the line items for it the next day (service → usage type/SKU → resource) and compare them with `tools/cost_estimator.py`. Explain any difference of more than 2x.

---

**Next:** [11: Solutions](11-solutions.md)
