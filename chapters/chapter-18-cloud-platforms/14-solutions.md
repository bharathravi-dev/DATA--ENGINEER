# 14: Solutions

> Exercises 5, 9, 13 and 19 are checked by [project/solutions/solutions.py](project/solutions/solutions.py); output in [results/solutions.txt](project/results/solutions.txt) (run 2026-12-15). Real-cloud answers are ⚠️ NOT RUN.

## A. Mapping
**1.** AWS: AppFlow/DMS/Glue (or MWAA) → S3 → EMR or Databricks on AWS → Redshift → QuickSight; Secrets Manager; Kinesis/MSK. GCP: Data Fusion/Datastream/Composer → GCS → Dataproc or Databricks on GCP → BigQuery → Looker; Secret Manager; Pub/Sub.

**2.** (a) Real IAM enforcement for every service (moto doesn't enforce) → deploy to a sandbox account and test with the real role, plus IAM Policy Simulator. (b) Networking: private endpoints, DNS, security groups → a sandbox VPC/VNet built with Terraform (Chapter 19). (c) Performance, quotas and throttling (Kinesis shard limits, Lambda concurrency, ADLS throughput) → load test in the cloud with metrics. Also pricing, which only the bill shows.

## B. AWS
**3.** `s3://foodrun-clickstream/events/event_date=2026-03-01/event_hour=13/part-*.parquet` (date + hour; app version and user are too high-cardinality for partitions, use clustering/sort or Iceberg/Delta with Z-order/liquid clustering on `user_id`). Files of 256 MB–1 GB: Firehose buffering into hourly batches, then a compaction job (or Delta `OPTIMIZE`, Iceberg `rewrite_data_files`).

**4.**
```json
{"Rules": [
  {"ID": "raw", "Filter": {"Prefix": "raw/"}, "Status": "Enabled",
   "Transitions": [{"Days": 30, "StorageClass": "STANDARD_IA"}, {"Days": 180, "StorageClass": "DEEP_ARCHIVE"}],
   "Expiration": {"Days": 2557}},
  {"ID": "tmp", "Filter": {"Prefix": "tmp/"}, "Status": "Enabled", "Expiration": {"Days": 3}},
  {"ID": "noncurrent", "Filter": {"Prefix": ""}, "Status": "Enabled", "NoncurrentVersionExpiration": {"NoncurrentDays": 14},
   "AbortIncompleteMultipartUpload": {"DaysAfterInitiation": 7}}]}
```

**5.** Policy in `solutions.py`; all 8 checks `ok` (reads curated, writes gold, can't write curated, lists only its prefixes, updates but can't delete the table, uses the KMS key). Note `s3:DeleteObject` on `gold/city_revenue/*` is needed if the job overwrites partitions; without KMS permissions, reads of SSE-KMS objects fail.

**6.** (1) An explicit Deny in the bucket policy (non-TLS, not from the VPC endpoint, not from the org); (2) an SCP or permission boundary; (3) the object is SSE-KMS encrypted and the key policy doesn't allow the user; (4) the object is owned by another account (ACLs, pre-"bucket owner enforced") or in another account without a matching bucket policy; also Lake Formation-governed data or an S3 Access Point policy.

**7.** The table's partitions aren't registered in the Glue catalog (lab 04's "0 partitions"). Fixes: `MSCK REPAIR TABLE curated.orders` or `ALTER TABLE ... ADD PARTITION`; run a crawler or have the writer call `BatchCreatePartition`; configure partition projection; or use Iceberg. (Also check the location and the partition value format: `2026-03-15` vs `20260315`.)

**8.** (a) Glue job (serverless, quick, scheduled) or EMR Serverless. (b) EMR on EC2 with Spot task nodes (or EMR on EKS), long-running and cost-sensitive. (c) Athena (or Redshift for heavy BI concurrency). (d) Athena CTAS or a Glue job; CTAS is simplest if the SQL fits and the 5 TB scan cost (~USD 25) is acceptable.

**9.** `md5("Hyderabad")` is below 2¹²⁷, so **shardId-000000000000**; the emulator agrees.

**10.** A poison record makes every invocation fail; the event source mapping retries the same batch forever (Kinesis is ordered per shard, so it can't skip). Fix: return `batchItemFailures`, set `BisectBatchOnFunctionError`, `MaximumRetryAttempts` and `MaximumRecordAgeInSeconds`, and an on-failure destination; fix the code and replay from the destination. Also check throttling (reserved concurrency), timeouts and slow downstream writes; raise `ParallelizationFactor` for throughput.

## C. Azure
**11.** Spark commits output by renaming temporary directories; on a flat namespace a rename is a copy and delete per blob, slow and non-atomic. Lab 06: 200 part files took 400 operations; with HNS it's one atomic metadata operation. HNS also gives directory ACLs.

**12.** Create an Access Connector for Azure Databricks (managed identity); grant it *Storage Blob Data Contributor* on the storage account/container; in UC create a `STORAGE CREDENTIAL` using the connector, an `EXTERNAL LOCATION` on `abfss://...`, catalogs/schemas (managed location), then `GRANT READ FILES / CREATE EXTERNAL TABLE ON EXTERNAL LOCATION`, `GRANT USE CATALOG, USE SCHEMA, SELECT` to groups. Remove the key from the notebook and rotate it (or disable shared key access).

**13.** Add a Filter activity between Lookup and ForEach:
```json
{"name": "FilterTier1", "type": "Filter", "dependsOn": [{"activity": "LookupCities", "dependencyConditions": ["Succeeded"]}],
 "typeProperties": {"items": {"value": "@activity('LookupCities').output.value", "type": "Expression"},
                    "condition": {"value": "@equals(item().tier, 1)", "type": "Expression"}}}
```
and point ForEach `items` at `@activity('FilterTier1').output.value`. `solutions.py` evaluates the condition per item: `['Pune', 'Chennai']`. To run it end to end, add a `Filter` branch to `adf_runner.run_activity` (store `{"value": kept}` as its output) and `equals` to `evaluate`.

**14.**
```json
{"name": "tr_tumbling_daily", "properties": {"type": "TumblingWindowTrigger",
 "typeProperties": {"frequency": "Hour", "interval": 24, "startTime": "2026-01-01T00:00:00Z", "maxConcurrency": 4,
                    "retryPolicy": {"count": 2, "intervalInSeconds": 300}},
 "pipeline": {"pipelineReference": {"referenceName": "pl_copy_city_orders"},
              "parameters": {"runDate": "@formatDateTime(trigger().outputs.windowStartTime, 'yyyy-MM-dd')"}}}}
```
Starting in the past creates one run per missed window (backfill), up to `maxConcurrency` at a time.

**15.** Contributor is a control-plane role: it manages the account but grants no data-plane access with Entra auth. Assign *Storage Blob Data Reader/Contributor*. (With key auth it would work, because Contributor can list keys; another reason to disable shared key access.)

**16.** `bootstrap.servers=<namespace>.servicebus.windows.net:9093`, `security.protocol=SASL_SSL`, `sasl.mechanism=OAUTHBEARER`, and an `oauth_cb` that returns a token from `DefaultAzureCredential().get_token("https://<namespace>.servicebus.windows.net/.default")`. Role: *Azure Event Hubs Data Sender* (consumers: *Data Receiver*) on the event hub or namespace.

## D. GCP and common
**17.** Pub/Sub topic + a push or pull subscription to Cloud Run functions (or Dataflow). Pub/Sub has no shards: it scales automatically; per-key order uses **ordering keys** (like partition keys) on an ordered subscription. Dead-letter topics replace on-failure destinations.

**18.** S3: a gateway endpoint on the private subnets' route tables, bucket policy allowing that `aws:SourceVpce`, KMS reachable (interface endpoint or NAT). Azure: private endpoint for `dfs` **and** `blob`, private DNS zones linked to the VNet, NSG rules, storage firewall exceptions for trusted services if needed. Both: DNS resolution from the cluster (`nslookup` the storage hostname should give a private IP), routes, and outbound access for package repositories.

**19.** USD 810 (workers) + USD 72 (driver) = **USD 882/month**. Real savings are lower when Spot capacity is reclaimed (tasks recomputed, longer runtime, fallback to on-demand), when spot prices rise for popular instance types, and because the platform fee isn't discounted.

**20.** `team`, `project`/`product`, `environment`, `cost-center`, `owner` (plus `data-classification`). Enforce with AWS Organizations tag policies + SCP denying untagged creates, Azure Policy (deny or append/inherit tags), GCP organization policies/labels in Terraform modules; Databricks cluster policies with required custom tags.

## E. Design
**21.** Example on Azure: Postgres → Debezium on AKS (or ADF incremental copy) → Event Hubs (Kafka) → Databricks Structured Streaming → ADLS Gen2 bronze/silver/gold (Delta, UC); clickstream → Event Hubs → Databricks; partner files → ADLS landing via SFTP → Auto Loader; Salesforce → ADF; dbt or Databricks SQL for marts; Power BI (Fabric Direct Lake or Databricks SQL); Databricks Workflows + ADF orchestration; UC + Purview governance; private endpoints, VNet-injected workspaces, managed identities, Key Vault; job clusters with Spot, auto-termination, lifecycle rules, budgets; geo-redundant storage + Delta deep clones to a paired region for DR. Draw it with the components above and justify each.

**22.** Options: (a) share in place: Delta Sharing / Snowflake data sharing / BigQuery Omni or Analytics Hub, no copies, consumer pays compute; (b) replicate the needed datasets nightly (AzCopy from S3, Storage Transfer Service, ADF) with egress costs; (c) query federation for low volumes. Security: dedicated identities, private connectivity (VPN/Interconnect), only curated datasets, audit. Estimate egress (GB/day × price) and choose sharing for large tables. End state: consolidate on one cloud's platform, migrate pipelines, keep sharing only for partners.

---

**Next:** [15: Interview Questions](15-interview-questions.md)
