# Amazon DynamoDB — Architecture, Configuration & Efficiency Guide

> Commands reference: [01-commands.md](01-commands.md)
> Versions covered: Amazon DynamoDB as a fully managed AWS service, state as of the verification date below. The service has no user-visible server versions. The things that *do* have versions are the low-level API (`2012-08-10`), global tables (version `2019.11.21` "Current"; `2017.11.29` "Legacy"), the AWS SDKs (JavaScript v3, Python boto3/botocore, Java v2) and DynamoDB Local (2.x line).
> Editions / services: DynamoDB tables (Standard and Standard-Infrequent Access table classes), on-demand and provisioned capacity (with auto scaling, reserved capacity, on-demand maximum throughput and warm throughput), GSIs, LSIs and vector indexes (`SearchVectors`, GA 2026-08), transactions, global tables (multi-Region eventual consistency MREC and multi-Region strong consistency MRSC), DynamoDB Streams, Kinesis Data Streams for DynamoDB, TTL, PITR, on-demand backup, AWS Backup, export to S3, import from S3, bulk put items (`StartBulkPutItems`, GA 2026-11), zero-ETL integrations, DynamoDB Accelerator (DAX), PartiQL, Contributor Insights, CloudWatch, IAM, KMS, resource-based policies, deletion protection, VPC endpoints, DynamoDB Local, NoSQL Workbench.
> Last verified: 2026-12-17 (service quotas, item/expression/transaction limits, on-demand maximum throughput, warm throughput, DAX caches, MRSC, vector indexes and bulk put items checked against docs.aws.amazon.com on this date)

**How to read this guide.** Every feature carries one label:
`Native` (part of the open API that also works in DynamoDB Local) · `Native (paid edition / license)` (not used: DynamoDB has no editions) · `Managed-service only` (works only in the real AWS service; this is almost everything) · `External tool (OSS)` · `External tool (commercial)`.
"Default" always means the documented out-of-the-box value. "Starting point" is a rule of thumb to begin load testing from, never a promise of the best value.
Change scope says *where* you change a setting: **account** (per Region quota), **table**, **index**, **request** (a parameter on each API call), **SDK client** (code or env var in your app), or **DAX cluster**.

**What is different about DynamoDB.** There is no server to install, no RAM or thread setting, no buffer pool and no query planner. You never size memory. You tune five things instead:
1. **Keys and access patterns.** These decide which partition does the work.
2. **Capacity mode.** This decides how you pay and when you are throttled.
3. **Item size.** This decides how many capacity units each request costs.
4. **Indexes and projections.** Each one is a second copy of your writes.
5. **The SDK client.** This decides latency, retries and connection reuse.

The commands for creating tables, CRUD, Query/Scan, PartiQL, batches, transactions, TTL and exports are already in [01-commands.md](01-commands.md). This guide does not repeat them. It explains *how the service works underneath, what to configure, and what it costs*.

---

## ⚡ Efficiency at a Glance

The question this guide answers: *how do I make DynamoDB do the most work for the fewest capacity units and dollars, with nothing provisioned and idle?* These are the levers, roughly in order of impact.

| Lever | What it saves | Type (Native/Paid/Managed/External) | Where configured | Section |
|---|---|---|---|---|
| Key design: high-cardinality partition key, `Query` instead of `Scan`, no hot keys | Read/write units, throttling, retries | Native | Table schema, data model | A, F |
| Small items: short attribute names, compress big text, move blobs >~100 KB to S3 | Every RCU/WCU (reads round up per 4 KB, writes per 1 KB), storage | Native | Application code | F, H |
| Pick the capacity mode per table: on-demand for spiky/unknown/idle, provisioned + auto scaling for steady | Paying for idle capacity, or paying the on-demand premium on steady load | Managed-service only | `BillingMode` on table | C, H |
| On-demand maximum throughput (`OnDemandThroughput`) | Runaway cost from a bug or retry storm | Managed-service only | Table / GSI | C, H |
| Reserved capacity (1- or 3-year) for steady provisioned tables | Unit price of provisioned RCU/WCU | Managed-service only | Billing console | H |
| Table class Standard-IA for tables where storage cost dominates | Storage cost per GB-month (throughput costs more) | Managed-service only | `TableClass` on table | C, H |
| GSI projection `KEYS_ONLY` or `INCLUDE` instead of `ALL`; drop unused GSIs | Write amplification and index storage | Native | `Projection` on index | F, H |
| TTL to expire old items | Storage; TTL deletes consume no write units | Managed-service only (Local accepts the setting) | Table `TimeToLiveSpecification` | E, H |
| Eventually consistent reads where acceptable | 50% of read units versus strongly consistent | Native | Request `ConsistentRead=false` (default) | C, F |
| One long-lived SDK client per process, HTTP keep-alive, sane timeouts and retry mode | Latency (TLS handshakes), Lambda duration, retry storms | Native (SDK) | SDK client config / env vars | D |
| DAX for read-heavy, repeat-key, eventually-consistent workloads | Read units and read latency (microseconds) | Managed-service only | DAX cluster + DAX client | E |
| Export to S3 / zero-ETL for analytics instead of `Scan` jobs | Read units on the live table; analytics isolation | Managed-service only | `ExportTableToPointInTime`, zero-ETL integration | F, M |
| Import from S3 (new table) or bulk put items (existing table) for big loads | Write units versus `BatchWriteItem` loops, loader fleets | Managed-service only | `ImportTable`, `StartBulkPutItems` | F, K |
| Warm throughput (pre-warming) before known peaks | Throttling at launch spikes without over-provisioning all year | Managed-service only | Table / GSI `WarmThroughput` | C, G |
| Contributor Insights on hot tables only | Finds hot keys fast; costs money if left on everywhere | Managed-service only | Table / GSI | J, N |
| PITR only where needed, and the shortest recovery window you can accept | Continuous-backup charges | Managed-service only | `PointInTimeRecoverySpecification` | G, H |
| Gateway VPC endpoint for DynamoDB | NAT gateway data-processing charges | Managed-service only | VPC route tables | I, H |
| Delete idle tables and stale on-demand backups; tag everything | Storage and backup charges nobody owns | Managed-service only | CLI / AWS Backup lifecycle | H |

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

### A.1 The big picture

DynamoDB is a **multi-tenant, fully managed key-value and document store**. AWS runs a fleet of servers in every Region. Your table is spread across that fleet as many small **partitions**, and you never see the machines.

You talk to it only through HTTPS API calls such as `PutItem`, `GetItem`, `Query` and `TransactWriteItems`. Every call is signed with AWS Signature Version 4.

| Concept | What it is | Label |
|---|---|---|
| Table | A named collection of items with a primary key (partition key, optionally plus sort key) | Native |
| Item | One record, up to **400 KB** including attribute names | Native |
| Partition | An internal slice of the table's key space, stored on SSDs and replicated 3 ways across Availability Zones | Managed-service only (hidden from you) |
| Request router | The front-end fleet that authenticates each call, finds the right partition and forwards the call | Managed-service only (hidden) |
| Storage node | A server that holds partition replicas and serves reads and writes | Managed-service only (hidden) |
| Capacity unit | The billing and throttling unit: RCU/RRU for reads, WCU/WRU for writes | Managed-service only |
| Index | GSI (own partitions, own throughput), LSI (inside the base partitions), vector index | Native (vector index: Managed-service only) |
| Stream | An ordered change log per partition (DynamoDB Streams) or a copy to Kinesis | Managed-service only (Streams also emulated in Local) |

> The internal design described in A.2–A.6 comes from AWS documentation plus the public USENIX ATC 2022 paper *"Amazon DynamoDB: A Scalable, Predictably Performant, and Fully Managed NoSQL Database Service"*. AWS can change internals at any time. Treat the details as a mental model, not a contract.

### A.2 Request path (query lifecycle)

```mermaid
flowchart LR
    App["App + AWS SDK<br/>(one client, keep-alive)"] -->|HTTPS + SigV4| RR["Request router fleet"]
    RR -->|authn/authz via IAM| IAM["IAM / resource policy"]
    RR -->|key -> partition lookup| META["Partition metadata"]
    RR -->|writes + strong reads| L["Leader replica<br/>(AZ-a)"]
    RR -->|eventual reads| F1["Follower replica<br/>(AZ-b)"]
    L -->|replicate log| F1
    L -->|replicate log| F2["Follower replica<br/>(AZ-c)"]
    L -.->|change records| STR["DynamoDB Streams /<br/>Kinesis Data Streams"]
    L -.->|async propagate| GSI["GSI partitions"]
    STR -.-> LAMBDA["Lambda / consumers"]
```

What happens on every call:

1. **SDK.** The SDK builds the JSON request and signs it. It reuses a pooled TLS connection if one is open, which is the single biggest latency saver (see D). On a retryable error it retries with backoff.
2. **Request router.**
   - It checks the signature and IAM permissions, plus any resource-based policy on the table.
   - It hashes the partition key to find the partition.
   - It checks admission control: is there capacity left for this table and partition?
   - If not, it returns a throttling error (`ProvisionedThroughputExceededException` or `ThrottlingException`) instead of queueing the request.
3. **Storage node.**
   - Writes go to the partition's **leader** replica.
   - Strongly consistent reads also go to the leader.
   - Eventually consistent reads can go to any of the three replicas.
4. **Response.** The response is sent back with `ConsumedCapacity` if you asked for it (see F.2).

There is **no query planner**. `GetItem` and `Query` go straight to one partition. `Scan` walks every partition in order. The "plan" is fixed by your choice of API and key. This is why data modelling *is* performance tuning in DynamoDB.

### A.3 Partitions and storage

- **Partitioning.** A table's items are spread across partitions by a hash of the partition key. Items with the same partition key form an *item collection*, kept sorted by sort key inside the same partition (or the same set of partitions once split).
- **Replication.** Each partition is stored as **three replicas in three Availability Zones**. A write is acknowledged once it is durable on a quorum.
  - Per the USENIX paper, a write must be durable on 2 of 3 replicas before it is acknowledged. ⚠️ VERIFY: AWS docs say only "multiple AZs".
- **Per-partition limits.** A single partition supports up to about **3,000 read units/s and 1,000 write units/s**, and holds about **10 GB**.
  - These limits are why a single hot partition key throttles even when the table has spare capacity.
  - ⚠️ VERIFY: these per-partition figures appear in AWS best-practice docs and blogs, not in the Service Quotas page.
- **Splitting.** DynamoDB splits partitions automatically in three cases:
  - when they grow past the size limit;
  - when you raise provisioned throughput beyond what the current partitions can serve;
  - when one partition stays hot (*split for heat*, see A.6).
  
  Partitions are never merged back. This is one reason that dropping provisioned capacity after a huge spike is safe but does not "shrink" the table.
- **Storage engine.** Per the USENIX paper, each replica keeps a write-ahead log plus a B-tree of items. You cannot see or tune it. There is no compaction, vacuum or fragmentation to manage.

### A.4 Write path

1. The router sends the write (`PutItem`, `UpdateItem`, `DeleteItem`, a batch member or a transaction member) to the partition leader.
2. The leader evaluates any `ConditionExpression`. If the condition is false you still pay for the write (see F.7), and the call fails with `ConditionalCheckFailedException`.
3. The leader appends the write to its log and replicates it to the followers. After a quorum acknowledges, the write is durable and the client gets success.
4. **After the acknowledgement, and asynchronously:**
   - GSIs are updated. GSI reads are therefore always eventually consistent.
   - Change records go to DynamoDB Streams or Kinesis.
   - Global table replicas in other Regions are updated, for MREC tables.
5. **LSIs are different.** They live in the same partition as the base item and are updated **synchronously** with it. That is why LSIs support strongly consistent reads and why they count toward the 10 GB item-collection limit.

**Cost of one write.** It costs `ceil(item size / 1 KB)` write units on the base table. Each GSI the write touches costs extra units, and a key change in a GSI costs a delete plus a put. Transactional writes cost **2×**.

### A.5 Read path and consistency

| Read type | Served by | Cost (items up to 4 KB) | Sees latest write? | Available on |
|---|---|---|---|---|
| Eventually consistent (default) | Any replica | 0.5 RCU/RRU | Usually within a second; not guaranteed | Table, GSI, LSI |
| Strongly consistent (`ConsistentRead=true`) | Leader replica | 1 RCU/RRU | Yes | Table, LSI (**not** GSI, not Streams) |
| Transactional (`TransactGetItems`) | Leader, with serializable isolation versus other transactions | 2 RCU/RRU | Yes, across up to 100 items | Table only |

Notes:

- `Query` and `Scan` add up the sizes of **all items read**, then round up once per 4 KB. A `GetItem` rounds up per item.
- `FilterExpression` runs *after* the read. It reduces bytes on the wire, not capacity (see F.7).
- `ProjectionExpression` also does **not** reduce read units. Units are based on the full item size read from storage.
- Global tables add a cross-Region dimension. See A.10.

### A.6 Burst capacity, adaptive capacity and split for heat

These three features are what make DynamoDB forgiving. All of them are **Managed-service only**, automatic and not configurable.

| Mechanism | What it does | Your control |
|---|---|---|
| **Burst capacity** | DynamoDB keeps up to **300 seconds (5 minutes)** of unused read/write capacity per partition and can spend it on short spikes. It is best-effort, and DynamoDB may also use it for background maintenance. | None. Never plan around it. |
| **Adaptive capacity** | It automatically lets a hot partition use more of the table's total throughput, as long as the table's total and the per-partition hard limits are not exceeded. It also isolates frequently accessed items onto their own partitions. | None (always on, no extra cost). |
| **Split for heat** | When one partition stays hot, DynamoDB splits it on the sort-key range so the load spreads across more partitions. | None. It does **not** help when one single key (one item, or a sort-key prefix that is monotonically increasing) is the hot spot. |

The practical rule: adaptive capacity can save you from *uneven* keys, but not from a *single* hot key. A single hot key needs write sharding or caching (F.3, E).

### A.7 Capacity modes and units

| Mode | How you pay | Throttles when | Best for | Label |
|---|---|---|---|---|
| **On-demand** (`PAY_PER_REQUEST`) | Per read request unit (RRU) and write request unit (WRU) actually used | You exceed the table's per-table quota (default 40,000 RRU and 40,000 WRU per table, adjustable), exceed your optional maximum throughput, hit per-partition limits, or traffic jumps faster than the table's warm throughput | Unknown, spiky, new or mostly idle tables; dev/test | Managed-service only |
| **Provisioned** (`PROVISIONED`) | Per RCU/WCU per hour provisioned, used or not; optional auto scaling; optional reserved capacity | Consumption exceeds provisioned capacity plus burst | Predictable, steady traffic with high utilisation | Managed-service only |

Unit definitions (both modes):

- **1 read unit.** One strongly consistent read per second, or two eventually consistent reads per second, of an item up to **4 KB**.
- **1 write unit.** One write per second of an item up to **1 KB**.
- **Transactions.** Transactional reads and writes cost **2×** the units.

Mode switch rules:

- On-demand → provisioned: at any time.
- Provisioned → on-demand: up to **4 times in any 24-hour rolling window**.

**Warm throughput** is the read/write rate a table or GSI can serve *instantly*, based on how far it has already scaled.

- You can read it from `DescribeTable`. You can raise it before a launch ("pre-warming") without changing the billing mode.
- Default warm throughput costs nothing. **Raising it is charged.** Once raised, it **cannot be decreased**.
- For global tables, it applies to all replicas.

### A.8 Indexes

| Index | Where it lives | When to create | Consistency | Limit | Capacity | Label |
|---|---|---|---|---|---|---|
| **GSI** (global secondary index) | Its own partitions, with a different partition key | Any time (online backfill) | Eventually consistent only | 20 per table (adjustable) | Its own RCU/WCU (provisioned) or billed per request (on-demand) | Native |
| **LSI** (local secondary index) | Same partitions as the table, same partition key and a different sort key | **Only at table creation** | Eventual or strong | 5 per table (not adjustable) | Uses the base table's capacity | Native |
| **Sparse index** (pattern) | A GSI/LSI on an attribute only some items have | Any time | As above | — | Only items with the attribute are written | Native |
| **Vector index** (GA 2026-08-05) | A specialised index for approximate nearest-neighbour search, queried with the `SearchVectors` API | Any time; 1 concurrent create/delete per table | Eventual | 5 per table (up to 20 via Support); counts toward the 20-GSI quota; up to 4,096 dimensions; TopK ≤ 100 | **On-demand tables only**; pay-per-request ⚠️ VERIFY exact price dimensions | Managed-service only |

Key rules:

- **GSI back-pressure.** If a provisioned GSI lacks write capacity, **writes to the base table are throttled**. Always give GSIs at least the write capacity of the base table for the attributes they index.
- **Projections.** `KEYS_ONLY`, `INCLUDE` or `ALL`. Up to **100 projected attributes** in total across all `INCLUDE` indexes on a table. What you project is copied and billed on every write. This is the main lever on index cost (F.6, H.8).
- **Index limits.** A table may be up to **50 TB** for a GSI to be added without allowlisting. For vector indexes the figure is 600 GB.

### A.9 Transactions and consistency guarantees

| Feature | Detail |
|---|---|
| APIs | `TransactWriteItems` (Put/Update/Delete/ConditionCheck), `TransactGetItems`; PartiQL `ExecuteTransaction` |
| Size | Up to **100 unique items** and **4 MB** total per transaction; two actions cannot target the same item |
| Scope | One account and one Region. On global tables, ACID holds only in the Region where the transaction ran; other replicas receive the changes asynchronously and may see partial transactions. **MRSC tables do not support transactions** |
| Isolation | Serializable between transactions; read-committed for normal reads versus transactions |
| Idempotency | `ClientRequestToken` makes a `TransactWriteItems` call idempotent for **10 minutes** ⚠️ VERIFY |
| Cost | 2× read/write units; failed transactions still consume capacity; conflicts raise `TransactionCanceledException` / `TransactionConflict` metric |
| Label | Native (DynamoDB Local supports transactions) |

### A.10 Replication and distribution (global tables)

Global tables replicate a table to other Regions. Every replica accepts reads and writes ("multi-active"). The current version is **2019.11.21**. Version 2017.11.29 (Legacy) should be upgraded; see K.6.

| Mode | How writes replicate | Conflict rule | Read your writes in another Region? | RPO on Region loss | Notes | Label |
|---|---|---|---|---|---|---|
| **MREC** (multi-Region eventual consistency; default) | Asynchronously, typically within about a second | Last writer wins (by timestamp) | No: reads elsewhere are eventually consistent | Seconds (unreplicated writes can be lost) | Any number of replica Regions; supports TTL, transactions (Region-local), Streams | Managed-service only |
| **MRSC** (multi-Region strong consistency; GA 2025-06-30) | Synchronously to at least one other Region before the write is acknowledged | No conflicts: a conflicting concurrent write fails with an error you retry | **Yes**: a strongly consistent read in any Region sees the latest acknowledged write | **Zero** | Exactly 3 Regions from a supported Region set, either 3 replicas or 2 replicas plus a **witness** Region (stores replication data, cheaper). **No TTL, no transactions** on MRSC tables. Consistency mode is chosen at creation and **cannot be changed**. Quota: 400 MRSC tables per account ⚠️ VERIFY the Region-set list and 3-Region rule. Higher write latency than MREC | Managed-service only |

General rules for global tables:

- Replicas must have the **same write capacity settings**: the same provisioned WCU or auto scaling, and the same on-demand maximum write throughput.
- Replicated writes are billed in every Region as **replicated write units**.
- Adding a replica to an existing table backfills it, up to **10 TB per account per Region per day**.

### A.11 Change data capture: DynamoDB Streams vs Kinesis Data Streams

| | DynamoDB Streams | Kinesis Data Streams for DynamoDB |
|---|---|---|
| Retention | **24 hours** (fixed) | 24 hours by default, extendable on the Kinesis stream (up to 365 days) |
| Readers | Up to **2 simultaneous readers per shard** (1 recommended for global tables) | Many consumers; enhanced fan-out available |
| Ordering / duplicates | Each change appears exactly once, in order per item | Records may be out of order or duplicated. Use the `ApproximateCreationDateTime` and de-duplicate |
| Shards | Managed automatically, following table partitions | You size and pay for the Kinesis stream (on-demand or provisioned) |
| Cost | Reads by Lambda triggers are free; other `GetRecords` reads are billed per streams read request unit | Billed per change data capture unit plus Kinesis stream costs |
| Use for | Lambda triggers, simple event-driven code, single-Region CDC | Multiple consumers, longer retention, Firehose to S3/Redshift/OpenSearch, analytics |
| Label | Managed-service only (DynamoDB Local emulates Streams) | Managed-service only |

Notes:
- A table with Streams enabled on provisioned capacity is limited to **40,000 WCU** per table.
- Kinesis timestamp precision (`ApproximateCreationDateTimePrecision`, millisecond or microsecond) can be changed 3 times per 24 hours.

### A.12 Memory, I/O and processes: what you do *not* manage

| Classic database concern | DynamoDB equivalent |
|---|---|
| Buffer pool / shared memory / cache size | None. The nearest equivalents are DAX node size (E.2) and your app cache |
| Worker threads / processes | None. The parallelism you control is SDK concurrency and parallel scan `TotalSegments` |
| Disk sizing, IOPS, volume type | None. Storage grows automatically; you pay per GB-month |
| Vacuum / compaction / statistics | None |
| Max connections | None on the server. The client side is SDK HTTP pool size (D) |
| Version upgrades | None for the service. You upgrade SDKs, and legacy global tables (K.6) |
| Query planner / hints | None. API + key choice *is* the plan |

### A.13 Deployment models

| Model | What it is | Label |
|---|---|---|
| DynamoDB in an AWS Region | The real service; endpoint `dynamodb.<region>.amazonaws.com`, plus account-based endpoints `<account-id>.ddb.<region>.amazonaws.com` ⚠️ VERIFY | Managed-service only |
| Global tables | Multi-Region replicas (A.10) | Managed-service only |
| AWS GovCloud (US) / China Regions | Same service, separate partitions; some features arrive later | Managed-service only |
| **DynamoDB Local** | A downloadable Java app / Docker image (`amazon/dynamodb-local`) that emulates the API on your laptop or in CI. No throughput, no real partitions, no IAM, no global tables, no DAX, no backups | Native (local tool; free, AWS-licensed, not OSS) |
| LocalStack (DynamoDB emulation) | Third-party AWS emulator; uses DynamoDB Local underneath for DynamoDB ⚠️ VERIFY | External tool (OSS core; paid Pro tier) |
| ScyllaDB Alternator | A DynamoDB-compatible API on ScyllaDB (self-hosted or ScyllaDB Cloud); not DynamoDB itself | External tool (OSS / commercial) |

**Official docs:** [How it works](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/HowItWorks.html) · [Partitions and data distribution](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/HowItWorks.Partitions.html) · [Burst and adaptive capacity](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/burst-adaptive-capacity.html) · [Read consistency](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/HowItWorks.ReadConsistency.html) · [Capacity modes](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/capacity-mode.html) · [Warm throughput](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/warm-throughput.html) · [Global tables](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/GlobalTables.html) · [MRSC](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/global-tables-mrsc.html) · [Streams](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Streams.html) · [Transactions](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/transactions.html)

---

## B. Installation & Environment Configuration

### B.1 "Installing" a managed service

There is no server to install. "Installation" means getting four things right:
1. the AWS account and Region;
2. credentials;
3. the table definition, kept in Infrastructure as Code;
4. the SDK in your app.

| Method | Use it for | Label |
|---|---|---|
| AWS Console | Learning, one-off inspection | Managed-service only |
| AWS CLI v2 (`aws dynamodb ...`) | Scripts, admin, checks in this guide | Managed-service only (works against Local with `--endpoint-url`) |
| AWS CloudFormation / AWS CDK (`AWS::DynamoDB::Table`, `AWS::DynamoDB::GlobalTable`) | IaC, AWS-native | Managed-service only |
| Terraform AWS provider (`aws_dynamodb_table`, `aws_dynamodb_table_replica`, `aws_appautoscaling_*`) | IaC, multi-cloud teams | External tool (OSS, HashiCorp BSL for Terraform ≥1.6; OpenTofu is MPL) |
| AWS SDKs (JS v3, boto3, Java v2, Go v2, .NET, Rust, ...) | Your application | Native (client library, Apache-2.0) |
| DynamoDB Local (JAR or Docker) | Laptop, unit/integration tests, CI | Native (local tool) |
| NoSQL Workbench | GUI data modeler, visualiser, operation builder; can run DynamoDB Local | Native (free AWS desktop tool) |

### B.2 Version management

| Component | What "version" means | How to pin |
|---|---|---|
| DynamoDB service | None visible; AWS updates it continuously. API version `2012-08-10` | Nothing to pin |
| Global tables | `2019.11.21` (Current) vs `2017.11.29` (Legacy) | Check `DescribeTable` → `GlobalTableVersion` |
| JS SDK v3 | `@aws-sdk/client-dynamodb`, `@aws-sdk/lib-dynamodb` | `package.json` + lockfile; keep all `@aws-sdk/*` on the same version |
| Python | `boto3` / `botocore` | `requirements.txt` / `uv.lock`. Lambda bundles a boto3 version, so pin your own for control |
| Java v2 | `software.amazon.awssdk:dynamodb`, `dynamodb-enhanced` | BOM `software.amazon.awssdk:bom` |
| DynamoDB Local | 2.x line (the 1.x line is older); requires a Java runtime (JRE 17+ for 2.x ⚠️ VERIFY) | Docker tag (`amazon/dynamodb-local:<version>`), not `latest`, in CI |

> JS SDK v2 (`aws-sdk`) reached end-of-support on 2025-09-08 ⚠️ VERIFY. Migrate to v3. Old blog posts that tell you to set `AWS_NODEJS_CONNECTION_REUSE_ENABLED=1` apply to v2 only. v3 keeps connections alive by default.

### B.3 Config file locations

| File / place | Holds | Scope |
|---|---|---|
| `~/.aws/config` | Profiles, `region`, `retry_mode`, `max_attempts`, `endpoint_url`, `services` sections | SDK client (all AWS SDKs + CLI) |
| `~/.aws/credentials` | Long-term keys (avoid in prod; prefer roles/SSO) | SDK client |
| Environment variables | Same settings, higher precedence than files | Process |
| Code (client constructor) | Highest precedence: timeouts, HTTP agent, retry strategy | SDK client |
| IaC (CloudFormation/CDK/Terraform) | Table, index, capacity, autoscaling, PITR, SSE, tags, policies | Table / index / account |
| Service Quotas console | Per-Region account and table throughput quotas | Account |

### B.4 Environment variables

| Variable | Purpose | Applies to |
|---|---|---|
| `AWS_REGION` / `AWS_DEFAULT_REGION` | Region to call (CLI prefers `AWS_REGION` then `AWS_DEFAULT_REGION`); Lambda sets `AWS_REGION` | All SDKs, CLI |
| `AWS_PROFILE` | Named profile from `~/.aws/config` | All |
| `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_SESSION_TOKEN` | Static/temporary credentials (use only for local dev; roles in prod) | All |
| `AWS_RETRY_MODE` | `legacy`, `standard`, `adaptive` | All modern SDKs, CLI |
| `AWS_MAX_ATTEMPTS` | Total attempts including the first | All modern SDKs, CLI |
| `AWS_ENDPOINT_URL_DYNAMODB` | Service-specific endpoint override, e.g. `http://localhost:8000` for DynamoDB Local | Modern SDKs, CLI |
| `AWS_ENDPOINT_URL` | Global endpoint override (all services) | Modern SDKs, CLI |
| `AWS_ACCOUNT_ID_ENDPOINT_MODE` | `preferred` / `required` / `disabled` for account-based endpoints ⚠️ VERIFY | Recent SDKs |
| `AWS_USE_FIPS_ENDPOINT` | Use FIPS endpoints | All |
| `AWS_NODEJS_CONNECTION_REUSE_ENABLED` | Keep-alive switch for **JS SDK v2 only**; ignored by v3 | JS v2 (legacy) |

### B.5 Docker Compose: DynamoDB Local for development

```yaml
# docker-compose.yml  — local dev only; DynamoDB Local is NOT for production
services:
  dynamodb-local:
    image: amazon/dynamodb-local:latest   # pin a version tag in CI
    command: ["-jar", "DynamoDBLocal.jar", "-sharedDb", "-dbPath", "/home/dynamodblocal/data"]
    ports:
      - "8000:8000"
    volumes:
      - ddb-data:/home/dynamodblocal/data
    working_dir: /home/dynamodblocal
    user: root          # the image runs as a non-root user; root avoids volume permission errors
  dynamodb-admin:       # optional third-party web UI (External tool, OSS)
    image: aaronshaf/dynamodb-admin
    environment:
      DYNAMO_ENDPOINT: http://dynamodb-local:8000
      AWS_REGION: us-east-1
      AWS_ACCESS_KEY_ID: local
      AWS_SECRET_ACCESS_KEY: local
    ports:
      - "8001:8001"
    depends_on: [dynamodb-local]
volumes:
  ddb-data:
```

DynamoDB Local flags you will use:

| Flag | Meaning |
|---|---|
| `-port <n>` | Listen port (default 8000) |
| `-inMemory` | Keep data in RAM only; fast, lost on restart. Cannot be combined with `-dbPath` |
| `-dbPath <dir>` | Directory for the SQLite-backed data file |
| `-sharedDb` | One database file for all credentials/Regions (otherwise one file per access key + Region, a common "where did my table go?" surprise) |
| `-delayTransientStatuses` | Simulates the real delays in `CREATING`/`DELETING` states |
| `-cors <origins>` | CORS allow-list for browser tests |
| `-disableTelemetry` | Turns off telemetry (2.x) ⚠️ VERIFY |

> DynamoDB Local does **not** enforce provisioned throughput, does not throttle, and ignores many settings (SSE, PITR, tags, Contributor Insights). Never use it to judge performance or cost.

### B.6 Kubernetes notes

- **Production apps on EKS** call the real service. Give pods AWS credentials through **EKS Pod Identity** or **IRSA** (IAM Roles for Service Accounts). Never put keys in Secrets.
- **Tables as Kubernetes resources.** The **AWS Controllers for Kubernetes (ACK) DynamoDB controller** (External tool, OSS, AWS-maintained) defines `Table`, `GlobalTable` and `Backup` custom resources. **Crossplane** AWS providers do the same. Pick one owner: IaC *or* ACK, never both.
- **Tests in a cluster.** Run DynamoDB Local as a sidecar or `Deployment` + `Service` on port 8000, with `-inMemory` for disposable test runs.
- **Private access.** Pods in private subnets need a **gateway VPC endpoint** for DynamoDB (free) or a NAT gateway (paid per GB). See I.7.

### B.7 Baseline table in Terraform

```hcl
resource "aws_dynamodb_table" "orders" {
  name                        = "orders"
  billing_mode                = "PAY_PER_REQUEST"       # start on-demand; revisit after 2–4 weeks of metrics
  hash_key                    = "pk"
  range_key                   = "sk"
  table_class                 = "STANDARD"              # STANDARD_INFREQUENT_ACCESS if storage dominates
  deletion_protection_enabled = true

  attribute { name = "pk"     type = "S" }
  attribute { name = "sk"     type = "S" }
  attribute { name = "gsi1pk" type = "S" }
  attribute { name = "gsi1sk" type = "S" }

  global_secondary_index {
    name            = "gsi1"
    hash_key        = "gsi1pk"
    range_key       = "gsi1sk"
    projection_type = "KEYS_ONLY"                       # widen only if a query needs more
  }

  on_demand_throughput {                                # cost guard-rail (best effort)
    max_read_request_units  = 5000
    max_write_request_units = 2000
  }

  point_in_time_recovery { enabled = true }             # recovery period configurable 1–35 days ⚠️ VERIFY provider argument name
  ttl { attribute_name = "expires_at" enabled = true }
  server_side_encryption { enabled = true }             # true = AWS managed key (aws/dynamodb); add kms_key_arn for a CMK
  stream_enabled   = true
  stream_view_type = "NEW_AND_OLD_IMAGES"

  tags = { app = "foodrun", env = "prod", owner = "orders-team" }
}
```

### B.8 Dev / staging / prod differences

| Setting | Dev | Staging | Prod |
|---|---|---|---|
| Where | DynamoDB Local or a dev account | Separate AWS account | Separate AWS account (AWS Organizations) |
| Capacity | On-demand (scales to zero cost when idle) | On-demand, with load-test runs | On-demand with max throughput, or provisioned + auto scaling (+ reserved) |
| PITR | Off | On (short window) | On (window set to your RPO/compliance need) |
| Deletion protection | Off | On | On |
| SSE key | AWS owned | AWS managed or CMK (match prod) | CMK if compliance requires; otherwise AWS owned/managed |
| Contributor Insights | Off | On during load tests | On for hot tables only |
| Global tables | No | Optional (test failover) | Only if multi-Region RTO/RPO needs it |
| DAX | No | Only if prod uses it | Only for proven read-heavy hot keys |
| Alarms | None | Throttles, errors | Full set (J.1) |

### B.9 Validation commands

```bash
# Who am I and which Region am I hitting?
aws sts get-caller-identity
aws configure get region

# Can I reach the service and list tables?
aws dynamodb list-tables --max-items 5

# Table status, mode, class, item count (approx.), size, indexes, warm throughput
aws dynamodb describe-table --table-name orders \
  --query 'Table.{Status:TableStatus,Mode:BillingModeSummary.BillingMode,Class:TableClassSummary.TableClass,Items:ItemCount,Bytes:TableSizeBytes,Warm:WarmThroughput,GSIs:GlobalSecondaryIndexes[].IndexName}'

# Account quotas in this Region (call at most once a minute)
aws dynamodb describe-limits

# PITR, TTL, Contributor Insights, deletion protection
aws dynamodb describe-continuous-backups --table-name orders
aws dynamodb describe-time-to-live --table-name orders
aws dynamodb describe-contributor-insights --table-name orders
aws dynamodb describe-table --table-name orders --query 'Table.DeletionProtectionEnabled'

# Local: is DynamoDB Local up?
aws dynamodb list-tables --endpoint-url http://localhost:8000
```

**Official docs:** [Setting up DynamoDB](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/SettingUp.html) · [DynamoDB Local](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/DynamoDBLocal.html) · [DynamoDB Local usage notes](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/DynamoDBLocal.UsageNotes.html) · [NoSQL Workbench](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/workbench.html) · [AWS SDKs settings reference](https://docs.aws.amazon.com/sdkref/latest/guide/settings-reference.html) · [Service-specific endpoints](https://docs.aws.amazon.com/sdkref/latest/guide/feature-ss-endpoints.html)

---

## C. Configuration Reference

DynamoDB has no `postgresql.conf` or `mongod.conf`. Settings live in **six layers**. Knowing the layer tells you who can change a setting and how fast.

| Layer (change scope) | Examples | How changed | Takes effect |
|---|---|---|---|
| **Account** (per Region) | Table/account throughput quotas, table count, reserved capacity | Service Quotas request, billing console | After approval / purchase |
| **Table** | Billing mode, provisioned RCU/WCU, on-demand max, warm throughput, table class, SSE, PITR, TTL, Streams, deletion protection, resource policy, tags | `UpdateTable` and related APIs, IaC | Seconds to minutes (some changes are async, with rate limits) |
| **Index** | GSI capacity/max/warm throughput, projection (create-time only) | `UpdateTable` | Async |
| **Request** | `ConsistentRead`, `ReturnConsumedCapacity`, `Limit`, `ProjectionExpression`, `ReturnValues`, `ReturnValuesOnConditionCheckFailure` | Per API call | Immediately |
| **SDK client** | Retry mode/attempts, timeouts, max connections, keep-alive, endpoint | Code / env vars / `~/.aws/config` | On client creation |
| **DAX cluster** | Node type, node count, item/query TTL, parameter group, SSE, TLS | DAX APIs, IaC | Node changes take minutes; TTL changes via parameter group |

> **Reading the tables below.** "Default (version)" is the documented default in the current service or SDK as of 2026-12-17. "Starting point" is a rule of thumb, not a guarantee. "N/A" in a group means DynamoDB has no such knob, and the table explains what to use instead.

### C.1 Memory

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| (service memory) | N/A: no buffer pool or cache setting | — | Managed | — | — | — | Never | — |
| DAX node type | Cache RAM per node | Node class | None (chosen at create) | Smallest node whose RAM holds the hot set plus headroom | DAX cluster | Hit ratio, evictions, cost | Evictions with misses rising | Bigger nodes cost more per hour |
| Lambda memory (if serverless) | Also scales CPU, so faster SDK JSON/TLS | MB | 128 MB (Lambda) | 512–1024 MB for SDK-heavy handlers, then measure | Function | Latency, cost per invocation | p99 latency dominated by CPU | More GB-seconds |

```bash
# DAX: change node type = create a new cluster (node type cannot be changed in place) ⚠️ VERIFY
aws dax create-cluster --cluster-name orders-cache --node-type dax.r5.large \
  --replication-factor 3 --iam-role-arn arn:aws:iam::123456789012:role/DAXServiceRole \
  --sse-specification Enabled=true --cluster-endpoint-encryption-type TLS
```

### C.2 CPU

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| (service CPU) | N/A: capacity units stand in for CPU | — | Managed | — | — | — | — | — |
| DAX replication factor | Nodes in the DAX cluster (1 primary + 0–10 replicas) | Nodes | Chosen at create | 3 nodes across 3 AZs for prod | DAX cluster | Read throughput, availability | DAX `CPUUtilization` high or `ThrottledRequestCount` > 0 | Cost per node-hour |

```bash
aws dax increase-replication-factor --cluster-name orders-cache --new-replication-factor 5
aws dax decrease-replication-factor --cluster-name orders-cache --new-replication-factor 3
```

### C.3 Connections (SDK client)

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| boto3 `max_pool_connections` | HTTP connection pool size per client | Connections | 10 (botocore) | = number of threads sharing the client | SDK client | Parallel requests; "Connection pool is full" warnings | Threads > pool size | More sockets/memory |
| boto3 `tcp_keepalive` | TCP keep-alive probes on sockets | Bool | `False` (botocore) | `True` for long idle gaps behind NAT | SDK client | Dead-connection detection | Idle connections dropped by NAT/firewalls | Negligible |
| JS v3 `NodeHttpHandler` `httpsAgent.maxSockets` | Max sockets per origin | Sockets | 50 (v3) ⚠️ VERIFY | 50–200 for high-concurrency Node servers | SDK client | Concurrency; queueing in Node | Many concurrent requests, "socket usage at capacity" warnings | Memory, file descriptors |
| JS v3 `httpsAgent.keepAlive` | Reuse TCP/TLS connections | Bool | `true` (v3) | `true` | SDK client | Latency (no handshake per call) | Never turn off | — |
| Java v2 `ApacheHttpClient.maxConnections` | Pool size | Connections | 50 ⚠️ VERIFY | = peak concurrent requests per client | SDK client | Throughput, "Timeout waiting for connection from pool" | Pool acquire timeouts | Memory |
| Java v2 `connectionMaxIdleTime` / `useIdleConnectionReaper` | Close idle pooled connections | Duration / bool | 60 s / `true` ⚠️ VERIFY | Keep defaults | SDK client | Stale-connection errors | Load balancer resets | — |

```python
# boto3: one client per process, sized pool, keep-alive
import boto3
from botocore.config import Config

cfg = Config(
    region_name="us-east-1",
    retries={"mode": "standard", "max_attempts": 3},
    max_pool_connections=50,        # match your thread count
    connect_timeout=1, read_timeout=2,
    tcp_keepalive=True,
)
ddb = boto3.client("dynamodb", config=cfg)   # create ONCE (module scope), reuse
```

### C.4 Threads / concurrency

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| Parallel scan `TotalSegments` | Split a Scan across workers | Segments | 1 (sequential) | 1 segment per ~2 GB of table data ⚠️ VERIFY (AWS rule of thumb), capped by your consumers | Request | Scan wall time; burst of RCU | Large exports when S3 export is not an option | Consumes capacity fast; can throttle the live app |
| App worker concurrency | How many requests in flight | Requests | App-defined | Little's law: `concurrency ≈ target req/s × p99 latency (s)` | App | Throughput, connection need | Throughput below target with low latency | Too high → throttling |
| Java `SdkAsyncHttpClient` (Netty) `maxConcurrency` | Async pool size | Connections | 50 ⚠️ VERIFY | = peak in-flight requests | SDK client | Async throughput | Acquire timeouts | Memory |

```java
// Java v2 async client with a sized Netty pool
DynamoDbAsyncClient ddb = DynamoDbAsyncClient.builder()
    .httpClientBuilder(NettyNioAsyncHttpClient.builder()
        .maxConcurrency(200)
        .connectionAcquisitionTimeout(Duration.ofSeconds(2)))
    .build();
```

### C.5 Disk (storage)

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `TableClass` | Storage-vs-throughput price balance | Enum | `STANDARD` | `STANDARD`; switch to `STANDARD_INFREQUENT_ACCESS` when storage is the bigger part of the table's bill | Table | Storage price (lower on IA), throughput price (higher on IA) | Storage > ~50% of table cost ⚠️ VERIFY (AWS guidance) | Reads/writes cost more on IA; reserved capacity not available for IA ⚠️ VERIFY |
| Item size | Bytes per item (names + values) | KB | Max 400 KB | Keep most items < 4 KB for reads, < 1 KB for writes | Data model | Every unit consumed; storage | Big items or many GSIs | Splitting items adds requests |
| Table size | Total data | GB | No practical limit | — | Table | Storage cost; partition count | — | — |
| LSI item-collection size | Items sharing one partition key on a table with LSIs | GB | Max 10 GB | Avoid LSIs on unbounded collections | Table | `ItemCollectionSizeLimitExceededException` | Collections growing | LSIs cannot be dropped without recreating the table |

```bash
aws dynamodb update-table --table-name audit_log --table-class STANDARD_INFREQUENT_ACCESS
# Table class can be updated twice in a trailing 30-day period ⚠️ VERIFY
```

### C.6 Cache

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| DAX `record-ttl-millis` | Item cache TTL (`GetItem`/`BatchGetItem`) | ms | 300,000 (5 min) | Match the staleness your users accept; 0 = expire only by LRU or write-through | DAX parameter group | Hit ratio vs staleness | Users see stale items, or hit ratio is low | Longer TTL = staler data |
| DAX `query-ttl-millis` | Query cache TTL (`Query`/`Scan`) | ms | 300,000 (5 min) ⚠️ VERIFY | Short (seconds to 1 min): writes do **not** invalidate query cache entries | DAX parameter group | Stale query results | Query results must reflect writes quickly | 0 = do not cache queries |

```bash
aws dax create-parameter-group --parameter-group-name orders-ttl
aws dax update-parameter-group --parameter-group-name orders-ttl \
  --parameter-name-values ParameterName=record-ttl-millis,ParameterValue=60000 \
                          ParameterName=query-ttl-millis,ParameterValue=10000
# Attach at create time (--parameter-group-name) or with update-cluster.
```

### C.7 Query (request-level settings)

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `ConsistentRead` | Strong vs eventual read | Bool | `false` | `false` unless correctness needs read-after-write | Request | 2× read cost when `true` | After a write, the same user must see it | Not allowed on GSIs |
| `ReturnConsumedCapacity` | Report units used | `NONE`/`TOTAL`/`INDEXES` | `NONE` | `TOTAL` in dev/tests and sampled in prod | Request | Visibility only | Always while tuning | Slightly bigger response |
| `Limit` | Max items *evaluated* per page | Items | None (1 MB page cap) | Page size the UI needs | Request | Read units per call | Pagination | Small `Limit` + filter = many empty pages |
| `ProjectionExpression` | Attributes returned | — | All | Only what you need | Request | Network, deserialisation (not RCU) | Large items | None |
| `Select` | `COUNT`, `SPECIFIC_ATTRIBUTES`, ... | Enum | `ALL_ATTRIBUTES` (table) | `COUNT` when you only count | Request | Payload size (not RCU) | Counting | Still reads every item |
| `ReturnValues` | Return old/new item on write | Enum | `NONE` | `NONE` | Request | Payload; no extra WCU | Need old value | Bigger response |
| `ReturnValuesOnConditionCheckFailure` | Return the item when a condition fails | Enum | `NONE` | `ALL_OLD` for debugging conflicts | Request | Saves a follow-up read | Optimistic locking | No extra units ⚠️ VERIFY |

```js
// JS v3: always measure while tuning
import { DynamoDBClient } from "@aws-sdk/client-dynamodb";
import { DynamoDBDocumentClient, QueryCommand } from "@aws-sdk/lib-dynamodb";
const doc = DynamoDBDocumentClient.from(new DynamoDBClient({}));
const out = await doc.send(new QueryCommand({
  TableName: "orders",
  KeyConditionExpression: "pk = :p AND begins_with(sk, :s)",
  ExpressionAttributeValues: { ":p": "CUST#42", ":s": "ORDER#2026-12" },
  ProjectionExpression: "sk, total, #st",
  ExpressionAttributeNames: { "#st": "status" },
  ReturnConsumedCapacity: "TOTAL",
}));
console.log(out.Count, out.ScannedCount, out.ConsumedCapacity);
```

### C.8 Transactions

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `TransactItems` count | Items in one transaction | Items | Max 100 unique items, 4 MB | As few as correctness needs | Request | 2× units per item; conflict probability | — | Big transactions conflict more |
| `ClientRequestToken` | Idempotency for `TransactWriteItems` | String | None | Always set it (UUID per business operation) | Request | Safe retries | Retries after timeouts | Same token + different params = error |
| `ReturnCancellationReasons` (PartiQL `ExecuteTransaction`) / `CancellationReasons` | Find which item failed | — | Returned on cancel | Log them | Request | Debugging | — | — |

```python
ddb.transact_write_items(
    ClientRequestToken=order_id,  # idempotent for ~10 minutes ⚠️ VERIFY
    TransactItems=[
        {"Update": {"TableName": "inventory", "Key": {"pk": {"S": "SKU#1"}},
                    "UpdateExpression": "SET qty = qty - :n",
                    "ConditionExpression": "qty >= :n",
                    "ExpressionAttributeValues": {":n": {"N": "1"}}}},
        {"Put": {"TableName": "orders", "Item": {"pk": {"S": f"ORDER#{order_id}"}, "sk": {"S": "META"}},
                 "ConditionExpression": "attribute_not_exists(pk)"}},
    ],
)
```

### C.9 Replication (global tables)

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| Replica Regions | Where copies live | Regions | None | 2 Regions for DR; 3 for MRSC | Table | Availability, latency, cost (replicated writes in each Region) | Multi-Region RTO/RPO need | Cost multiplies per replica |
| `MultiRegionConsistency` | `EVENTUAL` (MREC) or `STRONG` (MRSC) | Enum | `EVENTUAL` | MREC unless you need RPO = 0 | Table (create time only) | Write latency, RPO, features (no TTL/transactions on MRSC) | Zero data loss is a hard requirement | Cannot change later |
| Witness Region (MRSC) | Third Region that stores replication data only | Region | None | Use when you need only 2 full replicas | Table | Cost vs full third replica | — | Cannot serve reads/writes |
| Replica table class / CI / tags | Per-replica settings | — | Inherited at create | Keep identical | Replica | Behaviour after failover | — | Drift risk |

```bash
# Add a replica (MREC) to an existing table (version 2019.11.21)
aws dynamodb update-table --table-name orders \
  --replica-updates '[{"Create":{"RegionName":"eu-west-1"}}]'

# Create an MRSC global table: create the table, then add replicas with strong consistency
aws dynamodb update-table --table-name payments --region us-east-1 \
  --replica-updates '[{"Create":{"RegionName":"us-east-2"}},{"Create":{"RegionName":"us-west-2"}}]' \
  --multi-region-consistency STRONG      # ⚠️ VERIFY exact CLI shape for witness configuration
```

### C.10 Network

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| Gateway VPC endpoint | Private route from VPC to DynamoDB, no NAT | — | None | Always in VPCs that call DynamoDB | VPC | NAT cost, security | Any private-subnet workload | Same-Region only; not reachable from on-prem |
| Interface VPC endpoint (PrivateLink) | Private IPs for DynamoDB in your VPC; reachable from on-prem via VPN/Direct Connect | — | None | Only for on-prem/cross-VPC access | VPC | Private access | Hybrid networks | Hourly + per-GB charges |
| Endpoint URL | Regional, FIPS, account-based, or local | URL | Regional endpoint | Default | SDK client | Routing | Local dev, FIPS compliance | — |
| Region choice | Distance to users/compute | — | — | Same Region as the compute | Architecture | Latency (cross-Region adds tens of ms) | — | — |

```bash
aws ec2 create-vpc-endpoint --vpc-id vpc-0abc --vpc-endpoint-type Gateway \
  --service-name com.amazonaws.us-east-1.dynamodb --route-table-ids rtb-0123 rtb-0456
```

### C.11 Timeouts and retries (SDK)

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| Retry mode | `legacy` / `standard` / `adaptive` | Enum | boto3/botocore: `legacy`; JS v3: `standard`; Java v2: standard-style strategy ⚠️ VERIFY current SDK defaults | `standard` everywhere; `adaptive` only for single-client batch jobs that must self-throttle | SDK client | Retry storms, tail latency | Throttling bursts | `adaptive` can slow the client heavily |
| Max attempts | Total tries | Attempts | `standard`: 3; botocore `legacy` for DynamoDB: 10 retries ⚠️ VERIFY | 3 for user-facing APIs; 5–10 for background jobs | SDK client | Latency budget | — | More attempts = longer worst case |
| Connect timeout | TCP/TLS connect | s / ms | boto3 60 s; Java Apache 2 s; JS v3 0 = none ⚠️ VERIFY | 1–3 s | SDK client | Fail-fast on network trouble | Always set in Lambda/API paths | Too low → false failures |
| Read / socket / request timeout | Wait for response | s / ms | boto3 60 s; Java socket 30 s; JS v3 `requestTimeout` 0 = none ⚠️ VERIFY | 1–3 s for single-item calls; longer for big Query/Scan pages | SDK client | Tail latency, stuck calls | Lambda timeouts | Too low → retries of slow-but-OK calls |
| Java `apiCallAttemptTimeout` / `apiCallTimeout` | Per attempt / whole call incl. retries | Duration | None | Attempt 1–2 s; total 3–5 s | SDK client | Bounded latency | User-facing paths | — |

```js
// JS v3: explicit timeouts + standard retries
import { DynamoDBClient } from "@aws-sdk/client-dynamodb";
import { NodeHttpHandler } from "@smithy/node-http-handler";
import { Agent } from "node:https";

export const ddb = new DynamoDBClient({
  maxAttempts: 3,
  retryMode: "standard",
  requestHandler: new NodeHttpHandler({
    connectionTimeout: 1000,
    requestTimeout: 3000,
    httpsAgent: new Agent({ keepAlive: true, maxSockets: 100 }),
  }),
});
```

### C.12 Throughput (capacity) settings

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `BillingMode` | On-demand vs provisioned | Enum | `PROVISIONED` in the raw API/CLI; console and many IaC tools default to on-demand ⚠️ VERIFY | On-demand for new tables | Table | Cost model, throttling behaviour | After 2–4 weeks of steady metrics | Provisioned → on-demand only 4×/24 h |
| `ProvisionedThroughput` RCU/WCU | Fixed capacity | Units/s | None (min 1) | Peak ÷ target utilisation (e.g., 70%) | Table, GSI | Cost, throttling | Traffic changes | Decreases limited (up to 27 per day) |
| Auto scaling target / min / max | Target tracking on utilisation | % / units | Console default target 70% ⚠️ VERIFY | Target 70%; min = normal trough; max = budgeted peak | Table, GSI | Cost vs throttling | Spiky load with steady base | Scales up in minutes, not seconds |
| `OnDemandThroughput` `MaxReadRequestUnits` / `MaxWriteRequestUnits` | Best-effort ceiling on on-demand usage | Request units/s | Not set (bounded only by the 40,000 per-table quota); `-1` removes it ⚠️ VERIFY `-1` | ~2× normal peak | Table, GSI | Cost bound; `ThrottlingException` above it | All prod on-demand tables | Too low = self-inflicted throttling; burst may briefly exceed it |
| `WarmThroughput` `ReadUnitsPerSecond` / `WriteUnitsPerSecond` | Instantly available throughput | Units/s | Set by history, free | Expected launch peak | Table, GSI | Spike readiness | Days before a known event | Charged; can't be decreased |
| Throughput quotas | Per-table and per-account caps | Units/s | Table: 40,000 RRU/WRU (on-demand) and 40,000 RCU/WCU (provisioned); account provisioned: 80,000 RCU and 80,000 WCU | Raise early, before launches | Account | Hard ceiling | Approaching 80% | — |

```bash
# On-demand guard-rail on table and one GSI
aws dynamodb update-table --table-name orders \
  --on-demand-throughput MaxReadRequestUnits=5000,MaxWriteRequestUnits=2000 \
  --global-secondary-index-updates '[{"Update":{"IndexName":"gsi1","OnDemandThroughput":{"MaxReadRequestUnits":3000,"MaxWriteRequestUnits":2000}}}]'

# Pre-warm before a sale
aws dynamodb update-table --table-name orders \
  --warm-throughput ReadUnitsPerSecond=60000,WriteUnitsPerSecond=20000

# Provisioned + auto scaling (Application Auto Scaling)
aws application-autoscaling register-scalable-target --service-namespace dynamodb \
  --resource-id table/orders --scalable-dimension dynamodb:table:WriteCapacityUnits \
  --min-capacity 100 --max-capacity 4000
aws application-autoscaling put-scaling-policy --service-namespace dynamodb \
  --resource-id table/orders --scalable-dimension dynamodb:table:WriteCapacityUnits \
  --policy-name orders-wcu-70 --policy-type TargetTrackingScaling \
  --target-tracking-scaling-policy-configuration \
  '{"TargetValue":70,"PredefinedMetricSpecification":{"PredefinedMetricType":"DynamoDBWriteCapacityUtilization"}}'
```

### C.13 Background jobs

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| TTL attribute | Auto-delete expired items | Epoch seconds (Number) | Disabled | Enable on any table with expiring data | Table | Storage; deletes are free (no WCU) | Data has a lifetime | Deletion is background, typically within a few days of expiry; filter expired items in reads |
| PITR + `RecoveryPeriodInDays` | Continuous backups | Days | Disabled; period 35 when enabled ⚠️ VERIFY | Enable in prod; period = your restore need | Table | Backup cost (by table size) | Prod and staging | Cost grows with size |
| AWS Backup plan | Scheduled snapshots, copies, cold storage | — | None | Daily + monthly with lifecycle | Account / table | Compliance, cross-account copies | Compliance requirements | Separate per-GB charges |
| Auto scaling | Adjust provisioned capacity | — | None | See C.12 | Table / GSI | Cost vs throttling | Provisioned mode | Reaction time minutes |
| GSI backfill | Online index build | — | — | Create in quiet hours | Index | Consumes index write capacity | New access pattern | Long for large tables |

```bash
aws dynamodb update-time-to-live --table-name sessions \
  --time-to-live-specification Enabled=true,AttributeName=expires_at   # once per table per hour
aws dynamodb update-continuous-backups --table-name orders \
  --point-in-time-recovery-specification PointInTimeRecoveryEnabled=true,RecoveryPeriodInDays=14
```

### C.14 Logging and audit

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| CloudTrail management events | Control-plane audit (Create/Update/DeleteTable, ...) | — | On (90-day event history, free) | Also send to an org trail in S3 | Account | Audit | Always | S3 storage |
| CloudTrail data events for DynamoDB | Item-level API audit (`GetItem`, `PutItem`, ...) | Events | Off | Only on sensitive tables, with selectors | Table selector | Compliance | Regulated data | Charged per event; volume can be huge |
| Contributor Insights | Top keys / throttled keys | — | Off | On for hot tables | Table / GSI | Hot-key visibility | Throttling investigations | Charged per rule and events |
| SDK logging | Request IDs, retries | Level | Off | Log `RequestId` + `ConsumedCapacity` on errors | SDK client | Debugging | Incidents | Log cost |

```bash
aws dynamodb update-contributor-insights --table-name orders --contributor-insights-action ENABLE
aws dynamodb update-contributor-insights --table-name orders --index-name gsi1 --contributor-insights-action ENABLE
```

### C.15 Security settings

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `SSESpecification` | Encryption-at-rest key type | Enum | AWS owned key (always encrypted) | AWS owned; AWS managed (`aws/dynamodb`) or CMK if audit/compliance needs key control | Table | KMS cost, CloudTrail visibility of key use | Compliance | CMK: KMS request charges; key disabled = table inaccessible |
| `DeletionProtectionEnabled` | Blocks `DeleteTable` | Bool | `false` | `true` in staging/prod | Table | Safety | Always in prod | One extra step to delete |
| Resource-based policy | Table/stream/index policy, cross-account | JSON ≤ 20 KB | None | Add explicit deny guard-rails; cross-account access | Table / stream | Access | Cross-account or guard-rails | Policy changes rate-limited |
| Tags for ABAC | Attribute-based access control | — | None | `env`, `app`, `owner`, `data-class` on every table | Table | Access + cost allocation | Always | Tag discipline needed |

```bash
aws dynamodb update-table --table-name orders --deletion-protection-enabled
aws dynamodb update-table --table-name orders \
  --sse-specification Enabled=true,SSEType=KMS,KMSMasterKeyId=alias/ddb-orders
```

### C.16 Limits (quick list)

| Limit | Value | Adjustable? |
|---|---|---|
| Item size | 400 KB (names + values; with LSIs, item + LSI projections) | No |
| Partition key / sort key length | 1–2,048 bytes / 1–1,024 bytes | No |
| Nesting depth | 32 levels | No |
| Number precision | 38 digits | No |
| Expression size | 4 KB per expression; 300 operators; `IN` up to 100 operands | No |
| Query/Scan page | 1 MB of data read per call | No |
| `BatchGetItem` | 100 items / 16 MB | No |
| `BatchWriteItem` | 25 put/delete requests / 16 MB | No |
| Transactions | 100 unique items / 4 MB | No |
| GSIs / LSIs per table | 20 (adjustable) / 5 (not adjustable) | See left |
| Tables per Region | 2,500 initially (raise via Support / account team, up to 10,000) | Yes |
| Table throughput | 40,000 read and 40,000 write units per table (both modes) | Yes |
| Account provisioned throughput | 80,000 RCU and 80,000 WCU per Region | Yes |
| Provisioned decreases | 4 per UTC day + 1 per hour without a decrease (max 27/day), table and GSIs tracked separately | No |
| Concurrent control-plane ops | 500 simultaneous `CreateTable`/`UpdateTable`/`DeleteTable`/resource-policy ops | Yes ⚠️ VERIFY |
| `UpdateTimeToLive` | 1 per table per hour | No |
| Resource policy size | 20 KB (whitespace counts) | No |
| Reserved capacity | 1,000,000 active units per account | Yes |

**Official docs:** [Service quotas](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/ServiceQuotas.html) · [Constraints](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Constraints.html) · [UpdateTable API](https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_UpdateTable.html) · [On-demand maximum throughput](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/on-demand-capacity-mode-max-throughput.html) · [Auto scaling](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/AutoScaling.html) · [Table classes](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/HowItWorks.TableClasses.html) · [DAX parameter groups](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/DAX.cluster-management.html) · [AWS SDK retry behavior](https://docs.aws.amazon.com/sdkref/latest/guide/feature-retry-behavior.html)

---

## D. Connection Management & Pooling

DynamoDB has **no database connections** in the classic sense. Every call is a stateless HTTPS request.
- There is no server-side session, no `max_connections` and no connection pooler such as PgBouncer.
- What you *do* manage is the **HTTP connection pool inside each SDK client**: how many TCP+TLS connections it keeps open, how long it keeps them, and how fast it gives up.
- The cost of getting this wrong is latency. A new TLS handshake adds tens of milliseconds to a call that would otherwise take single-digit milliseconds.

### D.1 The eight connection questions

| # | Question | Supported? | How | Config | Command / snippet |
|---|---|---|---|---|---|
| 1 | Native (server-side) pooling? | **No**, not needed (stateless HTTPS) | The SDK keeps a client-side HTTP pool | SDK client options | See D.3 |
| 2 | External poolers (PgBouncer-style)? | **No** | Not applicable | — | — |
| 3 | Proxies? | Partial | HTTP(S) forward proxies are supported by SDKs (`HTTPS_PROXY`); VPC endpoints replace proxies for private access; DAX is a cache, not a pooler | `HTTPS_PROXY`, `NO_PROXY`; SDK proxy config | `export HTTPS_PROXY=http://proxy:3128` |
| 4 | Multiplexing? | Partial | HTTP/1.1 keep-alive reuses connections serially. The Java v2 async client (Netty / AWS CRT) multiplexes many in-flight requests over a pool. HTTP/2 for DynamoDB ⚠️ VERIFY (not generally advertised) | Async client + `maxConcurrency` | C.4 snippet |
| 5 | Idle connections and timeouts? | Yes, client side | Keep-alive on; idle reaper closes stale sockets; connect/request timeouts bound waits | `keepAlive`, `connectionMaxIdleTime`, `connect_timeout`, `read_timeout` | C.3, C.11 |
| 6 | Driver/client reuse? | **Yes, critical** | Create one client per process (or per Lambda execution environment) at module scope; never per request | Code structure | D.4 |
| 7 | Limits? | No server connection limit | Limits are throughput (units/s), not connections. Client limits: pool size (boto3 10, JS v3 50, Java 50 by default; see C.3), OS file descriptors, NAT gateway connection tracking | Pool sizes | `ulimit -n` |
| 8 | Monitoring? | Client side only | SDK metrics/logs (pool waits, retries), X-Ray/OpenTelemetry spans, CloudWatch `SuccessfulRequestLatency` (server time only) | SDK logging, X-Ray | J.4 |

### D.2 Sizing rule

```
pool size per client  ≈  peak concurrent in-flight requests from that process
                      ≈  (requests per second from the process) × (p99 latency in seconds) × 1.5 headroom
```

Worked examples:
- **API server.** 2,000 req/s from one process, p99 of 10 ms: `2000 × 0.010 × 1.5 = 30` connections. The boto3 default of 10 would queue; set `max_pool_connections=32`.
- **Batch job.** 32 worker threads sharing one boto3 client: `max_pool_connections=32`. Fewer means threads wait on "Connection pool is full, discarding connection" warnings and lose throughput.
- **Lambda.** One request at a time per execution environment. A pool of 1–10 is enough unless the handler fans out with `Promise.all` / `asyncio.gather`. If it does, size the pool for that fan-out.

Do not over-size pools on purpose. Extra sockets cost memory and file descriptors, and they do not buy throughput if your table's capacity is the real limit.

### D.3 Keep-alive by SDK

| SDK | Keep-alive default | Pool setting | Notes |
|---|---|---|---|
| JS v3 (`@aws-sdk/client-dynamodb`) | On (the SDK's `NodeHttpHandler` uses a keep-alive agent) | `httpsAgent.maxSockets` (default 50 ⚠️ VERIFY) | Ignore `AWS_NODEJS_CONNECTION_REUSE_ENABLED`; that was v2 |
| boto3 / botocore | On (urllib3 pool) | `max_pool_connections` (default 10) | `tcp_keepalive=True` adds OS-level probes |
| Java v2 Apache (sync) | On | `maxConnections` (default 50 ⚠️ VERIFY) | Also consider `UrlConnectionHttpClient` (smaller, faster cold start) or `AwsCrtHttpClient` |
| Java v2 Netty (async) | On | `maxConcurrency` (default 50 ⚠️ VERIFY) | Use one async client and share it |

### D.4 Lambda pattern (client reuse across invocations)

A Lambda execution environment is reused for many invocations. Anything created **outside the handler** survives between them, including SDK clients and their open TLS connections. Anything created **inside the handler** is rebuilt on every call.

**JavaScript (Node.js 20/22, SDK v3):**

```js
// handler.mjs
import { DynamoDBClient } from "@aws-sdk/client-dynamodb";
import { DynamoDBDocumentClient, GetCommand } from "@aws-sdk/lib-dynamodb";
import { NodeHttpHandler } from "@smithy/node-http-handler";

// Module scope: created once per execution environment, reused by every invocation
const client = new DynamoDBClient({
  maxAttempts: 3,
  requestHandler: new NodeHttpHandler({ connectionTimeout: 1000, requestTimeout: 2000 }),
});
const doc = DynamoDBDocumentClient.from(client, {
  marshallOptions: { removeUndefinedValues: true },
});

export const handler = async (event) => {
  const { Item } = await doc.send(new GetCommand({
    TableName: process.env.TABLE, Key: { pk: event.pk, sk: "META" },
  }));
  return Item ?? null;
};
```

**Python (boto3):**

```python
# handler.py
import os, boto3
from botocore.config import Config

# Module scope = reused across warm invocations
_ddb = boto3.resource("dynamodb", config=Config(
    retries={"mode": "standard", "max_attempts": 3},
    connect_timeout=1, read_timeout=2, tcp_keepalive=True,
))
_table = _ddb.Table(os.environ["TABLE"])

def handler(event, context):
    resp = _table.get_item(Key={"pk": event["pk"], "sk": "META"})
    return resp.get("Item")
```

**Java (SDK v2):**

```java
// Handler.java
public class Handler implements RequestHandler<Map<String, String>, Map<String, AttributeValue>> {
    // static = created once per execution environment (and can be primed by SnapStart)
    private static final DynamoDbClient DDB = DynamoDbClient.builder()
        .httpClient(UrlConnectionHttpClient.builder()          // light client = faster cold start
            .connectionTimeout(Duration.ofSeconds(1))
            .socketTimeout(Duration.ofSeconds(2)).build())
        .overrideConfiguration(o -> o.apiCallTimeout(Duration.ofSeconds(4))
                                     .apiCallAttemptTimeout(Duration.ofSeconds(2)))
        .region(Region.of(System.getenv("AWS_REGION")))       // explicit region skips the lookup chain
        .build();

    @Override
    public Map<String, AttributeValue> handleRequest(Map<String, String> in, Context ctx) {
        return DDB.getItem(r -> r.tableName(System.getenv("TABLE"))
            .key(Map.of("pk", AttributeValue.fromS(in.get("pk")),
                        "sk", AttributeValue.fromS("META")))).item();
    }
}
```

Lambda tips:
- Set the Region and credentials provider explicitly in Java to cut cold-start time. Consider **SnapStart** for Java.
- Keep SDK timeouts well below the Lambda timeout, so a hung call is retried instead of killing the invocation.
- Lambda concurrency × per-invocation request rate is your **real** traffic. A sudden concurrency jump on an on-demand table can still exceed warm throughput (A.7).

### D.5 Concurrency control and throttling (the "pool" you actually tune)

Since capacity, not connections, is the limit, the most important client behaviour is how it reacts to throttling:

| Situation | What the SDK does | What you do |
|---|---|---|
| `ProvisionedThroughputExceededException` / `ThrottlingException` | Retries with exponential backoff + jitter (`standard` mode); also draws from a client-side retry quota bucket so it stops retrying when most calls fail | Keep `standard`. Fix the cause: capacity, hot key, max throughput |
| Many workers hammering one table in a batch job | Each worker retries independently, which multiplies the load | Use `adaptive` retry mode **or** an explicit token-bucket rate limiter in the job |
| `BatchWriteItem` returns `UnprocessedItems` | **Not** retried automatically; the call "succeeds" | Loop with backoff until `UnprocessedItems` is empty (F.8) |
| `BatchGetItem` returns `UnprocessedKeys` | Not retried automatically | Same loop |
| `TransactionCanceledException` (conflict) | Not retried for `ConditionalCheckFailed` reasons | Inspect `CancellationReasons`; retry only `TransactionConflict` |
| Server 5xx (`InternalServerError`, `ServiceUnavailable`) | Retried | Alarm on `SystemErrors` |

**Official docs:** [Programming with DynamoDB and the AWS SDKs](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Programming.html) · [Error handling and retries](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Programming.Errors.html) · [Reuse connections with keep-alive in Node.js (SDK v3)](https://docs.aws.amazon.com/sdk-for-javascript/v3/developer-guide/node-reusing-connections.html) · [boto3 configuration](https://boto3.amazonaws.com/v1/documentation/api/latest/guide/configuration.html) · [Java v2 HTTP clients](https://docs.aws.amazon.com/sdk-for-java/latest/developer-guide/http-configuration.html) · [Lambda best practices](https://docs.aws.amazon.com/lambda/latest/dg/best-practices.html)

---

## E. Caching & Resource Optimization

### E.1 What DynamoDB caches by itself

DynamoDB has **no user-visible cache**: no buffer pool hit ratio and no cache size setting.
- Single-digit-millisecond reads come from the storage design, not a cache you can tune.
- Every read is charged in full, whether or not the service had the data "hot" internally.

So "caching" in DynamoDB always means putting **something in front of it**. The four options:

| Cache | Label | Latency | Saves read units? | Consistency | Effort |
|---|---|---|---|---|---|
| DAX | Managed-service only | Microseconds for hits | Yes (hits are not charged on the table) | Eventual; write-through for items | API-compatible client swap |
| ElastiCache (Valkey / Redis OSS / Memcached) | Managed-service only (engines are External tool OSS) | Sub-millisecond | Yes | Whatever your code implements (cache-aside) | You write cache logic |
| In-process cache (Lambda/container memory) | Native (your code) | Nanoseconds | Yes | Per-instance, short TTL | Lowest; tiny scope |
| CDN / API cache (CloudFront, API Gateway cache) | Managed-service only | Edge | Yes | HTTP TTL | For public, cacheable GET responses |

### E.2 DynamoDB Accelerator (DAX)

**How it works.**
- DAX is a cluster of cache nodes inside your VPC, with 1 primary and 0–10 read replicas.
- You point the **DAX client** at the cluster endpoint, and it speaks the DynamoDB API.
- Reads it can serve come from its caches. Everything else is passed through to DynamoDB.

| Operation | DAX behaviour |
|---|---|
| `GetItem`, `BatchGetItem` (eventually consistent) | **Item cache.** Hit → return; miss → read DynamoDB, store, return |
| `Query`, `Scan` (eventually consistent) | **Query cache**, keyed on the exact request parameters. Hit → return; miss → call DynamoDB, store the result set |
| Any read with `ConsistentRead=true` | Passed through to DynamoDB, **not cached** |
| `PutItem`, `UpdateItem`, `DeleteItem`, `BatchWriteItem` | **Write-through.** Writes to DynamoDB first, then updates the **item cache**. Does **not** update or invalidate the **query cache** |
| `TransactWriteItems`, `TransactGetItems` | Passed through ⚠️ VERIFY (supported by the DAX client but not cached) |
| Control plane (`CreateTable`, `UpdateTable`, ...) | **Not supported.** Call DynamoDB directly |
| PartiQL (`ExecuteStatement`) | ⚠️ VERIFY support in current DAX clients |

**Configuration.**

| Setting | Where | Default | Starting point |
|---|---|---|---|
| Node type | Cluster (create time) | — | Families: `dax.t3.*` (dev/burstable), `dax.r5.*` (memory-optimised prod) ⚠️ VERIFY current families |
| Nodes | Cluster | — | 3 (one per AZ) for prod; 1 is allowed but has no HA |
| `record-ttl-millis` (item cache TTL) | Parameter group | 300,000 ms (5 min) | Staleness your users accept |
| `query-ttl-millis` (query cache TTL) | Parameter group | 300,000 ms ⚠️ VERIFY | Seconds, because writes do not invalidate it; `0` = no query caching |
| Encryption at rest | Cluster (create time) | Off ⚠️ VERIFY | On |
| Encryption in transit (TLS) | Cluster (create time) | `NONE` ⚠️ VERIFY | `TLS` (TLS port 9111; plaintext 8111) |
| Subnet group / security group | Cluster | — | Private subnets in 3 AZs; allow only app SGs |
| IAM role for DAX | Cluster | — | Least privilege to the tables it caches |

**Enable / disable.** Enabling DAX means creating a cluster and switching the client:

```js
// JS: DAX client for SDK v3 ⚠️ VERIFY package name/version for your runtime
import { DynamoDBDocument } from "@aws-sdk/lib-dynamodb";
import AmazonDaxClient from "@amazon-dax-sdk/lib-dax";
const dax = new AmazonDaxClient({ endpoints: [process.env.DAX_ENDPOINT], region: "us-east-1" });
const doc = DynamoDBDocument.from(dax);   // same commands as the normal Document client
```

```python
# Python: amazondax package
from amazondax import AmazonDaxClient
dax = AmazonDaxClient.resource(endpoint_url="daxs://orders-cache.xxxxxx.dax-clusters.us-east-1.amazonaws.com")
table = dax.Table("orders")
```

To disable DAX, switch the client back to the normal DynamoDB client, then delete the cluster. Nothing about the table changes.

> ⚠️ Danger: `aws dax delete-cluster` removes all nodes immediately. Any client still pointing at the endpoint fails until it is reconfigured, so switch clients first.

**Invalidation rules (the part people get wrong).**
- The **item cache** is updated by write-through *only when the write goes through the same DAX cluster*. Writes that go straight to DynamoDB, from other services, another cluster, Lambda without DAX, or global-table replication, leave DAX stale until the TTL expires or LRU evicts the entry.
- The **query cache** is never invalidated by writes. Results stay until `query-ttl-millis` or eviction.
- **Negative caching.** A miss for an item that does not exist is cached too, for the item TTL ⚠️ VERIFY. "Create then read" through different paths can look like the item is missing.
- **Eviction** is LRU when memory is full; it is always on. Watch `EvictedSize`.

**Memory cost.** The cache holds the item size plus overhead. The query cache holds whole result sets, which can be large. Size the nodes so the hot item set plus hot query results fit with about 30% headroom.

**Hit ratio monitoring.** Use the CloudWatch namespace `AWS/DAX`:

```
item hit ratio  = ItemCacheHits  / (ItemCacheHits  + ItemCacheMisses)
query hit ratio = QueryCacheHits / (QueryCacheHits + QueryCacheMisses)
```

Also alarm on `CPUUtilization`, `ThrottledRequestCount`, `ErrorRequestCount`, `FaultRequestCount` and `EvictedSize`.

**When to use DAX.**
- **Yes:** read-heavy traffic (for example more than 80% reads) on a hot key set; repeated reads of the same items; microsecond latency needs; eventually consistent reads are fine; the app runs in a VPC.
- **No:**
  - write-heavy traffic;
  - mostly strongly consistent reads;
  - every read hitting a different key (low hit ratio);
  - many writers bypassing DAX;
  - Lambda functions outside a VPC;
  - small tables where on-demand reads are already cheap. A 3-node cluster has a fixed hourly cost and may cost more than the reads it saves.

### E.3 ElastiCache / Valkey (cache-aside)

Use ElastiCache when you need:
- caching of *computed* results, such as aggregates or joined views;
- cross-service sharing;
- data structures (sorted sets for leaderboards, rate-limit counters);
- explicit invalidation, which DAX cannot do for its query cache.

The pattern is cache-aside: read the cache; on a miss, read DynamoDB and `SET key value EX ttl`. On a write, update DynamoDB, then `DEL` the key. Delete rather than update, to avoid race conditions.

A DynamoDB Streams → Lambda trigger can invalidate cache keys for writes made by *other* services.

See [../redis/02-architecture-guide.md](../redis/02-architecture-guide.md) for cache configuration.

### E.4 In-process caches

Config tables, feature flags and reference data are read often and change rarely. Keep them in a module-level map with a short TTL (30–300 s). In Lambda, this lives as long as the execution environment.

This is free, but each instance has its own copy, so updates appear gradually.

### E.5 Other resource optimizations

| Technique | Saves | How |
|---|---|---|
| Shorter attribute names (`st` instead of `orderStatus`) | Units + storage (names count toward item size) | Data model; map in code |
| Compress large text attributes (gzip → Binary) | Units + storage | App code; you lose filter/query on that attribute |
| Large objects in S3, pointer in DynamoDB | Units, 400 KB limit | Store `s3://bucket/key` |
| Vertical partitioning (split a big item into "hot" and "cold" items under the same partition key) | Read units for frequent reads | `sk = META` (small, hot) and `sk = DETAIL` (big, rare) |
| Projection `KEYS_ONLY` + fetch on demand | Index write units + storage | Index design |
| TTL | Storage; deletes are free | C.13 |
| Eventually consistent reads | 50% read units | Default |

**Official docs:** [DAX overview](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/DAX.html) · [How DAX works (item and query cache)](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/DAX.concepts.html) · [DAX consistency models](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/DAX.consistency.html) · [DAX cluster sizing](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/DAX.sizing-guide.html) · [DAX metrics](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/dax-metrics-dimensions-dax.html) · [Best practices for storing large items](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/bp-use-s3-too.html)

---

## F. Performance Tuning

DynamoDB has **no query planner, no optimizer hints and no statistics**. A request does exactly what you asked for, and nothing more. `GetItem` and `Query` go straight to one partition, while `Scan` reads everything. So "tuning" means three things:
- choosing keys so each request touches as few items and partitions as possible,
- keeping items small, and
- measuring capacity units on every request.

### F.1 Measure first: `ReturnConsumedCapacity`, `Count` and `ScannedCount`

There is no `EXPLAIN`. Instead, ask each request what it cost (Native, request scope).

```bash
aws dynamodb query \
  --table-name Orders \
  --key-condition-expression "pk = :p" \
  --filter-expression "#s = :st" \
  --expression-attribute-names '{"#s":"status"}' \
  --expression-attribute-values '{":p":{"S":"CUST#42"},":st":{"S":"OPEN"}}' \
  --return-consumed-capacity INDEXES \
  --query '{Count:Count,Scanned:ScannedCount,Cap:ConsumedCapacity}'
```

| Field | Meaning | What to look for |
|---|---|---|
| `ScannedCount` | Items DynamoDB read *before* the filter | Large `ScannedCount`, small `Count` means you are paying for items you throw away |
| `Count` | Items returned *after* the filter | — |
| `ConsumedCapacity` (`TOTAL` / `INDEXES`) | Units charged, split by table and each index with `INDEXES` | Writes that charge many GSIs mean write amplification |
| `LastEvaluatedKey` | Present when the 1 MB page limit was hit | Loop until it is absent |
| `ReturnItemCollectionMetrics=SIZE` (writes) | Size estimate of the item collection (LSI tables) | Collections approaching 10 GB (see N.16) |

Rule: **cost = what DynamoDB read, not what it returned.**

### F.2 Cost math you need to know

| Operation | How it is charged (read unit = 4 KB, write unit = 1 KB) |
|---|---|
| `GetItem` | Item size rounded **up** to the next 4 KB. Eventually consistent = ½ unit per 4 KB, strongly consistent = 1, transactional = 2 |
| `BatchGetItem` | Each item is rounded up to 4 KB **separately**, then summed |
| `Query` | Sizes of **all items read** are summed, then rounded up to 4 KB **once per page**. Many small items in one collection are cheap |
| `Scan` | Same as Query, across the whole table or segment |
| `PutItem` / `DeleteItem` | Item size rounded up to the next 1 KB. Transactional = 2× |
| `UpdateItem` | The **larger** of the before and after item sizes, rounded up to 1 KB. Changing one byte of a 30 KB item costs 30 write units |
| GSI write | Each GSI the item projects into gets its own write. An update that changes a GSI key costs a delete plus a put in that GSI |
| Failed conditional write | **Still charged** (see F.7) |

Worked example. A 6 KB item read strongly consistent costs 2 RCU, and eventually consistent costs 1 RCU. The same item written costs 6 WCU. With 3 GSIs projecting `ALL`, it costs up to 6 + 3×6 = 24 WCU.

### F.3 Key design and write sharding

Each physical partition serves at most **3,000 read units/s and 1,000 write units/s**. This is per partition, whatever the table's capacity. Adaptive capacity and split-for-heat (A.6) help, but **a single partition key value** can never go beyond one partition's limits. That is because all items with the same partition key live together, unless split-for-heat can split on the sort key.

| Pattern | When to use | How |
|---|---|---|
| High-cardinality key | Always the first choice | `userId`, `orderId`, `deviceId` — not `status`, `date`, `country` |
| Composite sort key | Hierarchies and range queries | `SK = "ORDER#2026-12-17#000123"` → `begins_with(SK,"ORDER#2026-12")` |
| **Write sharding (random suffix)** | One logical key gets >1,000 WCU/s (a counter, "today's events") | `pk = "EVENTS#2026-12-17#" + rand(0..N-1)`. Reads must fan out N `Query` calls and merge them |
| **Write sharding (calculated suffix)** | You need to `GetItem` a single item later | `suffix = hash(orderId) % N`, so the reader can compute it |
| Time bucketing | Time series | One partition key per hour/day per source; old buckets expire by TTL |
| Sparse GSI | "Find the few items in state X" | Only items that *have* the GSI key attribute are indexed. Remove the attribute when done |

Starting point for N (shard count): peak WCU for that key ÷ ~500 (leave half the 1,000 WCU/s ceiling as headroom). Then validate under load.

```python
import random, boto3
N = 10  # shard count: starting point, validate with a load test
ddb = boto3.client("dynamodb")
def put_event(day, event_id, body):
    ddb.put_item(TableName="Events", Item={
        "pk": {"S": f"EVENTS#{day}#{random.randrange(N)}"},
        "sk": {"S": event_id}, "body": {"S": body}})
# Reading a day = N parallel Query calls, one per shard, merged in the app.
```

### F.4 Item size is throughput

The 400 KB item limit includes attribute **names**. Smaller items mean fewer units on every read and write, and on every GSI copy.

- Use short attribute names on hot, high-volume tables (`ts` rather than `eventTimestamp`). Hide this behind your data mapper.
- Compress big text (gzip, zstd) into a Binary attribute.
- Move blobs larger than ~100 KB to S3 and store the S3 key. This is a starting point, not a limit.
- Split rarely-read large attributes into a separate item (`SK = "PROFILE#DETAIL"`), so hot reads stay small (vertical partitioning).
- Do not store a growing list in one item, such as all comments on a post. Use one item per child under the same partition key.

### F.5 Projection and filter expressions do not save read units

| Expression | Saves network bytes? | Saves RCU? |
|---|---|---|
| `ProjectionExpression` | Yes | **No.** The whole item is read, then trimmed |
| `FilterExpression` | Yes | **No.** It is applied after the read. `ScannedCount` is what you pay for |
| `KeyConditionExpression` | Yes | **Yes.** This is the only expression that limits what is read |
| `Limit` | Yes | Yes. It caps items *evaluated* (before the filter), so a filter plus `Limit=10` may return 0 items |

To reduce reads, either move the filter into the key (composite sort key, or a GSI keyed on the filtered attribute) or read fewer, smaller items.

### F.6 GSI and LSI projections

| Projection | Index write cost | Index storage | Reads that need other attributes |
|---|---|---|---|
| `KEYS_ONLY` | Smallest | Smallest | Need a second `GetItem` / `BatchGetItem` on the base table (GSIs cannot fetch from the table). LSIs fetch automatically, at extra RCU |
| `INCLUDE` (list of attributes, up to 100 projected attributes across all indexes of a table) | Medium | Medium | None, if the list covers the query |
| `ALL` | Same as base item size | Full copy | None |

Rules of thumb:
- Project only what the query on that index needs.
- A GSI with `ALL` on a table with 1 KB → 8 KB items increases write cost on that index 8×.
- Every GSI is a separate write. 5 GSIs means up to 6 writes per item change.
- Writes to a GSI are **not** charged if the update does not touch any attribute projected into it, or its keys.

**GSI back-pressure (provisioned mode).** If a GSI's write capacity is too low, writes to the **base table** are throttled. Give GSIs at least the base table's WCU for the attributes they project, or use on-demand. See N.14.

### F.7 Conditional writes and condition expressions

- A `ConditionExpression` that evaluates to false returns `ConditionalCheckFailedException` and **still consumes write units**, based on item size.
- Use `ReturnValuesOnConditionCheckFailure=ALL_OLD` to get the current item back in the error. This avoids an extra `GetItem`.
- Optimistic locking (a `version` attribute plus `ConditionExpression "version = :v"`) is cheap and correct. Under heavy contention on one item, it turns into many paid retries. Redesign the hot item instead (F.3).
- `attribute_not_exists(pk)` on `PutItem` is the standard "insert only if new" check. It is cheaper than a read followed by a write.

Watch the `ConditionalCheckFailedRequests` metric (J.1). A sudden rise means contention or a logic bug.

### F.8 Batching: `BatchGetItem` / `BatchWriteItem` and the `UnprocessedItems` loop

Batch calls save **round trips, not capacity units**. Every item is charged as if sent alone. The batch call can also **partly succeed**:
- `BatchWriteItem`: up to 25 puts/deletes, 16 MB total. Returns `UnprocessedItems`.
- `BatchGetItem`: up to 100 keys, 16 MB. Returns `UnprocessedKeys`.

Batches are not atomic. There is no `UpdateItem` in a batch.

```python
import time, random, boto3
ddb = boto3.client("dynamodb")

def batch_write_all(table, requests):           # requests: list of {"PutRequest":{...}}
    for i in range(0, len(requests), 25):      # 25 = BatchWriteItem limit
        pending = {table: requests[i:i+25]}
        attempt = 0
        while pending:
            resp = ddb.batch_write_item(RequestItems=pending)
            pending = resp.get("UnprocessedItems") or {}
            if pending:                         # throttled items come back here
                attempt += 1
                if attempt > 8:
                    raise RuntimeError("gave up on UnprocessedItems")
                time.sleep(min(2 ** attempt * 0.05, 5) * random.random())  # full jitter
```

The SDK retries **throttling exceptions** automatically. It does **not** resend `UnprocessedItems`. That loop is your code's job. Higher-level helpers do handle it for you, such as boto3 `Table.batch_writer()`, the Java v2 Enhanced Client `batchWriteItem` with its retry loop, and the JS `lib-dynamodb` document client (with your own loop).

### F.9 Parallel scan (when you really must scan)

`Scan` with `Segment` / `TotalSegments` splits the key space so N workers read in parallel (Native).

```bash
# Worker 3 of 16
aws dynamodb scan --table-name Orders --total-segments 16 --segment 3 \
  --projection-expression "pk,sk,amount" --return-consumed-capacity TOTAL
```

Starting points:
- Use 1 segment per worker thread.
- Start with total segments ≈ table size in GB, capped by how many units you can afford to burn.
- Throttle each worker, for example with `Limit` and a token bucket.

A parallel scan can use **all** of a provisioned table's capacity and starve production traffic. For analytics, use export to S3 instead (F.11, M.7).

### F.10 Transactions: cost and tuning

| Fact | Value | Source scope |
|---|---|---|
| Max actions per `TransactWriteItems` / `TransactGetItems` | 100 items, 4 MB aggregate | Request |
| Cost | 2 write units per 1 KB (writes), 2 read units per 4 KB (reads): double a normal op | Request |
| Isolation | Serializable between transactions; non-transactional reads can see committed data only | — |
| Idempotency | `ClientRequestToken` makes retries safe for 10 minutes | Request |
| Conflicts | Two transactions on the same item → one gets `TransactionCanceledException` (`TransactionConflict`) | — |
| Cross-Region | MREC: atomic only in the Region where written. MRSC: transactions not supported | Global tables |

Tuning tips:
- Keep transactions small. Do not use them for bulk loads.
- Do not put a hot "counter" item into every transaction. It serializes them.
- Retry `TransactionCanceledException` only when the `CancellationReasons` code is `TransactionConflict` or `ThrottlingError`. A `ConditionalCheckFailed` reason is a business failure, not a retryable one.

### F.11 Bulk loading: pick the right tool

| Need | Tool | Label | Write units on the table? | Notes |
|---|---|---|---|---|
| Brand-new table from files | **Import from S3** (`ImportTable`) | Managed-service only | **No.** Priced per GB of uncompressed source data ⚠️ VERIFY current per-GB price | CSV, DynamoDB JSON or Ion; GZIP/ZSTD; creates the table (and GSIs) as part of the import; up to 50 concurrent import jobs per account |
| Load into an **existing** table | **Bulk put items** (`StartBulkPutItems`, CLI `aws dynamodb start-bulk-put-items`) | Managed-service only | Billed per bulk-put pricing ⚠️ VERIFY whether charged as WCU or per GB | GA 2026-11 ⚠️ VERIFY. DynamoDB JSON or Ion, optional gzip/zstd. **Standard** tier up to 100 GB, **Accelerated** tier up to 1 TB per operation. 5 concurrent operations per tier per account, 1 per table. Up to 50,000 S3 objects, ≤5 GB each. `MaxWriteRequestUnits` ≥ 1,024 caps its speed. Full-item puts only (no partial updates) |
| Small or continuous loads | `BatchWriteItem` loop (F.8) | Native | Yes, normal WCU | Easy; you own retries and back-off |
| Transform while loading | AWS Glue (DynamoDB connector) / EMR (Hive/Spark) | Managed-service only | Yes; set the write-throughput percent | Good when you need joins or reshaping |
| From another table or a backup | Restore (PITR / on-demand backup), export + import | Managed-service only | No for restore/import | Restore always creates a **new** table |

Notes:
- Bulk loads into an on-demand table can be throttled at first. A new on-demand table starts with modest warm throughput. Set **warm throughput** (C.12) before the load, or let bulk put items pace itself with `MaxWriteRequestUnits`.
- Load **in random key order**, not sorted by partition key. Sorted input hammers one partition at a time.

```bash
# Bulk put into an existing table (verify parameter names with: aws dynamodb start-bulk-put-items help)
aws dynamodb start-bulk-put-items \
  --table-name Orders \
  --s3-source "S3Bucket=my-load-bucket,S3KeyPrefix=orders/2026-12/" \
  --input-format DYNAMODB_JSON --input-compression-type GZIP \
  --max-write-request-units 4096        # ⚠️ VERIFY exact flag names for tier selection
```

### F.12 PartiQL pitfalls

PartiQL (`ExecuteStatement`, `BatchExecuteStatement`, `ExecuteTransaction`) is Native. It turns SQL-like text into the same Get/Query/Scan calls. Command examples are in [01-commands.md](01-commands.md).

| Pitfall | Why it hurts | Fix |
|---|---|---|
| `SELECT * FROM Orders WHERE status = 'OPEN'` | No partition-key equality → **full table scan**, charged for every item | Always include `WHERE pk = ?` (or `pk IN [...]`) on the table or a GSI: `SELECT * FROM "Orders"."status-index" WHERE status = ?` |
| `WHERE pk = ? OR other = ?` | `OR` with a non-key attribute → scan | Split into separate statements |
| Expecting SQL joins / `GROUP BY` / `ORDER BY` on any column | Not supported (`ORDER BY` only on the sort key with a partition-key condition) | Model the access pattern, or export to analytics |
| No pagination | Results stop at 1 MB; you must pass `NextToken` | Loop on `NextToken` |
| String-built statements | Injection risk, and no plan caching benefit anyway | Use `?` parameters |
| Assuming IAM blocks scans | `dynamodb:PartiQLSelect` allows both | Add a deny on full scans: condition key `dynamodb:FullTableScan` ⚠️ VERIFY key name |

### F.13 Latency: where the milliseconds go

| Layer | Typical cause of slow requests | Fix |
|---|---|---|
| SDK client | New TLS connection per request; client created per call | One client per process, keep-alive on (D.3) |
| Retries | `SuccessfulRequestLatency` is fine, but app p99 is high | Retries after throttling or timeouts. Check `ThrottledRequests`, use adaptive retry mode |
| Network path | NAT gateway hop, cross-AZ, cross-Region | Gateway VPC endpoint (I.7); same-Region clients |
| Item size | Large items take longer to transfer and to unmarshal | F.4 |
| Strong consistency | Must go to the leader replica | Use eventual consistency where it is safe |
| Hot partition | Throttles look like latency once retries kick in | F.3, F.14 |
| Need for microseconds | Single-digit ms is the service floor | DAX (E.2) for cache hits |

Server-side latency is `SuccessfulRequestLatency` (J.1). Client latency is measured with SDK metrics or tracing (J.4). A big gap between the two points to the client, the network or retries.

### F.14 Finding hot partitions and throttling causes

1. **CloudWatch throttle metrics.** Start with `ReadThrottleEvents` / `WriteThrottleEvents` / `ThrottledRequests` per table and per GSI.
2. **Throttling reason metrics.** Since 2025, DynamoDB reports *why* a request was throttled. Each `ThrottlingException` carries a `ThrottlingReasons` list ⚠️ VERIFY field name. There are also per-reason metrics ⚠️ VERIFY exact metric names:
   - key-range (hot partition): `ReadKeyRangeThroughputThrottleEvents` / `WriteKeyRangeThroughputThrottleEvents`
   - provisioned capacity exceeded: `ReadProvisionedThroughputThrottleEvents` / `WriteProvisionedThroughputThrottleEvents`
   - account limit: `ReadAccountLimitThrottleEvents` / `WriteAccountLimitThrottleEvents`
   - on-demand maximum reached: `ReadMaxOnDemandThroughputThrottleEvents` / `WriteMaxOnDemandThroughputThrottleEvents`
3. **CloudWatch Contributor Insights for DynamoDB** (Managed-service only, paid). It shows the most-accessed and most-throttled partition keys and sort keys. It has a "throttled keys only" mode, which costs less than tracking all accessed keys ⚠️ VERIFY mode names (`ACCESSED_AND_THROTTLED_KEYS` / `THROTTLED_KEYS`).

```bash
aws dynamodb update-contributor-insights --table-name Orders \
  --contributor-insights-action ENABLE
aws dynamodb describe-contributor-insights --table-name Orders
# Then: CloudWatch console > Contributor Insights > DynamoDBContributorInsights-PKC-Orders...
```

Reading the results:
- **One key dominates** → shard it (F.3) or cache it (E.2).
- **Provisioned reason** → raise capacity or auto scaling targets (C.12).
- **Account reason** → request a quota increase.
- **Max on-demand reason** → your own `OnDemandThroughput` cap was hit (by design, or set too low).

**Official docs:** [Best practices for partition keys](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/bp-partition-key-design.html) · [Write sharding](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/bp-partition-key-sharding.html) · [Read/write capacity units](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/read-write-operations.html) · [Query: filter expressions](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Query.FilterExpression.html) · [Parallel scan](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Scan.html#Scan.ParallelScan) · [GSI projections & throttling](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/GSI.html) · [Transactions](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/transaction-apis.html) · [Import from S3](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/S3DataImport.HowItWorks.html) · [PartiQL select](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/ql-reference.select.html) · [Contributor Insights](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/contributorinsights_HowItWorks.html) · [Diagnosing throttling](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/TroubleshootingThrottling.html)

---

## G. Scalability & High Availability

Within one Region, DynamoDB is already highly available. Every table is stored on **three replicas in three Availability Zones**, and this is not a setting. What you *do* decide:
- how the table scales (capacity mode and warm throughput),
- how it survives a whole-Region outage (global tables), and
- how you undo mistakes (PITR, backups).

### G.1 Availability targets (SLA)

| Deployment | SLA monthly uptime target | Label |
|---|---|---|
| Single-Region table | 99.99% ⚠️ VERIFY | Managed-service only |
| Global table (MREC or MRSC) | 99.999% ⚠️ VERIFY | Managed-service only |

The SLA is a service-credit promise, not an RPO/RTO. It does **not** protect you from your own deletes, bad deploys or bad data. That is what backups are for.

### G.2 RPO / RTO menu

| Option | Protects against | RPO (data you can lose) | RTO (time to recover) | Type |
|---|---|---|---|---|
| Multi-AZ storage (always on) | AZ failure, disk/node failure | 0 for acknowledged writes | Seconds (automatic) | Built-in |
| **PITR** (continuous backups) | Bad writes, accidental deletes, app bugs | Seconds: restore to any second within the recovery window (1–35 days, default 35) | Minutes to hours. A restore creates a **new table**, and the time grows with table size | Built-in, paid (per GB-month) |
| **On-demand backup** | Long-term retention, pre-change snapshots | Time of the backup | Minutes to hours (new table) | Built-in, paid |
| **AWS Backup** (schedules, cross-Region/account copy, cold storage, vault lock) | Region loss for backups, ransomware, compliance retention | Backup schedule interval | Minutes to hours, plus copy time | Paid-managed |
| **Global tables MREC** | Region outage, local latency for global users | Usually ~seconds (asynchronous; watch `ReplicationLatency`) | Near zero: point the app at another Region | Built-in, paid (replicated writes + storage per Region) |
| **Global tables MRSC** | Region outage with **no** data loss | **0** (strongly consistent across Regions) | Near zero: any Region can serve | Built-in, paid |
| Export to S3 (+ S3 replication) | Analytics copy, very long-term archive | Export time | Hours (needs import to a new table) | Built-in, paid |
| Third-party backup (e.g., Commvault, Druva, Clumio) | Org-wide backup policy | Product-specific | Product-specific | External (commercial) |

### G.3 Scaling inside one Region

| Mechanism | What it does | Your knob |
|---|---|---|
| Partition auto-split | Splits partitions as data or traffic grows | None (automatic) |
| Adaptive capacity | Gives a hot partition unused table throughput | None (automatic) |
| Split for heat | Splits a hot partition by sort key range | None. Does not help a single hot *item* |
| **On-demand mode** | Scales to previously seen peaks immediately. New peaks over ~2× previous are absorbed as the table splits ⚠️ VERIFY "double the previous peak" wording | `BillingMode=PAY_PER_REQUEST`; optional `OnDemandThroughput` cap |
| **Provisioned + auto scaling** | Application Auto Scaling target tracking on utilization | Min, max, target % (C.12). Scale-down limited to 27 decreases/day per table |
| **Warm throughput** | Pre-splits partitions so a table/GSI can *instantly* serve a known peak (read and write units/s) | `--warm-throughput ReadUnitsPerSecond=..,WriteUnitsPerSecond=..` on create/update. Paid one-time ⚠️ VERIFY pricing structure |

Use warm throughput before a launch, a migration cut-over or a big bulk load. It works in both capacity modes and is checked with `describe-table` (`WarmThroughput.Status`).

```bash
aws dynamodb update-table --table-name Orders \
  --warm-throughput ReadUnitsPerSecond=50000,WriteUnitsPerSecond=20000
aws dynamodb describe-table --table-name Orders --query 'Table.WarmThroughput'
```

### G.4 Global tables: MREC vs MRSC

| | MREC (multi-Region **eventual** consistency) | MRSC (multi-Region **strong** consistency) |
|---|---|---|
| Version | Global tables 2019.11.21 | Global tables 2019.11.21, MRSC mode (GA 2025-06-30) |
| Regions | Any supported Regions, any number of replicas | Exactly 3 Regions in one Region set: 3 replicas, **or** 2 replicas + 1 **witness** Region |
| Conflict resolution | Last writer wins (per item, by timestamp) | None needed: writes are synchronously replicated |
| Strongly consistent read | Only within the Region where data was written | Any Region sees the latest write |
| RPO | Seconds (in-flight replication) | 0 |
| Write latency | Local | Higher: cross-Region round trip on every write |
| TTL / transactions | Supported (transactions are atomic only in the Region written) | **Not supported** |
| Change mode later | — | Consistency mode is fixed at creation; create a new table to change it |
| Quota | Standard | Up to 400 MRSC tables per account ⚠️ VERIFY |
| Adding a replica | Backfills from existing data (up to ~10 TB/day) | At creation of the MRSC set |

How to pick:
- **MREC** is the default choice: active-active, low write latency, rare conflicts on the same item. Make writes idempotent, and use a version attribute when the same item can be written in two Regions.
- **MRSC** is for the "must never lose an acknowledged write and must read latest anywhere" case (ledgers, inventory). You accept higher write latency and lose TTL and transactions.

```bash
# MREC: add a replica Region to an existing table (2019.11.21)
aws dynamodb update-table --table-name Orders \
  --replica-updates '[{"Create":{"RegionName":"eu-west-1"}}]'
aws dynamodb describe-table --table-name Orders --query 'Table.Replicas'
```

Requirements and gotchas:
- Streams with `NEW_AND_OLD_IMAGES` is required for MREC (enabled for you).
- Settings that are *per replica*: table class, auto scaling, point-in-time recovery, Contributor Insights, KMS key (per Region key), and resource policies. Check each Region.
- Write capacity must be enough in **every** Region. Replicated writes consume replicated write units (rWCU) or WRU in the other Regions.
- A legacy 2017.11.29 global table should be upgraded (K.6).

### G.5 Testing failover

- Drill with **AWS Fault Injection Service (FIS)**. It has a DynamoDB global-table action that pauses replication to a replica so you can test Region isolation ⚠️ VERIFY action name (`aws:dynamodb:global-table-pause-replication`).
- Use AWS Resilience Hub or your own game days to check:
  - that the app retries against another Region endpoint, and
  - that DNS / Route 53 health checks fail over.
- Test restores on a schedule (K.9). A backup you have never restored is a hope, not a plan.

### G.6 Read and write scaling patterns

| Goal | Pattern |
|---|---|
| More reads on the same keys | DAX (E.2), ElastiCache, or eventual-consistency reads on GSIs |
| More reads globally | Global table replicas near users (MREC) |
| More writes on one key | Write sharding (F.3), or aggregate in the app / Streams and write less often |
| More writes overall | On-demand, or provisioned with a higher max; raise the account quota |
| Huge one-off writes | Import from S3 / bulk put items (F.11) with warm throughput |
| Isolate analytics | Export to S3 / zero-ETL (M.7), never `Scan` the hot table |

**Official docs:** [Global tables](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/GlobalTables.html) · [Multi-Region strong consistency](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/multi-region-strong-consistency-gt.html) · [Point-in-time recovery](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Point-in-time-recovery.html) · [On-demand backup and restore](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/BackupRestore.html) · [AWS Backup for DynamoDB](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/backuprestore_HowItWorksAWS.html) · [Warm throughput](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/warm-throughput.html) · [On-demand capacity mode](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/on-demand-capacity-mode.html) · [Resilience in DynamoDB](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/disaster-recovery-resiliency.html) · [DynamoDB SLA](https://aws.amazon.com/dynamodb/sla/)

---

## H. Resource Utilization & Cost Optimization

You never pay for CPU or RAM. You pay for **requests (or provisioned units), storage, and extras** such as backups, replicas, streams, DAX nodes and data transfer. This section gives the **price structure only**. Prices differ by Region and change over time, so always check the [DynamoDB pricing page](https://aws.amazon.com/dynamodb/pricing/) for your Region ⚠️ VERIFY all per-Region prices before quoting them.

### H.1 What you are billed for

| Item | Unit of billing | Applies to | Notes |
|---|---|---|---|
| On-demand reads / writes | Per million read request units (RRU) / write request units (WRU) | On-demand tables and GSIs | 1 RRU = one 4 KB strongly consistent read (½ for eventual); 1 WRU = one 1 KB write; transactions 2× |
| Provisioned reads / writes | Per RCU-hour / WCU-hour provisioned (used or not) | Provisioned tables and GSIs | Billed on what you *set*, not what you use |
| Storage | Per GB-month (table + indexes, plus ~100 bytes overhead per item) | All | Standard-IA has a lower storage price |
| Replicated writes | Per replicated WRU / rWCU-hour | Global tables | Every write is paid again in each replica Region |
| PITR | Per GB-month of table size | Tables with PITR on | Recovery window does not change price ⚠️ VERIFY |
| On-demand backup | Per GB-month stored | Backups | Plus per GB for restores |
| AWS Backup | Per GB-month (warm / cold tiers) + copies | Backup plans | Cold storage needs "advanced features" enabled |
| Export to S3 | Per GB exported (full and incremental) | Exports | Plus S3 storage |
| Import from S3 | Per GB of uncompressed source data | Imports | No WCU charged |
| Bulk put items | Per its own pricing dimension ⚠️ VERIFY | Bulk loads | — |
| Streams | Per `GetRecords` read request unit (Lambda triggers are free) | DynamoDB Streams | Kinesis Data Streams destination billed per change data capture unit + KDS costs |
| DAX | Per node-hour (by node type) | DAX clusters | Plus data transfer across AZs |
| Contributor Insights | Per events processed (CloudWatch pricing) | Enabled tables/GSIs | Leave it on only where useful |
| Warm throughput | One-time charge for raising warm throughput ⚠️ VERIFY | Tables/GSIs | — |
| Data transfer | Per GB out of Region / internet; cross-Region replication | All | Same-Region in-AZ traffic to DynamoDB is free; NAT gateway is not |
| Free tier | 25 GB storage and 25 provisioned RCU + 25 WCU (Standard class), per account per Region ⚠️ VERIFY current terms | — | — |

### H.2 On-demand vs provisioned: the break-even

There is no fixed percentage that works everywhere, so work it out with your Region's prices:

```text
On-demand monthly   = (reads_per_month  × RRU_price / 1e6) + (writes_per_month × WRU_price / 1e6)
Provisioned monthly = (provisioned_RCU × hours × RCU_hour_price) + (provisioned_WCU × hours × WCU_hour_price)

Average utilization u = actual units used / units provisioned
Provisioned is cheaper when  u  >  (unit-hour price × 3600) / (request-unit price)   ← compute per Region
```

Rules of thumb:
- **On-demand** wins for new tables, spiky or unpredictable traffic, dev/test tables, and tables idle most of the day.
- **Provisioned + auto scaling** wins for smooth, predictable traffic where auto scaling can hold utilization high, typically at a target of 70%.
- **Provisioned + reserved capacity** is cheapest for a steady baseline that will last 1–3 years.
- You may switch a table **to** on-demand up to **4 times per 24 hours**, and to provisioned at any time. So try both and compare a full billing week.
- Since late 2024 on-demand unit prices were reduced substantially, so re-check old decisions ⚠️ VERIFY size of the reduction.

### H.3 Reserved capacity

| Fact | Value |
|---|---|
| Terms | 1 year or 3 years |
| Applies to | **Provisioned** capacity (RCU/WCU) only, not on-demand ⚠️ VERIFY |
| Table class | **Standard** table class only (not Standard-IA) ⚠️ VERIFY |
| Payment | Upfront fee plus a discounted hourly rate |
| Scope | Per Region, shared across the account (or org, with consolidated billing) ⚠️ VERIFY |
| Quota | Up to 1,000,000 reserved units per account (raisable) |
| Replicated writes | Reserved rWCU can be bought for global tables ⚠️ VERIFY |

Buy reserved capacity only for the **minimum** you have seen for months. Leave the spikes to auto scaling at the normal hourly rate.

### H.4 Table classes: Standard vs Standard-IA

| | Standard (default) | Standard-Infrequent Access |
|---|---|---|
| Storage price | Base | Lower (docs: "up to 60% lower") ⚠️ VERIFY |
| Read/write price | Base | Higher ⚠️ VERIFY percentage |
| Features | All | Same features and performance |
| Reserved capacity | Yes | No |
| Change | `update-table --table-class` (limited number of changes per 30 days ⚠️ VERIFY count) | Same |

Choose Standard-IA when **storage is more than about half of the table's total bill**. This is a starting point; check it with Cost Explorer. Typical cases are logs, audit history and old orders that are kept but rarely read.

```bash
aws dynamodb update-table --table-name AuditLog --table-class STANDARD_INFREQUENT_ACCESS
```

### H.5 TTL: free deletes

- TTL deletes **do not consume write units** (Managed-service only).
- They happen in the background, usually within a few days of expiry ⚠️ VERIFY current wording. Expired-but-not-yet-deleted items can still be read, so filter them out: `#ttl > :now`.
- TTL deletes appear in Streams with a service principal identity (`userIdentity.principalId = "dynamodb.amazonaws.com"`). This lets you archive them to S3 with a Lambda.
- Global tables MREC: TTL deletes in one Region are replicated as normal deletes, which costs replicated writes in the other Regions ⚠️ VERIFY.

TTL is the cheapest "data lifecycle policy" you can have. Set `expiresAt` (epoch seconds) when you write the item.

### H.6 Backups and PITR cost

- **PITR**: turn it on for production tables holding data that cannot be rebuilt. For caches, derived tables and test tables, it is usually waste.
- **On-demand backups** live until deleted. Use **AWS Backup** lifecycle rules so old ones expire or move to cold storage.
- Restores and exports are charged per GB. Test restores (K.9) on small tables, or count their cost in your budget.

### H.7 Network cost: gateway endpoint vs NAT

| Path from a private subnet | Cost to reach DynamoDB | Notes |
|---|---|---|
| **Gateway VPC endpoint** | No charge for the endpoint or data ⚠️ VERIFY | Route-table based, same Region only |
| Interface VPC endpoint (PrivateLink) | Per endpoint-hour per AZ + per GB | Needed for on-premises / peered VPC access via private IP |
| NAT gateway | Per NAT-hour + per GB processed | The usual surprise bill item |
| Internet gateway (public subnet) | Data transfer rules only | Not private |

Waste signal: NAT gateway `BytesOutToDestination` grows with DynamoDB traffic. Add the gateway endpoint (I.7).

### H.8 Indexes, projections and item size

Every GSI is a second table that you pay for in writes and storage.
- A table with 4 GSIs projecting `ALL` pays roughly **5× the writes and 5× the storage** of the base table alone.
- Drop GSIs nobody queries. Find them with CloudWatch: `ConsumedReadCapacityUnits` with `GlobalSecondaryIndexName` dimension = 0 for 30 days.
- Prefer `KEYS_ONLY` / `INCLUDE` (F.6).
- Use **sparse** GSIs: only items with the attribute are written to the index.
- Shrink items (F.4). Every KB saved is saved in the table, every index copy, every replica and every backup.
- Vector indexes are billed separately ⚠️ VERIFY pricing dimensions. Keep embeddings only on items that need search.

### H.9 Budgets, tags and guard-rails

- **Tags**: tag every table, GSI-heavy table and DAX cluster with `team`, `app`, `env`, `cost-center`. Activate them as **cost allocation tags** in Billing.
- **AWS Budgets** with alerts per tag/env. **Cost Anomaly Detection** for DynamoDB.
- **On-demand maximum throughput** (`OnDemandThroughput`) on every on-demand table and GSI. This acts as a fuse against runaway loops (C.12).
- Auto scaling **max** values act as the same fuse for provisioned tables.
- SCPs / IAM to deny `dynamodb:CreateTable` without tags in production accounts (I.4).

### H.10 The Waste Hunt checklist

Run these once a month. `$T` is a table name and `$R` is a Region. Every check is Managed-service only (it uses the real AWS APIs).

| # | Check | Command | Waste found → action |
|---|---|---|---|
| 1 | Tables with zero traffic for 30 days | `aws cloudwatch get-metric-statistics --namespace AWS/DynamoDB --metric-name ConsumedReadCapacityUnits --dimensions Name=TableName,Value=$T --start-time $(date -u -v-30d +%FT%TZ) --end-time $(date -u +%FT%TZ) --period 2592000 --statistics Sum` (repeat for writes) | 0 both → back up, then delete or switch to on-demand |
| 2 | Provisioned tables with low utilization | Same metric vs `aws dynamodb describe-table --table-name $T --query 'Table.ProvisionedThroughput'` | Avg < ~30% → lower min / target or switch to on-demand |
| 3 | Unused GSIs | Check #1 with `Name=GlobalSecondaryIndexName,Value=$IDX` added | 0 reads → delete the GSI |
| 4 | GSIs projecting `ALL` | `aws dynamodb describe-table --table-name $T --query 'Table.GlobalSecondaryIndexes[].{n:IndexName,p:Projection.ProjectionType}'` | `ALL` without need → recreate as `INCLUDE` |
| 5 | Time-bounded data without TTL | `aws dynamodb describe-time-to-live --table-name $T` | `DISABLED` → enable TTL |
| 6 | Storage-heavy Standard tables | `aws dynamodb describe-table --table-name $T --query 'Table.{gb:TableSizeBytes,cls:TableClassSummary.TableClass}'` + Cost Explorer | Storage > half of bill → Standard-IA |
| 7 | Old on-demand backups | `aws dynamodb list-backups --backup-type USER --time-range-upper-bound $(date -u -v-90d +%s)` | Delete or move to AWS Backup lifecycle |
| 8 | PITR on non-critical tables | `aws dynamodb describe-continuous-backups --table-name $T --query 'ContinuousBackupsDescription.PointInTimeRecoveryDescription'` | Dev/test/derived → disable (see Danger in K.2) |
| 9 | Contributor Insights left on | `aws dynamodb list-contributor-insights --query 'ContributorInsightsSummaries[?ContributorInsightsStatus==\`ENABLED\`]'` | Disable when the investigation is over |
| 10 | Production scans | CloudWatch `ReturnedItemCount` / `ConsumedReadCapacityUnits` with `Operation=Scan` ⚠️ VERIFY dimension availability | Replace with Query/GSI or export |
| 11 | DAX clusters underused | `aws cloudwatch get-metric-statistics --namespace AWS/DAX --metric-name CPUUtilization ...` and `ItemCacheHits` vs `ItemCacheMisses` | Low hit ratio or CPU → downsize or remove |
| 12 | NAT instead of gateway endpoint | `aws ec2 describe-vpc-endpoints --filters Name=service-name,Values=com.amazonaws.$R.dynamodb` | None → create a gateway endpoint |
| 13 | Replicas nobody reads | `describe-table --query 'Table.Replicas'` + per-Region read metrics | Remove replica (after DR review) |
| 14 | Untagged tables | `aws resourcegroupstaggingapi get-resources --resource-type-filters dynamodb:table --query 'ResourceTagMappingList[?length(Tags)==\`0\`].ResourceARN'` | Tag or delete |
| 15 | Kinesis destination with no consumers | `aws dynamodb describe-kinesis-streaming-destination --table-name $T` | Disable if unused |

(The `date -v` syntax is macOS/BSD. On Linux use `date -u -d '30 days ago' +%FT%TZ`.)

**Official docs:** [Pricing overview (docs)](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/CostOptimization.html) · [Capacity modes](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/capacity-mode.html) · [Reserved capacity](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/reserved-capacity.html) · [Table classes](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/HowItWorks.TableClasses.html) · [TTL](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/TTL.html) · [Cost optimization: table class](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/CostOptimization_TableClass.html) · [Gateway endpoints](https://docs.aws.amazon.com/vpc/latest/privatelink/vpc-endpoints-ddb.html) · [Using cost allocation tags](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Tagging.html) · [Pricing page](https://aws.amazon.com/dynamodb/pricing/)

---

## I. Security & Access Management

DynamoDB has **no database users, passwords, roles or GRANT statements**. Every request is an AWS API call, signed with **SigV4** and authorized by **IAM**. Security therefore means three things:
- IAM policy design,
- encryption key choice, and
- network paths.

All features in this section are Managed-service only. DynamoDB Local accepts any credentials and ignores policies.

### I.1 Authentication

| Method | Use for | Notes |
|---|---|---|
| IAM role (instance profile, ECS task role, Lambda execution role, EKS Pod Identity / IRSA) | All workloads | Short-lived credentials, rotated automatically. **The default choice** |
| IAM Identity Center (SSO) | Humans: console and CLI | `aws sso login` |
| Cognito identity pools / web identity federation | Mobile/web clients writing directly | Combine with `dynamodb:LeadingKeys` (I.3) |
| IAM user access keys | Avoid | Long-lived secrets; if unavoidable, rotate and scope tightly |

### I.2 Least-privilege identity policies

Grant actions on **specific table and index ARNs**, never `dynamodb:*` on `*`.

```json
{
  "Version": "2012-10-17",
  "Statement": [{
    "Sid": "OrdersAppReadWrite",
    "Effect": "Allow",
    "Action": ["dynamodb:GetItem","dynamodb:Query","dynamodb:PutItem",
               "dynamodb:UpdateItem","dynamodb:BatchGetItem","dynamodb:ConditionCheckItem"],
    "Resource": [
      "arn:aws:dynamodb:eu-west-1:111122223333:table/Orders",
      "arn:aws:dynamodb:eu-west-1:111122223333:table/Orders/index/*"
    ]
  }]
}
```

Things to note:
- `Scan`, `DeleteItem`, `DeleteTable`, `UpdateTable`, `RestoreTable*`, `ExportTableToPointInTime` and `PartiQL*` are separate actions. Leave them out unless needed.
- PartiQL has its own actions: `dynamodb:PartiQLSelect`, `PartiQLInsert`, `PartiQLUpdate`, `PartiQLDelete`.
- Transactions are authorized per contained action, plus `dynamodb:ConditionCheckItem` for condition checks.

### I.3 Fine-grained access control (condition keys)

| Condition key | What it restricts | Example use |
|---|---|---|
| `dynamodb:LeadingKeys` | Partition key values the caller may touch | Each user only reads/writes items where `pk = ${cognito-identity.amazonaws.com:sub}` |
| `dynamodb:Attributes` | Which attributes may be read/written | Hide `ssn`, `salary` from a support role |
| `dynamodb:Select` | Allowed `Select` values (e.g. `SPECIFIC_ATTRIBUTES`) | Force projection when using `dynamodb:Attributes` |
| `dynamodb:ReturnValues` | Allowed `ReturnValues` on writes | Prevent `ALL_OLD` from leaking hidden attributes |
| `dynamodb:ReturnConsumedCapacity` | Allowed values | Rarely needed |
| `dynamodb:EnclosingOperation` | Lets you allow an action only inside a PartiQL/transaction call ⚠️ VERIFY | Advanced |
| `dynamodb:FullTableScan` | Deny PartiQL statements that would scan ⚠️ VERIFY | Block accidental full scans (F.12) |

```json
{
  "Effect": "Allow",
  "Action": ["dynamodb:GetItem","dynamodb:Query","dynamodb:PutItem","dynamodb:UpdateItem"],
  "Resource": "arn:aws:dynamodb:eu-west-1:111122223333:table/UserData",
  "Condition": {
    "ForAllValues:StringEquals": {
      "dynamodb:LeadingKeys": ["${cognito-identity.amazonaws.com:sub}"],
      "dynamodb:Attributes": ["pk","sk","displayName","prefs"]
    },
    "StringEqualsIfExists": {"dynamodb:Select": "SPECIFIC_ATTRIBUTES",
                             "dynamodb:ReturnValues": ["NONE","UPDATED_NEW"]}
  }
}
```

**DAX caveat.** DAX authorizes the *cluster* call, and its cache is shared. Fine-grained conditions such as `LeadingKeys` are **not** a safe isolation boundary through DAX. Only give DAX access to callers allowed to read everything the cluster caches ⚠️ VERIFY current wording in "DAX access control".

### I.4 Resource-based policies and organization guard-rails

**Resource-based policies** attach to a **table**, an **index** (via the table), or a **stream**.

Uses:
- cross-account access without assuming roles;
- restricting access to a VPC endpoint or an org (`aws:PrincipalOrgID`);
- an explicit deny of destructive actions.

| Fact | Value |
|---|---|
| Max policy size | 20 KB |
| Rate | `PutResourcePolicy`: up to 25 requests per second per account, with a 15-second wait before updating the same table again |
| Evaluated with | Identity policies, SCPs, RCPs, permission boundaries (normal IAM logic) |
| Global tables | Set per replica (not replicated) |
| Block public access | Policies granting public/anonymous access are rejected ⚠️ VERIFY |

```bash
aws dynamodb put-resource-policy \
  --resource-arn arn:aws:dynamodb:eu-west-1:111122223333:table/Orders \
  --policy file://orders-resource-policy.json
aws dynamodb get-resource-policy --resource-arn arn:aws:dynamodb:eu-west-1:111122223333:table/Orders
```

```json
{
  "Version": "2012-10-17",
  "Statement": [{
    "Sid": "DenyOutsideVpcEndpoint",
    "Effect": "Deny",
    "Principal": "*",
    "Action": "dynamodb:*",
    "Resource": ["arn:aws:dynamodb:eu-west-1:111122223333:table/Orders",
                 "arn:aws:dynamodb:eu-west-1:111122223333:table/Orders/*"],
    "Condition": {"StringNotEquals": {"aws:SourceVpce": "vpce-0abc1234def567890"},
                  "BoolIfExists": {"aws:ViaAWSService": "false"}}
  }]
}
```

> ⚠️ Danger: A `Deny` with `Principal: "*"` also applies to **your admin roles and to the console**. Always add an exception for a break-glass role (`aws:PrincipalArn`) before applying it. Otherwise you can lock yourself out of the table, and only a principal that is still allowed can call `DeleteResourcePolicy` to undo it.

**Org guard-rails (SCP / RCP)** across many accounts:
- deny `dynamodb:DeleteTable` and `dynamodb:DeleteBackup` in production accounts, except for a break-glass role;
- deny `dynamodb:CreateTable` without required tags (`aws:RequestTag/...`);
- deny turning off PITR (`dynamodb:UpdateContinuousBackups`) in production.

### I.5 Encryption at rest (KMS)

All data is encrypted at rest. **You cannot turn this off.** Encryption covers the table, indexes, streams, backups, global table replicas and exports (exports use S3 encryption settings). You only choose the key.

| Key type | Who manages it | Cost | Audit in CloudTrail | When |
|---|---|---|---|---|
| **AWS owned key** (default) | AWS, not visible in your account | No extra charge | No | Most tables |
| **AWS managed key** (`aws/dynamodb`) | AWS, visible in your account | KMS charges | Yes | You need key-use audit |
| **Customer managed key** | You (rotation, key policy, can disable) | KMS key + request charges | Yes | Compliance, crypto-shredding, cross-account control |

- Switching keys: up to **4 times in the first 24 hours**, then **once every 6 hours** per table.
- If a customer managed key is disabled or scheduled for deletion, the table becomes **inaccessible**. After a grace period, DynamoDB archives it ⚠️ VERIFY "inaccessible table" timeline.
- DAX has its own encryption-at-rest option, chosen at **cluster creation** only.

> ⚠️ Danger: Scheduling deletion of a customer managed KMS key used by a table, its backups or its exports makes that data **permanently unreadable** once the key is deleted. Use key disable (reversible) for testing, never deletion.

```bash
aws dynamodb update-table --table-name Orders \
  --sse-specification Enabled=true,SSEType=KMS,KMSMasterKeyId=alias/orders-cmk
```

### I.6 Encryption in transit

- All endpoints are **HTTPS (TLS)**. A minimum TLS version applies across AWS APIs (TLS 1.2+) ⚠️ VERIFY.
- **FIPS endpoints** (`dynamodb-fips.<region>.amazonaws.com`) exist in US and Canada Regions. Enable them with `AWS_USE_FIPS_ENDPOINT=true` or the SDK setting `use_fips_endpoint`.
- **DAX**: encryption in transit (TLS, `daxs://` endpoint) is chosen at **cluster creation** only.
- **Client-side encryption**: the **AWS Database Encryption SDK** (External tool (OSS), Apache-2.0) encrypts and signs attributes *before* they leave your app, with searchable encryption via beacons. Use it when even AWS operators must not see plaintext.

### I.7 Network: VPC endpoints and `aws:SourceVpce`

| | Gateway endpoint | Interface endpoint (PrivateLink) |
|---|---|---|
| Cost | Free ⚠️ VERIFY | Hourly per AZ + per GB |
| How it works | Route table entry to the DynamoDB prefix list | ENIs with private IPs in your subnets |
| Reachable from on-premises / other VPCs / other Regions | No | Yes (VPN/Direct Connect/peering) |
| DNS | Normal public DNS names | Endpoint-specific DNS names (`*.vpce.amazonaws.com`) ⚠️ VERIFY private DNS support |
| Policy | Endpoint policy | Endpoint policy + security groups |
| Condition key in table/IAM policy | `aws:SourceVpce`, `aws:SourceVpc` | `aws:SourceVpce`, `aws:SourceVpc` |
| DAX | Not used (DAX lives in your VPC) | Not used |

Starting point:
- Use a gateway endpoint in every VPC that talks to DynamoDB.
- Add an interface endpoint only for on-premises or cross-VPC access.
- Lock tables to the endpoint with a resource policy (I.4).
- Keep `aws:SourceIp` conditions out of policies for VPC traffic. Through endpoints, the source IP is private and will not match.

```bash
aws ec2 create-vpc-endpoint --vpc-id vpc-0123 --vpc-endpoint-type Gateway \
  --service-name com.amazonaws.eu-west-1.dynamodb --route-table-ids rtb-0aaa rtb-0bbb
```

### I.8 Auditing with CloudTrail

| Event type | Logged by default? | Examples | Cost |
|---|---|---|---|
| Management (control-plane) events | Yes | `CreateTable`, `UpdateTable`, `DeleteTable`, `PutResourcePolicy`, `UpdateContinuousBackups`, `RestoreTableToPointInTime` | Free first copy |
| **Data events** | **No.** Enable them per trail or event data store with advanced event selectors | `GetItem`, `PutItem`, `Query`, `Scan`, `ExecuteStatement`, Streams `GetRecords` | Per event; can be large on busy tables |

Starting point:
- Enable data events only for sensitive tables.
- Filter by `eventName` (for example, writes and deletes only) to control the cost.

### I.9 Deletion protection

- `DeletionProtectionEnabled=true` blocks `DeleteTable` until someone turns it off. Default: **off**.
- Set it on every production table, and on replicas. Each replica has its own setting ⚠️ VERIFY.

```bash
aws dynamodb update-table --table-name Orders --deletion-protection-enabled
```

### I.10 Attribute-based access control (ABAC)

DynamoDB supports tag-based authorization: `aws:ResourceTag/<key>`, `aws:RequestTag/<key>` and `aws:TagKeys` in IAM conditions. This lets one policy cover all tables tagged `team=payments` ⚠️ VERIFY GA date and action coverage.

Tag-on-create (`--tags` on `create-table`) needs `dynamodb:TagResource` permission.

### I.11 Security quick wins

1. Roles, not access keys.
2. Least-privilege actions on table/index ARNs.
3. Deletion protection on production.
4. PITR on production.
5. Customer managed KMS key where compliance needs it.
6. Gateway endpoint plus a resource policy limiting access to the endpoint.
7. CloudTrail data events on sensitive tables.
8. No `Scan`/`PartiQLSelect` for app roles that do not need them.
9. SCP deny on `DeleteTable` / `DeleteBackup` in production.

**Official docs:** [Identity and access management](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/security-iam.html) · [Fine-grained access control](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/specifying-conditions.html) · [Condition keys for DynamoDB](https://docs.aws.amazon.com/service-authorization/latest/reference/list_amazondynamodb.html) · [Resource-based policies](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/access-control-resource-based.html) · [Encryption at rest](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/EncryptionAtRest.html) · [Data protection / in transit](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/data-protection.html) · [VPC endpoints for DynamoDB](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/vpc-endpoints-dynamodb.html) · [CloudTrail logging](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/logging-using-cloudtrail.html) · [Deletion protection](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/WorkingWithTables.Basics.html#WorkingWithTables.Basics.DeletionProtection) · [ABAC](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/attribute-based-access-control.html) · [DAX access control](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/DAX.access-control.html) · [AWS Database Encryption SDK](https://docs.aws.amazon.com/database-encryption-sdk/latest/devguide/what-is-database-encryption-sdk.html)

---

## J. Monitoring & Observability

DynamoDB has no server to log into, so there is no `top`, slow query log or process list. Observability comes from four places:
1. **CloudWatch metrics**: per table, per index, per operation. Free for the standard set.
2. **CloudWatch Contributor Insights**: shows the hottest keys (paid).
3. **CloudTrail**: who changed what (I.8).
4. **Client-side signals**: `ReturnConsumedCapacity`, SDK retry counts, X-Ray / OpenTelemetry traces.

### J.1 Key metrics and alarms

All metrics live in the `AWS/DynamoDB` namespace. Dimensions are `TableName`, `GlobalSecondaryIndexName`, `Operation` and `ReceivingRegion`. Most metrics arrive every **1 minute**; some account-level metrics arrive every 5 minutes ⚠️ VERIFY.

| Metric | Unit / statistic to use | What it tells you | Starting-point alarm |
|---|---|---|---|
| `ConsumedReadCapacityUnits` / `ConsumedWriteCapacityUnits` | Count; use **Sum ÷ 60** for per-second rate | Real usage (both modes) | > 80% of provisioned for 5 min (provisioned) |
| `ProvisionedReadCapacityUnits` / `ProvisionedWriteCapacityUnits` | Count, Average | Current provisioned level (auto scaling changes it) | Info only |
| `ReadThrottleEvents` / `WriteThrottleEvents` | Count, Sum | Requests over capacity, per table and per GSI | Sum > 0 for 5 min on the table **and on each GSI** |
| `ThrottledRequests` | Count, Sum | Requests where at least one event was throttled | Sum > 0 for 5 min |
| `SystemErrors` | Count, Sum | HTTP 500 from DynamoDB (retryable) | Sum > 0 for 3 periods |
| `UserErrors` | Count, Sum; **account/Region level only** | HTTP 400s: validation, auth, missing table | Spike vs baseline |
| `ConditionalCheckFailedRequests` | Count, Sum | Failed conditional writes (expected in optimistic locking) | Only if unexpected |
| `TransactionConflict` | Count, Sum | Item-level transaction conflicts | Sustained rise |
| `SuccessfulRequestLatency` | ms; **p50/p99, Average**, per `Operation` | Service-side latency only (not network or client) | p99 GetItem > your SLO |
| `ReturnedItemCount` | Count, Average | Items per Query/Scan | Large Scan values = waste |
| `ReplicationLatency` | ms, Average/Max; dimension `ReceivingRegion` | Global table lag (MREC) | > 60 s for 5 min (start point) |
| `OnlineIndexPercentageProgress` | Percent | GSI backfill progress | Info |
| `OnlineIndexConsumedWriteCapacity` / `OnlineIndexThrottleEvents` | Count | GSI backfill cost and throttling | `OnlineIndexThrottleEvents` > 0 |
| `TimeToLiveDeletedItemCount` | Count, Sum | Items removed by TTL | Drops to 0 unexpectedly |
| `AccountProvisionedReadCapacityUtilization` / `...Write...` | Percent | Share of the **account** provisioned quota used | > 80% |
| `MaxProvisionedTableReadCapacityUtilization` / `...Write...` | Percent | Highest table share of the per-table quota | > 80% |
| `OnDemandMaxReadRequestUnits` / `OnDemandMaxWriteRequestUnits` | Count | The max throughput you set (on-demand) | Info; compare to consumed |
| Throttle-reason metrics (key-range vs capacity-exceeded) | Count | Why you were throttled (F.14) ⚠️ VERIFY exact names | > 0 |
| `AgeOfOldestUnreplicatedRecord` (Kinesis Data Streams for DynamoDB) | ms ⚠️ VERIFY | Lag to Kinesis | Rising |

Streams consumers: watch Lambda `IteratorAge` (DynamoDB Streams trigger). If it rises, the consumer is falling behind. Records expire after **24 hours**.

```bash
# Alarm: any write throttling on table or its GSI (repeat per GSI with the GlobalSecondaryIndexName dimension)
aws cloudwatch put-metric-alarm --alarm-name Orders-WriteThrottle \
  --namespace AWS/DynamoDB --metric-name WriteThrottleEvents \
  --dimensions Name=TableName,Value=Orders \
  --statistic Sum --period 60 --evaluation-periods 5 --threshold 0 \
  --comparison-operator GreaterThanThreshold --treat-missing-data notBreaching \
  --alarm-actions arn:aws:sns:eu-west-1:111122223333:dba-alerts
```

**Recommended alarms.** CloudWatch offers a "recommended alarms" set for DynamoDB in the console. Starting point: enable it, then tune thresholds ⚠️ VERIFY current list.

### J.2 Top 15 monitoring commands

```bash
# 1. Table status, size, item count (size/count refresh roughly every 6 hours)
aws dynamodb describe-table --table-name Orders \
  --query 'Table.{Status:TableStatus,Bytes:TableSizeBytes,Items:ItemCount,Mode:BillingModeSummary.BillingMode,Class:TableClassSummary.TableClass}'
# 2. GSI status and backfill
aws dynamodb describe-table --table-name Orders --query 'Table.GlobalSecondaryIndexes[].{Name:IndexName,Status:IndexStatus,Backfilling:Backfilling}'
# 3. Account quotas vs usage
aws dynamodb describe-limits
# 4. Consumed writes per second over the last hour (Sum / 60)
aws cloudwatch get-metric-statistics --namespace AWS/DynamoDB --metric-name ConsumedWriteCapacityUnits \
  --dimensions Name=TableName,Value=Orders --statistics Sum --period 60 \
  --start-time $(date -u -v-1H +%FT%TZ) --end-time $(date -u +%FT%TZ)      # GNU date: -d '-1 hour'
# 5. Throttles on a GSI
aws cloudwatch get-metric-statistics --namespace AWS/DynamoDB --metric-name ReadThrottleEvents \
  --dimensions Name=TableName,Value=Orders Name=GlobalSecondaryIndexName,Value=GSI1 \
  --statistics Sum --period 300 --start-time $(date -u -v-1d +%FT%TZ) --end-time $(date -u +%FT%TZ)
# 6. p99 latency of Query
aws cloudwatch get-metric-statistics --namespace AWS/DynamoDB --metric-name SuccessfulRequestLatency \
  --dimensions Name=TableName,Value=Orders Name=Operation,Value=Query \
  --extended-statistics p99 --period 300 --start-time $(date -u -v-3H +%FT%TZ) --end-time $(date -u +%FT%TZ)
# 7. Auto scaling policies and recent scaling activity
aws application-autoscaling describe-scaling-policies --service-namespace dynamodb --resource-id table/Orders
aws application-autoscaling describe-scaling-activities --service-namespace dynamodb --resource-id table/Orders --max-items 10
# 8. Contributor Insights status / enable
aws dynamodb describe-contributor-insights --table-name Orders
aws dynamodb update-contributor-insights --table-name Orders --contributor-insights-action ENABLE
# 9. Top partition keys (rule names come from describe-contributor-insights)
aws cloudwatch get-insight-rule-report --rule-name <rule-name> --start-time $(date -u -v-1H +%FT%TZ) \
  --end-time $(date -u +%FT%TZ) --period 60 --max-contributor-count 10
# 10. PITR and backup state
aws dynamodb describe-continuous-backups --table-name Orders
# 11. TTL state
aws dynamodb describe-time-to-live --table-name Orders
# 12. Global table replicas and their status
aws dynamodb describe-table --table-name Orders --query 'Table.Replicas'
# 13. Streams / Kinesis destination
aws dynamodb describe-table --table-name Orders --query 'Table.StreamSpecification'
aws dynamodb describe-kinesis-streaming-destination --table-name Orders
# 14. Every table with its billing mode (cost review)
for t in $(aws dynamodb list-tables --query 'TableNames[]' --output text); do
  aws dynamodb describe-table --table-name "$t" --query 'Table.[TableName,BillingModeSummary.BillingMode,TableSizeBytes]' --output text; done
# 15. Recent control-plane changes
aws cloudtrail lookup-events --lookup-attributes AttributeKey=EventSource,AttributeValue=dynamodb.amazonaws.com --max-results 20
```

### J.3 Contributor Insights

- Shows the **most-accessed** and **most-throttled** partition keys and partition+sort keys for a table or GSI.
- Billed per rule per month plus per event processed ⚠️ VERIFY pricing structure. A newer **throttled-keys-only** mode lowers the cost ⚠️ VERIFY (see F.14).
- Starting point: keep it **on** for tables that have throttled in the past 30 days. Turn it on temporarily for investigations elsewhere.

### J.4 Client-side tracing and SDK metrics

Server-side `SuccessfulRequestLatency` does not include network time, SDK retries, connection setup or DAX. To see what your users feel:

| Tool | Label | What you get |
|---|---|---|
| **AWS X-Ray** (SDK instrumentation or ADOT) | Managed-service only | Per-call segments, retries, latency by operation |
| **OpenTelemetry** (AWS Distro for OpenTelemetry, ADOT) | External tool (OSS) | Same, exported to any backend; semantic attributes `aws.dynamodb.*` |
| **Java SDK v2 metrics publisher** (`CloudWatchMetricPublisher`) | External tool (OSS) | `ApiCallDuration`, `RetryCount`, `ServiceCallDuration`, HTTP pool metrics such as `LeasedConcurrency` and `PendingConcurrencyAcquires` |
| **boto3 / botocore event hooks**; `logging.getLogger('botocore').setLevel(DEBUG)` | External tool (OSS) | Retry attempts and raw requests (debug only; noisy) |
| **JS SDK v3 middleware** | External tool (OSS) | `$metadata.attempts`, `$metadata.totalRetryDelay` on every response |
| `ReturnConsumedCapacity=INDEXES` | Native | Capacity per call, per table and per index |

```js
// JS v3: log retries and consumed capacity per call
const out = await ddb.send(new QueryCommand({ ...params, ReturnConsumedCapacity: "TOTAL" }));
console.log(out.$metadata.attempts, out.$metadata.totalRetryDelay, out.ConsumedCapacity?.CapacityUnits);
```

Starting point:
- Emit a custom metric for `attempts > 1`. Retries are the earliest sign of throttling, often before alarms fire.
- Log `ConsumedCapacity` on a sample (for example 1%) of requests.

### J.5 DAX metrics

Namespace `AWS/DAX`, dimensions `ClusterId` and `NodeId`.

| Metric | What it tells you | Starting-point alarm |
|---|---|---|
| `CPUUtilization` | Node CPU | > 70% sustained → scale up/out |
| `ItemCacheHits` / `ItemCacheMisses` | GetItem/BatchGetItem cache effectiveness | Hit ratio below your target |
| `QueryCacheHits` / `QueryCacheMisses`, `ScanCacheHits` / `ScanCacheMisses` | Query/Scan cache effectiveness | Same |
| `ThrottledRequestCount` | DAX node throttled requests | > 0 |
| `ErrorRequestCount`, `FaultRequestCount` | Client errors / server faults | > 0 sustained |
| `EvictedSize` | LRU evictions | Rising with misses → bigger nodes |
| `ClientConnections` | Open client connections | Near node limits ⚠️ VERIFY |
| `CacheMemoryUtilization` ⚠️ VERIFY | Memory in use | > 80% |

### J.6 Dashboards and logs

- The CloudWatch **automatic dashboard** for DynamoDB is free and a good start. Build a custom dashboard per service with consumed vs provisioned, throttles (table plus each GSI), p99 latency, `ReplicationLatency` and `SystemErrors`.
- DynamoDB writes **no** data-plane logs. For a per-request audit, use CloudTrail data events (I.8).
- **CloudWatch Application Signals / Database Insights** do not cover DynamoDB the way they cover RDS ⚠️ VERIFY. Rely on the metrics above.

**Official docs:** [Monitoring metrics with CloudWatch](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/monitoring-cloudwatch.html) · [DynamoDB metrics and dimensions](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/metrics-dimensions.html) · [Creating CloudWatch alarms](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/creating-alarms.html) · [Contributor Insights](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/contributorinsights_HowItWorks.html) · [DAX metrics](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/dax-metrics-dimensions-dax.html) · [Java SDK v2 metrics](https://docs.aws.amazon.com/sdk-for-java/latest/developer-guide/metrics.html) · [X-Ray with AWS SDKs](https://docs.aws.amazon.com/xray/latest/devguide/xray-services.html)

---

## K. Maintenance & Administration

DynamoDB needs no vacuum, no reindexing, no patching and no version upgrades. AWS does all of that. What remains is your work:
- backups and restore tests,
- schema-like changes (indexes, keys),
- data migrations,
- SDK upgrades, and
- housekeeping (TTL, tags, unused tables).

### K.1 What you do NOT have to do

| Task in other databases | DynamoDB |
|---|---|
| Engine upgrades / patching | None. The service is versionless. The API version stays `2012-08-10` |
| VACUUM / ANALYZE / index rebuild | None |
| Storage growth / disk full | Automatic, no limit on table size |
| Replica rebuild after node loss | Automatic (3 AZs per Region) |
| Statistics for the optimizer | No optimizer: you choose the access path (Query vs Scan, which index) |

### K.2 Backup and restore commands

**Labels:**
- PITR and on-demand backups: Native.
- AWS Backup: Managed-service only. It adds cross-Region/account copy, vault lock and lifecycle to cold storage.

Restores always create a **new table**.

```bash
# Enable PITR (choose recovery period 1-35 days; default 35)
aws dynamodb update-continuous-backups --table-name Orders \
  --point-in-time-recovery-specification PointInTimeRecoveryEnabled=true,RecoveryPeriodInDays=35

# On-demand backup (full, no performance impact, kept until deleted)
aws dynamodb create-backup --table-name Orders --backup-name Orders-pre-migration-2026-12-17
aws dynamodb list-backups --table-name Orders

# Restore to a point in time -> NEW table (indexes, billing mode can be overridden)
aws dynamodb restore-table-to-point-in-time --source-table-name Orders \
  --target-table-name Orders-restore-20261217 --restore-date-time 2026-12-17T08:00:00Z

# Restore from an on-demand backup -> NEW table
aws dynamodb restore-table-from-backup --target-table-name Orders-restored \
  --backup-arn arn:aws:dynamodb:eu-west-1:111122223333:table/Orders/backup/01734...
```

What a restore does **not** bring back. You must set these again on the new table:
- auto scaling policies
- IAM and resource policies
- CloudWatch alarms
- tags
- TTL settings
- Streams / Kinesis settings
- Contributor Insights
- PITR

Global table replicas are also not restored ⚠️ VERIFY current list.

> ⚠️ Danger: `aws dynamodb delete-table` deletes the table and all its items immediately. There is no undo. PITR stops with the table, but DynamoDB keeps a **system backup** for the PITR window ⚠️ VERIFY retention rules. Before deleting, check that deletion protection is truly meant to be off, and take an on-demand backup.

> ⚠️ Danger: `aws dynamodb update-continuous-backups ... PointInTimeRecoveryEnabled=false` **deletes all PITR history** at once. Turning it back on starts a fresh window from now. Never disable PITR on production to "save money". Shorten `RecoveryPeriodInDays` instead ⚠️ VERIFY whether shorter windows lower the price.

> ⚠️ Danger: `aws dynamodb delete-backup` permanently deletes an on-demand backup. Backups in an AWS Backup vault with Vault Lock (compliance mode) cannot be deleted even by root. That is exactly why to use it for critical tables.

> ⚠️ Danger: Restoring does not overwrite the source table. A common mistake comes *after* a restore: "swapping" by deleting the original and re-creating it under the same name from the restore. Writes made in between are lost. Point the application at the new table name (configuration or alias) instead.

### K.3 Schema-like changes

| Change | How | Online? | Notes |
|---|---|---|---|
| Add an attribute | Just write it | Yes | Schemaless outside keys |
| Add a GSI | `update-table --global-secondary-index-updates Create=...` | Yes. Backfill runs in the background | Uses extra write capacity (provisioned: set GSI WCU high during backfill). One GSI create per `UpdateTable` call ⚠️ VERIFY concurrent index build limits |
| Delete a GSI | `update-table ... Delete={IndexName=...}` | Yes | Free; stops write amplification |
| Add/remove an LSI | Not possible | — | LSIs only at `CreateTable`; needs a new table |
| Change primary key / key types | Not possible | — | New table + migration (K.4) |
| Change GSI keys or projection | Not possible in place | — | Create new GSI, switch reads, delete old |
| Switch capacity mode | `update-table --billing-mode` | Yes | On-demand switches: 4 per 24 h |
| Switch table class | `update-table --table-class STANDARD_INFREQUENT_ACCESS` | Yes | Limited number of switches ⚠️ VERIFY (2 per 30 days) |

```bash
aws dynamodb update-table --table-name Orders \
  --attribute-definitions AttributeName=gsi2pk,AttributeType=S AttributeName=gsi2sk,AttributeType=S \
  --global-secondary-index-updates '[{"Create":{"IndexName":"GSI2",
     "KeySchema":[{"AttributeName":"gsi2pk","KeyType":"HASH"},{"AttributeName":"gsi2sk","KeyType":"RANGE"}],
     "Projection":{"ProjectionType":"KEYS_ONLY"}}}]'
aws dynamodb wait table-exists --table-name Orders   # then poll IndexStatus until ACTIVE
```

### K.4 Data migrations

| Scenario | Tool | Label |
|---|---|---|
| New table with a different key design | **Export to S3** (PITR, full) → transform (Glue/EMR/Athena) → **Import from S3** into a new table | Native + Managed-service only |
| Load from files at scale into an *existing* table | **Bulk put items** (`StartBulkPutItems`) (F.11) ⚠️ VERIFY CLI syntax | Native |
| Zero-downtime cut-over | Dual-write (or Streams → Lambda copy) + backfill from export, then switch reads, then stop old writes | Pattern |
| Cross-account move | Restore from AWS Backup copy, or export → import in target account | Managed-service only |
| From MongoDB / Cassandra / RDBMS | AWS DMS (DynamoDB as target) | Managed-service only |
| Small reshape (< a few GB) | Parallel `Scan` + `BatchWriteItem` script | Native |

Starting point for a key-change migration:
1. Export at time T₀.
2. Turn on Streams on the old table *before* T₀.
3. Import the transformed export into the new table.
4. Replay stream records written since T₀ with a Lambda. Use idempotent conditional writes based on a version attribute.
5. Verify item counts and sampled checksums.
6. Switch reads, then writes.
7. Keep the old table (with deletion protection) for a rollback window.

> ⚠️ Danger: Import from S3 always creates a **new** table and cannot write into an existing one. A failed import leaves a partially filled table you will pay for. Delete it only after confirming it is the import target, not production.

### K.5 SDK and client maintenance

- **Retire unsupported SDKs:**
  - AWS SDK for JavaScript v2 reached end-of-support on 2025-09-08 ⚠️ VERIFY. Move to v3.
  - Java SDK v1 reached end-of-support on 2025-12-31 ⚠️ VERIFY. Move to v2.
- **Keep SDKs current** (quarterly) for retry fixes, endpoint changes and new APIs such as warm throughput, bulk put and vector search.
- **Account-based endpoints**: newer SDKs route to `https://<account-id>.ddb.<region>.amazonaws.com`. Firewalls and egress allow-lists must allow it ⚠️ VERIFY current default and opt-out setting (`AWS_ACCOUNT_ID_ENDPOINT_MODE`).
- **DAX client**: upgrade together with the SDK. The DAX SDK for JS v3 / Java v2 clients are separate packages.

### K.6 Upgrading legacy global tables (2017.11.29 → 2019.11.21)

- Version **2017.11.29 (Legacy)** global tables need manual setup per replica and have more limits.
- Version **2019.11.21 (Current)** is managed with `UpdateTable` replica updates and costs less to run.
- AWS provides an **in-place, online upgrade** from the console or API, with no downtime ⚠️ VERIFY current method and whether automatic upgrades have been scheduled.

```bash
# Check version
aws dynamodb describe-table --table-name Orders --query 'Table.GlobalTableVersion'
# Legacy tables are also visible via the old API
aws dynamodb describe-global-table --global-table-name Orders
```

Before upgrading:
1. Confirm your IAM policies allow the `UpdateTable` / replica actions.
2. Remove app code that depends on the legacy attributes (`aws:rep:*` reserved attributes) ⚠️ VERIFY.
3. Test in a non-production account.

### K.7 Health checks

```bash
# Quick daily health: status, PITR, deletion protection, class, mode
t=Orders
aws dynamodb describe-table --table-name $t --query 'Table.{Status:TableStatus,DelProt:DeletionProtectionEnabled,Mode:BillingModeSummary.BillingMode,Class:TableClassSummary.TableClass,SSE:SSEDescription.SSEType}'
aws dynamodb describe-continuous-backups --table-name $t --query 'ContinuousBackupsDescription.PointInTimeRecoveryDescription.PointInTimeRecoveryStatus'
```

AWS Config managed rules help detect drift ⚠️ VERIFY rule names:
- `dynamodb-pitr-enabled`
- `dynamodb-table-deletion-protection-enabled`
- `dynamodb-table-encrypted-kms`
- `dynamodb-autoscaling-enabled`
- `dynamodb-in-backup-plan`

Security Hub reports the same checks as controls `DynamoDB.1`–`DynamoDB.x`.

### K.8 Housekeeping

- Delete tables, GSIs and backups that nobody uses (H.10 Waste Hunt).
- Check that TTL is deleting what you expect: `TimeToLiveDeletedItemCount` (J.1).
- Rotate customer managed KMS keys (automatic yearly rotation is a KMS setting).
- Review IAM policies that still allow `Scan` or `dynamodb:*`.

### K.9 Restore testing and maintenance schedule

**Restore test (quarterly minimum).**
1. Restore PITR to `now - 1h` into `<table>-rt-<date>`.
2. Re-apply the settings that are not restored (K.2).
3. Run app smoke tests against it.
4. Record the time taken. That is your real RTO.
5. Delete the test table.

**AWS Backup restore testing** can automate this on a schedule ⚠️ VERIFY DynamoDB support details.

| Frequency | Tasks |
|---|---|
| **Daily** | Review throttle, `SystemErrors` and latency alarms; check `ReplicationLatency`; check failed Streams/Lambda consumers (`IteratorAge`, DLQ) |
| **Weekly** | Look at Contributor Insights on hot tables; review auto scaling activity; check `UserErrors` trend; review CloudTrail for unexpected `UpdateTable`/`DeleteTable` |
| **Monthly** | Cost Explorer by table tag; capacity-mode and table-class review (H.2, H.4); unused GSI/table/backup cleanup; quota headroom (`describe-limits`) |
| **Quarterly** | Restore test; FIS failover test for global tables (G.5); SDK upgrades; IAM least-privilege review; reserved capacity coverage review |
| **Yearly** | Reserved capacity renewal; data model review against new access patterns; DR runbook rehearsal |

**Official docs:** [Backup and restore](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Backup-and-Restore.html) · [Point-in-time recovery](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Point-in-time-recovery.html) · [AWS Backup with DynamoDB](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/backuprestore_HowItWorksAWS.html) · [Managing GSIs](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/GSI.OnlineOps.html) · [Export to S3](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/S3DataExport.HowItWorks.html) · [Import from S3](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/S3DataImport.HowItWorks.html) · [Upgrading global tables](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/V2globaltables_upgrade.html) · [AWS Config rules for DynamoDB](https://docs.aws.amazon.com/config/latest/developerguide/managed-rules-by-aws-config.html) · [AWS SDKs maintenance policy](https://docs.aws.amazon.com/sdkref/latest/guide/maint-policy.html)

---

## L. Extensions, Plugins & Ecosystem

DynamoDB has no plugins inside the engine. Its "ecosystem" is tools around the API.

| Name | Category | Purpose | Install | License | Compatibility | Maintained by |
|---|---|---|---|---|---|---|
| NoSQL Workbench | Modeling / GUI | Data modeler, visualizer, operation builder, code gen; bundles DynamoDB Local | Desktop download | Free (AWS) — External tool (commercial, no cost) ⚠️ VERIFY license wording | macOS, Windows, Linux | AWS |
| DynamoDB Local | Local emulator | Offline dev/test of the API (B.3) | JAR, Docker `amazon/dynamodb-local`, Maven | Free, AWS license ⚠️ VERIFY | Most APIs; no real capacity, IAM, TTL timing, Streams parity limits | AWS |
| AWS Controllers for Kubernetes (ACK) DynamoDB | IaC / K8s | Tables as Kubernetes CRDs | Helm chart | Apache-2.0 — External tool (OSS) | EKS / any K8s | AWS |
| Terraform AWS provider (`aws_dynamodb_table`) | IaC | Tables, GSIs, replicas, auto scaling | `terraform init` | MPL-2.0 — External tool (OSS) | All features with lag | HashiCorp + community |
| AWS CDK (`aws-dynamodb` `TableV2`) / CloudFormation | IaC | `AWS::DynamoDB::GlobalTable` / `Table` | `npm i aws-cdk-lib` | Apache-2.0 — External tool (OSS) | Prefer `TableV2` for global tables | AWS |
| LocalStack | Local emulator | Emulates many AWS services incl. DynamoDB + Streams | Docker | Community OSS (Apache-2.0) + paid tiers ⚠️ VERIFY | Good for multi-service tests | LocalStack |
| dynamodb-admin | GUI | Web UI for DynamoDB Local | `npm i -g dynamodb-admin` | MIT — External tool (OSS) | Local / dev | Community |
| ElectroDB | ODM (TypeScript) | Single-table design, typed entities, composite keys | `npm i electrodb` | MIT — External tool (OSS) | JS SDK v3 | Community |
| DynamoDB Toolbox | ODM (TypeScript) | Entities, schemas, typed commands | `npm i dynamodb-toolbox` | MIT — External tool (OSS) | JS SDK v3 | Community |
| PynamoDB | ODM (Python) | Model classes over botocore | `pip install pynamodb` | MIT — External tool (OSS) | Python 3 | Community |
| DynamoDB Enhanced Client | Mapper (Java) | Annotated beans, `TableSchema`, extensions (versioning, atomic counters) | Maven `software.amazon.awssdk:dynamodb-enhanced` | Apache-2.0 — External tool (OSS) | Java SDK v2 | AWS |
| `@aws-sdk/lib-dynamodb` (Document client) | SDK helper | Native JS types instead of `{S: ...}` | `npm i @aws-sdk/lib-dynamodb` | Apache-2.0 — External tool (OSS) | JS SDK v3 | AWS |
| AWS Database Encryption SDK | Client-side encryption | Attribute encryption + signing, searchable beacons (I.6) | Maven / pip / npm ⚠️ VERIFY language list | Apache-2.0 — External tool (OSS) | Java, .NET, Rust, Python… | AWS |
| AWS Glue (DynamoDB connector) | ETL | Read/write tables or S3 exports in Spark jobs | Managed | Managed-service only | Uses table capacity unless reading exports | AWS |
| Amazon EMR / Hive DynamoDB connector | ETL | Spark/Hive over DynamoDB | EMR | Managed-service only (connector OSS) | Consumes capacity | AWS |
| Athena DynamoDB connector | Federated query | SQL over a live table via Lambda connector | Serverless app repo | Managed-service only | Scans = cost; prefer exports | AWS |
| Zero-ETL to Redshift / OpenSearch / SageMaker Lakehouse | Analytics integration | Continuous replication without pipelines | Console / API | Managed-service only | Needs PITR; see M.7 | AWS |
| Dynobase | GUI | Desktop client: browse, query, codegen, import/export | Download | External tool (commercial) | All OSes | Dynobase |
| ScyllaDB Alternator | Compatible engine | DynamoDB-compatible API on ScyllaDB (self-hosted or cloud) | Docker / Scylla Cloud | AGPL / commercial ⚠️ VERIFY license after 2024 changes | Subset of API; no DynamoDB-specific features like Streams parity ⚠️ VERIFY | ScyllaDB |
| AWS DMS | Migration | Migrate from RDBMS/MongoDB/Cassandra to DynamoDB | Managed | Managed-service only | Target endpoint | AWS |

For the redis/valkey side of caching (instead of DAX), see [../redis/02-architecture-guide.md](../redis/02-architecture-guide.md).

**Official docs:** [NoSQL Workbench](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/workbench.html) · [DynamoDB Local](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/DynamoDBLocal.html) · [Java Enhanced Client](https://docs.aws.amazon.com/sdk-for-java/latest/developer-guide/dynamodb-enhanced-client.html) · [JS v3 lib-dynamodb](https://docs.aws.amazon.com/AWSJavaScriptSDK/v3/latest/Package/-aws-sdk-lib-dynamodb/) · [Zero-ETL integrations](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/zero-etl.html) · [Athena DynamoDB connector](https://docs.aws.amazon.com/athena/latest/ug/connectors-dynamodb.html) · [DMS DynamoDB target](https://docs.aws.amazon.com/dms/latest/userguide/CHAP_Target.DynamoDB.html) · [ACK](https://aws-controllers-k8s.github.io/community/docs/community/overview/)

---

## M. Workload Profiles (Production-Ready Configurations)

Each profile is a **starting point**, not a final answer. Validate it with a load test that replays your real access patterns, and watch J.1 metrics for a week before trusting it. Snippets use CLI or CloudFormation-style YAML for brevity.

### M.1 Local development

**Assumptions:** one developer, laptop, no AWS bill, fast reset.

```bash
docker run -d -p 8000:8000 --name ddb amazon/dynamodb-local -jar DynamoDBLocal.jar -sharedDb -inMemory
export AWS_ENDPOINT_URL_DYNAMODB=http://localhost:8000 AWS_ACCESS_KEY_ID=x AWS_SECRET_ACCESS_KEY=x AWS_REGION=us-east-1
aws dynamodb create-table --cli-input-json file://tables/orders.json
```

**What changed:** in-memory, shared database, service-specific endpoint env var so code is unchanged.
**Trade-offs:** no throttling, IAM, real latency or TTL timing. Run a final test stage against a real AWS dev table.

### M.2 Small production (spiky, < ~100 req/s)

**Assumptions:** new or unpredictable traffic, small team, low cost.

```yaml
BillingMode: PAY_PER_REQUEST
OnDemandThroughput: { MaxReadRequestUnits: 500, MaxWriteRequestUnits: 200 }   # cost guard-rail; size to your peak
DeletionProtectionEnabled: true
PointInTimeRecoverySpecification: { PointInTimeRecoveryEnabled: true }
TimeToLiveSpecification: { AttributeName: expiresAt, Enabled: true }
TableClass: STANDARD
```

**What changed:** on-demand with a max throughput ceiling as a runaway-cost guard; PITR; deletion protection; TTL.
**Trade-offs:** requests above the max are throttled, so set it above the real peak. On-demand per-request cost is higher than well-used provisioned (H.2).

### M.3 Medium production (steady daytime traffic)

**Assumptions:** predictable daily curve, utilisation > ~30% of peak most of the day (check with H.2).

```bash
aws dynamodb update-table --table-name Orders --billing-mode PROVISIONED \
  --provisioned-throughput ReadCapacityUnits=400,WriteCapacityUnits=200
aws application-autoscaling register-scalable-target --service-namespace dynamodb \
  --resource-id table/Orders --scalable-dimension dynamodb:table:WriteCapacityUnits --min-capacity 100 --max-capacity 2000
aws application-autoscaling put-scaling-policy --service-namespace dynamodb --resource-id table/Orders \
  --scalable-dimension dynamodb:table:WriteCapacityUnits --policy-name w70 --policy-type TargetTrackingScaling \
  --target-tracking-scaling-policy-configuration '{"TargetValue":70,"PredefinedMetricSpecification":{"PredefinedMetricType":"DynamoDBWriteCapacityUtilization"}}'
# repeat for reads and for EACH GSI (dynamodb:index:...)
```

**What changed:** provisioned + target tracking at 70%, min floor for morning ramp, every GSI scaled too.
**Trade-offs:** scale-up takes minutes and decreases are limited per day (27). Sudden spikes can throttle; keep burst headroom with a higher floor.

### M.4 High-throughput (tens of thousands of req/s)

**Assumptions:** known launch or event peak, large table, many partitions needed on day one.

```bash
aws dynamodb update-table --table-name Events \
  --warm-throughput ReadUnitsPerSecond=60000,WriteUnitsPerSecond=40000      # pre-warm before the event
```

**What changed:**
- Warm throughput pre-split partitions before the peak.
- Write sharding on hot keys (F.3).
- Request a per-table quota increase above 40,000 units if needed.
- Clients with keep-alive and tuned connection pools (D).

**Trade-offs:** warm throughput is a one-time charge ⚠️ VERIFY. Write sharding makes reads scatter-gather. Quota increases take time, so ask weeks ahead.

### M.5 Read-heavy, latency-critical (DAX)

**Assumptions:** read:write > 10:1, same items read repeatedly, eventual consistency OK, microsecond goal.

```bash
aws dax create-cluster --cluster-name orders-dax --node-type dax.r6g.large --replication-factor 3 \
  --iam-role-arn arn:aws:iam::111122223333:role/DAXServiceRole --subnet-group-name dax-private \
  --sse-specification Enabled=true --cluster-endpoint-encryption-type TLS \
  --parameter-group-name orders-ttl-5m
```

**What changed:** 3 nodes across AZs, TLS and encryption at rest at creation, item TTL left at 5 min (tune per data freshness).
**Trade-offs:**
- Strongly consistent reads and transactions pass through to DynamoDB uncached.
- Cache is per cluster; fine-grained IAM is not an isolation boundary (I.3).
- Pay per node-hour even when idle.
- Alternative: ElastiCache/Valkey for richer data structures.

### M.6 Write-heavy (ingest, IoT, events)

**Assumptions:** many small writes, few reads per item, data ages out.

Configuration:
- Keys: high-cardinality partition key (device ID + time bucket); write sharding for hot devices.
- Items: small, with short attribute names; large payloads go to S3 with a pointer.
- `BatchWriteItem` with an `UnprocessedItems` retry loop (F.8).
- TTL for expiry; few GSIs, `KEYS_ONLY` projections.
- On-demand, or provisioned with reserved capacity once stable.
- Standard-IA if the table is mostly cold storage (H.4).

**Trade-offs:** each GSI adds a full extra write. Batch writes are not atomic. TTL deletes are not instant (typically within a few days) ⚠️ VERIFY wording, so filter out expired items on read.

### M.7 Analytics (export / zero-ETL)

**Assumptions:** analysts need SQL over DynamoDB data without hurting the OLTP table.

| Option | Freshness | Impact on table capacity | Label |
|---|---|---|---|
| Export to S3 (full, from PITR) + Athena/Glue | Hours | None | Native + Managed-service only |
| Incremental export (15 min – 24 h window) | Minutes–hours | None | Native |
| Zero-ETL to Redshift / OpenSearch / SageMaker Lakehouse | Near real time ⚠️ VERIFY | None (uses PITR/exports) | Managed-service only |
| Streams/Kinesis → Firehose → S3 (Iceberg/Parquet) | Seconds–minutes | None | Managed-service only |
| Athena DynamoDB connector / Scan-based Glue job | Live | **Consumes RCU**; avoid on busy tables | Managed-service only |

```bash
aws dynamodb export-table-to-point-in-time --table-arn arn:aws:dynamodb:eu-west-1:111122223333:table/Orders \
  --s3-bucket analytics-exports --s3-prefix orders/ --export-format DYNAMODB_JSON \
  --export-type INCREMENTAL_EXPORT \
  --incremental-export-specification ExportFromTime=2026-12-16T00:00:00Z,ExportToTime=2026-12-17T00:00:00Z,ExportViewType=NEW_AND_OLD_IMAGES
```

**What changed:** PITR on (required for export and zero-ETL); analytics read from S3 or the warehouse, never Scan.
**Trade-offs:** exports are charged per GB ⚠️ VERIFY. Zero-ETL charges on the target side. Schema-on-read in Athena needs a crawler or explicit table definition.

**Official docs:** [Best practices for DynamoDB](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/best-practices.html) · [On-demand max throughput](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/on-demand-capacity-mode-max-throughput.html) · [Warm throughput](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/warm-throughput.html) · [Auto scaling](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/AutoScaling.html) · [DAX](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/DAX.html) · [Export to S3](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/S3DataExport.HowItWorks.html) · [Zero-ETL integrations](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/zero-etl.html)

---

## N. Troubleshooting & Anti-Patterns

Each entry follows **Symptom → Diagnose → Root causes → Fix → Prevent**. N.1–N.12 are the generic problems every database guide covers, translated to DynamoDB. N.13–N.17 are specific to DynamoDB.

### N.1 Slow queries (high latency)
- **Symptom:** p99 latency high in the app.
- **Diagnose:** compare app latency with `SuccessfulRequestLatency` (J.1). If the server side is fine, the time is in the client: retries (`$metadata.attempts`), cold connections, cross-Region calls.
- **Root causes:** Scan instead of Query; large items or pages; retries after throttling; no keep-alive; Lambda cold starts; calling a far Region.
- **Fix:** move to Query on a key or GSI; project fewer attributes; enable keep-alive and reuse clients (D); call the nearest replica.
- **Prevent:** X-Ray/OTel tracing (J.4); latency SLO alarms per operation.

### N.2 Throttling (`ProvisionedThroughputExceededException`, `ThrottlingException`)
- **Symptom:** throttle errors, rising SDK retries.
- **Diagnose:** `Read/WriteThrottleEvents` on the table **and each GSI**; consumed vs provisioned; throttle-reason metrics (F.14).
- **Root causes:** capacity too low or auto scaling too slow; on-demand max throughput too low; on-demand doubling past the previous peak; hot partition (N.13); GSI back-pressure (N.14).
- **Fix:** raise capacity or max throughput; use warm throughput before known peaks; fix key design.
- **Prevent:** alarms on throttles > 0; auto scaling on GSIs; load tests.

### N.3 Connection problems / timeouts
- **Symptom:** `ECONNRESET`, socket timeouts, `UnknownEndpoint`, DNS errors.
- **Diagnose:** VPC routes (gateway endpoint present?), NAT health, security groups for interface endpoints, SDK timeout settings.
- **Root causes:** no route to DynamoDB from private subnets; connection pool exhausted; timeouts too low or too high; account-based endpoint blocked by a firewall (K.5).
- **Fix:** add a gateway endpoint (I.7); size the pool to concurrency; set connect timeout ~1 s and request timeout to fit your SLO (C, D).
- **Prevent:** pool metrics (J.4); test from the real subnet.

### N.4 High cost
- **Symptom:** bill jump.
- **Diagnose:** Cost Explorer by usage type and table tag (H.9); `ConsumedRCU/WCU` trend; Contributor Insights.
- **Root causes:** Scans; over-projected GSIs; large items; PITR/backups on huge tables; wrong capacity mode; cross-Region replication of unused replicas; retry storms.
- **Fix:** follow the Waste Hunt (H.10).
- **Prevent:** budgets and anomaly detection; on-demand max throughput as a ceiling.

### N.5 Storage growing without limit
- **Symptom:** `TableSizeBytes` keeps rising.
- **Diagnose:** sample items; check that TTL is enabled and that `TimeToLiveDeletedItemCount` > 0.
- **Root causes:** no TTL; TTL attribute in milliseconds instead of **epoch seconds**; TTL attribute stored as a string instead of a number.
- **Fix:** write TTL as a Number in epoch seconds; backfill expiry on old items.
- **Prevent:** a unit test on the TTL attribute format.

### N.6 Lost or overwritten updates
- **Symptom:** concurrent writers overwrite each other.
- **Diagnose:** look for `PutItem` of whole items read earlier (read-modify-write).
- **Root causes:** no condition expression; last-writer-wins in MREC global tables.
- **Fix:** optimistic locking with a `version` attribute + `ConditionExpression`; use `UpdateItem` with `SET a = a + :n` for counters.
- **Prevent:** Enhanced Client `@DynamoDbVersionAttribute`; route writes for one item to one Region (MREC), or use MRSC (G.4).

### N.7 Stale reads
- **Symptom:** a read right after a write misses the write.
- **Root causes:** eventually consistent read (default); reading from a GSI (always eventual); DAX cache; reading a different MREC replica.
- **Fix:** `ConsistentRead=true` on base table reads where needed (2× RCU); read your own writes from the response (`ReturnValues`).
- **Prevent:** document which reads need strong consistency.

### N.8 Transaction failures (`TransactionCanceledException`)
- **Diagnose:** read `CancellationReasons` per item (`ConditionalCheckFailed`, `TransactionConflict`, `ThrottlingError`).
- **Root causes:** contention on the same items; condition failed; over 100 items / 4 MB; same item twice in one transaction.
- **Fix:** retry conflicts with backoff; make the operation idempotent with `ClientRequestToken` (valid 10 min); split into smaller transactions.
- **Prevent:** avoid "global counter" items in transactions.

### N.9 Replication lag / conflicts (global tables)
- **Symptom:** `ReplicationLatency` high; items differ between Regions.
- **Root causes:** replica under-provisioned (provisioned mode); write conflicts under MREC last-writer-wins.
- **Fix:** keep replica write capacity ≥ source; MRSC for strong consistency.
- **Prevent:** alarm on `ReplicationLatency` (J.1).

### N.10 Streams consumer falling behind
- **Symptom:** Lambda `IteratorAge` rising; records lost after 24 h.
- **Root causes:** slow function; a "poison" record blocking a shard; more than 2 readers per shard.
- **Fix:** `BisectBatchOnFunctionError`, `MaximumRetryAttempts`, an on-failure destination; parallelization factor; or Kinesis Data Streams for more consumers.
- **Prevent:** alarm on `IteratorAge`.

### N.11 `ValidationException` errors
- **Common causes:** item > 400 KB; empty key attribute; reserved word used without `ExpressionAttributeNames` (`#status`); type mismatch on a key; `BatchWriteItem` with duplicate keys.
- **Fix:** use placeholders for every attribute name; store large blobs in S3.
- **Prevent:** schema validation in the data layer (ElectroDB, Enhanced Client).

### N.12 Access denied / lock-out
- **Symptom:** `AccessDeniedException`.
- **Diagnose:** the error names the action and resource; check identity policy, resource policy, SCP/RCP, KMS key policy (customer managed key), VPC endpoint policy.
- **Root causes:** missing `/index/*` ARN; KMS `Decrypt` not granted; resource policy deny (I.4).
- **Fix:** IAM Policy Simulator; IAM Access Analyzer.
- **Prevent:** policy unit tests; break-glass exception in every deny.

### N.13 DynamoDB-specific: hot key / hot partition
- **Symptom:** throttling while table-level consumption is far below capacity.
- **Diagnose:** Contributor Insights (J.3); key-range throttle-reason metrics (F.14).
- **Root causes:** one partition key takes most traffic (celebrity user, "today" date key, status = `OPEN`); a single partition can serve up to 3,000 RCU / 1,000 WCU.
- **Fix:** write sharding with a random or calculated suffix (F.3); cache hot reads with DAX; spread time-series keys.
- **Prevent:** model keys for high cardinality and even access before launch.

### N.14 DynamoDB-specific: GSI back-pressure
- **Symptom:** **base-table writes** are throttled, but the base table has capacity left.
- **Diagnose:** `WriteThrottleEvents` with the `GlobalSecondaryIndexName` dimension.
- **Root causes:** under-provisioned GSI (provisioned mode); hot GSI partition key (for example a low-cardinality `status` key). A throttled GSI throttles base-table writes.
- **Fix:** scale GSI write capacity together with the table; redesign the GSI key; use sparse indexes.
- **Prevent:** auto scaling on every GSI; never use a low-cardinality GSI partition key.

### N.15 DynamoDB-specific: `UnprocessedItems` / `UnprocessedKeys` ignored
- **Symptom:** missing items after a "successful" batch load.
- **Root causes:** `BatchWriteItem`/`BatchGetItem` return HTTP 200 even when part of the batch was throttled; code does not retry the leftovers.
- **Fix:** loop until `UnprocessedItems` is empty, with exponential backoff and jitter (F.8).
- **Prevent:** count written vs expected items; use bulk put or Import for big loads.

### N.16 DynamoDB-specific: `ItemCollectionSizeLimitExceededException`
- **Symptom:** writes fail for one partition key value.
- **Root causes:** tables with **LSIs** limit an item collection (all items with one partition key value, plus LSI entries) to **10 GB**.
- **Fix:** move to a new table without the LSI and use a GSI (no such limit); split the partition key (sharding). Monitor with `ReturnItemCollectionMetrics=SIZE`.
- **Prevent:** add LSIs only when you need strongly consistent alternate sort orders and collections stay small.

### N.17 DynamoDB-specific: PartiQL statement runs a full scan
- **Symptom:** a simple-looking `SELECT ... WHERE` is slow and expensive.
- **Root causes:** the `WHERE` clause does not use the partition key with `=` or `IN`, so PartiQL silently runs a Scan (F.12).
- **Fix:** include the partition key; query the GSI with `FROM "Table"."Index"`.
- **Prevent:** deny scans for PartiQL with the `dynamodb:FullTableScan` condition key ⚠️ VERIFY (I.3); review PartiQL in code review.

### N.18 Anti-patterns summary

| Anti-pattern | Why it hurts | Instead |
|---|---|---|
| Relational model with one table per entity + app-side joins | Many round trips, many tables to manage | Model access patterns first; single-table or few tables |
| `Scan` + `FilterExpression` in request paths | Pays for every item scanned | Query on a key or GSI |
| Low-cardinality partition key (`status`, `country`, today's date) | Hot partitions | High-cardinality key or sharding |
| `ProjectionType: ALL` on every GSI | Doubles storage and write cost | `KEYS_ONLY`/`INCLUDE` |
| Big items (images, logs) | High RCU/WCU per access | S3 + pointer |
| Creating a new SDK client per request | TLS handshakes, latency | One client per process |
| Disabling PITR to save money | Deletes recovery history | Keep PITR; shorten window |
| Scanning the live table for analytics | Consumes OLTP capacity | Export / zero-ETL (M.7) |

**Official docs:** [Troubleshooting throttling](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/TroubleshootingThrottling.html) · [Error handling](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Programming.Errors.html) · [Troubleshooting latency](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/TroubleshootingLatency.html) · [Partition key design](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/bp-partition-key-design.html) · [LSI item collections](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/LSI.html#LSI.ItemCollections) · [Transactions errors](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/transaction-apis.html) · [PartiQL select](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/ql-reference.select.html)

---

## O. Quick Reference & Checklists

Day-to-day item commands (get, put, query, scan) are in [01-commands.md](01-commands.md). This section covers admin work only.

### O.1 Admin commands

| Task | Command |
|---|---|
| Describe table | `aws dynamodb describe-table --table-name T` |
| Account quotas | `aws dynamodb describe-limits` |
| Switch to on-demand + max | `aws dynamodb update-table --table-name T --billing-mode PAY_PER_REQUEST --on-demand-throughput MaxReadRequestUnits=N,MaxWriteRequestUnits=N` |
| Pre-warm | `aws dynamodb update-table --table-name T --warm-throughput ReadUnitsPerSecond=N,WriteUnitsPerSecond=N` |
| Table class | `aws dynamodb update-table --table-name T --table-class STANDARD_INFREQUENT_ACCESS` |
| Deletion protection | `aws dynamodb update-table --table-name T --deletion-protection-enabled` |
| PITR on | `aws dynamodb update-continuous-backups --table-name T --point-in-time-recovery-specification PointInTimeRecoveryEnabled=true` |
| On-demand backup | `aws dynamodb create-backup --table-name T --backup-name B` |
| PITR restore | `aws dynamodb restore-table-to-point-in-time --source-table-name T --target-table-name T2 --use-latest-restorable-time` |
| TTL on | `aws dynamodb update-time-to-live --table-name T --time-to-live-specification Enabled=true,AttributeName=expiresAt` |
| Streams on | `aws dynamodb update-table --table-name T --stream-specification StreamEnabled=true,StreamViewType=NEW_AND_OLD_IMAGES` |
| Add replica (MREC) | `aws dynamodb update-table --table-name T --replica-updates '[{"Create":{"RegionName":"us-west-2"}}]'` |
| Contributor Insights | `aws dynamodb update-contributor-insights --table-name T --contributor-insights-action ENABLE` |
| Resource policy | `aws dynamodb put-resource-policy --resource-arn ARN --policy file://p.json` |
| Export to S3 | `aws dynamodb export-table-to-point-in-time --table-arn ARN --s3-bucket B` |
| Import from S3 | `aws dynamodb import-table --s3-bucket-source S3Bucket=B,S3KeyPrefix=P --input-format DYNAMODB_JSON --table-creation-parameters file://t.json` |
| Tag | `aws dynamodb tag-resource --resource-arn ARN --tags Key=team,Value=payments` |

### O.2 Top 20 settings

| # | Setting | Scope | Default | Starting point | Section |
|---|---|---|---|---|---|
| 1 | `BillingMode` | Table | `PROVISIONED` via API/CLI; console default on-demand ⚠️ VERIFY | On-demand for new/spiky; provisioned when steady | C, H.2 |
| 2 | `OnDemandThroughput` max | Table/GSI | Unset (no cap) | ~2× expected peak as a cost guard | C, M.2 |
| 3 | `WarmThroughput` | Table/GSI | Set by DynamoDB from history | Raise before known peaks | G.3, M.4 |
| 4 | Auto scaling target | Table/GSI | Console: 70% ⚠️ VERIFY | 70% | M.3 |
| 5 | `TableClass` | Table | `STANDARD` | Standard-IA when storage > ~50% of cost | H.4 |
| 6 | Key schema | Table (immutable) | — | High-cardinality partition key | F.3 |
| 7 | GSI `ProjectionType` | GSI (immutable) | — | `KEYS_ONLY` / `INCLUDE` | F.6 |
| 8 | `DeletionProtectionEnabled` | Table | `false` | `true` in prod | I.9 |
| 9 | PITR + `RecoveryPeriodInDays` | Table | Off; 35 when on | On; 35 (or policy) | K.2 |
| 10 | SSE key type | Table | AWS owned | CMK if compliance needs it | I.5 |
| 11 | TTL attribute | Table | Off | On for expiring data | H.5 |
| 12 | `StreamViewType` | Table | Off | `NEW_AND_OLD_IMAGES` only if consumers need both | C |
| 13 | `ConsistentRead` | Request | `false` | `false` unless read-after-write needed | N.7 |
| 14 | `ReturnConsumedCapacity` | Request | `NONE` | `TOTAL` in tests / sampled prod | F.1 |
| 15 | SDK retry mode / max attempts | Client | Standard, 3 attempts (most SDKs) ⚠️ VERIFY | Standard or adaptive; 3–5 | D |
| 16 | Connect / request timeout | Client | SDK-specific | ~1 s connect; SLO-based request | D |
| 17 | Max connections (pool) | Client | Java v2: 50; JS v3: Infinity sockets ⚠️ VERIFY | Match concurrency | D |
| 18 | HTTP keep-alive | Client | On in JS v3 / boto3 ⚠️ VERIFY | On | D |
| 19 | DAX item / query TTL | DAX parameter group | 5 min | Per data freshness | E |
| 20 | Contributor Insights | Table/GSI | Off | On for hot tables | J.3 |

### O.3 Performance checklist
- [ ] Every request-path access pattern is a `GetItem` or `Query` (no `Scan`).
- [ ] Partition keys are high-cardinality; hot keys are sharded.
- [ ] GSIs use `KEYS_ONLY`/`INCLUDE` projections.
- [ ] Items are small; blobs in S3.
- [ ] Batch calls retry `UnprocessedItems` with backoff and jitter.
- [ ] One SDK client per process, keep-alive on, pool sized to concurrency.
- [ ] Load test done at 2× expected peak, including GSIs.
- [ ] Warm throughput set before known events.

### O.4 Production-readiness checklist
- [ ] Deletion protection on.
- [ ] PITR on; restore test done and RTO recorded (K.9).
- [ ] AWS Backup plan with cross-Region/account copy for critical tables.
- [ ] Capacity mode chosen with H.2 math; max throughput or auto scaling on table **and GSIs**.
- [ ] Global tables (MREC/MRSC) chosen to match RPO/RTO (G.2).
- [ ] Runbooks for throttling, restore and Region failover.
- [ ] Infrastructure as code for tables, alarms and policies.

### O.5 Security checklist
- [ ] Workloads use IAM roles; no long-lived keys.
- [ ] Policies list table and index ARNs; no `dynamodb:*`.
- [ ] Fine-grained `LeadingKeys` for multi-tenant direct access.
- [ ] Gateway endpoint + resource policy limiting access to it (I.7).
- [ ] KMS key type decided and documented.
- [ ] CloudTrail data events on sensitive tables.
- [ ] SCP denies `DeleteTable`/`DeleteBackup` in prod (break-glass exception).

### O.6 Monitoring checklist
- [ ] Throttle alarms on the table **and every GSI**.
- [ ] `SystemErrors`, p99 `SuccessfulRequestLatency`, `ReplicationLatency` alarms.
- [ ] Account quota utilisation alarm (> 80%).
- [ ] Streams/Lambda `IteratorAge` alarm.
- [ ] Client retry metric (`attempts > 1`).
- [ ] Contributor Insights on hot tables.

### O.7 Cost checklist
- [ ] Monthly capacity-mode review (H.2) and reserved capacity coverage (H.3).
- [ ] Standard-IA for storage-dominated tables (H.4).
- [ ] TTL removes expired data (free deletes).
- [ ] Unused GSIs, tables, replicas and backups deleted (H.10).
- [ ] Gateway endpoint instead of NAT for DynamoDB traffic.
- [ ] Budgets and cost anomaly detection by table tag.

**Official docs:** [AWS CLI dynamodb reference](https://docs.aws.amazon.com/cli/latest/reference/dynamodb/) · [DynamoDB API reference](https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/Welcome.html) · [Service quotas](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/ServiceQuotas.html) · [Best practices](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/best-practices.html) · [SDK retry behavior](https://docs.aws.amazon.com/sdkref/latest/guide/feature-retry-behavior.html)

---

## Sources

All facts were checked against AWS documentation on or before 2026-12-17. Items marked ⚠️ VERIFY could not be confirmed and should be checked before relying on them.

- Amazon DynamoDB Developer Guide — https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Introduction.html
- Service, account and table quotas — https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/ServiceQuotas.html
- Read/write capacity modes — https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/capacity-mode.html
- On-demand max throughput — https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/on-demand-capacity-mode-max-throughput.html
- Warm throughput — https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/warm-throughput.html
- Table classes — https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/HowItWorks.TableClasses.html
- Reserved capacity — https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/reserved-capacity.html
- Secondary indexes — https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/SecondaryIndexes.html
- Vector search — https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/vector-search.html ⚠️ VERIFY URL
- Transactions — https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/transaction-apis.html
- Read consistency — https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/HowItWorks.ReadConsistency.html
- Global tables (MREC and MRSC) — https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/GlobalTables.html
- Change data capture (Streams and Kinesis) — https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/streamsmain.html
- Time to Live — https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/TTL.html
- Backup and restore / PITR — https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Backup-and-Restore.html
- Export to and import from S3 — https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/S3DataExport.HowItWorks.html , https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/S3DataImport.HowItWorks.html
- Bulk put items — https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/ ⚠️ VERIFY exact page path
- Zero-ETL integrations — https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/zero-etl.html
- DynamoDB Accelerator (DAX) — https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/DAX.html
- PartiQL for DynamoDB — https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/ql-reference.html
- DynamoDB Local — https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/DynamoDBLocal.html
- Monitoring and metrics — https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/metrics-dimensions.html
- Contributor Insights — https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/contributorinsights_HowItWorks.html
- Security (IAM, encryption, VPC endpoints, resource policies) — https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/security.html
- Condition keys for DynamoDB — https://docs.aws.amazon.com/service-authorization/latest/reference/list_amazondynamodb.html
- Best practices — https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/best-practices.html
- AWS SDK for JavaScript v3 — https://docs.aws.amazon.com/sdk-for-javascript/v3/developer-guide/
- Boto3 configuration — https://boto3.amazonaws.com/v1/documentation/api/latest/guide/configuration.html
- AWS SDK for Java 2.x HTTP clients — https://docs.aws.amazon.com/sdk-for-java/latest/developer-guide/http-configuration.html
- Pricing (structure only; per-Region prices ⚠️ VERIFY) — https://aws.amazon.com/dynamodb/pricing/
- Elhemali et al., "Amazon DynamoDB: A Scalable, Predictably Performant, and Fully Managed NoSQL Database Service", USENIX ATC 2022 — https://www.usenix.org/conference/atc22/presentation/elhemali
- Companion command file — [01-commands.md](01-commands.md)
