# 12: Interview Questions

> Real-cloud and cost questions for data engineer and architect roles. 🟢 basic · 🟡 intermediate · 🔴 advanced. The lesson number is in brackets.

## A. Accounts, safety and guard rails (Q1–Q7)

**Q1 🟢 How do you set up a personal or sandbox cloud account safely?** *(01)*
MFA on the root/owner, no daily use of root, short-lived credentials (SSO, `az login`, `gcloud auth`) instead of access keys, one account/resource group/project for the work, a budget with alerts before anything else, tags on everything, and a scripted teardown.

**Q2 🟢 Does a cloud budget stop spending?** *(01)*
No. AWS, Azure and GCP budgets send alerts (AWS budget actions and GCP's Pub/Sub plus a function can be wired to act, but that is extra work). Billing data also lags by hours. Snowflake resource monitors are the exception: they can suspend warehouses.

**Q3 🟡 What guard rails would you put in a data pipeline's infrastructure code?** *(01, 02)*
Budget, data expiry/lifecycle rules, per-query byte caps, job timeouts and max workers, schedules created disabled, storage with public access blocked, least-privilege roles, a teardown path with an audit, and secret scanning.

**Q4 🟡 How do you find resources a teardown missed?** *(01)*
Search by tag or name prefix per service (the scripts' `audit`), check every region you used, and look at the next day's cost by service and resource. The strongest teardown is deleting the whole resource group or project.

**Q5 🟡 Why are long-lived access keys a problem, and what do you use instead?** *(01)*
They leak (repos, laptops, logs) and work from anywhere until someone rotates them. Use SSO/Identity Center sessions, workload identity and managed identities, OIDC federation for CI, and short-lived tokens.

**Q6 🔴 A budget alert fires at 3 a.m. Walk through your response.** *(01, 07)*
Cost by service for the last day, then usage type/SKU, then the resource. Stop or scale down the resource that bills per hour. Check whether a schedule or loop is creating more. Then the postmortem: why the teardown or guard rails missed it, and add a check.

**Q7 🟡 What does least privilege look like for a Glue job?** *(02)*
Read on the raw and code prefixes, read/write on silver and rejects only, list on the bucket, logs on its own log group, and `PutMetricData` limited by a namespace condition. No `s3:*`, no `Resource: "*"` on writes.

## B. AWS (Q8–Q13)

**Q8 🟢 Glue or Athena for a transform?** *(02)*
Glue (Spark) for wide shuffles, complex logic, Python libraries or big data. Athena for SQL over modest data, where paying per TB scanned is cheaper than starting workers.

**Q9 🟡 How do you add new partitions to Athena tables without crawlers?** *(02)*
Partition projection (Athena computes partitions from table properties), or write partitions to the Glue catalog from the job. Crawlers cost DPU-hours and can guess schemas wrong.

**Q10 🟡 Why are your Athena gold tables Iceberg rather than Parquet CTAS?** *(02)*
CTAS fails if the target folder has files, so re-runs need cleanup. Iceberg supports DELETE/INSERT/MERGE, so a daily re-run is idempotent, and you also get snapshots and schema evolution.

**Q11 🟡 What does `.sync` mean in a Step Functions task?** *(02)*
The state waits for the job or query to finish and fails if it fails. Without it, Step Functions starts the job and moves on immediately.

**Q12 🔴 Why is Redshift Serverless sometimes expensive for small queries?** *(02, 07)*
It bills RPU-seconds with a 60-second minimum per query. A dashboard sending tiny queries every few minutes bills a minute each time. Use usage limits, cache results, or batch queries.

**Q13 🟡 What changed with Athena in late 2026?** *(02)*
AWS previewed a DuckDB-based Athena engine billed per DPU-hour (per millisecond) rather than per TB scanned. In preview, the bytes-scanned cutoff is not enforced, so you cap DPUs instead.

## C. Azure and Fabric (Q14–Q17)

**Q14 🟢 How does ADF reach ADLS without secrets?** *(03)*
A system-assigned managed identity with Storage Blob Data Contributor on the storage account, and `use_managed_identity` on the linked service.

**Q15 🟡 Why convert JSON to Parquet before loading a Fabric Warehouse?** *(03)*
Warehouse `COPY INTO` reads Parquet and CSV. Parquet is also typed, compressed and columnar. The alternative is a Lakehouse plus Spark.

**Q16 🟡 Name three T-SQL porting traps.** *(03)*
No QUALIFY (use a subquery), integer division (`DATEDIFF(...)/60` truncates), no `CREATE OR REPLACE TABLE`. Also, `DATEDIFF` counts boundaries crossed.

**Q17 🟡 ADF vs Fabric Data Factory?** *(03)*
The same engine. ADF is an Azure resource billed per activity run and DIU-hour. Fabric Data Factory runs on a Fabric capacity and consumes its capacity units. New features land in Fabric first.

## D. GCP (Q18–Q20)

**Q18 🟢 How do you control BigQuery on-demand cost?** *(04)*
Partition and cluster on filter columns, select only needed columns, set `maximum_bytes_billed`, dry-run first, use table expiration, and move to capacity pricing when spend is high and steady.

**Q19 🟡 Composer or Workflows?** *(04)*
Composer (managed Airflow) for many DAGs and Airflow's ecosystem; it bills every hour it exists. Workflows for a few ordered API calls; it bills per step and has a free tier.

**Q20 🟡 External table or native table in BigQuery?** *(04)*
External for raw data you read rarely, so no load and no duplicate storage. Native (or BigLake/Iceberg managed tables) for data you query often: faster, clustered, cached.

## E. Databricks and Snowflake (Q21–Q26)

**Q21 🟢 What do you get on Databricks Free Edition?** *(05)*
Serverless compute, one 2X-Small SQL warehouse, Unity Catalog, Lakeflow (one active pipeline per type), 5 concurrent job tasks, a daily fair-use quota, restricted internet, not for commercial use.

**Q22 🟡 Auto Loader or COPY INTO on Databricks?** *(05)*
Auto Loader (`read_files` in a streaming table) for continuous or large incremental file ingestion with schema evolution. COPY INTO for simple, occasional, idempotent loads.

**Q23 🟡 What are pipeline expectations?** *(05)*
Data-quality constraints on Lakeflow tables: warn (record), `DROP ROW`, or `FAIL UPDATE`. The counts appear in the event log and UI.

**Q24 🟡 How do you cap Snowflake spend?** *(06)*
Resource monitors with `SUSPEND`/`SUSPEND_IMMEDIATE` triggers, small warehouses, short auto-suspend, statement timeouts, and watching `WAREHOUSE_METERING_HISTORY`.

**Q25 🔴 Why can a 10-second dynamic table refresh cost $2,000 a month?** *(06)*
Each resume bills a 60-second minimum plus the auto-suspend idle time. With a 1-minute lag the warehouse never suspends: 24 credits a day. The work is irrelevant; the lag sets the cost.

**Q26 🟡 Is COPY INTO idempotent in Snowflake?** *(06)*
Yes, by default: the table's load history (64 days) skips files already loaded. `FORCE = TRUE` reloads them and duplicates rows.

## F. Cost and multi-cloud design (Q27–Q32)

**Q27 🟢 Estimate the cost of a small daily pipeline.** *(07)*
Name the unit prices and minimum billing units, compute per run, multiply by runs, add storage, and state your assumptions. For this lab: about $0.03 a run on AWS, dominated by Glue's 1-minute minimum.

**Q28 🟡 Why don't lab-sized estimates scale linearly?** *(07)*
At small sizes, minimums (1 minute, 10 MB, 60 seconds) dominate. At large sizes, scanning and compute dominate. Re-estimate at the real size.

**Q29 🟡 The bill doubled. How do you find out why?** *(07)*
Cost by service → usage type/SKU → resource/tag for the days it changed; match to deployments and schedule changes; check for new always-on resources.

**Q30 🔴 How would you prove a pipeline gives the same answer on two platforms?** *(09)*
One reference implementation and dataset; each platform's SQL transpiled or run against it; compare sorted outputs with a tolerance; include edge cases (duplicates, late data). Then a real run compared with the reference, and a reconciliation check in production.

**Q31 🔴 Your company runs on AWS, but one business unit is on Azure + Fabric. How do you keep metrics consistent?** *(09)*
One definition of each metric (semantic layer or shared SQL with tests), the same reference tests in both CIs, open table formats (Iceberg/Delta) to share data instead of copying it, and reconciliation reports that compare the two daily.

**Q32 🟡 What makes a lab project convincing in an interview?** *(08)*
Evidence (run history, matching results, the bill, the teardown), measured numbers, and an honest story about something that broke and the guard you added.

## Rapid fire

| Question | Answer |
|---|---|
| AWS new-account offer (2025+) | up to $200 credits + 6-month free plan |
| Azure free account | $200 for 30 days |
| GCP trial | $300 for 90 days |
| BigQuery free tier | 1 TiB queries + 10 GiB storage a month |
| Fabric trial | 60 days, F4 or F64 |
| Snowflake trial | 30 days |
| Glue minimum | 1 minute, 2 DPUs for Spark |
| Athena v3 price | $5 per TB scanned, 10 MB minimum |
| BigQuery on-demand | $6.25 per TiB |
| Redshift Serverless minimum | 60 s per query |
| Snowflake XS | 1 credit/hour, 60 s minimum per resume |
| Composer 3 | $0.06 per DCU-hour, bills while it exists |
| Workflows free tier | 5,000 internal steps a month |
| Only budget that stops compute | Snowflake resource monitor |
| Glue 5.1 Spark version | 3.5.6 |
| Databricks bundles' new name | Declarative Automation Bundles |

---

**Next:** [13: Practice Plan and Checklist](13-practice-plan-and-checklist.md)
