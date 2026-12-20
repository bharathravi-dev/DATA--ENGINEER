# 12: Mini Project: FoodRun Landing-to-Curated on AWS, with an Azure Copy

> Build the event-driven ingestion FoodRun runs every day: partner CSV drops land in S3, a Lambda handler validates and converts them to partitioned Parquet registered in the Glue catalog, bad rows go to quarantine, duplicate events change nothing, results are verified, permissions are least-privilege, and the curated data is copied to Azure for DR.

**Code:** [project/mini_project.py](project/mini_project.py), handler [project/functions/landing_handler.py](project/functions/landing_handler.py), policy [project/functions/landing_handler_policy.json](project/functions/landing_handler_policy.json) · **Run:** `./emulators.sh start && ./run_local.sh` · **Output:** [results/mini_project.txt](project/results/mini_project.txt), [results/tests.txt](project/results/tests.txt)

---

## 1. Architecture
```
partner SFTP/API ──► s3://foodrun-lake-dev/landing/orders/<city>/orders <date>.csv
                          │ S3 ObjectCreated event (at-least-once)
                          ▼
                Lambda: landing_handler (role: foodrun-landing-handler, least privilege)
                  ├── valid rows ─► curated/orders/order_date=<d>/city=<city>/<file>.parquet ─► Glue partition
                  └── invalid rows ─► quarantine/orders/<city>/<file>.jsonl
                          ▼
     Athena-style query through the Glue catalog ──► verified against Python
     curated/ ──copy──► Azure Blob container dr-curated (sha256 verified)
```

## 2. What it printed
| Step | Result |
|---|---|
| 1. Infrastructure | bucket with public access block, versioning, lifecycle (landing expires after 30 days, old versions after 7); Glue table; role trusted by `lambda.amazonaws.com` |
| 2. 15 files (3 days × 5 cities) | `4491 rows curated, 9 quarantined, 15 partitions registered`; example `order_id=abc errors=parse` |
| 3. Replay every event | `curated objects / partitions before (15, 15), after replay (15, 15) -> idempotent: True` |
| 4. Query and verify | `15 partitions, delivered revenue 3,224,000.02 vs Python 3,224,000.02, mismatched cells: 0` |
| 5. IAM | `5 needed actions allowed: True; 5 other actions denied: True` |
| 6. Azure copy | `15 objects copied S3 -> Azure Blob, sha256 identical: True` |

## 3. Design decisions to explain
- **Idempotency from deterministic keys**: the output key is derived from the input key (`orders 2026-03-01.parquet`), so a duplicate event overwrites instead of adding a second file; partition registration treats `AlreadyExists` as success. With versioning on, a replay does create a new *version* of each object; the lifecycle rule expires noncurrent versions.
- **URL-encoded keys**: S3 event notifications URL-encode keys (a space arrives as `+`). The handler calls `unquote_plus`; forgetting it is a classic "NoSuchKey" bug the mini project provokes on purpose with `orders 2026-03-01.csv`.
- **Quarantine instead of failing the file**: one bad row shouldn't block 299 good ones; quarantined rows keep the error and source key for replay after a fix.
- **Partitions registered by the writer**: no crawler run, no lag; Athena sees new data immediately.
- **Least privilege**: the handler can read only `landing/orders/*`, write only `curated/orders/*` and `quarantine/orders/*`, and create partitions only on `foodrun_curated.orders`.
- **Verification**: per-partition revenue vs an independent calculation, not just a total.

## 4. Tests ([project/tests/test_cloud.py](project/tests/test_cloud.py), 7 passed)
IAM evaluation cases (including case-insensitive actions), ADF expression evaluation, and the handler against moto's in-process mock: 2 good rows on 2 dates and 2 quarantined, replay registers no new partitions, output keys exactly as expected.

## 5. Make it yours
1. Get an AWS free-tier account and deploy for real: bucket, role, Lambda (zip with pyarrow as a layer), S3 event notification. Compare behaviour with the emulator.
2. Replace Parquet files + Glue partitions with an Iceberg table (Athena or Glue can write Iceberg) and remove partition registration.
3. Add an SQS queue between S3 and Lambda (S3 → SQS → Lambda) with a dead-letter queue. Why do many teams prefer this?
4. Rebuild the flow on Azure: Event Grid blob-created events → Azure Function with managed identity → ADLS Gen2.
5. Add a daily reconciliation: count rows in landing vs curated + quarantine per file, alert on differences.

## 6. Interview story
> "I built FoodRun's event-driven landing pipeline: S3 events trigger a Lambda that validates partner CSVs, writes partitioned Parquet, registers Glue partitions and quarantines bad rows with their errors. Because S3 delivers events at least once, outputs use deterministic keys and partition registration is idempotent; I proved that by replaying every event. Revenue per partition matched an independent calculation, the role has only the five actions it needs, and curated data is copied to Azure with checksum verification for DR."

---

**Next:** [13: Exercises](13-exercises.md)
