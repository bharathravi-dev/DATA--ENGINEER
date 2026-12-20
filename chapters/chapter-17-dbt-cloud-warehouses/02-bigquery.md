# 02: BigQuery

> BigQuery is serverless: no clusters to size. You pay for bytes scanned (on-demand) or for slot capacity (editions). Partitioning and clustering decide how many bytes you scan, so table design is cost design.

## What you'll learn
- Architecture: Dremel execution, slots, Colossus storage
- On-demand vs capacity pricing, with worked numbers
- Partitioning (time, ingestion time, integer range) and clustering
- Cost guards: dry runs, `maximum_bytes_billed`, required partition filters
- Other features: materialized views, BI Engine, external and BigLake tables

**Lab:** [project/labs/lab_02_warehouse_cost_models.py](project/labs/lab_02_warehouse_cost_models.py) · output [results/labs/lab_02_warehouse_cost_models.txt](project/results/labs/lab_02_warehouse_cost_models.txt)

⚠️ NOT RUN: no Google Cloud project in this setup. Prices are list-price assumptions marked ⚠️ VERIFY.

---

## 1. Architecture in one paragraph
Storage (Colossus, columnar Capacitor format) and compute (Dremel) are separate, connected by Google's network. A query is split into stages; each stage runs on **slots** (a slot is a unit of CPU + memory + network). BigQuery decides how many slots a query gets; you never size a cluster. Data shuffles between stages through an in-memory shuffle tier, so huge joins and aggregations work without tuning partitions as in Spark (Chapter 11).

## 2. Two ways to pay for compute
| Model | You pay for | Good for |
|---|---|---|
| **On-demand** | Bytes read by each query (after pruning), about USD 6.25 per TiB ⚠️ VERIFY; first 1 TiB per month free | Spiky, small or unpredictable workloads |
| **Editions** (Standard / Enterprise / Enterprise Plus) | Slot-hours, with a baseline and autoscaling up to a max | Steady heavy workloads, predictable bills |

Lab 02 runs one FoodRun workload (2 TiB fact table, 4,000 dashboard queries a day) through both:
```
dashboards scan the whole table (no partition filter)                USD 1,500,004 / month
partitioned by order_date, dashboards read the last 7 of ~700 days   USD    15,004 / month
... and clustered by city, dashboards filter one of 8 cities         USD     1,879 / month
100 slots baseline, 24 h                                             USD     4,320 / month
```
The first line is not a typo: on-demand pricing punishes full scans. In real life the result cache and BI Engine reduce it, but one unpartitioned table behind a busy dashboard is a classic bill shock.

Storage is billed separately (active vs long-term, logical vs physical/compressed bytes); it is usually the small line.

## 3. Partitioning and clustering
```sql
CREATE TABLE foodrun.fct_orders (
  order_id INT64, order_ts TIMESTAMP, restaurant_city STRING, payment_method STRING, amount_rupees NUMERIC
)
PARTITION BY DATE(order_ts)                     -- or: _PARTITIONTIME (ingestion time), RANGE_BUCKET(customer_id, ...)
CLUSTER BY restaurant_city, payment_method      -- up to 4 columns, order matters
OPTIONS (require_partition_filter = TRUE, partition_expiration_days = 730);
```
- **Partitioning** physically separates data (daily partitions are the norm; hourly/monthly/yearly also exist; a table has a partition limit around 10,000 ⚠️ VERIFY). The bytes estimate before the query runs already reflects partition pruning.
- **Clustering** sorts data inside partitions into blocks; filters on clustered columns skip blocks. The estimate is an upper bound; the bill reflects the actual (smaller) bytes. BigQuery re-clusters automatically and for free.
- Partition on the column almost every query filters by (usually a date). Cluster on the next most common filters or join keys. Avoid partitioning small tables (under ~1 GB per partition, cluster only).
- `require_partition_filter` makes a query without a partition filter fail instead of costing money.

## 4. Cost guards
```bash
bq query --dry_run --use_legacy_sql=false 'SELECT sum(amount_rupees) FROM foodrun.fct_orders WHERE DATE(order_ts) = "2026-03-15"'
# Query successfully validated. Assuming the tables are not modified, running this query will process N bytes.
bq query --maximum_bytes_billed=10000000000 --use_legacy_sql=false '...'     # fail instead of scanning more than 10 GB
```
- Custom quotas per project or user (bytes per day), budgets and alerts in Cloud Billing.
- `INFORMATION_SCHEMA.JOBS` shows bytes billed per query and user: find the expensive queries first.
- Select only needed columns: columnar storage bills per column read. `SELECT * ... LIMIT 10` still scans every column of every partition read.

## 5. Other features to know
- **Materialized views**: incrementally maintained aggregates; the optimizer rewrites matching queries to use them.
- **BI Engine**: in-memory acceleration for dashboards (Looker, Looker Studio).
- **External and BigLake tables**: query Parquet/Iceberg/Delta on GCS (or S3/ADLS via Omni) without loading; BigLake adds fine-grained security.
- **Streaming**: the Storage Write API (exactly-once with committed streams) for row-level ingestion; Pub/Sub BigQuery subscriptions for no-code streaming.
- **Time travel**: `FOR SYSTEM_TIME AS OF` up to 7 days; table **snapshots** and **clones** for longer or cheaper copies.
- **BigQuery ML** and remote functions: SQL-callable models (Chapter 21).

## 6. Snowflake vs BigQuery in one table
| | Snowflake | BigQuery |
|---|---|---|
| Compute | Virtual warehouses you size | Serverless slots |
| Price | Credits while warehouses run | Bytes scanned, or slot capacity |
| Pruning | Micro-partitions (automatic), optional clustering key | Explicit partitioning + clustering |
| Main cost risk | Idle or oversized warehouses | Full scans on big tables |
| Clouds | AWS, Azure, GCP | GCP (Omni for others) |

## 7. Interview answer
> "BigQuery is serverless: queries run on slots and I don't size clusters. On-demand bills bytes scanned, so I partition by date, cluster by the common filters, require partition filters and set maximum_bytes_billed; for steady heavy use, editions with reserved and autoscaled slots give a predictable bill. I check cost with dry runs and INFORMATION_SCHEMA.JOBS."

---

**Next:** [03: Redshift, Synapse and Microsoft Fabric (overview)](03-redshift-synapse-fabric.md)
