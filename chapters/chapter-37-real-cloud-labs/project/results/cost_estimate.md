# FoodRun lab cost estimate (20 runs a month, 14 MB raw)

Unit prices: tools/prices.yaml (retrieved 2026-12-16). Rows that use an unverified price are estimates.

| Platform | Per run | Month (runs + storage) | Biggest part |
|---|---:|---:|---|
| AWS | $0.0296 | $0.59 | Glue (2 DPU Flex) |
| GCP | $0.0000 | $0.00 | BigQuery queries |
| Azure + Fabric trial | $0.0757 | $1.51 | ADF copy (DIU) |
| Databricks Free Edition | $0.0000 | $0.00 | serverless (free, fair-use quota) |
| Snowflake trial | $0.1500 | $3.00 | XS warehouse |

## What it costs to forget something (30 days)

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
