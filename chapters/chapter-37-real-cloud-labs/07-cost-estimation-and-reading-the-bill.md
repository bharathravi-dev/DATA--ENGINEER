# 07: Cost: Estimating Before You Build and Reading the Bill After

> The lab itself costs cents. What costs real money is **something that bills by the hour that you forgot about**. This lesson puts numbers on both, then shows where to find the line item when a bill surprises you.

## 1. Every price has a source

[tools/prices.yaml](project/tools/prices.yaml) holds every unit price the estimator uses, with its source URL and a `verified` flag:

```yaml
glue_dpu_hour:     {value: 0.44, verified: true,  source: "https://aws.amazon.com/glue/pricing", note: "per second, 1 min minimum, Spark >= 2 DPU"}
athena_per_tb:     {value: 5.0,  verified: true,  source: "https://aws.amazon.com/athena/pricing/", note: "engine v3, 10 MB minimum per query"}
bq_per_tib:        {value: 6.25, verified: true,  source: "https://cloud.google.com/bigquery/pricing", note: "first 1 TiB a month free"}
redshift_rpu_hour: {value: 0.375, verified: false, ...}
```

`verified: true` means it was read from the provider's page on 2026-12-16. `false` means it is a typical value that was **not** checked (some pricing pages only show prices through a calculator). Always say which kind of number you are quoting. "About $0.03, from Glue's $0.44 per DPU-hour and a one-minute minimum" is a strong answer. "It's cheap" is not.

## 2. The lab estimate

```bash
python tools/cost_estimator.py --runs 20
```

```text
| Platform | Per run | Month (runs + storage) | Biggest part |
|---|---:|---:|---|
| AWS | $0.0296 | $0.59 | Glue (2 DPU Flex) |
| GCP | $0.0000 | $0.00 | BigQuery queries |
| Azure + Fabric trial | $0.0757 | $1.51 | ADF copy (DIU) |
| Databricks Free Edition | $0.0000 | $0.00 | serverless (free, fair-use quota) |
| Snowflake trial | $0.1500 | $3.00 | XS warehouse |
```

Notice that the biggest part is never "data size". At 14 MB, every cost comes from **minimum billing units**:

| Minimum | Where | Effect here |
|---|---|---|
| 1 minute per Glue job, 2 DPUs | AWS Glue | a 20-second job bills 2 DPU-minutes |
| 10 MB per Athena query | Athena v3 | a `DELETE` that touches nothing still bills 10 MB (a fraction of a cent) |
| 1 minute per Copy activity (rounded up) | ADF | 8 folders × 2 DIU × 1 min |
| 60 s per warehouse resume, plus auto-suspend idle | Snowflake | a 10-second refresh bills about 2 minutes |
| 60 s per query | Redshift Serverless | a 100 ms query bills a minute of RPUs |

At 50 GB (`--raw-mb 50000`) the picture changes: Athena and BigQuery scanning become the biggest costs (about $13–15 a month for 20 runs in this model). This simple model keeps Glue at 3 minutes regardless of size; a real job would run longer. **Lab-sized estimates do not scale linearly.** Minimums dominate small data, and scan or compute dominates big data.

## 3. The cost of forgetting

```text
| Platform | Left running | USD / 30 days |
|---|---|---:|
| Snowflake | Dynamic table with TARGET_LAG = '1 minute' (warehouse never suspends) | $2,160.00 |
| Azure | Azure Databricks all-purpose cluster with no auto-termination (ASSUMED rate) | $540.00 |
| GCP | Cloud Composer 3 small environment (ASSUMED idle DCUs) | $259.20 |
| Azure | Paid Fabric F2 capacity never paused | $259.20 |
| AWS | Redshift Serverless hit by a dashboard every 5 min (60 s minimum each, 4 RPU) | $216.00 |
| Snowflake | Dynamic table with TARGET_LAG = '1 hour' (60 s minimum + 60 s auto-suspend per refresh) | $72.00 |
| AWS | NAT gateway left in a lab VPC (before data transfer) | $32.40 |
| AWS | Redshift Serverless with the 4 RPU base, idle | $0.00 |
| Databricks Free | anything | $0.00 |
```

The worst row costs more than **700 times** the most expensive lab month. Rows marked ASSUMED use an unverified rate or size, so treat them as an order of magnitude. The point does not depend on the exact numbers: **the risk is in things that bill per hour of existence, not per unit of work.** Redshift Serverless idle is $0 because it bills only while queries run. That is exactly why a chatty dashboard on it is expensive: each tiny query bills a full minute.

How this lab avoids each one:
- No VPC, so no NAT gateway.
- No Composer: Workflows bills per step.
- No paid Fabric capacity: the trial. If you buy F2 later, **pause** it when not in use (a paused capacity does not bill compute).
- No Azure Databricks cluster: Free Edition. If you use one, set auto-termination.
- Redshift is off by default, with a daily usage limit that deactivates it.
- Snowflake silver uses `TARGET_LAG = '1 day'`, and the checker fails minute-level lags.

## 4. Reading the bill the next day

Billing data lags. Check the morning after each session.

| Platform | Where | Filter by |
|---|---|---|
| AWS | Billing and Cost Management → Cost Explorer, daily, group by Service | tag `project = foodrun-lab` (activate it as a cost allocation tag first; it only applies from activation on) |
| Azure | Cost Management → Cost analysis, scope = `rg-foodrun-lab` | resource group, or tag `project` |
| GCP | Billing → Reports, group by SKU | project `foodrun-lab-<you>`, label `project` |
| Databricks Free | nothing to read | — |
| Snowflake | `SNOWFLAKE.ACCOUNT_USAGE.WAREHOUSE_METERING_HISTORY` and Admin → Cost Management | warehouse `FOODRUN_XS` |

When a number surprises you, go down one level at a time: service → usage type/SKU → resource. "Glue → `APS3-ETL-Flex-DPU-Hour` → job foodrun-silver" tells you exactly what ran. Cost Explorer can also show usage quantity (DPU-hours), which you can compare with the estimate.

## 5. A five-line FinOps routine for any data platform

1. Estimate before you build, from unit prices with sources.
2. Tag everything with owner, project and environment.
3. Put caps in the code: byte limits, timeouts, max workers, usage limits, resource monitors.
4. Schedules off until needed; idle resources suspend or terminate.
5. Look at cost by service and tag every week, and after every change that adds a schedule.

That is Chapter 26's FinOps lesson made concrete.

## Interview angle
- "Estimate the monthly cost of this pipeline." Name the unit prices and minimums, compute per run, multiply by runs, add storage, and state which numbers you assumed.
- "The cloud bill doubled last month. How do you find out why?" Cost by service, then by SKU/usage type, then by tag/resource, for the days it changed; match it to deploys and schedule changes; check for new always-on resources.
- "Why can a small query be expensive?" Minimum billing units (60 s, 10 MB, 1 minute) and warehouses that stay awake.

## Practice
1. Change `composer3_small_idle_dcu` in `prices.yaml` after checking the Composer pricing page for the real size of a small environment. Re-run. How far off was the assumption?
2. Add Glue job minutes as a function of data size to `aws_run` (say 1 minute per 5 GB, minimum 1). Re-run at 50 GB.
3. Find one line item on a real bill (any account you have) and trace it to the resource that caused it.

---

**Next:** [08: Proving It: Portfolio Evidence and Interview Stories](08-proving-it-portfolio-and-interview-stories.md)
