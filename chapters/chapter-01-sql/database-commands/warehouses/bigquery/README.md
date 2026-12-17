# Google BigQuery — Architecture, Configuration & Efficiency Guide

> Commands reference: [../bigquery.md](../bigquery.md) · Practice data: [../../../sample-data/bigquery.sql](../../../sample-data/bigquery.sql)
> Versions covered: BigQuery is a fully managed, continuously released service. There are no version numbers, so this guide follows the state of the service and its release notes up to the date below. Features still in Preview are marked *(Preview)*.
> Editions / services: on-demand compute (billed per TiB scanned); capacity compute with **BigQuery editions** (Standard, Enterprise, Enterprise Plus), using reservations, baseline + autoscaling slots and optional 1- or 3-year commitments; logical or physical storage billing; BigLake / BigQuery Omni for data outside native storage. Legacy flat-rate and flex slots were retired in 2023 and are mentioned only for history.
> Last verified: 2026-12-17 (written against the structure and terminology of cloud.google.com/bigquery/docs: quotas and limits, editions, reservations, storage, time travel, materialized views, BI Engine, Storage Write API, INFORMATION_SCHEMA. A live re-check of every number was not possible in this pass, so any value that changes often or that we could not re-confirm is marked ⚠️ VERIFY. Check those against the linked page before you rely on them.)

**How to read this guide.** The command file ([../bigquery.md](../bigquery.md)) shows *how to type things*: `bq` commands, GoogleSQL syntax, DDL, MERGE, time travel, `LOAD DATA`. This guide explains *how BigQuery works and how to make it cheap and fast*. Every feature carries one label:
`Native` (works in any project, on-demand or any edition) · `Native (paid edition / license)` (needs a capacity reservation of a particular edition, usually Enterprise or Enterprise Plus) · `Managed-service only` (BigQuery is managed-only, so this label is used for things that exist *only* as Google-run control-plane features, such as the slot recommender or the admin resource charts) · `External tool (OSS)` · `External tool (commercial)`.
"Default" always means the documented out-of-the-box value. "Starting point" is a rule of thumb to begin testing from, never a promise of the best value.

**Where settings live in BigQuery.** There is no server, no config file and no restart. Settings live at six layers, and the most specific layer wins:

| Layer | Examples | How you change it | Change scope |
|---|---|---|---|
| Organization / project | default time zone, default query timeout, default KMS key, query queue timeouts | `ALTER ORGANIZATION SET OPTIONS` / `ALTER PROJECT SET OPTIONS` | dynamic (applies to new jobs) |
| Reservation (capacity) | baseline slots, autoscale max, edition, idle-slot sharing, target concurrency | `bq mk/update --reservation`, `CREATE/ALTER RESERVATION`, Terraform | dynamic (seconds to minutes) |
| Dataset | location (fixed at creation), default table/partition expiration, time-travel window, storage billing model, default KMS key, collation | `bq mk/update`, `ALTER SCHEMA SET OPTIONS` | dynamic; location is **not changeable** |
| Table / view | partitioning and clustering spec, expiration, `require_partition_filter`, MV refresh options, change history | DDL `CREATE/ALTER TABLE`, `bq update` | dynamic; partitioning spec is fixed at creation (clustering can be changed) |
| Job / query | `maximum_bytes_billed`, `use_query_cache`, `job_timeout_ms`, priority (interactive / batch), labels, dry run | `bq query` flags, API job config, `SET @@...` system variables | per job |
| Session | session-level temp tables, `@@dataset_id`, `@@query_label` | `bq query --create_session`, `SET` | session-level |

---

## ⚡ Efficiency at a Glance

The question this guide answers: *how do I make BigQuery do the most work while scanning the fewest bytes and holding the fewest slots, with nothing sitting idle or over-provisioned?* In BigQuery the bill is **bytes scanned (on-demand) or slot-hours (editions), plus storage**. Every lever below cuts one of those. They are listed roughly in order of impact.

| Lever | What it saves | Type (Native/Paid/Managed/External) | Where configured | Section |
|---|---|---|---|---|
| Partition big tables on the filter column and set `require_partition_filter = TRUE` | Bytes scanned (often 90%+), slot time | Native | `CREATE TABLE ... PARTITION BY`, table options | F, H |
| Cluster on the next 1–4 filter/join columns | Bytes scanned (block pruning), shuffle | Native | `CLUSTER BY` | F |
| Select only the needed columns (never `SELECT *` on wide tables); use table preview, not `LIMIT`, to look at data | Bytes scanned, because storage is columnar and `LIMIT` does not reduce bytes billed | Native | Query text | F, H |
| Pick the right compute model: on-demand for spiky/small, editions reservation for steady/large | Compute bill | Native / Native (paid edition / license) | Reservations admin project | C, H |
| Baseline 0 + autoscaling with a sensible `autoscale_max_slots` | Idle reserved slots | Native (paid edition / license) | `bq mk --reservation` | C, H |
| `maximum_bytes_billed` per query + custom daily quota per user/project | Runaway on-demand cost | Native | Job config, Cloud Quotas | C, H |
| Dry run before running big ad-hoc queries | Surprise scans | Native | `bq query --dry_run` | B, H |
| Physical (compressed) storage billing for well-compressing datasets | Storage bill (often a large cut; time-travel bytes are billed under this model) | Native | `ALTER SCHEMA SET OPTIONS(storage_billing_model='PHYSICAL')` | E, H |
| Table and partition expiration; shorter time-travel window on scratch data | Stale storage | Native | Dataset/table options | H, K |
| Long-term storage (automatic lower rate after 90 days unmodified) | Storage bill, with no action needed, as long as you do not rewrite old partitions | Native | Automatic | H |
| Materialized views (incremental refresh, automatic query rewrite) | Repeated aggregation scans and slots | Native | `CREATE MATERIALIZED VIEW` | E |
| Query result cache (24 h, free) and BI Engine for dashboards | Repeated dashboard scans and latency | Native (cache) / Native (paid capacity) (BI Engine) | Default on / BI Engine reservation | E |
| Batch loads (free ingestion) and the Storage Write API instead of legacy streaming | Ingestion cost | Native | `bq load`, `LOAD DATA`, Write API client | F, H |
| Short query optimized mode (optional job creation) | Latency and per-job overhead for small queries | Native | `jobCreationMode = JOB_CREATION_OPTIONAL` | D, F |
| `INFORMATION_SCHEMA.JOBS` cost review + slot recommender | Finds the top 20 expensive queries and over-sized reservations | Native / Managed-service only | SQL, Cloud console | J, H |
| Search indexes for needle-in-haystack lookups on logs and text | Bytes scanned for point lookups | Native | `CREATE SEARCH INDEX` | F |

---

## Table of Contents

- [⚡ Efficiency at a Glance](#-efficiency-at-a-glance)
- [A. Architecture](#a-architecture)
- [B. Installation & Environment Configuration](#b-installation--environment-configuration)
- [C. Configuration Reference](#c-configuration-reference)
- [D. Connection Management & Pooling](#d-connection-management--pooling)
- [E. Caching & Resource Optimization](#e-caching--resource-optimization)
- [F. Performance Tuning](#f-performance-tuning)
- [G. Scalability & High Availability](#g-scalability--high-availability)
- [H. Resource Utilization & Cost Optimization](#h-resource-utilization--cost-optimization)
- [I. Security & Access Management](#i-security--access-management)
- [J. Monitoring & Observability](#j-monitoring--observability)
- [K. Maintenance & Administration](#k-maintenance--administration)
- [L. Extensions, Plugins & Ecosystem](#l-extensions-plugins--ecosystem)
- [M. Workload Profiles (Production-Ready Configurations)](#m-workload-profiles-production-ready-configurations)
- [N. Troubleshooting & Anti-Patterns](#n-troubleshooting--anti-patterns)
- [O. Quick Reference & Checklists](#o-quick-reference--checklists)
- [Sources](#sources)

---

## A. Architecture

### A.1 The one-paragraph version

BigQuery is a **serverless, columnar, massively parallel data warehouse**. You never see a server. Data sits in Google's distributed file system (**Colossus**) in a columnar format (**Capacitor**). Queries run on a shared pool of compute workers (**Dremel**), measured in **slots**, which are units of virtual CPU, memory and network. The two halves talk over Google's petabit network (**Jupiter**). Intermediate results move between query stages through a separate in-memory **shuffle** tier. Because storage and compute are separate, you pay for them separately, scale them separately, and an idle warehouse costs only storage.

### A.2 Big-picture diagram

```mermaid
flowchart LR
  subgraph Clients
    A1[bq CLI / Console / BigQuery Studio]
    A2[Client libraries<br/>Python, Java, Go, Node]
    A3[JDBC / ODBC drivers]
    A4[Looker / BI tools]
  end
  subgraph ControlPlane[Control plane - REST / gRPC APIs]
    B1[Jobs API<br/>query, load, copy, extract]
    B2[Reservations API<br/>editions, slots, assignments]
    B3[IAM, policy tags, audit logs]
  end
  subgraph Compute[Dremel compute]
    C1[Query planner + optimizer<br/>history-based optimizations]
    C2[Slots: workers running stages]
    C3[In-memory shuffle tier]
    C4[BI Engine<br/>in-memory accelerator]
  end
  subgraph Storage[Storage]
    D1[Colossus: Capacitor columnar files<br/>managed tables]
    D2[Storage Write API / Read API]
    D3[BigLake / external:<br/>Cloud Storage, Iceberg, Omni on AWS/Azure]
  end
  A1 & A2 & A3 & A4 --> B1
  B1 --> C1 --> C2
  C2 <--> C3
  C2 <-->|Jupiter network| D1
  C2 <--> D3
  D2 <--> D1
  C4 --> C2
  B2 -.assigns capacity.-> C2
```

### A.3 Components

| Component | What it does | Why it matters for efficiency |
|---|---|---|
| **Colossus** | Google's distributed file system. Stores table data, replicated across zones in the region. | Storage is cheap and separate from compute, so you can keep history without paying for idle CPUs. |
| **Capacitor** | Columnar, compressed file format. Each column is stored and read separately. | You are billed for the columns you read. `SELECT *` reads every column. |
| **Dremel** | The query engine. It turns SQL into a tree of stages, and each stage runs on many slots in parallel. | More slots means more parallelism, up to the query's natural limit. |
| **Slot** | One unit of compute capacity (CPU + RAM + network share). | The unit of cost in editions, and the unit of contention everywhere. |
| **Shuffle tier** | Distributed memory that holds data between stages (joins, `GROUP BY`, `ORDER BY`). | Large shuffles spill to disk and slow queries down. Pre-filtering cuts shuffle. |
| **Jupiter** | Data-centre network with very high bisection bandwidth. | Makes "read from remote storage" fast enough that local disks are not needed. |
| **Borg** | Google's cluster manager. It schedules Dremel workers. | Invisible to you, but it is why there is no capacity planning for hardware. |
| **BigLake** | Storage engine and table type that lets BigQuery (and Spark etc.) read open formats (Parquet, ORC, Iceberg, Delta) in Cloud Storage, with fine-grained security and metadata caching. | Lets you query lake data without loading it first. Native tables are still faster. |
| **BigQuery Omni** | Runs Dremel inside AWS and Azure regions to query S3 / Azure Blob data in place. | Avoids moving data across clouds. It has its own regions and edition rules (⚠️ VERIFY: Omni needs Enterprise or Enterprise Plus edition reservations). |
| **BI Engine** | In-memory analysis service that caches and vectorises data for sub-second dashboard queries. | Cuts slot use and latency for repeated BI queries. |

### A.4 Resource hierarchy

`Organization → folders → project → dataset → table / view / routine / model`.

- A **project** is the unit of billing, quotas, API enablement and (usually) IAM. It is also where **jobs** run and are billed. FoodRun uses `foodrun-prod`, `foodrun-dev` and a separate `foodrun-admin` project that owns reservations.
- A **dataset** is the unit of **location** (for example `asia-south1` for Mumbai, or the `US` / `EU` multi-regions). A query can only join tables in the same location.
- **Jobs run in the project you run them from**, not the project that owns the data. This is how you split cost: analysts run queries from `foodrun-analytics` against tables in `foodrun-prod`.

### A.5 Query lifecycle (what happens when FoodRun runs a query)

```sql
-- Revenue per city for last week
SELECT r.city, SUM(o.total_amount) AS revenue
FROM `foodrun-prod.core.orders` AS o
JOIN `foodrun-prod.core.restaurants` AS r USING (restaurant_id)
WHERE o.order_date BETWEEN '2026-12-07' AND '2026-12-13'
GROUP BY r.city;
```

1. **Submit.** The client calls `jobs.query` (synchronous) or `jobs.insert` (asynchronous). In short query optimized mode, BigQuery may skip creating a job record for small queries (see D and F).
2. **Authorise.** IAM checks: `bigquery.jobs.create` on the running project; `bigquery.tables.getData` on the tables, plus row-access policies, policy tags and masking rules.
3. **Cache check.** If the same query text ran recently against unchanged tables (and cache rules are met), the cached result comes back free. See E.1.
4. **Plan.** The SQL is parsed and optimised. Partition pruning uses the `order_date` filter, and cluster pruning uses clustered columns. History-based optimizations may reuse lessons from earlier runs of similar queries.
5. **Queue.** If the project or reservation already has too many queries running, the new query waits in a **query queue**. Interactive queries queue for up to 6 h by default, batch queries for up to 24 h (⚠️ VERIFY current queue timeouts and limits).
6. **Execute in stages.** Stage 1 reads `orders` (only the needed columns and partitions) on many slots. Stage 2 reads `restaurants`; a small table is **broadcast**, a big one is **hash-partitioned**. The join and the `GROUP BY` exchange data through shuffle. The final stage writes the result.
7. **Write result.** Results go to a temporary (anonymous) table, which is also the cache, or to a destination table.
8. **Bill.** On-demand: bytes processed, rounded up to 10 MB per table referenced (⚠️ VERIFY minimum), billed per TiB. Editions: slot-seconds consumed from the reservation, billed per slot-hour, with autoscaled slots billed in 50-slot steps with a one-minute minimum (⚠️ VERIFY step size and minimum).

### A.6 Compute model: on-demand vs capacity (editions)

| | On-demand | Capacity (editions) |
|---|---|---|
| What you pay for | Bytes processed per query (per TiB), with a monthly free allowance | Slot-hours, from a reservation with baseline + autoscaling slots |
| Slots available | Shared pool, typically up to about 2,000 concurrent slots per project, which can burst higher (⚠️ VERIFY) | Whatever you reserve: baseline + autoscale up to your max |
| Good for | Spiky, small, unpredictable use; dev; small teams | Steady or large workloads; predictable spend; isolation between teams |
| Cost control | `maximum_bytes_billed`, custom quotas | Max slots, baseline, commitments, assignments |
| Features | Most features. Some security and DR features require an edition | Feature set depends on edition (A.7) |

Pricing is on the [BigQuery pricing page](https://cloud.google.com/bigquery/pricing). This guide does not quote prices.

### A.7 Editions at a glance

| Capability | Standard | Enterprise | Enterprise Plus |
|---|---|---|---|
| Autoscaling slots | Yes | Yes | Yes |
| Baseline slots / commitments (1 or 3 year) | Autoscale only, no commitments (⚠️ VERIFY) | Yes | Yes |
| Idle slot sharing between reservations | No (⚠️ VERIFY) | Yes | Yes |
| Max reservation size | Capped (1,600 slots, ⚠️ VERIFY) | Quota-bound | Quota-bound |
| BigQuery ML, BI Engine, search/vector indexes, continuous queries | Limited (⚠️ VERIFY per feature) | Yes | Yes |
| Column-level security / dynamic data masking, row-level security | Limited (⚠️ VERIFY) | Yes | Yes |
| VPC Service Controls | No (⚠️ VERIFY) | Yes | Yes |
| CMEK, managed disaster recovery, compliance controls (Assured Workloads) | No | No | Yes (⚠️ VERIFY) |
| SLA | Lower (⚠️ VERIFY) | 99.99% | 99.99% |

> ⚠️ Danger: the editions feature matrix changes. Before you choose **Standard** for production, check the [editions feature table](https://cloud.google.com/bigquery/docs/editions-intro). A missing feature (for example data masking or VPC-SC) can force a later migration.

### A.8 Storage model

- **Managed (native) tables.** Capacitor columnar files in Colossus, replicated across at least two zones in the dataset's region. Data is written in immutable files; DML writes new files and marks old ones deleted. Background processes **compact** small files and **re-cluster** clustered tables at no charge.
- **Partitions.** Physical sub-divisions by a time-unit column, ingestion time, or integer range. A table can have up to **10,000 partitions** (⚠️ VERIFY; this limit was raised from 4,000), and one job can modify up to 4,000 partitions (⚠️ VERIFY).
- **Clustering.** Within each partition, data is sorted into blocks by up to **4 clustering columns**. Block metadata (min/max) allows pruning.
- **Time travel.** Changed or deleted data is kept for a configurable **2–7 days** (default 7) so you can query `FOR SYSTEM_TIME AS OF` or restore. After that, **fail-safe** keeps it for another **7 days**, recoverable only through Google support / by the documented fail-safe procedure. You cannot query fail-safe data.
- **Billing.** Logical (uncompressed) bytes by default, or physical (compressed) bytes per dataset. Data unmodified for **90 consecutive days** drops automatically to the **long-term** storage rate.

### A.9 Distribution and parallelism

There are no distribution keys or sort keys to declare (unlike Redshift). Parallelism comes from splitting files and partitions across slots. The things you control are:

1. **Partitioning and clustering.** These decide how many files a query must open.
2. **Join shape.** Broadcast (small side copied to all workers) versus hash join (both sides shuffled). BigQuery picks automatically. You can help by filtering early and putting the largest table first (the optimizer usually reorders, but not always).
3. **Data skew.** One hot key (for example one mega-restaurant in `order_items`) makes one worker do most of the work. You will see this in the query plan as a large gap between average and max compute time.

### A.10 Consistency and transactions

- **Strong consistency for reads after a committed write**: a query sees all committed DML and load jobs.
- **Snapshot isolation**: each query reads a snapshot taken at its start time.
- **Multi-statement transactions** (`BEGIN TRANSACTION ... COMMIT`) work across tables in the same project and location, with snapshot isolation. Conflicting concurrent mutations on the same table cause one transaction to fail and retry (see N.6).
- **DML concurrency**: `INSERT` statements run concurrently. `UPDATE`, `DELETE` and `MERGE` on the same table are limited in concurrency and queued (see F.8). With **fine-grained DML** turned on, conflicts are tracked at a finer level (⚠️ VERIFY GA status).
- **Streaming via the Storage Write API**: committed-type streams give exactly-once delivery; the default stream is at-least-once. Data written through the Write API is readable almost at once.

### A.11 Where BigQuery is the wrong tool

| Need | Why BigQuery is a poor fit | Use instead |
|---|---|---|
| OLTP: many small single-row reads/writes per second with millisecond latency | Each statement is a job with planning overhead; mutating DML concurrency is limited per table | Cloud SQL / AlloyDB (PostgreSQL), Spanner, Firestore |
| Key-value lookups at very high QPS | Point lookups still open files; latency is seconds at best without BI Engine | Bigtable, Memorystore |
| Enforced constraints and referential integrity | PK/FK exist but are **not enforced** | An OLTP database upstream |
| Sub-second dashboards on raw tables without any acceleration | Cold queries take seconds | BI Engine, materialized views, or a serving store |

**Official docs:** [BigQuery overview](https://cloud.google.com/bigquery/docs/introduction) · [Storage overview](https://cloud.google.com/bigquery/docs/storage_overview) · [Query execution / slots](https://cloud.google.com/bigquery/docs/slots) · [Editions introduction](https://cloud.google.com/bigquery/docs/editions-intro) · [Time travel and fail-safe](https://cloud.google.com/bigquery/docs/time-travel) · [Transactions](https://cloud.google.com/bigquery/docs/transactions) · [BigLake](https://cloud.google.com/bigquery/docs/biglake-intro) · [BigQuery Omni](https://cloud.google.com/bigquery/docs/omni-introduction)

---

## B. Installation & Environment Configuration

BigQuery is not installed. You **enable the API in a project**, give people IAM roles, create datasets in the right location, and set up tools. This section covers each way to get a working environment, then how to check it.

### B.1 Ways to get started

| Method | Label | Good for | Notes |
|---|---|---|---|
| Cloud console / BigQuery Studio | Native | Learning, ad-hoc SQL, notebooks, data canvas | Browser only. Includes query editor, table preview (free), execution graph. |
| BigQuery sandbox | Native | Free learning without a billing account | Free storage and query allowance; tables expire after 60 days; no DML/streaming in some cases (⚠️ VERIFY current sandbox limits). |
| Google Cloud CLI (`gcloud` + `bq`) | Native | Scripting, CI, admin work | `bq` ships with the gcloud SDK. |
| Client libraries (Python, Java, Go, Node.js, C#, PHP, Ruby) | Native | Applications and pipelines | `pip install google-cloud-bigquery google-cloud-bigquery-storage`. |
| Terraform (`google` provider) | External tool (OSS) | Datasets, tables, reservations, IAM as code | Recommended for prod. |
| BigQuery emulator (`goccy/bigquery-emulator`) | External tool (OSS) | Offline unit tests | Not made by Google. It supports a subset of GoogleSQL and has no cost or performance model. Never use it for performance tests. |
| Docker image of the gcloud SDK (`gcr.io/google.com/cloudsdktool/google-cloud-cli`) | Native (tooling) | CI runners | Contains `bq`. |

### B.2 Minimal setup for FoodRun with the CLI

```bash
# 1. Install the Google Cloud CLI (macOS shown), then log in
brew install --cask google-cloud-sdk
gcloud auth login
gcloud auth application-default login        # for client libraries

# 2. Pick the project and enable the APIs
gcloud config set project foodrun-dev
gcloud services enable bigquery.googleapis.com \
  bigquerystorage.googleapis.com \
  bigqueryreservation.googleapis.com \
  bigquerydatatransfer.googleapis.com

# 3. Create datasets in ONE location (Mumbai). Location cannot be changed later.
bq --location=asia-south1 mk --dataset \
  --default_table_expiration=0 \
  --description="FoodRun core tables" \
  foodrun-dev:core

bq --location=asia-south1 mk --dataset \
  --default_table_expiration=604800 \
  --description="Scratch tables, auto-deleted after 7 days" \
  foodrun-dev:scratch

# 4. Make bq always use the same location and cap bytes billed (~/.bigqueryrc)
cat >> ~/.bigqueryrc <<'RC'
--location=asia-south1
[query]
--use_legacy_sql=false
--maximum_bytes_billed=10737418240
RC
```

`--maximum_bytes_billed=10737418240` is 10 GiB. Any query that would bill more fails *before* it runs, and costs nothing.

> ⚠️ Danger: dataset **location is permanent**. A dataset created in `US` cannot be moved to `asia-south1`. You must copy the data (Data Transfer Service dataset copy or `CREATE TABLE ... AS` across a cross-region copy) and switch every query. Decide location before you load anything.

### B.3 Terraform skeleton

```hcl
resource "google_bigquery_dataset" "core" {
  project                     = "foodrun-prod"
  dataset_id                  = "core"
  location                    = "asia-south1"
  max_time_travel_hours       = "168"          # 7 days (default)
  storage_billing_model       = "PHYSICAL"     # see H.7 before choosing
  default_partition_expiration_ms = null
  labels = { team = "data-platform", env = "prod" }
}

resource "google_bigquery_table" "orders" {
  project    = "foodrun-prod"
  dataset_id = google_bigquery_dataset.core.dataset_id
  table_id   = "orders"
  time_partitioning {
    type  = "DAY"
    field = "order_date"
  }
  require_partition_filter = true
  clustering               = ["restaurant_id", "city"]
  deletion_protection      = true
  schema = file("${path.module}/schemas/orders.json")
}
```

### B.4 Environment layout (recommended)

| Project | Purpose | Compute |
|---|---|---|
| `foodrun-admin` | Owns reservations and commitments only. No data. | — |
| `foodrun-prod` | Production datasets (`raw`, `core`, `marts`), pipelines' service accounts | Assigned to `prod-etl` reservation |
| `foodrun-analytics` | Analysts and BI tools run queries from here, against prod data | Assigned to `bi` reservation, or on-demand with quotas |
| `foodrun-dev` | Development and CI | On-demand with a low daily quota |

Splitting where jobs **run** from where data **lives** gives clean cost attribution and lets you give each workload its own slots.

### B.5 Validate the setup

```bash
# Who am I and which project?
gcloud auth list
gcloud config list project

# Can I see the datasets, and where are they?
bq ls --project_id=foodrun-dev
bq show --format=prettyjson foodrun-dev:core | grep -E '"location"|"defaultTableExpirationMs"|"storageBillingModel"|"maxTimeTravelHours"'

# Does a query work, and how many bytes would it bill?
bq query --dry_run --nouse_legacy_sql \
  'SELECT order_id FROM `foodrun-dev.core.orders` WHERE order_date = CURRENT_DATE()'
```

```sql
-- Effective project/org settings (defaults resolved through the hierarchy)
SELECT option_name, option_value
FROM `region-asia-south1`.INFORMATION_SCHEMA.EFFECTIVE_PROJECT_OPTIONS;

-- Which reservation will my queries use?
SELECT *
FROM `region-asia-south1`.INFORMATION_SCHEMA.ASSIGNMENTS_BY_PROJECT;  -- ⚠️ VERIFY view name; run in the admin project
```

**Official docs:** [Quickstart: bq tool](https://cloud.google.com/bigquery/docs/quickstarts/quickstart-command-line) · [bq command-line reference](https://cloud.google.com/bigquery/docs/reference/bq-cli-reference) · [Sandbox](https://cloud.google.com/bigquery/docs/sandbox) · [Dataset locations](https://cloud.google.com/bigquery/docs/locations) · [Terraform google_bigquery_dataset](https://registry.terraform.io/providers/hashicorp/google/latest/docs/resources/bigquery_dataset) · [Client libraries](https://cloud.google.com/bigquery/docs/reference/libraries)

---

## C. Configuration Reference

BigQuery has no memory, buffer, WAL or thread settings: Google runs all of that. What you configure is **capacity** (slots), **guard rails** (bytes, time, quotas), **storage behaviour** (expiration, time travel, billing model) and **table layout** (partitioning, clustering). The usual "Memory / CPU / Disk" groups are mapped to the nearest BigQuery concept below. Where a classic group does not exist, the table says so.

| Classic group | BigQuery equivalent | Notes |
|---|---|---|
| Memory | Not configurable (managed) | Per-slot memory is fixed. You influence memory use only through query shape (shuffle size, `ORDER BY` without `LIMIT`, huge `ARRAY_AGG`). |
| CPU / parallelism | Slots: reservations, baseline, autoscale, concurrency | C.1 |
| Disk / I/O | Partitioning, clustering, storage billing, expiration | C.3, C.4 |
| WAL / durability | Time travel window; fail-safe fixed at 7 days | C.4 |
| Connections | API quotas, query concurrency, queue timeouts | C.2, D |
| Query planner | Optimizer options (history-based optimizations), job creation mode | C.5 |
| Logging | Audit logs, `INFORMATION_SCHEMA` retention (not configurable) | J |
| Security | Default KMS key, IAM, policy tags | C.6, I |

### C.1 Compute capacity (reservations and editions)

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| Pricing model | On-demand vs capacity | — | On-demand (every new project) | On-demand until monthly on-demand spend is steady and large; then model editions | dynamic (assign/unassign project) | Cost, max slots, features | Steady load, or need for isolation / edition features | Editions bill for slots even when queries are inefficient but scan little; on-demand bills scans even when slots are idle |
| `edition` | Feature set and price per slot | STANDARD / ENTERPRISE / ENTERPRISE_PLUS | None (chosen at reservation creation) | ENTERPRISE for most prod | managed-service only (edition fixed per reservation; create a new one to change, ⚠️ VERIFY in-place upgrade) | Features (A.7), price | Need CMEK/DR (Plus) or idle sharing (Enterprise) | Higher edition = higher slot price |
| `slot_capacity` (baseline) | Always-on slots for the reservation | slots (multiples of 50, ⚠️ VERIFY) | 0 | 0 for spiky; ≈ the P10–P25 of observed slot use for steady load | dynamic | Cost floor, cold start latency | Steady 24×7 load; commitments | Billed every second whether used or not |
| `autoscale_max_slots` | Extra slots the autoscaler may add on top of baseline | slots (steps of 50, ⚠️ VERIFY) | 0 | P90 of observed slot use minus baseline | dynamic | Peak speed, cost ceiling | Queries queue or run slow at peaks | Autoscaled slots are billed while allocated (minimum about 60 s, ⚠️ VERIFY), even if the query finished early |
| `max_slots` / `scaling_mode` *(Preview)* | Hard cap on total slots (baseline + autoscale + idle) and how idle slots are used | slots / enum | Unset (⚠️ VERIFY) | Set a cap for predictable cost | dynamic | Predictability | Need a strict cap including idle slots | Newer option; check API support |
| `ignore_idle_slots` | Whether this reservation borrows idle slots from others in the admin project | boolean | false (borrowing allowed) | false, except for workloads that must have predictable speed | dynamic | Speed, predictability | Benchmarking; strict isolation | Borrowed slots are free but can be taken back mid-query |
| `concurrency` (target job concurrency) | Target number of queries running at once in the reservation; others queue | queries | 0 = automatic (dynamic) | 0 (auto); set only if many small queries starve each other | dynamic | Queueing, per-query slots | Too many concurrent queries → each gets few slots | Lower = more queueing, faster individual queries |
| Capacity commitment `plan` | Discounted slots for 1 or 3 years | ANNUAL / THREE_YEAR (⚠️ VERIFY enum names) | None | Commit only to the baseline you would run 24×7 anyway | managed-service only (cannot cancel early) | Cost | 6+ months of stable baseline data | Locked in; Standard edition has no commitments |
| Assignment `job_type` | Which job types use a reservation | QUERY, PIPELINE, ML_EXTERNAL, BACKGROUND, CONTINUOUS (⚠️ VERIFY list) | Unassigned = on-demand | QUERY and PIPELINE to separate reservations | dynamic | Isolation | Loads/DML (PIPELINE) or index builds (BACKGROUND) compete with BI | More reservations to manage |
| Assignee | Org, folder or project mapped to a reservation | — | None | Project-level assignments | dynamic | Billing and isolation | New team or workload | Folder/org assignments are inherited; project overrides |

```bash
# Enterprise reservation for FoodRun ETL: no baseline, autoscale to 400 slots
bq mk --project_id=foodrun-admin --location=asia-south1 \
  --reservation --edition=ENTERPRISE \
  --slots=0 --autoscale_max_slots=400 \
  --ignore_idle_slots=false \
  prod-etl

# Send foodrun-prod's queries and loads to it
bq mk --project_id=foodrun-admin --location=asia-south1 \
  --reservation_assignment \
  --reservation_id=foodrun-admin:asia-south1.prod-etl \
  --job_type=QUERY --assignee_type=PROJECT --assignee_id=foodrun-prod

# Later: raise the ceiling for month-end
bq update --project_id=foodrun-admin --location=asia-south1 \
  --reservation --autoscale_max_slots=800 prod-etl
```

```sql
-- Same thing in DDL (run in the admin project)
CREATE RESERVATION `foodrun-admin.region-asia-south1.bi`
OPTIONS (edition = 'ENTERPRISE', slot_capacity = 100, autoscale_max_slots = 200);

CREATE ASSIGNMENT `foodrun-admin.region-asia-south1.bi.analytics_queries`
OPTIONS (assignee = 'projects/foodrun-analytics', job_type = 'QUERY');
```

### C.2 Concurrency, queues and time limits

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| Job `priority` | INTERACTIVE runs as soon as possible; BATCH waits until resources are free | enum | INTERACTIVE | BATCH for nightly jobs that are not time-critical | per job | Latency, queue position | Background reports | Batch can wait a long time (24 h queue timeout, ⚠️ VERIFY) |
| `default_interactive_query_queue_timeout_ms` | Max time an interactive query waits in the queue | ms | 6 h (⚠️ VERIFY) | 10–30 min for BI projects, so users get a clear error | dynamic (project/org option) | User experience | Dashboards hang in queue | Too short = failures at peaks |
| `default_batch_query_queue_timeout_ms` | Same for batch | ms | 24 h (⚠️ VERIFY) | Default | dynamic | Pipeline SLAs | Need batch to fail fast | — |
| `default_query_job_timeout_ms` / job `jobTimeoutMs` | Kill queries that run too long | ms | 6 h hard maximum for query execution | 30 min for BI, 2 h for ETL | dynamic / per job | Runaway slot use | Runaway queries | Legitimate long jobs need a per-job override |
| Max queued interactive queries | Queue depth | queries per project per region | 1,000 (⚠️ VERIFY) | — | not configurable (managed) | Error `Too many queries queued` | Hitting it means you need more slots or less fan-out | — |
| Max concurrent interactive queries (on-demand) | Running queries before queueing | queries | Dynamic, based on available slots (query queues) | — | not configurable (managed) | Throughput | — | — |

```sql
ALTER PROJECT `foodrun-analytics`
SET OPTIONS (
  `region-asia-south1.default_interactive_query_queue_timeout_ms` = 1800000,  -- 30 min
  `region-asia-south1.default_query_job_timeout_ms` = 1800000                -- 30 min
);
```

### C.3 Table layout (the biggest performance settings)

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `PARTITION BY` | Split table by date/timestamp column, ingestion time, or integer range | DAY / HOUR / MONTH / YEAR; or `RANGE_BUCKET` | None (unpartitioned) | DAY on the main filter date for tables over ~10 GB (⚠️ VERIFY Google's size guidance) | fixed at creation (recreate to change) | Bytes scanned, DML cost, expiration | Every large fact table | Too many tiny partitions (HOUR on low volume) add metadata overhead; 10,000-partition limit |
| `require_partition_filter` | Reject queries without a partition filter | boolean | false | true on big fact tables | dynamic | Prevents full scans | Always for `orders`, `deliveries` | Ad-hoc users must add a date filter |
| `partition_expiration_days` | Drop partitions older than N days | days | None (never) | Match retention policy, e.g. 400 days for raw events | dynamic (applies to existing partitions too) | Storage | Retention rules | Deleted partitions enter time travel, then fail-safe |
| `CLUSTER BY` | Sort data in blocks by up to 4 columns | columns | None | 1–3 columns: the most common filters, then join keys | dynamic (`ALTER TABLE ... SET OPTIONS` / `bq update --clustering_fields`; applies to new data, background re-clusters) | Bytes scanned, shuffle | Filters on non-partition columns | Order matters: filter on the first column to benefit |
| `expiration_timestamp` | Delete the whole table at a time | timestamp | None | Set on every scratch/staging table | dynamic | Storage | Temporary tables | Easy to forget, hence dataset defaults |
| `enable_fine_grained_mutations` | Track DML changes at finer granularity, so `UPDATE/DELETE/MERGE` rewrite less data | boolean | false (⚠️ VERIFY default and GA) | true on tables with frequent small DML | dynamic | DML slot use and speed | Small, frequent CDC merges | Extra background work; check pricing note |
| `enable_change_history` | Keep a change log readable with `CHANGES()` | boolean | false | true only where you need CDC out of BigQuery | dynamic | Storage | Downstream CDC | Extra storage cost |
| `max_staleness` (table) | Allow queries to read slightly stale data for tables fed by Write API CDC upserts | INTERVAL | None | `INTERVAL 15 MINUTE` for CDC tables | dynamic | Cost and speed of CDC tables | CDC with `_CHANGE_TYPE` | Data can be up to that old |

```sql
CREATE TABLE `foodrun-prod.core.deliveries`
(
  delivery_id   STRING NOT NULL,
  order_id      STRING NOT NULL,
  courier_id    STRING,
  city          STRING,
  picked_up_at  TIMESTAMP,
  delivered_at  TIMESTAMP,
  distance_km   NUMERIC
)
PARTITION BY DATE(delivered_at)
CLUSTER BY city, courier_id
OPTIONS (
  require_partition_filter = TRUE,
  partition_expiration_days = 730,
  description = 'One row per completed delivery'
);

ALTER TABLE `foodrun-prod.core.deliveries`
SET OPTIONS (enable_fine_grained_mutations = TRUE);   -- ⚠️ VERIFY option availability
```

### C.4 Storage, retention and durability

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `storage_billing_model` (dataset) | Bill logical (uncompressed) or physical (compressed) bytes | LOGICAL / PHYSICAL | LOGICAL | PHYSICAL when the compression ratio is high (H.7) | dynamic; after changing, you must wait 14 days to change again (⚠️ VERIFY) | Storage bill | Ratio of logical:physical well above the price ratio | Physical billing also bills time-travel and fail-safe bytes |
| `max_time_travel_hours` (dataset) | Time-travel window | hours (48–168, multiple of 24) | 168 (7 days) | 168 for prod core; 48 for scratch/staging | dynamic | Storage (under physical billing), recovery window | High-churn staging data | Shorter window = less ability to undo mistakes |
| Fail-safe | Extra 7-day recovery after time travel | days | 7 | — | not configurable (managed) | Storage under physical billing | — | Not queryable |
| `default_table_expiration_days` (dataset) | Default lifetime for new tables | days | None | 7 for `scratch`, None for `core` | dynamic (new tables only) | Storage | Scratch and staging datasets | Applies only to tables created after the change |
| `default_partition_expiration_days` (dataset) | Default partition lifetime for new partitioned tables | days | None | Match retention | dynamic (new tables only) | Storage | Raw / landing data | Same |
| `is_case_insensitive` / `default_collation` | Case-insensitive names / string comparisons | — | case-sensitive | Default | dataset creation / dynamic | Correctness, some pruning | Migrations from case-insensitive systems | Collation can prevent some optimizations |

```sql
ALTER SCHEMA `foodrun-prod.scratch`
SET OPTIONS (
  default_table_expiration_days = 7,
  max_time_travel_hours = 48,
  storage_billing_model = 'PHYSICAL'
);
```

### C.5 Query engine and job options

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `maximum_bytes_billed` | Fail the query if it would bill more than N bytes | bytes | None (unlimited) | 10 GiB for analysts; per pipeline measured max × 2 | per job (or `~/.bigqueryrc`) | Cost safety | Always on on-demand | Legit big queries need an override |
| `use_query_cache` | Use the 24 h result cache | boolean | true | true; false only for benchmarks | per job | Cost, speed | Benchmarks | — |
| `dry_run` | Validate and estimate bytes without running | boolean | false | Use in CI for every scheduled query | per job | Free | Before big ad-hoc runs | Estimate is an upper bound on-demand; clustered pruning can make actual bytes lower |
| `jobCreationMode` | Short query optimized mode: `JOB_CREATION_OPTIONAL` lets BigQuery skip creating a job for small queries | enum | JOB_CREATION_REQUIRED (⚠️ VERIFY) | OPTIONAL for dashboards/APIs with many small queries | per request (`jobs.query`) / client option | Latency | Many small interactive queries | No job id for some queries, so they show differently in `INFORMATION_SCHEMA.JOBS` (⚠️ VERIFY) |
| `default_query_optimizer_options` (history-based optimizations) | Turn adaptive optimizations on or off | string | `adaptive=on` (on by default, ⚠️ VERIFY) | On | dynamic (project/org) | Slot time on repeated queries | Disable only for debugging plan changes | Plans may change between runs |
| Job `labels` | Tag jobs for cost attribution | key:value | None | `team`, `pipeline`, `dashboard` labels on every job | per job / `@@query_label` | Cost visibility | Always | — |
| `default_time_zone` | Time zone for date/time functions without an explicit zone | IANA zone | UTC | `Asia/Kolkata` only if *all* users want it | dynamic | Correctness | Single-country team | Surprises for people expecting UTC |

```bash
bq query --nouse_legacy_sql \
  --maximum_bytes_billed=5368709120 \
  --label=team:growth --label=dashboard:city_revenue \
  'SELECT city, COUNT(*) FROM `foodrun-prod.core.orders`
   WHERE order_date >= DATE_SUB(CURRENT_DATE(), INTERVAL 7 DAY) GROUP BY city'
```

```sql
-- Label every job in this script / session
SET @@query_label = 'team:growth,pipeline:daily_kpis';
```

### C.6 Security and encryption defaults

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `default_kms_key_name` (project/dataset) | Customer-managed encryption key for new tables | KMS key path | Google-managed keys | Only if compliance requires CMEK | dynamic (new tables) | Compliance; key-availability risk | Regulator requires CMEK | Losing or disabling the key makes data unreadable |
| Dataset `access` / IAM | Who can read and write | IAM bindings | Project-level roles inherited | Dataset-level groups, no individual users | dynamic | Security | Always | — |
| Policy tags taxonomy | Column-level security / masking | taxonomy | None | Tag PII columns (customer phone, address) | dynamic | Security | PII present | Need Data Catalog / Dataplex taxonomy admin |

### C.7 Quotas you can lower (cost guard rails)

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| Query usage per day (project) | Cap on-demand bytes per day for the project | TiB/day | Unlimited (⚠️ VERIFY: new projects may have a default cap) | 2–5× a normal day | dynamic (Cloud Quotas) | Cost ceiling | Every on-demand project | Hitting it stops all queries for the rest of the day |
| Query usage per day per user | Same, per user | TiB/day | Unlimited | 1 TiB for analysts | dynamic | Cost ceiling per person | Shared analytics project | Same |

```bash
# Quotas are set in the console (IAM & Admin → Quotas) or with the Cloud Quotas API:
gcloud alpha quotas preferences create \
  --service=bigquery.googleapis.com \
  --quota-id=QueryUsagePerDay \
  --preferred-value=5242880 \
  --project=foodrun-dev   # value is in MiB; ⚠️ VERIFY quota id and unit before use
```

**Official docs:** [Reservations introduction](https://cloud.google.com/bigquery/docs/reservations-intro) · [Slots autoscaling](https://cloud.google.com/bigquery/docs/slots-autoscaling-intro) · [Work with reservations](https://cloud.google.com/bigquery/docs/reservations-tasks) · [Query queues](https://cloud.google.com/bigquery/docs/query-queues) · [Default configurations (ALTER PROJECT)](https://cloud.google.com/bigquery/docs/default-configuration) · [Partitioned tables](https://cloud.google.com/bigquery/docs/partitioned-tables) · [Clustered tables](https://cloud.google.com/bigquery/docs/clustered-tables) · [Dataset options DDL](https://cloud.google.com/bigquery/docs/reference/standard-sql/data-definition-language#schema_option_list) · [Custom quotas](https://cloud.google.com/bigquery/docs/custom-quotas)

---

## D. Connection Management & Pooling

BigQuery has **no persistent database connections**. Every query is an HTTPS API call (`jobs.insert` or `jobs.query`), and results come back through `jobs.getQueryResults` (REST) or the **Storage Read API** (gRPC streams). So "connection exhaustion" in the classic sense cannot happen. The equivalent limits are **slots**, **concurrent query limits**, **API request quotas**, and, for streaming ingestion, **Storage Write API connections**. This section answers the eight standard pooling questions in that light.

### D.1 Is connection pooling needed?

Not for the database itself: there is no connection to pool. What you **do** want to reuse is the **client object** (it holds credentials, the HTTP session and gRPC channels). Creating a new `bigquery.Client()` per request costs an auth token refresh and a new TLS handshake each time. In a web service, create one client at start-up and share it.

```python
# app/bq.py — one client per process, reused by every request
from google.cloud import bigquery

_client = bigquery.Client(project="foodrun-analytics", location="asia-south1")

def city_revenue(day):
    job_config = bigquery.QueryJobConfig(
        query_parameters=[bigquery.ScalarQueryParameter("day", "DATE", day)],
        maximum_bytes_billed=2 * 1024**3,
        labels={"service": "ops-dashboard"},
    )
    sql = """
      SELECT city, SUM(total_amount) AS revenue
      FROM `foodrun-prod.marts.daily_city_revenue`
      WHERE order_date = @day
      GROUP BY city
    """
    return list(_client.query_and_wait(sql, job_config=job_config))  # short-query optimized path
```

`query_and_wait` uses `jobs.query`, which can return small results in one round trip and allows the short query optimized mode (C.5).

### D.2 What does "pool size" mean here?

| Classic concept | BigQuery equivalent | Who controls it |
|---|---|---|
| Max connections | Concurrent queries running in a reservation / project (dynamic, query queues) | Google; you influence it with the `concurrency` target and slot count |
| Pool size | Slots available (on-demand shared pool, or baseline + autoscale) | You (editions) or Google (on-demand) |
| Wait queue | Query queue (interactive and batch) | You set queue timeouts (C.2) |
| Per-connection memory | Per-slot memory (fixed) | Google |
| Connection rate limit | API requests per second / per user quotas | Google quotas; some can be raised by request |

### D.3 How many queries can run at once?

- **On-demand:** a project can burst to about 2,000 concurrent slots (⚠️ VERIFY), shared fairly between running queries. BigQuery decides how many queries run at once from available capacity. The rest wait in the queue.
- **Editions:** concurrency depends on the reservation's slots. With `concurrency = 0` (automatic), BigQuery picks the number. Set a target only when many small queries get too few slots each.
- **DML on a single table:** at most 2 mutating DML statements (`UPDATE`, `DELETE`, `MERGE`) run at once per table, and up to 20 more queue (⚠️ VERIFY). `INSERT` has a separate, higher limit.

> ⚠️ Danger: a BI tool that opens 200 dashboard tiles at once becomes 200 queries in the same second. On a small reservation they queue, and users see spinning tiles, not errors. Fix it with BI Engine, materialized views, or pre-aggregated tables (E), not by adding slots alone.

### D.4 What should a connection-string / driver setup look like?

| Client | Use | Key settings |
|---|---|---|
| Python `google-cloud-bigquery` | Pipelines, notebooks, services | One `Client`; `bigquery-storage` installed so `to_dataframe()` uses the Storage Read API |
| Java / Go / Node.js libraries | Services | Same rules; reuse the client |
| JDBC / ODBC (Simba drivers from Google) | BI tools, SQL clients | `ProjectId`, `OAuthType`, `DefaultDataset`, `EnableHighThroughputAPI=1` for large results (⚠️ VERIFY property names), `Location` |
| Google-built JDBC driver (newer, open source) | Java apps | ⚠️ VERIFY current status and name |
| ADBC / Arrow-based drivers | Python/Arrow-native tools | External tool (OSS); check maturity |

Example JDBC URL (Simba driver):

```text
jdbc:bigquery://https://www.googleapis.com/bigquery/v2:443;ProjectId=foodrun-analytics;OAuthType=3;DefaultDataset=marts;Location=asia-south1;EnableHighThroughputAPI=1;Timeout=600
```

`OAuthType=3` uses Application Default Credentials (⚠️ VERIFY numbering in your driver version).

### D.5 How do I stop too many requests reaching BigQuery?

1. **Cache in front.** Dashboards should read from BI Engine, a materialized view, or an app-side cache (Redis or Memorystore) keyed by query and parameters.
2. **Batch small writes.** Never call `INSERT ... VALUES (one row)` in a loop. Use the Storage Write API or a load job.
3. **Back off on `rateLimitExceeded` / `quotaExceeded`.** The client libraries retry with exponential backoff by default. Do not add your own tight retry loop on top.
4. **Limit fan-out in orchestrators.** Airflow/Composer: use a pool (e.g. `bigquery_pool` with 20 slots) so 300 DAG tasks do not start 300 queries at once.

### D.6 How do sessions work?

A **session** keeps state (temp tables, variables, `@@` settings) across several queries. Create one with `--create_session`, then pass the session id. Sessions end after 24 hours or after 6 hours idle (⚠️ VERIFY). Use them for multi-statement transactions from tools that send one statement at a time.

```bash
bq query --nouse_legacy_sql --create_session --location=asia-south1 \
  'CREATE TEMP TABLE late_orders AS
   SELECT order_id FROM `foodrun-prod.core.orders`
   WHERE order_date = CURRENT_DATE() AND status = "LATE"'
# Output includes "In session: <SESSION_ID>"

bq query --nouse_legacy_sql --session_id=<SESSION_ID> --location=asia-south1 \
  'SELECT COUNT(*) FROM late_orders'
```

### D.7 Reading results quickly (the "network" side)

| Result size | Best path |
|---|---|
| Small (< ~10 MB) | `jobs.query` / `query_and_wait` returns rows directly |
| Medium to large | Storage Read API (`to_dataframe()` / `to_arrow()` with `bigquery-storage` installed). Multiple parallel streams, Arrow format |
| Very large (GBs to TBs) | `EXPORT DATA` to Cloud Storage (Parquet/Avro), then read files |

> ⚠️ Danger: paging millions of rows through `tabledata.list` (REST JSON) is slow and hits API quotas. If a tool is "slow to download", check that it uses the Storage Read API.

### D.8 Streaming-ingestion connections (Storage Write API)

This is the one place where real connection limits exist:

| Limit | Multi-region (`US`, `EU`) | Single region (e.g. `asia-south1`) |
|---|---|---|
| Throughput per project | 3 GB/s | 300 MB/s |
| Concurrent connections per project | 10,000 | 1,000 |

(⚠️ VERIFY both rows against the current quotas page.)

Rules:

- Reuse one writer and its streams. Do **not** open a new stream per row or per small batch.
- Use the **default stream** for at-least-once, high-volume events (courier GPS pings).
- Use **committed** or **pending** streams when you need exactly-once (order payments), and use offsets.
- Close streams you created and do not need. Abandoned streams count toward limits until they expire.

### D.9 What does a healthy client look like?

- One client per process, created at start-up.
- Every job has `labels` and, on-demand, `maximum_bytes_billed`.
- Parameterised queries (`@day`), never string-built SQL (security and cache hits).
- Retries use the library's default retry/backoff.
- Large reads use the Storage Read API.
- Orchestrators limit concurrent BigQuery tasks with a pool.

### D.10 Monitoring the "connection" layer

```sql
-- Queries waiting vs running right now, per project (last 10 minutes)
SELECT
  project_id,
  state,
  COUNT(*) AS jobs
FROM `region-asia-south1`.INFORMATION_SCHEMA.JOBS_BY_ORGANIZATION
WHERE creation_time > TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 10 MINUTE)
  AND state IN ('PENDING', 'RUNNING')
GROUP BY project_id, state
ORDER BY jobs DESC;

-- Write API traffic and errors in the last hour
SELECT
  start_timestamp,
  error_code,
  SUM(total_requests) AS requests,
  SUM(total_input_bytes) AS bytes
FROM `region-asia-south1`.INFORMATION_SCHEMA.WRITE_API_TIMELINE_BY_PROJECT
WHERE start_timestamp > TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 1 HOUR)
GROUP BY start_timestamp, error_code
ORDER BY start_timestamp DESC;
```

Cloud Monitoring metric `bigquery.googleapis.com/job/num_in_flight` shows running jobs over time. API errors such as `429` / `rateLimitExceeded` appear in Cloud Logging and in API metrics (`serviceruntime.googleapis.com/api/request_count` filtered by response code).

**Official docs:** [Client libraries](https://cloud.google.com/bigquery/docs/reference/libraries) · [Quotas and limits](https://cloud.google.com/bigquery/quotas) · [Query queues](https://cloud.google.com/bigquery/docs/query-queues) · [Sessions](https://cloud.google.com/bigquery/docs/sessions-intro) · [Storage Read API](https://cloud.google.com/bigquery/docs/reference/storage) · [Storage Write API](https://cloud.google.com/bigquery/docs/write-api) · [ODBC and JDBC drivers](https://cloud.google.com/bigquery/docs/reference/odbc-jdbc-drivers) · [Short query optimized mode](https://cloud.google.com/bigquery/docs/running-queries#short-query-optimized)

---

## E. Caching & Resource Optimization

BigQuery has several caches and "pre-computed answer" features. You do not size a buffer pool. You choose which of these to use and for which workloads.

### E.1 Overview

| Feature | What is cached | Label | Cost model | Best for |
|---|---|---|---|---|
| Query result cache | Final result of an identical query | Native | Free; cached queries bill 0 bytes and use no slots | Repeated dashboard queries over unchanged tables |
| BI Engine | Hot table data in memory | Native (paid capacity) | Billed per GiB of reservation (see pricing page) | Sub-second dashboards (Looker Studio, Looker, Tableau, SQL via `jobs.query`) |
| Materialized views (MVs) | Pre-computed aggregates, kept fresh incrementally | Native | Storage + refresh slots; queries that use them scan less | Repeated aggregates (revenue by city by day) |
| Smart tuning (MV rewrite) | Queries on the base table are rewritten to use an MV automatically | Native | Free | Analysts who do not know the MV exists |
| Metadata caching (BigLake / external tables) | File listings and stats for Cloud Storage tables | Native | Small | External / BigLake tables over many files |
| History-based optimizations | Learned execution hints from earlier runs | Native | Free | Repeated, scheduled queries |
| Search indexes | Token index for `SEARCH()` and some equality/`IN` predicates | Native (Enterprise for some features ⚠️ VERIFY) | Index storage + background slots | Finding needles in big text/log tables |
| Vector indexes | ANN index for `VECTOR_SEARCH` | Native | Index storage + background slots | Embeddings (menu-item similarity) |
| Table snapshots / clones | Point-in-time copies (no compute cache) | Native | Only changed bytes billed | Backups, test copies |

### E.2 Query result cache

- Lives 24 hours (approximately). It is **per user** and per project. Another user running the same SQL does not hit your cache (⚠️ VERIFY: cross-user caching exists for some cases in the same project).
- Invalidated when any referenced table changes (including streaming inserts into it).
- **Not used** when the query uses non-deterministic functions (`CURRENT_TIMESTAMP()`, `RAND()`), writes to a destination table, references external tables (except some cases), or row-level security policies apply (⚠️ VERIFY current exceptions).

Check whether your query hit the cache:

```sql
SELECT
  job_id, user_email, cache_hit, total_bytes_billed, query
FROM `region-asia-south1`.INFORMATION_SCHEMA.JOBS_BY_PROJECT
WHERE creation_time > TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 1 DAY)
  AND statement_type = 'SELECT'
ORDER BY creation_time DESC
LIMIT 50;
```

Easy wins:

- Replace `CURRENT_DATE()` in dashboard SQL with a parameter the BI tool fills in (`@day`). The SQL text stays the same, so the cache works.
- Point dashboards at tables updated on a schedule (e.g. hourly), not at tables receiving a constant stream.

### E.3 BI Engine

BI Engine is an in-memory acceleration layer. You create a **BI Engine reservation** of N GiB per project per location. BigQuery keeps the most-used columns of tables in memory and runs suitable query parts there.

```bash
# 20 GiB BI Engine capacity for the analytics project
bq update --bi_reservation --location=asia-south1 \
  --reservation_size=20G --project_id=foodrun-analytics   # ⚠️ VERIFY flag spelling
```

```sql
ALTER BI_CAPACITY `foodrun-analytics.region-asia-south1.default`
SET OPTIONS (
  size_gb = 20,
  preferred_tables = ['foodrun-prod.marts.daily_city_revenue',
                      'foodrun-prod.marts.restaurant_kpis']
);
```

- Use `preferred_tables` so random ad-hoc queries do not push dashboard tables out of memory.
- Check acceleration: `INFORMATION_SCHEMA.JOBS` has a `bi_engine_statistics` column with `bi_engine_mode` (FULL / PARTIAL / DISABLED) and reasons.
- Maximum capacity is about 250 GiB per project per location (⚠️ VERIFY).

```sql
SELECT
  bi_engine_statistics.bi_engine_mode AS mode,
  reason.code AS reason_code,
  COUNT(*) AS jobs
FROM `region-asia-south1`.INFORMATION_SCHEMA.JOBS_BY_PROJECT,
  UNNEST(bi_engine_statistics.bi_engine_reasons) AS reason
WHERE creation_time > TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 7 DAY)
GROUP BY mode, reason_code
ORDER BY jobs DESC;
```

> ⚠️ Danger: BI Engine capacity is billed whether or not queries use it. If `bi_engine_mode` is mostly `DISABLED` (wrong tables, unsupported SQL, table too big), you pay for nothing. Check the reasons for a week before increasing size.

### E.4 Materialized views

```sql
CREATE MATERIALIZED VIEW `foodrun-prod.marts.mv_city_day_revenue`
PARTITION BY order_date
CLUSTER BY city
OPTIONS (
  enable_refresh = TRUE,
  refresh_interval_minutes = 30,          -- default 30
  max_staleness = INTERVAL 1 HOUR         -- allow reads without merging very fresh changes
)
AS
SELECT
  order_date,
  city,
  COUNT(*)           AS orders,
  SUM(total_amount)  AS revenue
FROM `foodrun-prod.core.orders`
GROUP BY order_date, city;
```

Key facts:

- Incremental MVs support a limited SQL set (aggregations, inner joins, some others). For anything else use `allow_non_incremental_definition = true`, which **requires** `max_staleness` and does full refreshes (⚠️ VERIFY current rules).
- Without `max_staleness`, a query reads the MV **and** merges in base-table changes since the last refresh, so results are always fresh but cost more when the MV is behind.
- Refresh jobs use slots in the project that owns the MV (job type BACKGROUND under editions).
- Smart tuning rewrites queries on `core.orders` to use the MV when it can answer them. Check `materialized_view_statistics` in `INFORMATION_SCHEMA.JOBS`.
- Limits: about 20 MVs per base table per dataset (⚠️ VERIFY).

```sql
SELECT table_name, last_refresh_time, refresh_watermark
FROM `foodrun-prod.marts`.INFORMATION_SCHEMA.MATERIALIZED_VIEWS;

-- Manual refresh (e.g. after a large backfill)
CALL BQ.REFRESH_MATERIALIZED_VIEW('foodrun-prod.marts.mv_city_day_revenue');
```

### E.5 Metadata caching for BigLake and external tables

For tables over Cloud Storage files, BigQuery must otherwise list files on every query. Metadata caching keeps file lists and statistics.

```sql
CREATE OR REPLACE EXTERNAL TABLE `foodrun-prod.lake.courier_pings`
WITH CONNECTION `foodrun-prod.asia-south1.lake-conn`
OPTIONS (
  format = 'PARQUET',
  uris = ['gs://foodrun-lake/courier_pings/*'],
  hive_partition_uri_prefix = 'gs://foodrun-lake/courier_pings',
  require_hive_partition_filter = TRUE,
  max_staleness = INTERVAL 4 HOUR,
  metadata_cache_mode = 'AUTOMATIC'
);
```

`metadata_cache_mode = 'MANUAL'` means you call `BQ.REFRESH_EXTERNAL_METADATA_CACHE` yourself (e.g. after each batch lands).

### E.6 History-based optimizations (HBO)

BigQuery learns from earlier runs of similar queries (join order, parallelism, pushing filters). It is on by default (⚠️ VERIFY). You see its effect in `query_info.optimization_details` in `INFORMATION_SCHEMA.JOBS`. Turn it off only to debug a plan change:

```sql
ALTER PROJECT `foodrun-prod`
SET OPTIONS (`region-asia-south1.default_query_optimizer_options` = 'adaptive=off');
```

### E.7 Search indexes

```sql
CREATE SEARCH INDEX restaurant_reviews_idx
ON `foodrun-prod.core.restaurant_reviews` (review_text, restaurant_name)
OPTIONS (analyzer = 'LOG_ANALYZER');

SELECT review_id, rating
FROM `foodrun-prod.core.restaurant_reviews`
WHERE SEARCH(review_text, 'cold biryani');

-- Is the index built?
SELECT index_name, index_status, coverage_percentage, total_storage_bytes
FROM `foodrun-prod.core`.INFORMATION_SCHEMA.SEARCH_INDEXES;
```

- The index is built and updated in the background. Under editions, that work uses BACKGROUND assignments. Without a BACKGROUND assignment it uses a shared free pool, which can be slow (⚠️ VERIFY current behavior).
- Small tables (under ~10 GB) may not get an index (⚠️ VERIFY threshold).

### E.8 Vector indexes

```sql
CREATE VECTOR INDEX menu_item_embedding_idx
ON `foodrun-prod.ml.menu_item_embeddings` (embedding)
OPTIONS (index_type = 'IVF', distance_type = 'COSINE');

SELECT base.menu_item_id, distance
FROM VECTOR_SEARCH(
  TABLE `foodrun-prod.ml.menu_item_embeddings`, 'embedding',
  (SELECT embedding FROM `foodrun-prod.ml.menu_item_embeddings` WHERE menu_item_id = 'mi_1042'),
  top_k => 10, distance_type => 'COSINE');
```

`TREE_AH` is the other index type, better for large batches of queries (⚠️ VERIFY).

### E.9 Picking the right accelerator

| Question | Choose |
|---|---|
| Same dashboard SQL repeated many times a day, data changes hourly | Query cache + scheduled refresh, then BI Engine |
| Same aggregate asked in many different shapes | Materialized view (smart tuning finds it) |
| Sub-second response needed on tens of GB | BI Engine with `preferred_tables` |
| "Find rows containing this word / id" in TBs | Search index |
| "Find similar items" | Vector index |
| Files in Cloud Storage queried often | BigLake table + metadata caching, or load into native storage |

**Official docs:** [Cached results](https://cloud.google.com/bigquery/docs/cached-results) · [BI Engine intro](https://cloud.google.com/bigquery/docs/bi-engine-intro) · [Materialized views intro](https://cloud.google.com/bigquery/docs/materialized-views-intro) · [Metadata caching](https://cloud.google.com/bigquery/docs/metadata-caching) · [History-based optimizations](https://cloud.google.com/bigquery/docs/history-based-optimizations) · [Search indexes](https://cloud.google.com/bigquery/docs/search-intro) · [Vector indexes](https://cloud.google.com/bigquery/docs/vector-index)

---

## F. Performance Tuning

In BigQuery, the two numbers that matter are **bytes processed** (what you read) and **slot-milliseconds** (how much compute you used). Most tuning reduces one or both. There are no B-tree indexes to add. The tools are table layout, query shape, and pre-computation.

### F.1 How to read a query's cost and plan

```bash
# Before running: bytes that would be processed (free)
bq query --dry_run --nouse_legacy_sql \
  'SELECT restaurant_id, SUM(total_amount) FROM `foodrun-prod.core.orders`
   WHERE order_date BETWEEN "2026-12-01" AND "2026-12-16" GROUP BY restaurant_id'

# After running: full job statistics including the execution plan
bq show --format=prettyjson -j <JOB_ID> | less
```

```sql
-- The 20 most expensive queries in slot time, last 7 days
SELECT
  job_id,
  user_email,
  total_slot_ms,
  total_bytes_processed,
  TIMESTAMP_DIFF(end_time, start_time, SECOND) AS seconds,
  SAFE_DIVIDE(total_slot_ms, TIMESTAMP_DIFF(end_time, start_time, MILLISECOND)) AS avg_slots,
  LEFT(query, 200) AS query_start
FROM `region-asia-south1`.INFORMATION_SCHEMA.JOBS_BY_PROJECT
WHERE creation_time > TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 7 DAY)
  AND job_type = 'QUERY'
ORDER BY total_slot_ms DESC
LIMIT 20;
```

In the console, the **Execution details** tab shows each stage: wait, read, compute, write times, rows in/out, and shuffle bytes. Look for:

| What you see | Meaning | Fix |
|---|---|---|
| One stage's max compute time far above average | **Data skew**: one worker got a huge key | Filter or pre-aggregate the hot key; salt it; check for `NULL` keys in joins |
| Large "bytes spilled to disk" in shuffle | Shuffle too big for memory | Filter earlier, aggregate before joining, avoid giant `ARRAY_AGG` |
| Rows out of a join much larger than rows in | Exploding join (many-to-many) | Fix join keys; deduplicate first |
| Most time in "wait" | Not enough slots | More slots, lower concurrency, or run off-peak |
| Huge bytes read from one table | Missing partition/cluster pruning | Add filters on partition and cluster columns |

### F.2 The rules that give the biggest wins

1. **Select only the columns you need.** Storage is columnar. `SELECT *` reads every column. `LIMIT` does **not** reduce bytes scanned on a normal table.
2. **Filter on the partition column with a constant or parameter.** `WHERE order_date = @day` prunes. `WHERE DATE(created_at) = @day` on a table partitioned by `order_date` does not.
3. **Filter on clustering columns in order.** Cluster `orders` by `(restaurant_id, city)`: a filter on `restaurant_id` prunes blocks; a filter on `city` alone prunes less.
4. **Reduce data before joins.** Aggregate or filter each side in a CTE first.
5. **Put the largest table first in joins?** Not needed anymore. The optimizer handles join order and broadcast vs shuffle. Focus on reducing data.
6. **Avoid `ORDER BY` without `LIMIT`** on big results. A full sort runs on one final stage.
7. **Use approximate functions** where exact is not needed: `APPROX_COUNT_DISTINCT`, `APPROX_QUANTILES`, `APPROX_TOP_COUNT`, HyperLogLog++ sketches (`HLL_COUNT.*`) for rolling distinct counts.
8. **Avoid JavaScript UDFs** in hot paths. Use SQL UDFs or built-ins.
9. **Do not use `WITH` CTEs as a cache.** A CTE referenced twice may be evaluated twice. Materialize to a temp table if it is expensive and reused.
10. **Prefer `QUALIFY`** to filter window function results instead of an extra subquery (cleaner, same cost).

### F.3 Partition pruning: good vs bad

```sql
-- GOOD: prunes to 7 partitions
SELECT restaurant_id, COUNT(*) AS orders
FROM `foodrun-prod.core.orders`
WHERE order_date BETWEEN DATE_SUB(@day, INTERVAL 6 DAY) AND @day
GROUP BY restaurant_id;

-- BAD: the filter uses a subquery result; pruning may not happen at plan time
SELECT restaurant_id, COUNT(*) AS orders
FROM `foodrun-prod.core.orders`
WHERE order_date >= (SELECT MAX(order_date) FROM `foodrun-prod.core.orders`) - 7
GROUP BY restaurant_id;

-- BETTER for the "latest week" case: use a script variable
DECLARE latest DATE DEFAULT (SELECT MAX(order_date) FROM `foodrun-prod.core.orders` WHERE order_date > DATE_SUB(CURRENT_DATE(), INTERVAL 30 DAY));
SELECT restaurant_id, COUNT(*) AS orders
FROM `foodrun-prod.core.orders`
WHERE order_date BETWEEN latest - 6 AND latest
GROUP BY restaurant_id;
```

Dynamic pruning on subquery filters does exist in some cases (⚠️ VERIFY), but the dry-run byte estimate will not show it. A variable is predictable.

### F.4 Choosing partition and cluster keys for FoodRun

| Table | Size profile | Partition | Cluster | Why |
|---|---|---|---|---|
| `orders` | Hundreds of millions of rows | `order_date` DAY | `restaurant_id, city` | Most reports filter by date, then restaurant or city |
| `order_items` | Several rows per order | `order_date` DAY (denormalized in) | `order_id, menu_item_id` | Joins to `orders` by `order_id` within the same date range |
| `deliveries` | One per order | `DATE(delivered_at)` DAY | `city, courier_id` | Courier performance per city |
| `courier_pings` (GPS) | Billions per month | `DATE(ping_ts)` DAY, 90-day expiration | `courier_id` | Huge, append-only, short retention |
| `restaurants` | Thousands of rows | None | `city` (optional) | Small dimension; partitioning adds nothing |
| `couriers` | Tens of thousands | None | None | Small dimension |

> ⚠️ Danger: partitioning small tables (under ~1 GB per partition on average, ⚠️ VERIFY guidance) adds metadata overhead and can make queries **slower**. If daily partitions would hold only a few MB, use MONTH partitioning or clustering only.

### F.5 Denormalization with nested and repeated fields

BigQuery is fastest when related data is stored together. Instead of joining `orders` to `order_items` every time, store items as a repeated `STRUCT`:

```sql
CREATE TABLE `foodrun-prod.core.orders_nested`
PARTITION BY order_date
CLUSTER BY restaurant_id
AS
SELECT
  o.order_id, o.order_date, o.restaurant_id, o.city, o.total_amount,
  ARRAY_AGG(STRUCT(i.menu_item_id, i.quantity, i.unit_price)) AS items
FROM `foodrun-prod.core.orders` o
JOIN `foodrun-prod.core.order_items` i USING (order_id)
WHERE o.order_date >= '2026-01-01'
GROUP BY 1, 2, 3, 4, 5;

-- Items per restaurant without a join
SELECT restaurant_id, SUM(item.quantity) AS units
FROM `foodrun-prod.core.orders_nested`, UNNEST(items) AS item
WHERE order_date = '2026-12-16'
GROUP BY restaurant_id;
```

Trade-off: updating a single item means rewriting the whole order row. Good for append-mostly facts, poor for frequently changing children.

### F.6 DML performance

- BigQuery DML rewrites the affected storage blocks. One `UPDATE` touching one row in each of 1,000 partitions rewrites 1,000 blocks.
- **Batch changes**: load the day's changes to a staging table, then run one `MERGE` per batch. Do not run thousands of single-row `UPDATE`s.
- Restrict `MERGE` to the target partitions: put a partition filter in the `ON` clause or a constant date range in the `WHEN MATCHED AND ...` (⚠️ VERIFY pruning rules for `MERGE`).
- Consider `enable_fine_grained_mutations` (C.3) for frequent, small changes.
- For CDC from an OLTP database, consider **Write API CDC upserts** (`_CHANGE_TYPE`) with a primary key and `max_staleness`, or Datastream, instead of hand-written `MERGE`.

```sql
MERGE `foodrun-prod.core.orders` T
USING `foodrun-prod.staging.orders_changes_20261216` S
ON  T.order_id = S.order_id
AND T.order_date BETWEEN '2026-12-10' AND '2026-12-16'      -- limit target partitions
WHEN MATCHED THEN
  UPDATE SET status = S.status, total_amount = S.total_amount
WHEN NOT MATCHED THEN
  INSERT (order_id, order_date, restaurant_id, city, status, total_amount)
  VALUES (S.order_id, S.order_date, S.restaurant_id, S.city, S.status, S.total_amount);
```

### F.7 Unenforced primary and foreign keys

Declaring keys helps the optimizer remove unneeded joins (join elimination) and helps BI tools.

```sql
ALTER TABLE `foodrun-prod.core.restaurants` ADD PRIMARY KEY (restaurant_id) NOT ENFORCED;
ALTER TABLE `foodrun-prod.core.orders`
  ADD CONSTRAINT fk_orders_restaurant FOREIGN KEY (restaurant_id)
  REFERENCES `foodrun-prod.core.restaurants` (restaurant_id) NOT ENFORCED;
```

> ⚠️ Danger: `NOT ENFORCED` means BigQuery trusts you. If duplicates exist in `restaurant_id`, queries that rely on join elimination can return **wrong results**. Test uniqueness in your pipeline (e.g. a dbt `unique` test) before declaring keys.

### F.8 Slot sizing under editions

1. Look at a month of slot usage per hour (`JOBS_TIMELINE`, J.4 metric 1).
2. Baseline ≈ the level you use most of the day (or 0 for spiky workloads).
3. `autoscale_max_slots` ≈ peak minus baseline, rounded up to 50.
4. Watch queue time and `total_slot_ms` after the change. If peak queries are fine and autoscale is rarely at max, lower the max.

```sql
-- Average and P95 slots per hour for the prod project, last 30 days
WITH per_second AS (
  SELECT period_start, SUM(period_slot_ms) / 1000 AS slots
  FROM `region-asia-south1`.INFORMATION_SCHEMA.JOBS_TIMELINE_BY_PROJECT
  WHERE job_creation_time > TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 30 DAY)
  GROUP BY period_start
)
SELECT
  TIMESTAMP_TRUNC(period_start, HOUR) AS hour,
  ROUND(AVG(slots)) AS avg_slots,
  APPROX_QUANTILES(slots, 100)[OFFSET(95)] AS p95_slots
FROM per_second
GROUP BY hour
ORDER BY hour;
```

The Slot Estimator in the console (Capacity management → Slot estimator) does the same and models the effect of more slots (⚠️ VERIFY current console location).

### F.9 Query-level knobs

| Knob | When |
|---|---|
| `priority = BATCH` | Non-urgent jobs that can wait for idle capacity |
| Temporary tables in scripts | Reuse an expensive intermediate result |
| `CREATE TEMP FUNCTION` (SQL) instead of JS UDF | Speed |
| `TABLESAMPLE SYSTEM (1 PERCENT)` | Exploration on huge tables; reduces bytes billed |
| Table preview (`bq head`, console Preview) | Look at data for free |
| `--dry_run` in CI | Catch expensive queries before merge |

**Official docs:** [Optimize query computation](https://cloud.google.com/bigquery/docs/best-practices-performance-compute) · [Query plan explanation](https://cloud.google.com/bigquery/docs/query-plan-explanation) · [Nested and repeated fields](https://cloud.google.com/bigquery/docs/best-practices-performance-nested) · [DML best practices](https://cloud.google.com/bigquery/docs/data-manipulation-language#best_practices) · [Primary and foreign keys](https://cloud.google.com/bigquery/docs/primary-foreign-keys) · [Estimate slot capacity](https://cloud.google.com/bigquery/docs/slot-estimator) · [Change data capture](https://cloud.google.com/bigquery/docs/change-data-capture)

---

## G. Scalability & High Availability

### G.1 How BigQuery scales

| Dimension | How it scales | Your job |
|---|---|---|
| Storage | Unlimited, automatic | Retention rules, layout |
| Compute | On-demand pool or reservation slots + autoscaling | Choose model, set caps |
| Concurrency | Query queues + slots | Separate workloads into reservations |
| Ingestion | Storage Write API, load jobs (parallel by file) | Batch writes; respect per-table limits |
| Readers outside BigQuery | Storage Read API parallel streams | Use Arrow-based readers |

There is no sharding, no read replica and no node count to plan. Scale problems appear as **queueing**, **slot contention** or **quota errors**, not as a node running out of disk.

### G.2 Availability built in

- A **regional** dataset (e.g. `asia-south1`) stores data in two zones of that region (synchronous within the region, ⚠️ VERIFY wording). A zone failure is handled by Google with no action from you.
- A **multi-region** dataset (`US`, `EU`) is stored in one region inside the multi-region, across two zones, with a backup copy in a second region for disaster resilience. Compute is **not** active-active across regions: if the primary region is down, queries fail until Google recovers it. For your own cross-region failover, use replication (G.4). (⚠️ VERIFY current wording on multi-region storage.)
- The service SLA is published (see the SLA page). Pick the SLA level from the page, do not quote numbers in design docs without checking.

### G.3 Recovery tools

| Tool | Protects against | Window | Label |
|---|---|---|---|
| Time travel (`FOR SYSTEM_TIME AS OF`) | Bad DML, accidental deletes, dropped tables (undelete) | 2–7 days (dataset setting) | Native |
| Fail-safe | Disasters after time travel expires; recover via support / undelete | 7 days after time travel | Native (managed) |
| Table snapshots | Point-in-time copy you keep as long as you want | Until snapshot expiration | Native |
| Table clones | Writable copy, billed for changed bytes only | Until deleted | Native |
| Cross-region dataset replication | Region outage (read replica in second region) | Continuous, asynchronous | Native (⚠️ VERIFY edition requirement) |
| Managed disaster recovery (failover reservations) | Region outage for compute **and** storage, with planned/unplanned failover | Continuous | Native (paid edition / license): Enterprise Plus |
| Export to Cloud Storage (Avro/Parquet) | Account-level mistakes, long-term archive, leaving GCP | Your schedule | Native + external storage |
| Data Transfer Service dataset copy | Copy datasets across regions/projects on a schedule | Scheduled | Native |

```sql
-- Undo a bad update: read the table as it was one hour ago
CREATE OR REPLACE TABLE `foodrun-prod.core.orders_restore` AS
SELECT * FROM `foodrun-prod.core.orders`
  FOR SYSTEM_TIME AS OF TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 1 HOUR)
WHERE order_date >= '2026-12-01';

-- Daily snapshot kept for 30 days
CREATE SNAPSHOT TABLE `foodrun-prod.backups.orders_20261217`
CLONE `foodrun-prod.core.orders`
OPTIONS (expiration_timestamp = TIMESTAMP_ADD(CURRENT_TIMESTAMP(), INTERVAL 30 DAY));
```

```bash
# Restore a deleted table from time travel (table decorator in ms since epoch)
bq cp foodrun-prod:core.couriers@1765929600000 foodrun-prod:core.couriers_restored
```

### G.4 Cross-region replication

```sql
-- Add a secondary replica of the dataset in another region
ALTER SCHEMA `foodrun-prod.core`
ADD REPLICA `asia-southeast1`
OPTIONS (location = 'asia-southeast1');

-- Promote the replica to primary (planned switchover / during an outage)
ALTER SCHEMA `foodrun-prod.core`
SET OPTIONS (primary_replica = 'asia-southeast1');
```

(⚠️ VERIFY exact syntax, and that cross-region replication billing includes replication and storage in both regions.)

With **managed disaster recovery** (Enterprise Plus), you pair a reservation with a secondary location (a *failover reservation*) and fail over compute and the replicated datasets together.

> ⚠️ Danger: replication is **asynchronous**. On an unplanned failover, writes from the last minutes may be missing in the secondary. Note this as your RPO and make pipelines able to replay from the source (Pub/Sub, Cloud Storage landing files).

### G.5 RPO / RTO options

| Scenario | Approach | RPO | RTO | Type |
|---|---|---|---|---|
| Someone runs a bad `DELETE` | Time travel restore | 0 (any point in window) | Minutes | built-in |
| Table dropped by mistake | Undelete from time travel (`bq cp table@time`) | 0 | Minutes | built-in |
| Mistake found after 7 days | Restore from daily snapshot | Up to 24 h | Minutes–hours | built-in (you schedule snapshots) |
| Mistake found after time travel + 7 days | Fail-safe via Google support | Varies | Hours–days | built-in (managed, not self-service) ⚠️ VERIFY |
| Zone failure | Automatic | 0 | Near 0 | built-in |
| Region outage, read access needed | Cross-region replica, query in secondary | Minutes (async lag) | Minutes after promotion | built-in (replication billed) ⚠️ VERIFY edition |
| Region outage, full read/write + compute | Managed DR with failover reservation | Minutes (async lag) | Minutes | paid-managed only (Enterprise Plus) |
| Project deleted / org-level disaster | Exports to Cloud Storage in another project, bucket with retention lock | Export interval | Hours–days (reload) | requires external infra |
| Leaving Google Cloud | Parquet/Avro exports to another cloud | Export interval | Days | requires external infra |

### G.6 Scaling ingestion

| Method | Throughput profile | Notes |
|---|---|---|
| Load jobs (batch) | Very high; free with the shared pool (on-demand) | 1,500 load jobs per table per day; 100,000 per project per day. Group files, do not load one file per job. |
| Storage Write API default stream | High (see D.8 limits) | At-least-once; cheapest streaming path (⚠️ VERIFY: includes free tier per month) |
| Storage Write API committed/pending | High | Exactly-once with offsets |
| Legacy streaming (`insertAll`) | Lower, more expensive | Avoid for new pipelines |
| Pub/Sub BigQuery subscription | Managed, no code | Good for events from apps; schema must match |
| Dataflow / Datastream | Managed pipelines | CDC from MySQL/PostgreSQL/Oracle (Datastream) |

### G.7 Scaling many teams

- One **admin project** holds reservations. Each team's project is assigned to the right reservation.
- **Idle slot sharing** lets teams borrow each other's unused baseline (Enterprise and above).
- Org-level **custom quotas** cap on-demand projects that are not on reservations.
- Use **Analytics Hub / BigQuery sharing** to share datasets with other teams or companies without copying.

**Official docs:** [Data availability and durability](https://cloud.google.com/bigquery/docs/reliability-intro) · [Time travel and fail-safe](https://cloud.google.com/bigquery/docs/time-travel) · [Table snapshots](https://cloud.google.com/bigquery/docs/table-snapshots-intro) · [Table clones](https://cloud.google.com/bigquery/docs/table-clones-intro) · [Cross-region dataset replication](https://cloud.google.com/bigquery/docs/data-replication) · [Managed disaster recovery](https://cloud.google.com/bigquery/docs/managed-disaster-recovery) · [BigQuery SLA](https://cloud.google.com/bigquery/sla) · [Batch loading](https://cloud.google.com/bigquery/docs/batch-loading-data)

---

## H. Resource Utilization & Cost Optimization

The BigQuery bill has two main parts, **compute** and **storage**, plus smaller items (streaming ingestion, Storage Read API, BI Engine, replication, network egress). This guide gives no prices. Always check the [pricing page](https://cloud.google.com/bigquery/pricing) for your region and edition.

### H.1 Where the money goes

| Bill line | What drives it | Main lever |
|---|---|---|
| On-demand queries | Bytes processed (per TiB, with a 10 MB minimum per table referenced, ⚠️ VERIFY) | Partition/cluster pruning, column selection, `maximum_bytes_billed`, quotas |
| Editions compute | Slot-hours (baseline + autoscaled) | Right-size baseline, cap autoscale, commitments for steady baseline |
| Active storage | Bytes in tables/partitions modified in the last 90 days | Expiration, physical billing, drop unused tables |
| Long-term storage | Bytes unmodified for 90 days (about half the active price, see pricing page) | Avoid touching old partitions (any DML resets the 90-day clock for that partition) |
| Time travel + fail-safe (physical billing only) | Changed/deleted bytes kept for recovery | Shorter `max_time_travel_hours` on high-churn datasets |
| Streaming ingestion | Bytes ingested (Write API cheaper than legacy `insertAll`) | Use Write API or batch loads |
| Storage Read API | Bytes read by external tools | Read only needed columns/rows (`selected_fields`, `row_restriction`) |
| BI Engine | GiB reserved | Size from usage; `preferred_tables` |
| Cross-region replication / egress | Bytes copied out of the region | Replicate only datasets that need DR |

### H.2 On-demand or editions?

| Signal | Lean to on-demand | Lean to editions |
|---|---|---|
| Workload shape | Spiky, small, unpredictable | Steady, all day, many teams |
| Query style | Highly selective (few bytes, heavy compute is rare) | Scans many bytes but is CPU-light |
| Need cost ceiling | Quotas + `maximum_bytes_billed` | `autoscale_max_slots` caps spend |
| Need isolation between teams | Limited (shared per-project pool) | Reservations per workload |
| Need features (CMEK, DR) | Some features not available (⚠️ VERIFY which) | Enterprise / Enterprise Plus |

A practical method: for 30 days, compute both the on-demand cost (sum of `total_bytes_billed`) and the slot-hours you would need (sum of `total_slot_ms`), apply prices from the pricing page, and compare. You can mix: keep ad-hoc analysts on-demand with quotas and put scheduled ETL on an autoscaling reservation.

```sql
-- 30 days: bytes billed (on-demand view) and slot-hours (editions view) per project
SELECT
  project_id,
  ROUND(SUM(total_bytes_billed) / POW(1024, 4), 2) AS tib_billed,
  ROUND(SUM(total_slot_ms) / 1000 / 3600, 1)       AS slot_hours
FROM `region-asia-south1`.INFORMATION_SCHEMA.JOBS_BY_ORGANIZATION
WHERE creation_time > TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 30 DAY)
  AND job_type = 'QUERY'
  AND state = 'DONE'
GROUP BY project_id
ORDER BY tib_billed DESC;
```

> ⚠️ Danger: `total_slot_ms` measures slots *used*. Autoscaled reservations bill slots *allocated*, which is higher because of 50-slot steps and the minimum scale-down time. Expect the editions bill to be above the "slot_hours" estimate, often by a large margin for spiky loads. Model with the Slot Estimator before switching.

### H.3 Cost guard rails (set these on day one)

1. `maximum_bytes_billed` in every scheduled query, BI connection and `~/.bigqueryrc`.
2. Custom quotas: query usage per day per project and per user (C.7).
3. `require_partition_filter = true` on all large partitioned tables.
4. Budget alerts in Cloud Billing, at 50 % / 90 % / 100 % of expected monthly spend, sent to a Pub/Sub topic or email.
5. Labels on datasets and jobs (`team`, `env`, `pipeline`) so billing export can split cost.
6. `autoscale_max_slots` on every reservation (never "unlimited").
7. Billing export to BigQuery, with a weekly report.

### H.4 Storage optimizations

```sql
-- Biggest tables, with logical vs physical size and long-term share
SELECT
  table_schema,
  table_name,
  ROUND(total_logical_bytes  / POW(1024, 3), 1) AS logical_gib,
  ROUND(total_physical_bytes / POW(1024, 3), 1) AS physical_gib,
  ROUND(long_term_logical_bytes / NULLIF(total_logical_bytes, 0) * 100) AS pct_long_term,
  ROUND(time_travel_physical_bytes / POW(1024, 3), 1) AS time_travel_gib,
  ROUND(fail_safe_physical_bytes  / POW(1024, 3), 1) AS fail_safe_gib
FROM `region-asia-south1`.INFORMATION_SCHEMA.TABLE_STORAGE_BY_PROJECT
ORDER BY total_logical_bytes DESC
LIMIT 25;
```

- Set `partition_expiration_days` on event tables (`courier_pings`: 90 days).
- Set `default_table_expiration_days` on `scratch` and `staging`.
- Do not rewrite whole tables daily (`CREATE OR REPLACE TABLE` of a 5-year history) when only recent days change. It resets long-term pricing for every partition. Use `MERGE` or partition-level replace (`bq cp ... table$20261216` or `INSERT OVERWRITE`-style delete + insert on one partition).
- Delete stale snapshots and clones.

### H.5 Compute optimizations

- Kill `SELECT *` on wide tables. Create narrow views for common use.
- Replace repeated heavy dashboard queries with MVs or a scheduled summary table.
- Move nightly ETL to `BATCH` priority or to its own reservation, so it does not fight BI for slots.
- Remove duplicate pipelines (two teams computing the same mart).
- Use `JOBS` to find scheduled queries that nobody reads (destination table not queried in 30 days).

### H.6 Commitments

Commit only to slots you would run 24×7 anyway (your baseline). Commitments are 1-year or 3-year and give a discount over pay-as-you-go slot pricing (see pricing page). They cannot be cancelled early.

```bash
bq mk --project_id=foodrun-admin --location=asia-south1 \
  --capacity_commitment --edition=ENTERPRISE --plan=ANNUAL --slots=100
```

> ⚠️ Danger: buying a commitment does not automatically assign slots anywhere. Create or resize a reservation with baseline slots, otherwise you pay for committed slots nobody uses (they only flow as idle slots if sharing is enabled).

### H.7 Logical vs physical storage billing

Physical billing charges compressed bytes, at a higher price per byte than logical billing (see pricing page), and **also charges time-travel and fail-safe bytes**. It saves money when data compresses well (common for event data and repetitive strings) and changes rarely.

```sql
-- Forecast per dataset: compare compression ratio with the price ratio from the pricing page
SELECT
  table_schema AS dataset,
  ROUND(SUM(active_logical_bytes)    / POW(1024, 3)) AS active_logical_gib,
  ROUND(SUM(long_term_logical_bytes) / POW(1024, 3)) AS lt_logical_gib,
  ROUND(SUM(active_physical_bytes)   / POW(1024, 3)) AS active_physical_gib,   -- includes time travel
  ROUND(SUM(long_term_physical_bytes)/ POW(1024, 3)) AS lt_physical_gib,
  ROUND(SUM(fail_safe_physical_bytes)/ POW(1024, 3)) AS fail_safe_gib,
  ROUND(SAFE_DIVIDE(SUM(total_logical_bytes), SUM(total_physical_bytes)), 1) AS compression_ratio
FROM `region-asia-south1`.INFORMATION_SCHEMA.TABLE_STORAGE_BY_PROJECT
GROUP BY dataset
ORDER BY active_logical_gib DESC;
```

Rule of thumb: if `compression_ratio` is clearly above the physical/logical price ratio **and** time-travel + fail-safe bytes are small, switch that dataset to `PHYSICAL`. Do it per dataset, not globally.

### H.8 Waste Hunt

Run these checks monthly. Each one finds money or slots that bring no value.

- [ ] **Queries that scan the most bytes** (top 20 on-demand costs; look for missing partition filters and `SELECT *`):
  ```sql
  SELECT user_email, LEFT(query, 150) AS q, ROUND(SUM(total_bytes_billed)/POW(1024,4),2) AS tib, COUNT(*) AS runs
  FROM `region-asia-south1`.INFORMATION_SCHEMA.JOBS_BY_PROJECT
  WHERE creation_time > TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 30 DAY) AND job_type='QUERY'
  GROUP BY user_email, q ORDER BY tib DESC LIMIT 20;
  ```
- [ ] **Large tables without partitioning or clustering** (biggest pruning opportunities):
  ```sql
  SELECT t.table_schema, t.table_name, ROUND(s.total_logical_bytes/POW(1024,3)) AS gib
  FROM `foodrun-prod.region-asia-south1`.INFORMATION_SCHEMA.TABLES t
  JOIN `region-asia-south1`.INFORMATION_SCHEMA.TABLE_STORAGE_BY_PROJECT s
    ON s.table_schema = t.table_schema AND s.table_name = t.table_name
  WHERE t.table_type = 'BASE TABLE'
    AND NOT EXISTS (SELECT 1 FROM `foodrun-prod.region-asia-south1`.INFORMATION_SCHEMA.COLUMNS c
                    WHERE c.table_schema = t.table_schema AND c.table_name = t.table_name
                      AND (c.is_partitioning_column = 'YES' OR c.clustering_ordinal_position IS NOT NULL))
    AND s.total_logical_bytes > POW(1024,3) * 10
  ORDER BY gib DESC;
  ```
- [ ] **Tables nobody reads** (no query referenced them in 90 days; candidates to archive or delete):
  ```sql
  WITH used AS (
    SELECT DISTINCT ref.dataset_id, ref.table_id
    FROM `region-asia-south1`.INFORMATION_SCHEMA.JOBS_BY_PROJECT, UNNEST(referenced_tables) ref
    WHERE creation_time > TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 90 DAY))
  SELECT s.table_schema, s.table_name, ROUND(s.total_logical_bytes/POW(1024,3)) AS gib
  FROM `region-asia-south1`.INFORMATION_SCHEMA.TABLE_STORAGE_BY_PROJECT s
  LEFT JOIN used u ON u.dataset_id = s.table_schema AND u.table_id = s.table_name
  WHERE u.table_id IS NULL AND s.deleted = FALSE
  ORDER BY gib DESC LIMIT 50;
  ```
- [ ] **Scratch tables without expiration** (should disappear on their own):
  ```sql
  SELECT table_schema, table_name, creation_time
  FROM `foodrun-prod.region-asia-south1`.INFORMATION_SCHEMA.TABLES t
  WHERE table_schema IN ('scratch', 'staging', 'tmp')
    AND NOT EXISTS (SELECT 1 FROM `foodrun-prod.region-asia-south1`.INFORMATION_SCHEMA.TABLE_OPTIONS o
                    WHERE o.table_schema = t.table_schema AND o.table_name = t.table_name
                      AND o.option_name = 'expiration_timestamp');
  ```
- [ ] **Scheduled queries whose output nobody reads** (written daily, never queried):
  ```sql
  WITH writes AS (
    SELECT destination_table.dataset_id AS ds, destination_table.table_id AS tbl, COUNT(*) AS runs,
           SUM(total_slot_ms) AS slot_ms
    FROM `region-asia-south1`.INFORMATION_SCHEMA.JOBS_BY_PROJECT
    WHERE creation_time > TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 30 DAY)
      AND destination_table.table_id IS NOT NULL AND NOT STARTS_WITH(destination_table.dataset_id, '_')
    GROUP BY ds, tbl),
  reads AS (
    SELECT DISTINCT ref.dataset_id AS ds, ref.table_id AS tbl
    FROM `region-asia-south1`.INFORMATION_SCHEMA.JOBS_BY_PROJECT, UNNEST(referenced_tables) ref
    WHERE creation_time > TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 30 DAY))
  SELECT w.* FROM writes w LEFT JOIN reads r USING (ds, tbl) WHERE r.tbl IS NULL ORDER BY slot_ms DESC;
  ```
- [ ] **Low cache-hit rate on dashboards** (same SQL re-run without cache):
  ```sql
  SELECT labels.value AS dashboard, COUNTIF(cache_hit) / COUNT(*) AS hit_rate, COUNT(*) AS runs
  FROM `region-asia-south1`.INFORMATION_SCHEMA.JOBS_BY_PROJECT, UNNEST(labels) labels
  WHERE creation_time > TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 7 DAY) AND labels.key = 'dashboard'
  GROUP BY dashboard ORDER BY runs DESC;
  ```
- [ ] **Idle baseline slots** (reservation baseline far above what is used):
  ```sql
  SELECT reservation_id,
         ROUND(AVG(period_slot_ms) / 1000) AS avg_slots_used_per_second_bucket
  FROM `region-asia-south1`.INFORMATION_SCHEMA.JOBS_TIMELINE_BY_ORGANIZATION
  WHERE job_creation_time > TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 7 DAY)
  GROUP BY reservation_id;
  -- Compare with slot_capacity in INFORMATION_SCHEMA.RESERVATIONS (run in foodrun-admin)
  ```
- [ ] **Autoscale stuck at max** (cap too low → slow, or runaway query → waste):
  ```sql
  SELECT change_timestamp, reservation_name, slot_capacity, autoscale.current_slots, autoscale.max_slots
  FROM `foodrun-admin.region-asia-south1`.INFORMATION_SCHEMA.RESERVATION_CHANGES
  WHERE change_timestamp > TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 7 DAY)
  ORDER BY change_timestamp DESC;   -- ⚠️ VERIFY column names
  ```
- [ ] **BI Engine capacity not used** (mode DISABLED most of the time): run the query in E.3. If FULL + PARTIAL is a small share, shrink or remove the reservation.
- [ ] **Datasets on the wrong storage billing model** (compression ratio high, still LOGICAL): run the query in H.7, then
  ```sql
  SELECT schema_name, option_value
  FROM `foodrun-prod.region-asia-south1`.INFORMATION_SCHEMA.SCHEMATA_OPTIONS
  WHERE option_name = 'storage_billing_model';
  ```
- [ ] **High time-travel bytes on churn-heavy datasets** (staging rewritten every hour):
  ```sql
  SELECT table_schema, ROUND(SUM(time_travel_physical_bytes)/POW(1024,3)) AS tt_gib
  FROM `region-asia-south1`.INFORMATION_SCHEMA.TABLE_STORAGE_BY_PROJECT
  GROUP BY table_schema ORDER BY tt_gib DESC;
  ```
- [ ] **Legacy streaming inserts still in use** (move to Storage Write API):
  ```sql
  SELECT dataset_id, table_id, SUM(total_input_bytes)/POW(1024,3) AS gib, SUM(total_rows) AS rows
  FROM `region-asia-south1`.INFORMATION_SCHEMA.STREAMING_TIMELINE_BY_PROJECT
  WHERE start_timestamp > TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 7 DAY)
  GROUP BY dataset_id, table_id ORDER BY gib DESC;
  ```
- [ ] **Old snapshots and clones** (no expiration, created long ago):
  ```sql
  SELECT table_schema, table_name, creation_time, snapshot_time_ms
  FROM `foodrun-prod.region-asia-south1`.INFORMATION_SCHEMA.TABLES
  WHERE table_type IN ('SNAPSHOT', 'CLONE') AND creation_time < TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 90 DAY);
  ```
- [ ] **Google's own recommendations** (partition/cluster suggestions, MV suggestions, slot recommendations):
  ```sql
  SELECT recommender, subtype, primary_impact, description
  FROM `foodrun-prod.region-asia-south1`.INFORMATION_SCHEMA.RECOMMENDATIONS
  ORDER BY last_updated_time DESC;   -- ⚠️ VERIFY column names
  ```
- [ ] **Queries failing late** (slots spent then error, e.g. resources exceeded after 40 minutes):
  ```sql
  SELECT error_result.reason, COUNT(*) AS jobs, ROUND(SUM(total_slot_ms)/3.6e6,1) AS wasted_slot_hours
  FROM `region-asia-south1`.INFORMATION_SCHEMA.JOBS_BY_PROJECT
  WHERE creation_time > TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 30 DAY) AND error_result IS NOT NULL
  GROUP BY 1 ORDER BY wasted_slot_hours DESC;
  ```

**Official docs:** [BigQuery pricing](https://cloud.google.com/bigquery/pricing) · [Control costs](https://cloud.google.com/bigquery/docs/best-practices-costs) · [Storage billing models](https://cloud.google.com/bigquery/docs/datasets-intro#dataset_storage_billing_models) · [Capacity commitments](https://cloud.google.com/bigquery/docs/reservations-commitments) · [TABLE_STORAGE view](https://cloud.google.com/bigquery/docs/information-schema-table-storage) · [Recommendations](https://cloud.google.com/bigquery/docs/recommendations-intro) · [Billing export to BigQuery](https://cloud.google.com/billing/docs/how-to/export-data-bigquery)

---

## I. Security & Access Management

BigQuery has no database users or passwords. Every request is made by a **Google identity** (user, group, service account, or federated workload identity) and checked against **IAM**. The basic GRANT and row-access commands are in [the command file](../bigquery.md). This section explains the model and the production setup.

### I.1 Security layers

| Layer | Controls | Label |
|---|---|---|
| Identity | Google accounts, Groups, service accounts, Workforce/Workload Identity Federation | `Native` |
| Authorization | IAM roles at org / folder / project / dataset / table / routine level; SQL `GRANT` / `REVOKE` | `Native` |
| Row level | Row access policies (`CREATE ROW ACCESS POLICY`) | `Native` |
| Column level | Policy tags (Data Catalog / Dataplex taxonomies) + fine-grained reader role | `Native` |
| Masking | Dynamic data masking rules on policy tags (hash, nullify, default value, custom routine) | `Native (paid edition / license)` (Enterprise or higher, ⚠️ VERIFY) |
| Sharing without copying | Authorized views, authorized datasets, authorized routines | `Native` |
| Network perimeter | VPC Service Controls | `Native` (Google Cloud feature) |
| Encryption at rest | Google-managed keys (default) or CMEK via Cloud KMS | `Native`; CMEK needs Enterprise Plus for reservation-backed queries in some cases (⚠️ VERIFY) |
| Encryption in transit | TLS everywhere | `Native` |
| Column encryption | AEAD functions (`AEAD.ENCRYPT`, `DETERMINISTIC_ENCRYPT`) with keysets, optionally KMS-wrapped | `Native` |
| Audit | Cloud Audit Logs (Admin Activity always on; Data Access for BigQuery on by default, ⚠️ VERIFY) | `Native` |
| Clean rooms | BigQuery data clean rooms (via sharing) with analysis rules | `Native (paid edition / license)` (⚠️ VERIFY edition) |
| Data loss prevention | Sensitive Data Protection (DLP) profiling of tables | `Managed-service only` (separate Google Cloud service) |

### I.2 IAM roles you will use

| Role | Give to | Can do |
|---|---|---|
| `roles/bigquery.jobUser` | Anyone who runs queries in a project | Create jobs (queries, loads) in **that** project; does not grant data access |
| `roles/bigquery.user` | Analysts who also create their own datasets | jobUser + create datasets + list datasets |
| `roles/bigquery.dataViewer` | Readers of a dataset | Read tables and views |
| `roles/bigquery.dataEditor` | Pipelines writing to a dataset | Read + write + create tables |
| `roles/bigquery.dataOwner` | Dataset owners (rare) | Plus manage dataset IAM |
| `roles/bigquery.metadataViewer` | Catalog tools | See schemas, not data |
| `roles/bigquery.resourceViewer` / `resourceEditor` / `resourceAdmin` | Platform team | View / manage reservations and assignments |
| `roles/bigquery.admin` | Break-glass only | Everything |
| `roles/bigquery.readSessionUser` | Spark / external readers | Create Storage Read API sessions |
| `roles/datacatalog.categoryFineGrainedReader` | Few trusted readers | See raw values of policy-tagged columns |
| `roles/bigquerydatapolicy.maskedReader` | Analysts | See masked values of tagged columns |

The key idea: **running a query** (jobUser in the billing project) and **reading data** (dataViewer on the dataset) are separate grants. This lets FoodRun bill each team's queries to its own project while data lives in `foodrun-prod`.

```sql
-- Analysts can read marts; ETL service account can write core
GRANT `roles/bigquery.dataViewer`
  ON SCHEMA `foodrun-prod.marts`
  TO "group:analysts@foodrun.example";

GRANT `roles/bigquery.dataEditor`
  ON SCHEMA `foodrun-prod.core`
  TO "serviceAccount:etl@foodrun-prod.iam.gserviceaccount.com";

-- Table-level: only finance can read the payouts table
GRANT `roles/bigquery.dataViewer`
  ON TABLE `foodrun-prod.core.courier_payouts`
  TO "group:finance@foodrun.example";
```

> ⚠️ Danger: basic roles (`roles/owner`, `roles/editor`, `roles/viewer`) on a project give broad BigQuery access to every dataset in it. Do not use them for people. Grant BigQuery roles to **Google Groups**, not individual users, so leavers lose access when removed from the group.

### I.3 Authorized views, datasets and routines

Use these to share a **result** without sharing the source tables.

```sql
-- 1. A view in a separate "shared" dataset
CREATE OR REPLACE VIEW `foodrun-prod.shared.restaurant_daily_orders` AS
SELECT restaurant_id, DATE(created_at) AS order_date, COUNT(*) AS orders
FROM `foodrun-prod.core.orders`
GROUP BY 1, 2;
```

```bash
# 2. Authorize the view on the source dataset (bq: edit dataset access JSON)
bq show --format=prettyjson foodrun-prod:core > /tmp/core_access.json
# add to "access": {"view": {"projectId":"foodrun-prod","datasetId":"shared","tableId":"restaurant_daily_orders"}}
bq update --source /tmp/core_access.json foodrun-prod:core

# 3. Partners get dataViewer on "shared" only; they never see core.orders
```

- **Authorized dataset:** authorize a whole dataset of views at once (new views work without re-authorizing).
- **Authorized routine:** a table function or UDF that may read source data on behalf of the caller.

### I.4 Row-level security

```sql
-- Restaurant partners see only their own orders
CREATE OR REPLACE ROW ACCESS POLICY partner_rows
ON `foodrun-prod.core.orders`
GRANT TO ("group:partner-r101@foodrun.example")
FILTER USING (restaurant_id = 'R101');

-- Internal analysts see everything
CREATE OR REPLACE ROW ACCESS POLICY all_rows
ON `foodrun-prod.core.orders`
GRANT TO ("group:analysts@foodrun.example")
FILTER USING (TRUE);

SELECT * FROM `foodrun-prod.core.INFORMATION_SCHEMA.ROW_ACCESS_POLICIES`
WHERE table_name = 'orders';   -- ⚠️ VERIFY view name and scope
```

> ⚠️ Danger: once a table has **any** row access policy, users not named in any policy see **zero rows** (no error). Always add an explicit "all rows" policy for internal readers when you add the first restrictive one. Also, row policies can disable some features for that table (e.g. some caching and BI Engine acceleration, ⚠️ VERIFY current list).

### I.5 Column-level security and masking

1. Create a **taxonomy** with policy tags (e.g. `PII > high: phone, email`, `PII > medium: address`).
2. Attach tags to columns (`customers.phone`, `customers.email`, `deliveries.drop_address`).
3. Grant **Fine-Grained Reader** to the few who need raw values.
4. Add **data policies** (masking rules) and grant **Masked Reader** to analysts: they see `SHA256` hashes or `NULL` instead of an error.

```bash
# Attach a policy tag through the schema JSON (column-level)
bq show --schema --format=prettyjson foodrun-prod:core.customers > /tmp/customers_schema.json
# edit: "policyTags": {"names": ["projects/foodrun-prod/locations/asia-south1/taxonomies/123/policyTags/456"]}
bq update foodrun-prod:core.customers /tmp/customers_schema.json
```

Readers without either role get an **access denied** error when they select a protected column (`SELECT *` fails; `SELECT * EXCEPT (phone, email)` works).

### I.6 Encryption with CMEK

```sql
CREATE SCHEMA `foodrun-prod.core_secure`
OPTIONS (
  location = 'asia-south1',
  default_kms_key_name = 'projects/foodrun-kms/locations/asia-south1/keyRings/bq/cryptoKeys/core'
);
```

- The KMS key must be in the **same location** as the dataset.
- The BigQuery service account (`bq-PROJECT_NUMBER@bigquery-encryption.iam.gserviceaccount.com`) needs `cloudkms.cryptoKeyEncrypterDecrypter` on the key.
- An org policy can **require** CMEK for new datasets (`constraints/gcp.restrictNonCmekServices`).

> ⚠️ Danger: if the key is disabled or destroyed, the data is unreadable, and that includes time travel and snapshots. Key destruction is effectively data deletion. Protect KMS keys with separate admin roles and key-destruction delays.

### I.7 Network and perimeter

- **VPC Service Controls** put `bigquery.googleapis.com` inside a perimeter, so a stolen credential cannot copy data to a project outside it. Plan ingress/egress rules for BI tools, Dataflow and sharing before you turn it on (start in dry-run mode).
- **Private Google Access / Private Service Connect** let workloads in a VPC reach BigQuery APIs without public internet.
- BigQuery has no IP allow-list on the service itself. Use VPC-SC access levels for IP- or device-based rules.

### I.8 Service accounts and keys

- One service account per pipeline (`sa-ingest-orders`, `sa-dbt-marts`), with only the roles it needs.
- Prefer **no keys**: attach the account to Cloud Run / GKE (Workload Identity) / Composer, or use **Workload Identity Federation** for GitHub Actions and other clouds.
- Block key creation with the org policy `iam.disableServiceAccountKeyCreation`.
- Use **service account impersonation** for humans who need to test as a pipeline.

### I.9 Audit logging

| Log | What it records | On by default? |
|---|---|---|
| Admin Activity | Dataset/table/IAM/reservation changes | Yes, cannot be disabled |
| Data Access | Queries, reads, table data changes (job inserts, `tabledata.list`) | Yes for BigQuery (⚠️ VERIFY) |
| System Event | Table expiration, system actions | Yes |
| Policy Denied | VPC-SC denials | Yes |

Route logs with a **log sink** to a BigQuery dataset in a separate, locked-down `foodrun-security` project, so admins of `foodrun-prod` cannot delete them.

```sql
-- Who read the customers table in the last 7 days (from an audit-log sink, v2 schema)
SELECT
  protopayload_auditlog.authenticationInfo.principalEmail AS who,
  COUNT(*) AS reads
FROM `foodrun-security.audit.cloudaudit_googleapis_com_data_access`
WHERE timestamp > TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 7 DAY)
  AND protopayload_auditlog.metadataJson LIKE '%customers%'
GROUP BY who ORDER BY reads DESC;   -- ⚠️ VERIFY table and field names of your sink
```

### I.10 Data sharing and clean rooms

- **BigQuery sharing** (formerly Analytics Hub) publishes **listings** of datasets to subscribers in other projects/orgs. The subscriber gets a read-only linked dataset; no copy, and the subscriber pays for their own queries.
- **Data clean rooms** add **analysis rules** (aggregation threshold, differential privacy, list overlap) so partners can join FoodRun data with their own without seeing row-level records.
- Egress controls on a listing can block export and copy of the shared data.

### I.11 Security baseline for FoodRun

- [ ] Org policies: restrict resource locations, disable SA key creation, require CMEK where needed.
- [ ] No basic roles for humans; groups only.
- [ ] Separate projects for prod data, team billing, reservations admin, security logs.
- [ ] Policy tags on all PII columns; masking for analysts.
- [ ] Row access policies on partner-facing tables, with an explicit "all rows" policy for staff.
- [ ] Audit log sink to a locked project; alert on IAM changes on `core`.
- [ ] VPC-SC perimeter around prod after a dry-run period.

**Official docs:** [Access control (IAM)](https://cloud.google.com/bigquery/docs/access-control) · [Authorized views](https://cloud.google.com/bigquery/docs/authorized-views) · [Row-level security](https://cloud.google.com/bigquery/docs/row-level-security-intro) · [Column-level access control](https://cloud.google.com/bigquery/docs/column-level-security-intro) · [Data masking](https://cloud.google.com/bigquery/docs/column-data-masking-intro) · [CMEK](https://cloud.google.com/bigquery/docs/customer-managed-encryption) · [VPC Service Controls](https://cloud.google.com/vpc-service-controls/docs/supported-products#table_bigquery) · [Audit logs](https://cloud.google.com/bigquery/docs/reference/auditlogs) · [Data clean rooms](https://cloud.google.com/bigquery/docs/data-clean-rooms)

---

## J. Monitoring & Observability

BigQuery has no hosts to watch. You monitor **jobs**, **slots**, **storage**, **ingestion** and **errors**. There are four main tools:

| Tool | Best for | Latency | Label |
|---|---|---|---|
| `INFORMATION_SCHEMA` views (JOBS, JOBS_TIMELINE, RESERVATIONS, TABLE_STORAGE, WRITE_API_TIMELINE, STREAMING_TIMELINE) | Detailed SQL analysis, 180-day history for jobs (⚠️ VERIFY retention) | Seconds to minutes | `Native` |
| Cloud Monitoring metrics (`bigquery.googleapis.com/...`, `bigquerystorage.googleapis.com/...`) | Dashboards and alerting | ~1–3 min | `Native` |
| Admin resource charts and Monitoring page in the console | Slot usage per reservation/project, job concurrency, quickly | Minutes | `Native` |
| Cloud Audit Logs | Who did what; feeding SIEM | Near real time | `Native` |
| Query execution graph | One query's stages, skew, spills | Per query | `Native` |
| Grafana / Datadog / other APM via Monitoring API | Unified dashboards | Minutes | `External tool (OSS)` / `External tool (commercial)` |

### J.1 INFORMATION_SCHEMA basics

- Regional: always write `` `region-asia-south1`.INFORMATION_SCHEMA.JOBS_BY_PROJECT `` (or `JOBS` as a shorter alias).
- `JOBS_BY_USER` (your jobs), `JOBS_BY_PROJECT`, `JOBS_BY_FOLDER`, `JOBS_BY_ORGANIZATION` (needs org-level permission).
- `JOBS_TIMELINE_*` has one row per job per second with `period_slot_ms`: use it for slot usage over time.
- Querying INFORMATION_SCHEMA is itself a billable query (on-demand minimum bytes apply, ⚠️ VERIFY). Filter on `creation_time` / `job_creation_time` because those are partition columns.

### J.2 Cloud Monitoring metrics

| Metric | Meaning |
|---|---|
| `bigquery.googleapis.com/slots/allocated` | Slots in use, filterable by project, reservation, job type |
| `bigquery.googleapis.com/slots/total_available` | Slots available (⚠️ VERIFY) |
| `bigquery.googleapis.com/job/num_in_flight` | Running jobs |
| `bigquery.googleapis.com/query/count` | Queries in flight |
| `bigquery.googleapis.com/query/execution_times` | Distribution of query run times |
| `bigquery.googleapis.com/query/scanned_bytes_billed` | Bytes billed (on-demand cost signal) |
| `bigquery.googleapis.com/storage/stored_bytes` | Bytes stored per dataset/table |
| `bigquery.googleapis.com/storage/uploaded_bytes` | Bytes ingested |
| `bigquerystorage.googleapis.com/write/append_bytes`, `.../write/concurrent_connections` | Storage Write API traffic and connections (⚠️ VERIFY names) |

### J.3 Slot usage over time

```sql
-- Average and peak slots per minute, last 24 hours (per reservation)
SELECT
  TIMESTAMP_TRUNC(period_start, MINUTE) AS minute,
  reservation_id,
  ROUND(SUM(period_slot_ms) / 60000)  AS avg_slots   -- slot_ms in a 60 s window / 60,000
FROM `region-asia-south1`.INFORMATION_SCHEMA.JOBS_TIMELINE_BY_PROJECT
WHERE job_creation_time > TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 1 DAY)
  AND period_start      > TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 1 DAY)
GROUP BY minute, reservation_id
ORDER BY minute;
```

### J.4 Top 15 metrics

| # | Metric | Why it matters | Source / query | Alert starting point |
|---|---|---|---|---|
| 1 | **Slot-hours per hour** (by project/reservation) | Main compute cost and capacity signal | `SUM(total_slot_ms)/3.6e6` from JOBS, or J.3 | Above 2× the 30-day average for 1 h |
| 2 | **Bytes billed per day** (on-demand) | Main on-demand cost signal | `SUM(total_bytes_billed)` from JOBS | Above daily budget share |
| 3 | **Query p50 / p95 duration** | User experience | `TIMESTAMP_DIFF(end_time, start_time, MILLISECOND)` | p95 above SLO (e.g. 30 s for BI) |
| 4 | **Queued time** (pending) | Slot starvation | `TIMESTAMP_DIFF(start_time, creation_time, SECOND)` | p95 above 10 s |
| 5 | **Jobs in flight / queued** | Concurrency pressure | `job/num_in_flight`, JOBS where `state='PENDING'` | Queued above 50 for 10 min |
| 6 | **Error rate by reason** | Quota, resources exceeded, access denied | `error_result.reason` from JOBS | Above 2 % |
| 7 | **Cache hit rate** | Free queries; dashboard health | `COUNTIF(cache_hit)/COUNT(*)` | Below 30 % for dashboards |
| 8 | **Bytes shuffled / spilled to disk** | Big joins and skew | `JOBS.job_stages` (`shuffle_output_bytes_spilled`) | Any spill on a recurring job |
| 9 | **Autoscale slots in use vs max** | Cap too low or runaway | Admin charts / RESERVATION timeline | At max for 30 min |
| 10 | **BI Engine acceleration mode** | Whether BI Engine helps | `bi_engine_statistics.bi_engine_mode` | DISABLED share above 50 % |
| 11 | **Storage growth per dataset** | Cost trend, missing expiration | TABLE_STORAGE / `storage/stored_bytes` | Growth above 20 %/week |
| 12 | **Time-travel + fail-safe bytes** | Hidden cost on physical billing | TABLE_STORAGE | Above 30 % of active physical |
| 13 | **Write API / streaming errors and throughput** | Ingestion health | WRITE_API_TIMELINE `error_code`, `total_input_bytes` | Any non-OK for 5 min |
| 14 | **Data freshness** | Pipelines late | `MAX(ingested_at)` per table, or TABLES `last_modified_time` (⚠️ VERIFY column) | Older than SLA (e.g. 15 min for `orders`) |
| 15 | **Quota usage** (query usage per day, DML, load jobs) | Avoid hard stops | Cloud Quotas / `serviceruntime.googleapis.com/quota/...` | Above 80 % of limit |

```sql
-- Metrics 1–7 in one daily report
SELECT
  DATE(creation_time)                                                AS day,
  ROUND(SUM(total_slot_ms) / 3.6e6, 1)                               AS slot_hours,
  ROUND(SUM(total_bytes_billed) / POW(1024, 4), 3)                   AS tib_billed,
  APPROX_QUANTILES(TIMESTAMP_DIFF(end_time, start_time, MILLISECOND), 100)[OFFSET(50)] AS p50_ms,
  APPROX_QUANTILES(TIMESTAMP_DIFF(end_time, start_time, MILLISECOND), 100)[OFFSET(95)] AS p95_ms,
  APPROX_QUANTILES(TIMESTAMP_DIFF(start_time, creation_time, SECOND), 100)[OFFSET(95)] AS p95_queue_s,
  COUNTIF(error_result IS NOT NULL) / COUNT(*)                       AS error_rate,
  COUNTIF(cache_hit) / COUNT(*)                                      AS cache_hit_rate
FROM `region-asia-south1`.INFORMATION_SCHEMA.JOBS_BY_PROJECT
WHERE creation_time > TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 14 DAY)
  AND job_type = 'QUERY'
GROUP BY day
ORDER BY day DESC;
```

```sql
-- Metric 8: recurring queries that spill shuffle to disk
SELECT job_id, LEFT(query, 120) AS q,
       SUM(s.shuffle_output_bytes_spilled) / POW(1024, 3) AS spilled_gib
FROM `region-asia-south1`.INFORMATION_SCHEMA.JOBS_BY_PROJECT, UNNEST(job_stages) s
WHERE creation_time > TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 7 DAY)
GROUP BY job_id, q
HAVING spilled_gib > 0
ORDER BY spilled_gib DESC LIMIT 20;
```

```sql
-- Metric 13: Write API errors per table
SELECT dataset_id, table_id, error_code,
       SUM(total_requests) AS requests, SUM(total_input_bytes) / POW(1024, 3) AS gib
FROM `region-asia-south1`.INFORMATION_SCHEMA.WRITE_API_TIMELINE_BY_PROJECT
WHERE start_timestamp > TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 1 DAY)
GROUP BY dataset_id, table_id, error_code
ORDER BY requests DESC;
```

### J.5 Alerts to create

```bash
# Example: alert when slots allocated in the prod reservation stay high (gcloud monitoring policy from file)
cat > /tmp/slots_policy.json <<'JSON'
{
  "displayName": "BQ slots high - foodrun-prod",
  "combiner": "OR",
  "conditions": [{
    "displayName": "slots/allocated > 800 for 30m",
    "conditionThreshold": {
      "filter": "metric.type=\"bigquery.googleapis.com/slots/allocated\" resource.type=\"bigquery_project\"",
      "comparison": "COMPARISON_GT",
      "thresholdValue": 800,
      "duration": "1800s",
      "aggregations": [{"alignmentPeriod": "60s", "perSeriesAligner": "ALIGN_MEAN"}]
    }
  }]
}
JSON
gcloud monitoring policies create --policy-from-file=/tmp/slots_policy.json   # ⚠️ VERIFY resource type labels
```

Recommended alerts: budget thresholds (Cloud Billing), slots at autoscale max, p95 queue time, error-rate spike, Write API errors, freshness SLA breach (scheduled query that raises `ERROR()` when stale), IAM change on prod datasets (log-based alert).

```sql
-- Freshness check as a scheduled query: fails (and alerts via notification) if orders are stale
SELECT IF(
  TIMESTAMP_DIFF(CURRENT_TIMESTAMP(), MAX(created_at), MINUTE) > 15,
  ERROR('orders is stale by more than 15 minutes'),
  'ok')
FROM `foodrun-prod.core.orders`
WHERE DATE(created_at) >= CURRENT_DATE() - 1;
```

**Official docs:** [INFORMATION_SCHEMA intro](https://cloud.google.com/bigquery/docs/information-schema-intro) · [JOBS view](https://cloud.google.com/bigquery/docs/information-schema-jobs) · [JOBS_TIMELINE view](https://cloud.google.com/bigquery/docs/information-schema-jobs-timeline) · [Monitoring and metrics](https://cloud.google.com/bigquery/docs/monitoring) · [Admin resource charts](https://cloud.google.com/bigquery/docs/admin-resource-charts) · [Query plan explanation](https://cloud.google.com/bigquery/docs/query-plan-explanation) · [Cloud Monitoring BigQuery metrics](https://cloud.google.com/monitoring/api/metrics_gcp_a_b#gcp-bigquery)

---

## K. Maintenance & Administration

BigQuery does the classic chores for you: there is no `VACUUM`, no index rebuild, no statistics job, no patching and no backup schedule to run. Storage is re-clustered automatically in the background at no charge (⚠️ VERIFY that auto re-clustering is still free on all editions). Your maintenance is about **schema**, **lifecycle**, **capacity** and **access**.

### K.1 Schema changes

| Change | How | Rewrite needed? |
|---|---|---|
| Add a NULLABLE column | `ALTER TABLE ... ADD COLUMN` | No |
| Relax REQUIRED → NULLABLE | `ALTER TABLE ... ALTER COLUMN ... DROP NOT NULL` | No |
| Rename a column | `ALTER TABLE ... RENAME COLUMN` | No |
| Drop a column | `ALTER TABLE ... DROP COLUMN` (storage freed later) | No |
| Widen a type (`INT64` → `NUMERIC`/`FLOAT64`) | `ALTER COLUMN ... SET DATA TYPE` (allowed coercions only) | No |
| Change partitioning or clustering column | Clustering: `ALTER TABLE ... SET OPTIONS` style update via `bq update --clustering_fields` (new data only). Partitioning: **create a new table** with `CREATE TABLE ... AS SELECT` | Partitioning: yes |
| Set column default | `ALTER COLUMN ... SET DEFAULT` | No |

```sql
ALTER TABLE `foodrun-prod.core.orders`
  ADD COLUMN IF NOT EXISTS promo_code STRING OPTIONS (description = 'Applied promo, if any');

-- Change partitioning: rebuild, then swap names
CREATE TABLE `foodrun-prod.core.orders_v2`
PARTITION BY DATE(created_at)
CLUSTER BY restaurant_id, status
AS SELECT * FROM `foodrun-prod.core.orders`;
-- verify counts, then: ALTER TABLE core.orders RENAME TO orders_old; ALTER TABLE core.orders_v2 RENAME TO orders;
```

```bash
# Changing clustering affects newly written data; old data is re-clustered by background maintenance over time (⚠️ VERIFY)
bq update --clustering_fields=restaurant_id,status,courier_id foodrun-prod:core.orders
```

> ⚠️ Danger: a rebuilt table (`CREATE TABLE ... AS SELECT`) is a **new object**. Table-level IAM grants, row access policies and policy tags from the old table do not follow it (⚠️ VERIFY what `CREATE OR REPLACE` keeps). Re-apply security after every swap, ideally from Terraform or dbt `grants`.

### K.2 Lifecycle and cleanup

```sql
-- Dataset defaults for new tables / partitions
ALTER SCHEMA `foodrun-prod.scratch` SET OPTIONS (default_table_expiration_days = 7);
ALTER SCHEMA `foodrun-prod.raw`     SET OPTIONS (default_partition_expiration_days = 400);

-- Existing table: set an expiry date or partition expiry
ALTER TABLE `foodrun-prod.scratch.tmp_courier_scores`
  SET OPTIONS (expiration_timestamp = TIMESTAMP_ADD(CURRENT_TIMESTAMP(), INTERVAL 3 DAY));
ALTER TABLE `foodrun-prod.raw.courier_pings` SET OPTIONS (partition_expiration_days = 90);
```

- Dataset defaults only apply to **new** tables. Fix existing ones one by one (Waste Hunt check 4 in H.8 finds them).
- Delete a single old partition with `bq rm 'foodrun-prod:raw.courier_pings$20250101'` or `DELETE ... WHERE DATE(ts) = ...` (a whole-partition `DELETE` is a metadata operation and costs nothing on on-demand, ⚠️ VERIFY).

### K.3 Snapshots for change safety

```sql
-- Before a risky migration: zero-copy snapshot that expires itself
CREATE SNAPSHOT TABLE `foodrun-prod.backups.orders_20261217`
CLONE `foodrun-prod.core.orders`
OPTIONS (expiration_timestamp = TIMESTAMP_ADD(CURRENT_TIMESTAMP(), INTERVAL 30 DAY));
```

Snapshots only store bytes that later change in the base table. A monthly snapshot of `core` gives you recovery beyond the 7-day time-travel window, at low cost.

### K.4 Capacity reviews

- **Weekly:** look at slots used vs baseline and autoscale max (J.3); queue times (J.4 #4).
- **Monthly:** re-run H.2 on-demand vs editions comparison per project; check reservation assignments still match teams.
- **Quarterly / before renewal:** review commitments; the Slot Recommender / Slot Estimator in the console models what-if sizes.

### K.5 Access reviews

```sql
-- Who has which role on each dataset (needs permission to view IAM)
SELECT object_schema, object_name, privilege_type, grantee
FROM `foodrun-prod.region-asia-south1`.INFORMATION_SCHEMA.OBJECT_PRIVILEGES
WHERE object_schema IN ('core', 'marts')    -- ⚠️ VERIFY filter requirement (object_name may be required)
ORDER BY object_schema, grantee;
```

Also check: service account keys (should be none), stale groups, row access policies still mapping to existing partners, policy-tag reader lists.

### K.6 Maintenance schedule

| Frequency | Task |
|---|---|
| Daily | Check failed scheduled queries / transfers / Dataform or dbt runs; freshness checks (J.5); budget burn vs plan; Write API error count |
| Daily | Review top 10 most expensive queries of the last 24 h (H.8 check 1) and contact owners |
| Weekly | Slot usage vs baseline and autoscale max; p95 queue time; cache hit rate on dashboards; BI Engine mode share |
| Weekly | Look for new large tables without partitioning/clustering; new datasets without labels or expiration |
| Monthly | Full Waste Hunt (H.8); storage billing model review (H.7); delete expired snapshots and stale scratch data |
| Monthly | Access review of `core` and PII columns; audit-log review for unusual readers; INFORMATION_SCHEMA.RECOMMENDATIONS |
| Monthly | Test a restore: time-travel query, snapshot restore, `bq cp` undelete in `foodrun-dev` |
| Quarterly | On-demand vs editions cost model; commitment review; quota review (raise or lower custom quotas) |
| Quarterly | DR drill if using cross-region replication / managed DR (switch primary in a test dataset); review release notes for new defaults |
| Quarterly | Re-check org policies, VPC-SC perimeter, CMEK key rotation settings |

**Official docs:** [Modify table schemas](https://cloud.google.com/bigquery/docs/managing-table-schemas) · [Managing tables](https://cloud.google.com/bigquery/docs/managing-tables) · [Table snapshots](https://cloud.google.com/bigquery/docs/table-snapshots-intro) · [Dataset properties](https://cloud.google.com/bigquery/docs/updating-datasets) · [OBJECT_PRIVILEGES view](https://cloud.google.com/bigquery/docs/information-schema-object-privileges) · [Release notes](https://cloud.google.com/bigquery/docs/release-notes)

---

## L. Extensions, Plugins & Ecosystem

BigQuery has no extension mechanism like PostgreSQL. Its "extensions" are built-in features (BigQuery ML, remote functions, BigLake), Google Cloud services around it, and third-party tools that talk to its APIs.

| Name | Category | Purpose | Install | License | Compatibility | Maintained by |
|---|---|---|---|---|---|---|
| BigQuery ML | Built-in ML | `CREATE MODEL`, `ML.PREDICT`, `ML.GENERATE_TEXT` / AI functions with Vertex AI | Built in | `Native` | All editions; some model types need reservations (⚠️ VERIFY) | Google |
| Remote functions | Built-in | Call Cloud Run / Cloud Functions from SQL | `CREATE FUNCTION ... REMOTE WITH CONNECTION` | `Native` | All | Google |
| BigLake tables / Iceberg | Lakehouse | Query and govern Parquet/ORC/Iceberg in Cloud Storage (and S3/Azure via Omni) | `CREATE EXTERNAL TABLE ... WITH CONNECTION` | `Native` | Omni needs Enterprise (⚠️ VERIFY) | Google |
| BigQuery Omni | Multi-cloud | Run BigQuery SQL on data in AWS S3 / Azure Blob in those clouds | Console setup + connection | `Native (paid edition / license)` | Enterprise / Enterprise Plus | Google |
| Dataform | Transformation | SQLX models, tests, scheduling inside BigQuery | Console (BigQuery Studio) | `Native` (open-source core, Apache 2.0) | All | Google |
| dbt-bigquery | Transformation | dbt models, tests, docs | `pip install dbt-bigquery` | `External tool (OSS)` (Apache 2.0) | dbt Core 1.x | dbt Labs |
| BigQuery Data Transfer Service | Ingestion | Scheduled loads from SaaS, S3, other warehouses; scheduled queries | Console / `bq mk --transfer_config` | `Native` | All | Google |
| Datastream | CDC | Replicate MySQL / PostgreSQL / Oracle / SQL Server into BigQuery | Console / gcloud | `Managed-service only` | All | Google |
| Dataflow (Apache Beam) | Streaming/batch ETL | Pipelines with `BigQueryIO` (Write API) | Templates or Beam SDK | `Managed-service only` (Beam is Apache 2.0) | All | Google / Apache |
| Pub/Sub BigQuery subscriptions | Streaming ingestion | Write messages straight to a table, no code | `gcloud pubsub subscriptions create --bigquery-table` | `Managed-service only` | All | Google |
| Cloud Composer / Apache Airflow | Orchestration | `BigQueryInsertJobOperator` etc. | Composer env or `pip install apache-airflow-providers-google` | `Managed-service only` / `External tool (OSS)` | Airflow 2.x | Google / Apache |
| Spark BigQuery connector | Engines | Read/write BigQuery from Spark (Dataproc, Databricks) via Storage APIs | `--packages com.google.cloud.spark:spark-bigquery-with-dependencies_2.12:<ver>` | `External tool (OSS)` (Apache 2.0) | Spark 3.x | Google |
| Looker | BI | Semantic model (LookML), dashboards | SaaS | `External tool (commercial)` | All | Google |
| Looker Studio | BI | Free dashboards; BI Engine acceleration | Web | `Managed-service only` | All | Google |
| BigQuery sharing (Analytics Hub) | Data sharing | Listings, exchanges, clean rooms | Console | `Native` | Clean rooms: ⚠️ VERIFY edition | Google |
| Dataplex Universal Catalog | Governance | Catalog, lineage, data quality, profiling | Console | `Managed-service only` | All | Google |
| goccy/bigquery-emulator | Local dev | Fake BigQuery API for tests | `docker run ghcr.io/goccy/bigquery-emulator` | `External tool (OSS)` (MIT) | Subset of SQL and APIs | Community |
| Terraform google provider | IaC | Datasets, tables, IAM, reservations | `terraform init` | `External tool (OSS)` (MPL 2.0) | All | HashiCorp / Google |
| SQLFluff | Linting | Lint and format BigQuery SQL (`dialect = bigquery`) | `pip install sqlfluff` | `External tool (OSS)` (MIT) | All | Community |
| google-cloud-bigquery (Python), Java, Go, Node clients | Client libraries | Jobs, tables, Storage Read/Write API | `pip install google-cloud-bigquery google-cloud-bigquery-storage` | `External tool (OSS)` (Apache 2.0) | All | Google |
| Simba ODBC/JDBC drivers | Drivers | Connect BI tools and Java apps | Download from Google | `External tool (commercial)` (free to use) | All | insightsoftware for Google |
| BigQuery DataFrames (bigframes) | Python | pandas-like API that runs in BigQuery | `pip install bigframes` | `External tool (OSS)` (Apache 2.0) | All | Google |

**Choosing for FoodRun:**

- CDC from the app's PostgreSQL → **Datastream**.
- Courier GPS pings → **Pub/Sub BigQuery subscription** (simple) or **Dataflow** (if you need enrichment).
- Transformations → **Dataform** if you want everything inside Google Cloud; **dbt** if the team already knows it or uses several warehouses.
- Orchestration → **Composer** when you have many cross-system steps; Dataform/scheduled queries for SQL-only.

**Official docs:** [BigQuery ML](https://cloud.google.com/bigquery/docs/bqml-introduction) · [Remote functions](https://cloud.google.com/bigquery/docs/remote-functions) · [BigLake](https://cloud.google.com/bigquery/docs/biglake-intro) · [Dataform](https://cloud.google.com/dataform/docs/overview) · [Data Transfer Service](https://cloud.google.com/bigquery/docs/dts-introduction) · [Datastream to BigQuery](https://cloud.google.com/datastream/docs/destination-bigquery) · [Pub/Sub BigQuery subscriptions](https://cloud.google.com/pubsub/docs/bigquery) · [Spark connector](https://github.com/GoogleCloudDataproc/spark-bigquery-connector) · [dbt-bigquery](https://docs.getdbt.com/docs/core/connect-data-platform/bigquery-setup)

---

## M. Workload Profiles (Production-Ready Configurations)

BigQuery has no config file. A "profile" is a choice of **compute model**, **reservation settings**, **table layout**, **guard rails** and **ingestion path**. Numbers below are starting points to measure against, not rules.

### M.1 Local dev

**Goal:** learn and test SQL with near-zero cost.

| Setting | Value |
|---|---|
| Compute | On-demand, sandbox or `foodrun-dev` project |
| Guard rails | `maximum_bytes_billed = 1 GB` in `~/.bigqueryrc`; project quota ~1 TiB/day (⚠️ adjust) |
| Data | Sample tables from [sample-data/bigquery.sql](../../../sample-data/bigquery.sql); `default_table_expiration_days = 7` |
| Unit tests | goccy/bigquery-emulator or dry runs (`bq query --dry_run`) in CI |
| Storage | Logical billing (small data; not worth tuning) |

```bash
bq mk --dataset --location=asia-south1 --default_table_expiration=604800 foodrun-dev:dev_$(whoami)
bq query --use_legacy_sql=false --dry_run 'SELECT COUNT(*) FROM `foodrun-dev.core.orders`'
```

### M.2 Small prod

**Goal:** a team of 5–20 analysts plus nightly ETL; total spend should stay small and predictable.

| Setting | Value |
|---|---|
| Compute | On-demand (usually cheapest at this size) |
| Guard rails | Custom quota per user per day; `maximum_bytes_billed` on scheduled queries; budget alerts |
| Tables | Partition `orders`, `deliveries` by day; cluster by `restaurant_id`; `require_partition_filter` |
| Ingestion | Datastream or nightly load jobs from Cloud Storage |
| Transform | Scheduled queries or Dataform |
| Recovery | Default 7-day time travel; monthly snapshots of `core` |

### M.3 Medium prod

**Goal:** several teams, BI dashboards all day, hourly pipelines.

| Setting | Value |
|---|---|
| Compute | Enterprise edition reservations in `foodrun-admin`, autoscaling |
| Reservations | `etl`: baseline 100, max 400, assigned `QUERY` for pipeline projects; `bi`: baseline 100, max 300; `adhoc`: baseline 0, max 200 |
| Idle sharing | On (`ignore_idle_slots = false`) |
| Caching | BI Engine reservation sized to hot marts (start 10–20 GiB, measure) |
| Tables | Partition + cluster all facts; MVs for top dashboard aggregations |
| Storage | Physical billing for `raw` and event datasets after H.7 check |
| Monitoring | J.4 dashboard + alerts; weekly slot review |

```sql
CREATE RESERVATION `foodrun-admin.region-asia-south1.bi`
OPTIONS (edition = 'ENTERPRISE', slot_capacity = 100, autoscale_max_slots = 300);

CREATE ASSIGNMENT `foodrun-admin.region-asia-south1.bi.looker`
OPTIONS (assignee = 'projects/foodrun-bi', job_type = 'QUERY');
```

### M.4 High-throughput (streaming ingestion + near-real-time analytics)

**Goal:** courier GPS pings (tens of thousands of rows per second) and live order status, queried within seconds.

| Setting | Value |
|---|---|
| Ingestion | Storage Write API, default stream (at-least-once) for pings; committed type streams with offsets when exactly-once is needed |
| Client | One long-lived writer per process, multiplexing on; batch 1–10 MB per append (⚠️ VERIFY current request size limit) |
| Table | `courier_pings` partitioned by `DATE(ts)`, clustered by `courier_id`; `partition_expiration_days = 90` |
| Upserts | Write API CDC (`_CHANGE_TYPE`) into a table with a primary key and `max_staleness = INTERVAL 15 MINUTE` |
| Queries | Read recent partitions only; continuous queries for alerts (Enterprise+, ⚠️ VERIFY) |
| Compute | Separate reservation for streaming-related queries; `CONTINUOUS` assignment if used |
| Quotas | Check Write API throughput and connection limits per region (D.8) before launch |

> ⚠️ Danger: legacy `insertAll` streaming is more expensive and has weaker dedup. Use the Storage Write API for new pipelines. Do not run high-frequency single-row `INSERT` DML: it hits DML quotas and creates many tiny files.

### M.5 Read-heavy (BI / dashboards / embedded analytics)

**Goal:** hundreds of dashboard users, sub-second to few-second responses.

| Setting | Value |
|---|---|
| Compute | Dedicated `bi` reservation with baseline sized for the busy hour; autoscale to 2–3× |
| Caching | BI Engine with `preferred_tables` = marts used by dashboards; keep query text stable so the query cache hits |
| Data model | Pre-aggregated marts (`restaurant_daily`, `courier_daily`) + MVs with `max_staleness` |
| Concurrency | Raise the reservation `concurrency` only if queue time is high **and** slots are free |
| Security | Authorized views / row policies per partner; keep policies simple (complex ones slow BI Engine) |
| Guard rails | Looker/BI connection with `maximum_bytes_billed`; disable "query on every filter change" if the tool allows |

```sql
ALTER BI_CAPACITY `foodrun-bi.region-asia-south1.default`
SET OPTIONS (size_gb = 20, preferred_tables = ['foodrun-prod.marts.restaurant_daily', 'foodrun-prod.marts.courier_daily']);
```

### M.6 Write-heavy (OLTP)

**BigQuery is not an OLTP database. Do not use it as the system of record for the FoodRun app.**

Why it does not fit:

- DML is limited per table (2 running mutating statements + a small queue, C.2); single-row updates cost a full job each.
- Latency is hundreds of milliseconds to seconds per statement, not single-digit milliseconds.
- Primary and foreign keys are **not enforced** (F.7), so it cannot protect uniqueness of `order_id`.
- No row-level locks or `SELECT ... FOR UPDATE`; multi-statement transactions exist but are coarse (table-level conflict detection).

**What to use instead:**

| Need | Use | Then into BigQuery via |
|---|---|---|
| Orders, payments, courier assignments (classic OLTP) | **Cloud SQL** (PostgreSQL/MySQL) or **AlloyDB** | **Datastream** CDC → BigQuery (minutes of lag) |
| Global scale, strong consistency | **Spanner** | Spanner change streams → Dataflow, or Spanner federated queries / Data Boost |
| Key-value, very high write rate (sessions, live courier state) | **Bigtable** or **Firestore** | Dataflow, or Bigtable external tables |

The "write-heavy" profile that **does** fit BigQuery is high-volume **append** ingestion (M.4): events, logs, CDC streams. For that: Write API, append-only raw tables, periodic `MERGE` into curated tables in batches (every 5–15 minutes), never row-by-row.

### M.7 Analytics (large batch / data science)

**Goal:** heavy joins over years of orders, feature engineering, BigQuery ML.

| Setting | Value |
|---|---|
| Compute | `etl` / `ds` reservation with baseline 0 and high autoscale max, or on-demand with quotas for occasional use |
| Priority | `BATCH` for large backfills so they do not compete with interactive work |
| Data model | Denormalized, nested `orders` with `ARRAY<STRUCT>` items (F.5); history partitioned and clustered |
| Storage | Physical billing; long-term pricing kicks in for untouched history |
| ML | BigQuery ML for in-warehouse models; BigQuery DataFrames or Spark connector for Python/Spark |
| Guard rails | Per-user quota for data scientists; `scratch` dataset with 7-day expiry |

```bash
bq query --use_legacy_sql=false --batch --label=team:ds --label=job:backfill \
  --maximum_bytes_billed=5000000000000 \
  'CREATE OR REPLACE TABLE `foodrun-prod.ml.courier_features` AS SELECT ...'
```

### M.8 Profile summary

| Profile | Compute | Key setting | Biggest risk |
|---|---|---|---|
| Local dev | On-demand / sandbox | `maximum_bytes_billed` | Accidental full scans |
| Small prod | On-demand | Custom quotas | Bill spike from one query |
| Medium prod | Enterprise autoscale | Per-workload reservations | Idle baseline cost |
| High-throughput | Reservation + Write API | Stream batching, partition expiry | Write API quota, small files |
| Read-heavy | BI reservation + BI Engine | `preferred_tables`, MVs | Concurrency queues |
| Write-heavy | **Not BigQuery** for OLTP | Cloud SQL/AlloyDB/Spanner + Datastream | Treating BigQuery as an OLTP database |
| Analytics | Autoscale 0→max, batch priority | Nested schema, physical billing | Long-running jobs at autoscale max |

**Official docs:** [Workload management](https://cloud.google.com/bigquery/docs/reservations-workload-management) · [Storage Write API](https://cloud.google.com/bigquery/docs/write-api) · [BI Engine](https://cloud.google.com/bigquery/docs/bi-engine-intro) · [Datastream](https://cloud.google.com/datastream/docs/overview) · [DML quotas](https://cloud.google.com/bigquery/quotas#data-manipulation-language-statements) · [Batch queries](https://cloud.google.com/bigquery/docs/running-queries#batch)

---

## N. Troubleshooting & Anti-Patterns

Many classic database problems do not exist in BigQuery because Google runs the servers. Where a problem is **not applicable**, the section names the BigQuery concern that takes its place.

### N.1 Connection exhaustion

*Not applicable as such: there is no connection pool on the server.* **Equivalent concern: API rate limits and concurrent-query queuing.**

- **Symptom:** `rateLimitExceeded` / `quotaExceeded` errors, or queries that sit in `PENDING`.
- **Diagnose:** `SELECT state, COUNT(*) FROM region-asia-south1.INFORMATION_SCHEMA.JOBS_BY_PROJECT WHERE creation_time > TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 1 HOUR) GROUP BY state;` and check API quotas in the Cloud Quotas console.
- **Root causes:** dashboards firing dozens of queries per page view; scripts polling `jobs.get` in tight loops; one client per request.
- **Fix:** reuse one client (D.1); use exponential backoff; cache results in the app; combine small queries.
- **Prevent:** load-test BI dashboards; keep `concurrency` and API usage under monitoring (J.4 #5, #15).

### N.2 High CPU

*Not applicable: there is no CPU to watch.* **Equivalent concern: slot saturation.**

- **Symptom:** queries slower than usual; slots at baseline + autoscale max in admin charts.
- **Diagnose:** J.3 slots per minute; F.1 top slot consumers.
- **Root causes:** one heavy job (cross join, unpruned scan, `REGEXP` on billions of rows); new dashboard; a backfill running as `INTERACTIVE`.
- **Fix:** cancel the runaway (`CALL BQ.JOBS.CANCEL('job_id')` or `bq cancel`); move backfills to `BATCH` or a separate reservation; tune the query (F.2).
- **Prevent:** per-workload reservations; autoscale caps; review of new scheduled queries.

### N.3 High memory

*Not applicable as a server setting.* **Equivalent concern: "Resources exceeded" in a single stage.**

- **Symptom:** `Resources exceeded during query execution` (often with "too many partitions produced by ORDER BY" or "memory").
- **Diagnose:** execution graph: look for one stage with a few workers doing most of the work, large `shuffle_output_bytes_spilled`.
- **Root causes:** `ORDER BY` without `LIMIT` on huge results; `ARRAY_AGG` of huge groups; analytic functions with `OVER ()` (no partition); very skewed join keys.
- **Fix:** add `LIMIT` or remove the global `ORDER BY`; partition window functions; pre-aggregate; split skewed keys (N.16).
- **Prevent:** code review rules for global sorts and unbounded windows.

### N.4 Disk saturation

*Not applicable: storage is unlimited and managed.* **Equivalent concern: shuffle spill and storage growth cost.**

- **Symptom:** slow joins with spill in job stages; storage bill rising each month.
- **Diagnose:** J.4 #8 (spill query); H.4 biggest tables; TABLE_STORAGE time-travel bytes.
- **Root causes:** joins of two huge unfiltered tables; no expiration on raw data; daily full rewrites under physical billing.
- **Fix:** filter and aggregate before joining; set partition expiration; switch rewrites to incremental `MERGE`.
- **Prevent:** monthly Waste Hunt (H.8).

### N.5 Slow queries

- **Symptom:** a query or dashboard takes much longer than before or than its SLO.
- **Diagnose:** compare `total_bytes_processed`, `total_slot_ms`, and queue time (`start_time - creation_time`) with earlier runs of the same query (`query_info.query_hashes.normalized_literals`, ⚠️ VERIFY field).
- **Root causes:** lost partition pruning (filter on a function of the partition column); data growth; slot contention (queue time, not run time); cache disabled by `CURRENT_TIMESTAMP()` or non-deterministic functions.
- **Fix:** restore pruning (F.3); cluster on filter columns; MV or summary table; separate reservation if it is contention.
- **Prevent:** `require_partition_filter`; track p95 per labeled dashboard.

### N.6 Lock contention

*Not applicable: no row locks.* **Equivalent concern: concurrent DML conflicts and DML queue limits.**

- **Symptom:** `Could not serialize access to table ... due to concurrent update`, or DML jobs waiting in queue / failing with quota errors.
- **Diagnose:** `SELECT destination_table.table_id, statement_type, COUNT(*) FROM ...JOBS_BY_PROJECT WHERE statement_type IN ('UPDATE','DELETE','MERGE','INSERT') AND creation_time > TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 1 HOUR) GROUP BY 1, 2 ORDER BY 3 DESC;`
- **Root causes:** many pipelines `MERGE`-ing into the same table at once; row-by-row `UPDATE` from an app.
- **Fix:** batch changes into a staging table and run one `MERGE` per interval; serialize writers per table in the orchestrator; retry with backoff on conflict.
- **Prevent:** one owner pipeline per table; use Write API CDC for upserts at high frequency.

### N.7 Replication lag

*Only applies to cross-region dataset replicas and to CDC feeds.*

- **Symptom:** secondary replica or Datastream target is behind; dashboards show old data.
- **Diagnose:** `INFORMATION_SCHEMA.SCHEMATA_REPLICAS` (`replication_time`, ⚠️ VERIFY columns); Datastream metrics (`freshness`, `total_latencies`); `MAX(_metadata_timestamp)` style checks on CDC tables.
- **Root causes:** very high change volume; large `MERGE` rewrites causing big replication copies; Datastream source throughput limits; `max_staleness` set too high.
- **Fix:** reduce rewrite size (incremental changes only); tune Datastream parallelism; lower `max_staleness` if fresher data is worth the extra cost.
- **Prevent:** freshness alerts (J.5); write runbooks stating acceptable lag.

### N.8 Cache misses

- **Symptom:** dashboards that should be cached keep billing bytes or slots; BI Engine mode shows `DISABLED`.
- **Diagnose:** J.4 #7 cache hit rate by label; `bi_engine_statistics.bi_engine_reasons` for BI Engine.
- **Root causes:** non-deterministic functions (`CURRENT_DATE()`, `RAND()`); the table changes every few minutes (streaming invalidates the cache); different users (query cache is per user); `useQueryCache=false` in the tool; unsupported features for BI Engine.
- **Fix:** query MVs / summary tables refreshed on a schedule; pass dates as fixed parameters; service-account connection for shared dashboards (⚠️ VERIFY cache-sharing rules for the same project).
- **Prevent:** dashboard design review; monitor cache rate per dashboard label.

### N.9 Connection leaks

*Not applicable on the server.* **Equivalent concern: leaked Write API streams, sessions and open read sessions.**

- **Symptom:** Write API `concurrent connections` near quota; pending (uncommitted) streams; sessions piling up.
- **Diagnose:** Cloud Monitoring `bigquerystorage` connection metrics; WRITE_API_TIMELINE by `stream_type`; `INFORMATION_SCHEMA.SESSIONS_BY_PROJECT` (⚠️ VERIFY view).
- **Root causes:** one writer per request instead of per process; app crashes leaving pending streams uncommitted; sessions never terminated (`CALL BQ.ABORT_SESSION()`).
- **Fix:** long-lived writers with multiplexing; finalize/commit streams in `finally`; abort sessions after use.
- **Prevent:** connection metrics alert at 80 % of quota.

### N.10 Excessive indexing

*Mostly not applicable: there are no B-tree indexes.* **Equivalent concern: unused search/vector indexes, MVs and BI Engine capacity.**

- **Symptom:** storage and background slot use for indexes/MVs that no query benefits from.
- **Diagnose:** `INFORMATION_SCHEMA.SEARCH_INDEXES` (`index_status`, `total_storage_bytes`); `search_statistics.index_usage_mode` in JOBS; MVs never used (`materialized_view_statistics` in JOBS, ⚠️ VERIFY field).
- **Root causes:** indexes created "just in case"; MVs created for one dashboard that was later removed.
- **Fix:** `DROP SEARCH INDEX`, `DROP MATERIALIZED VIEW`, shrink BI Engine.
- **Prevent:** create indexes and MVs only for a measured query pattern; review quarterly.

### N.11 Poor partitioning

- **Symptom:** "Too many partitions" errors; queries still scan whole tables; many tiny partitions.
- **Diagnose:** `SELECT table_name, COUNT(*) AS parts, AVG(total_logical_bytes)/POW(1024,2) AS avg_mib FROM foodrun-prod.core.INFORMATION_SCHEMA.PARTITIONS GROUP BY table_name;`
- **Root causes:** hourly partitioning of a small table; partitioning by a column that queries do not filter on; integer-range partitions too fine; hitting the 10,000-partition limit.
- **Fix:** move to daily/monthly partitions and add clustering; repartition with CTAS (K.1); set partition expiration.
- **Prevent:** rule of thumb: partitions should average at least ~1 GB (⚠️ VERIFY current guidance) and match query filters (F.4).

### N.12 Unnecessary background jobs

*There is no autovacuum to tune.* **Equivalent concern: scheduled queries, transfers and MV refreshes that do work nobody uses.**

- **Symptom:** steady slot use at night or every 30 minutes with no consumer.
- **Diagnose:** H.8 check 5 (outputs nobody reads); JOBS grouped by `labels` or by `job_id` prefix `scheduled_query_`; MV refresh jobs (`job_id LIKE 'materialized_view_refresh%'`, ⚠️ VERIFY prefix).
- **Root causes:** forgotten scheduled queries; MVs on fast-changing tables with short refresh intervals; duplicate Dataform/dbt models.
- **Fix:** disable/delete unused transfers (`bq rm --transfer_config`); raise `refresh_interval_minutes` or disable auto refresh.
- **Prevent:** owner label required on every scheduled job; quarterly review.

### N.13 BigQuery-specific: runaway on-demand bill

- **Symptom:** budget alert fires; billing report shows a jump in analysis cost.
- **Diagnose:** H.8 check 1 for the last 24 h, grouped by `user_email` and label.
- **Root causes:** `SELECT *` on a multi-TB table in a loop; BI tool re-running unfiltered queries; a script missing a partition filter.
- **Fix:** cancel jobs; set custom quotas per user/project immediately; add `require_partition_filter`.
- **Prevent:** H.3 guard rails on day one.

### N.14 BigQuery-specific: DML quota and "too many DML statements"

- **Symptom:** `Quota exceeded: Your table exceeded quota for ...` or long DML queues.
- **Diagnose:** N.6 query; count DML per table per day.
- **Root causes:** row-by-row `INSERT`/`UPDATE` from an app or a loop in a script.
- **Fix:** batch into staging + `MERGE`; use load jobs or Write API for inserts.
- **Prevent:** treat BigQuery as analytical (M.6).

### N.15 BigQuery-specific: query exceeds limits (complexity, response size, nested views)

- **Symptom:** "Query is too complex", "Resources exceeded ... too many subqueries", "Response too large".
- **Diagnose:** count view nesting levels and `UNION ALL` branches; result size of the job.
- **Root causes:** views stacked 10+ deep; generated SQL with hundreds of `CASE`/`UNION`; returning millions of rows to a client.
- **Fix:** materialize intermediate steps into tables; write large results to a destination table and read with the Storage Read API.
- **Prevent:** limit view depth in modeling standards; use dbt/Dataform `table` or `incremental` materializations for heavy steps.

### N.16 BigQuery-specific: data skew

- **Symptom:** one stage runs far longer than the others; a single worker processes most rows.
- **Diagnose:** execution graph `max` vs `avg` compute time per stage; `GROUP BY` key counts (`SELECT restaurant_id, COUNT(*) ... ORDER BY 2 DESC LIMIT 10`).
- **Root causes:** `NULL` or default keys (`restaurant_id = 'UNKNOWN'`) holding a large share of rows; one giant customer.
- **Fix:** filter or handle `NULL` keys separately; salt hot keys; pre-aggregate before the join.
- **Prevent:** data quality checks on default/NULL keys at ingestion.

### N.17 Anti-patterns at a glance

| Anti-pattern | Why it hurts | Do instead |
|---|---|---|
| `SELECT *` "to explore" | Bills every column | Table preview (free), `SELECT` named columns, `LIMIT` does not reduce bytes |
| `LIMIT 10` to save money | Still scans all referenced columns | Filter on partition/cluster columns |
| Sharded tables `orders_20261217` | Metadata overhead, slow wildcard queries | One partitioned table |
| App as OLTP on BigQuery | DML quotas, latency, no enforced keys | M.6 alternatives |
| Unbounded autoscale | Bill risk | `autoscale_max_slots` |
| Daily full rebuild of history | Resets long-term storage; wastes slots | Incremental models |
| Personal service account keys in notebooks | Leaked credentials | User credentials / impersonation |

**Official docs:** [Troubleshoot query errors](https://cloud.google.com/bigquery/docs/error-messages) · [Troubleshoot quota errors](https://cloud.google.com/bigquery/docs/troubleshoot-quotas) · [Query plan explanation](https://cloud.google.com/bigquery/docs/query-plan-explanation) · [Optimize query computation](https://cloud.google.com/bigquery/docs/best-practices-performance-compute) · [DML best practices](https://cloud.google.com/bigquery/docs/data-manipulation-language#best_practices) · [Quotas and limits](https://cloud.google.com/bigquery/quotas)

---

## O. Quick Reference & Checklists

### O.1 Admin commands you will use most

The command file [`../bigquery.md`](../bigquery.md) covers everyday SQL. This list covers **admin** tasks only.

```bash
# Who am I, and which project is active?
gcloud auth list
gcloud config set project foodrun-prod

# Dry run: how many bytes would this query read? (free)
bq query --use_legacy_sql=false --dry_run \
  'SELECT order_id FROM `foodrun-prod.core.orders` WHERE order_date = "2026-12-16"'

# Cap bytes for one query (fails instead of billing more)
bq query --use_legacy_sql=false --maximum_bytes_billed=10000000000 'SELECT ...'

# List and cancel running jobs
bq ls -j -a --max_results=20 foodrun-prod
bq cancel -j foodrun-prod:asia-south1.JOB_ID

# Table info, schema, partitions
bq show --format=prettyjson foodrun-prod:core.orders
bq show --schema foodrun-prod:core.orders

# Dataset defaults
bq update --default_table_expiration 604800 foodrun-dev:scratch      # 7 days, in seconds
bq update --max_time_travel_hours=48 foodrun-prod:staging             # ⚠️ VERIFY flag name

# Snapshot and restore
bq cp --snapshot --no_clobber foodrun-prod:core.orders foodrun-prod:backups.orders_snap_20261217
bq cp foodrun-prod:core.orders@-3600000 foodrun-prod:core.orders_restored   # 1 hour ago

# Reservations (admin project)
bq ls --reservation --project_id=foodrun-admin --location=asia-south1
bq ls --reservation_assignment --project_id=foodrun-admin --location=asia-south1

# Scheduled queries / transfers
bq ls --transfer_config --transfer_location=asia-south1 --project_id=foodrun-prod
```

```sql
-- Jobs running now
SELECT job_id, user_email, TIMESTAMP_DIFF(CURRENT_TIMESTAMP(), start_time, SECOND) AS running_s
FROM `region-asia-south1`.INFORMATION_SCHEMA.JOBS_BY_PROJECT
WHERE state = 'RUNNING' ORDER BY running_s DESC;

-- Cancel a job from SQL
CALL BQ.JOBS.CANCEL('foodrun-prod.asia-south1.JOB_ID');   -- ⚠️ VERIFY id format

-- Restore a dropped table (within the time travel window)
-- bq cp 'foodrun-prod:core.orders@<epoch_ms_before_drop>' foodrun-prod:core.orders

-- Recommendations from BigQuery itself
SELECT recommender, subtype, primary_impact, description
FROM `region-asia-south1`.INFORMATION_SCHEMA.RECOMMENDATIONS
ORDER BY last_updated_time DESC LIMIT 20;
```

### O.2 Top 20 parameters

| # | Parameter | Where | Default | FoodRun starting point |
|---|---|---|---|---|
| 1 | `maximum_bytes_billed` | Query / job | none | 10 GB for ad-hoc and BI |
| 2 | Custom quota "Query usage per day" | Project / user | unlimited | Set per project and per user |
| 3 | Pricing model | Project | On-demand | On-demand until steady load, then editions (H.2) |
| 4 | `edition` | Reservation | — | Enterprise (needs row/column security + VPC-SC) |
| 5 | `slot_capacity` (baseline) | Reservation | 0 | 0, raise only when always busy |
| 6 | `autoscale_max_slots` | Reservation | 0 | Cap at the budgeted peak |
| 7 | `ignore_idle_slots` | Reservation | false | false (share idle slots) |
| 8 | Assignment `job_type` | Reservation | — | `QUERY` and `PIPELINE` in separate reservations |
| 9 | `partition_expiration_days` | Table / dataset | none | raw: 400; scratch: 7 |
| 10 | `require_partition_filter` | Table | false | true on big fact tables |
| 11 | Clustering columns | Table | none | `restaurant_id, city` on orders |
| 12 | `default_table_expiration_days` | Dataset | none | scratch: 7 |
| 13 | `max_time_travel_hours` | Dataset | 168 | 48 for staging; 168 for core |
| 14 | `storage_billing_model` | Dataset | LOGICAL | PHYSICAL where compression ratio is high (H.7) |
| 15 | `enable_refresh` / `refresh_interval_minutes` | MV | true / 30 | 60 for daily dashboards |
| 16 | `max_staleness` | Table / MV | none | `INTERVAL 15 MINUTE` for dashboards |
| 17 | BI Engine capacity | Project / location | 0 | Size to dashboard working set |
| 18 | `priority` | Job | INTERACTIVE | BATCH for backfills |
| 19 | `job_timeout_ms` | Job | none (6 h max) | 30 min for BI |
| 20 | `default_kms_key_name` | Dataset | Google-managed | CMEK only if policy requires |

Full details, units, and trade-offs are in [C. Configuration Reference](#c-configuration-reference).

### O.3 Performance checklist

- [ ] Fact tables partitioned on the main date filter and clustered on the top 1–4 filter columns
- [ ] `require_partition_filter = TRUE` on large partitioned tables
- [ ] No `SELECT *` in scheduled jobs or dashboards
- [ ] Filters applied before joins; big table on the left of joins (F.2)
- [ ] Dashboards read from MVs or summary tables, not raw facts
- [ ] BI Engine sized for interactive dashboards (if used)
- [ ] Search indexes only where text/point lookups are proven
- [ ] Spill and skew checked for top 20 jobs (J.4 #8, N.16)
- [ ] View depth limited; heavy steps materialized

### O.4 Production readiness checklist

- [ ] Separate projects for prod, dev, admin (reservations), and audit
- [ ] Datasets created in the right region (cannot move later)
- [ ] Infrastructure as code (Terraform) for datasets, IAM, reservations
- [ ] Every scheduled job has an owner label and an alert on failure
- [ ] Snapshots or cross-region replica for critical tables (G, K.3)
- [ ] Restore from time travel tested at least once
- [ ] Quotas and limits reviewed for expected load (load jobs, DML, Write API)
- [ ] Runbook for N.1–N.16

### O.5 Security checklist

- [ ] No basic roles (Owner/Editor/Viewer) for people on data projects
- [ ] Access granted to groups, not individuals
- [ ] Service accounts per pipeline; no downloaded keys (Workload Identity)
- [ ] PII columns tagged with policy tags; masking for analysts
- [ ] Row access policies where needed, tested for zero-row surprises
- [ ] Authorized views / datasets for sharing across teams
- [ ] Data Access audit logs exported to `foodrun-security`
- [ ] VPC Service Controls perimeter around prod (if required)
- [ ] CMEK only where policy requires, with key-destruction procedure documented

### O.6 Monitoring checklist

- [ ] J.4 Top 15 metrics on one dashboard
- [ ] Alerts: slot saturation, failed scheduled jobs, freshness, bytes billed spike
- [ ] Budget alerts on the billing account
- [ ] Weekly review of top 20 jobs by slots and bytes
- [ ] Audit log sink working (test query returns recent rows)

### O.7 Cost checklist

- [ ] `maximum_bytes_billed` and custom quotas set
- [ ] Partition and table expiration set on raw, staging, scratch
- [ ] Storage billing model chosen per dataset (H.7)
- [ ] Compute model reviewed every quarter (H.2)
- [ ] Autoscale max set on every reservation
- [ ] Waste Hunt (H.8) done monthly
- [ ] Unused MVs, search indexes, scheduled queries removed (N.10, N.12)

### O.8 Tools

| Tool | Use it for | Label |
|---|---|---|
| BigQuery Studio (console) | Queries, execution graph, admin charts | `Native` |
| `bq` CLI / `gcloud` | Scripting, admin | `Native` |
| INFORMATION_SCHEMA | Jobs, storage, privileges, recommendations | `Native` |
| Cloud Monitoring / Logging | Metrics, alerts, audit logs | `Managed-service only` |
| Slot estimator / recommender | Reservation sizing | `Native (paid edition / license)` ⚠️ VERIFY |
| Terraform Google provider | Datasets, IAM, reservations as code | `External tool (OSS)` |
| dbt / Dataform | SQL models, tests, incremental loads | `External tool (OSS)` / `Native` |
| Looker / Looker Studio | BI | `Managed-service only` / `External tool (commercial)` |

**Official docs:** [bq command-line reference](https://cloud.google.com/bigquery/docs/reference/bq-cli-reference) · [INFORMATION_SCHEMA intro](https://cloud.google.com/bigquery/docs/information-schema-intro) · [Best practices: performance](https://cloud.google.com/bigquery/docs/best-practices-performance-overview) · [Best practices: costs](https://cloud.google.com/bigquery/docs/best-practices-costs) · [Security overview](https://cloud.google.com/bigquery/docs/data-governance)

---

## Sources

All accessed 2026-12-17.

- BigQuery documentation home: https://cloud.google.com/bigquery/docs
- BigQuery pricing (the only place to check prices): https://cloud.google.com/bigquery/pricing
- Introduction to BigQuery editions: https://cloud.google.com/bigquery/docs/editions-intro
- Slots and reservations: https://cloud.google.com/bigquery/docs/slots and https://cloud.google.com/bigquery/docs/reservations-intro
- Slots autoscaling: https://cloud.google.com/bigquery/docs/slots-autoscaling-intro
- Quotas and limits: https://cloud.google.com/bigquery/quotas
- Partitioned tables: https://cloud.google.com/bigquery/docs/partitioned-tables
- Clustered tables: https://cloud.google.com/bigquery/docs/clustered-tables
- Storage overview and billing models: https://cloud.google.com/bigquery/docs/storage_overview and https://cloud.google.com/bigquery/docs/datasets-intro#dataset_storage_billing_models
- Time travel and fail-safe: https://cloud.google.com/bigquery/docs/time-travel
- Table snapshots and clones: https://cloud.google.com/bigquery/docs/table-snapshots-intro and https://cloud.google.com/bigquery/docs/table-clones-intro
- Cached results: https://cloud.google.com/bigquery/docs/cached-results
- BI Engine: https://cloud.google.com/bigquery/docs/bi-engine-intro
- Materialized views: https://cloud.google.com/bigquery/docs/materialized-views-intro
- Search indexes: https://cloud.google.com/bigquery/docs/search-intro
- Storage Write API: https://cloud.google.com/bigquery/docs/write-api
- Storage Read API: https://cloud.google.com/bigquery/docs/reference/storage
- Change data capture: https://cloud.google.com/bigquery/docs/change-data-capture
- Data Transfer Service: https://cloud.google.com/bigquery/docs/dts-introduction
- Datastream to BigQuery: https://cloud.google.com/datastream/docs/destination-bigquery
- BigLake and Omni: https://cloud.google.com/bigquery/docs/biglake-intro and https://cloud.google.com/bigquery/docs/omni-introduction
- Cross-region dataset replication: https://cloud.google.com/bigquery/docs/data-replication
- Managed disaster recovery: https://cloud.google.com/bigquery/docs/managed-disaster-recovery
- IAM roles: https://cloud.google.com/bigquery/docs/access-control
- Authorized views: https://cloud.google.com/bigquery/docs/authorized-views
- Row-level security: https://cloud.google.com/bigquery/docs/row-level-security-intro
- Column-level security and masking: https://cloud.google.com/bigquery/docs/column-level-security-intro and https://cloud.google.com/bigquery/docs/column-data-masking-intro
- CMEK: https://cloud.google.com/bigquery/docs/customer-managed-encryption
- VPC Service Controls: https://cloud.google.com/vpc-service-controls/docs/supported-products#table_bigquery
- Audit logs: https://cloud.google.com/bigquery/docs/reference/auditlogs
- Analytics Hub / sharing and data clean rooms: https://cloud.google.com/bigquery/docs/analytics-hub-introduction and https://cloud.google.com/bigquery/docs/data-clean-rooms
- INFORMATION_SCHEMA JOBS: https://cloud.google.com/bigquery/docs/information-schema-jobs
- Monitoring with Cloud Monitoring: https://cloud.google.com/bigquery/docs/monitoring
- Query plan explanation: https://cloud.google.com/bigquery/docs/query-plan-explanation
- Error messages: https://cloud.google.com/bigquery/docs/error-messages
- Troubleshoot quota errors: https://cloud.google.com/bigquery/docs/troubleshoot-quotas
- Best practices for performance: https://cloud.google.com/bigquery/docs/best-practices-performance-overview
- Best practices for controlling costs: https://cloud.google.com/bigquery/docs/best-practices-costs
- Custom cost controls: https://cloud.google.com/bigquery/docs/custom-quotas
- BigQuery ML: https://cloud.google.com/bigquery/docs/bqml-introduction
- Dataform: https://cloud.google.com/dataform/docs/overview
- Client libraries: https://cloud.google.com/bigquery/docs/reference/libraries
- bq CLI reference: https://cloud.google.com/bigquery/docs/reference/bq-cli-reference
- BigQuery release notes: https://cloud.google.com/bigquery/docs/release-notes
