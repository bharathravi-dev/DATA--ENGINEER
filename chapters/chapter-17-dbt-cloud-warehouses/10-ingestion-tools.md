# 10: Ingestion Tools: Fivetran, Airbyte, AWS Glue, Azure Data Factory

> In the modern data stack, the E and L of ELT are usually bought, not built: a managed connector copies SaaS apps and databases into the warehouse's raw schema, and dbt takes over from there. Know how these tools work, their sync modes and blind spots, and when to build your own.

## What you'll learn
- What a connector does: discover schema, sync incrementally, keep state
- Sync modes and their failure cases (hard deletes, missing updated_at, late commits)
- Fivetran, Airbyte, AWS Glue (and DMS/AppFlow), Azure Data Factory, GCP options
- Choosing: build vs buy, cost models

**Lab:** [project/labs/lab_10_ingestion_connector.py](project/labs/lab_10_ingestion_connector.py) · output [results/labs/lab_10_ingestion_connector.txt](project/results/labs/lab_10_ingestion_connector.txt)

---

## 1. What a connector does
1. **Discover** the source schema (tables, columns, types, primary keys).
2. **Sync**: read rows, write them to the destination's raw schema, often adding metadata columns (Fivetran `_fivetran_synced`, `_fivetran_deleted`; Airbyte `_airbyte_extracted_at`, `_airbyte_raw_id`).
3. **Save state** (a cursor or log position) **after** the write succeeds, so the next sync resumes there.
4. Handle **schema drift**: new columns added automatically, type changes widened, removed columns kept.

The lab builds a tiny connector from a SQLite "app DB" to DuckDB with a JSON state file:
```
first sync:  rows read: 5     state: {"orders": {"cursor": "2026-03-01 10:05:00"}}
order 2 delivered, order 6 created:  rows read: 2 (only the 2 changed rows, thanks to the cursor)
```

## 2. Sync modes
| Mode | How | Destination | Watch out |
|---|---|---|---|
| Full refresh, overwrite | read everything, replace | current copy | expensive for big tables; fine for small ones |
| Full refresh, append | read everything, append | a snapshot per sync | storage grows |
| Incremental append | rows where cursor > saved cursor | every version, duplicates | dedupe in dbt |
| Incremental dedup (upsert) | incremental + merge on primary key | current copy (+ history table) | needs a reliable PK |
| Log-based CDC | read the WAL/binlog/redo log (Chapter 14) | inserts, updates **and deletes** | needs DB permissions and log retention |

### The blind spots of cursor-based sync (lab output)
```
blind spot 1: a HARD DELETE in the source          rows read: 0   order 3 still in the warehouse
blind spot 2: an update that does NOT bump updated_at   warehouse amount for order 4: 400 | source: 9999
blind spot 3: late commit with an OLDER updated_at  rows read: 0 -> order 7 is missed forever
a full refresh repairs all three, at the cost of re-reading everything
```
Fixes: log-based CDC (sees deletes and every change), soft deletes in the app, a lookback window on the cursor with PK dedup, and periodic full re-syncs (Fivetran calls them "re-syncs"; Airbyte "refreshes"). Ask these questions about any source before trusting an incremental sync.

## 3. The tools
| Tool | Model | Strengths | Watch out |
|---|---|---|---|
| **Fivetran** | Fully managed SaaS | 700+ connectors ⚠️ VERIFY, log-based CDC for major DBs (HVR), schema drift handled, almost no maintenance | priced on **monthly active rows** (MAR) ⚠️ VERIFY: high-churn tables get expensive; limited control over transformation |
| **Airbyte** | Open source (self-host on Kubernetes/Docker) or Airbyte Cloud | many community connectors, Connector Builder / CDK to build your own, no per-row cost when self-hosted | you run and upgrade it; connector quality varies |
| **AWS Glue** | Serverless Spark ETL + Data Catalog + crawlers | native to S3/Iceberg/Redshift, pay per DPU-hour | it's Spark code you write (Ch 12), not point-and-click connectors |
| **AWS DMS** | Managed database replication | full load + CDC from Oracle/SQL Server/Postgres/MySQL into S3/Redshift/Kinesis | replication instance sizing, LOB handling |
| **AWS AppFlow** | SaaS → AWS | Salesforce, SAP, Slack into S3/Redshift | limited sources |
| **Azure Data Factory** (and Fabric Data Factory) | Managed pipelines: Copy activity, mapping data flows, 90+ connectors ⚠️ VERIFY | integration runtimes reach on-prem sources; orchestrates Databricks/Synapse | JSON-defined pipelines; CI/CD via ARM/Bicep templates |
| **GCP Datastream / Data Transfer Service** | CDC into BigQuery / scheduled SaaS loads | serverless, native | GCP-only destinations |
| **Others** | Stitch, Hevo, Matillion, Meltano (Singer taps), dlt (Python library) | | |

## 4. Choosing
- **Buy** (Fivetran/Airbyte Cloud/ADF) for standard sources (Salesforce, Stripe, HubSpot, Postgres): connector maintenance (API changes, rate limits, pagination, schema drift) is the hidden cost of building.
- **Build** (Spark, Kafka Connect, dlt, Python) when no connector exists, volume makes per-row pricing too expensive, latency must be seconds (streaming CDC, Chapters 13–14), or data must not leave your network.
- **Cloud-native** (Glue, DMS, ADF, Datastream) when you're committed to one cloud and the sources are its databases.
- Whatever you pick: land data **raw and untouched** (append or dedup, with sync metadata), version nothing by hand, and do all business logic in dbt where it is tested and reviewed. Monitor freshness (lesson 06) because connectors fail silently (expired OAuth tokens, schema changes, quota limits).
- For FoodRun: Debezium CDC → Kafka for orders (high volume, needs deletes, Ch 14); Fivetran for Salesforce and Zendesk; a custom Python + dlt job for a partner API with no connector.

## 5. Interview answer
> "Ingestion tools discover the source schema, sync incrementally with a saved cursor or log position, and handle schema drift, landing raw tables that dbt then transforms. Cursor-based syncs miss hard deletes, updates that don't touch updated_at, and late commits, so for important databases I prefer log-based CDC plus periodic re-syncs. I buy connectors for standard SaaS sources (Fivetran, Airbyte, ADF) and build only when there's no connector, the per-row price is too high, or latency must be seconds. Either way I monitor freshness."

---

**Next:** [11: Mini Project: FoodRun's dbt Warehouse, Verified](11-mini-project-foodrun-warehouse.md)
