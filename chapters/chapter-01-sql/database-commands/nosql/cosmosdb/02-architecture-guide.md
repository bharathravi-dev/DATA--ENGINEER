# Azure Cosmos DB — Architecture, Configuration & Efficiency Guide

> Commands reference: [01-commands.md](01-commands.md)
> Versions covered: Azure Cosmos DB managed service (no customer-visible engine version; behaviour as documented on learn.microsoft.com on the verification date) · API for NoSQL first, with notes on API for MongoDB (RU and vCore), Apache Cassandra, Apache Gremlin, Table and PostgreSQL · SDKs: .NET v3 (3.38+), Java v4 (4.45+), Python `azure-cosmos` 4.x (4.14.2+), JavaScript `@azure/cosmos` 4.x · Azure CLI 2.81+ · Local tools: Windows emulator and Linux Docker emulator (vnext preview)
> Editions / services: Provisioned throughput (manual and autoscale), Serverless, Free tier, Reserved capacity · Periodic and Continuous (7 / 30 / 35 day) backup · Dedicated gateway with integrated cache · Analytical store (Synapse Link legacy) and Mirroring for Microsoft Fabric
> Last verified: 2026-12-17

**How to read this guide.** Cosmos DB is a fully managed service. You never install or patch the database engine, and most "server settings" are account, database or container properties that you change through the portal, the Azure CLI, Bicep, Terraform or an SDK. Every feature carries exactly one label:

- **Native** — built into Cosmos DB and available on every account at no extra licence cost (you still pay for the RU and storage it uses).
- **Native (paid edition / license)** — built in, but you pay for an extra option (for example dedicated gateway nodes or the 30/35-day continuous backup tier).
- **Managed-service only** — exists only because Cosmos DB is an Azure service (capacity modes, regions, failover, backups, Azure Monitor). Almost everything in Cosmos DB falls here; the emulator does not reproduce most of these.
- **External tool (OSS)** / **External tool (commercial)** — something you install or buy separately.

Configuration tables keep two columns apart on purpose. **Default (version)** is what you get if you do nothing, with the SDK or API version where that default applies. **Starting point** is a sensible first value for a real workload, which you must then confirm with load testing. Anything this guide could not confirm on learn.microsoft.com on the verification date is marked inline with `⚠️ VERIFY`.

This guide does not repeat the command file. For the resource model, the API table, system properties, basic `az` commands, query syntax, indexing policy JSON, TTL and change feed basics, read [01-commands.md](01-commands.md) first.

---

## ⚡ Efficiency at a Glance

| Lever | What it saves | Type (Native/Paid/Managed/External) | Where configured | Section |
|---|---|---|---|---|
| Pick a high-cardinality partition key (or hierarchical key) that matches your top queries | 429 storms, hot partitions, cross-partition RU, the 20 GB logical partition wall | Native | Container creation (cannot change later without migration) | [A.3](#a3-partitions-logical-physical-split-and-merge), [F.6](#f6-partitioning-for-performance) |
| Match capacity mode to traffic shape (manual, autoscale, serverless) | 30–90% of RU spend on spiky or idle workloads | Managed-service only | Account (serverless) or database/container throughput | [H.3](#h3-right-sizing-provisioned-throughput), [H.4](#h4-serverless-and-free-tier) |
| Trim the indexing policy (exclude `/*`, include only queried paths) | Write RU and index storage | Native | Container indexing policy | [F.2](#f2-indexing-policy-and-index-types) |
| Use point reads (`id` + partition key) instead of queries | A 1 KB point read costs 1 RU; the same lookup as a query costs more | Native | Application code | [F.1](#f1-query-and-access-pattern-optimisation) |
| One singleton client per account, direct mode where the SDK supports it | Latency, SNAT ports, CPU, connection storms | Native | SDK client options | [D.5](#d5-driver-and-client-reuse-per-language) |
| Integrated cache for repeated reads | Read RU (cache hits cost 0 RU) | Native (paid edition / license) | Dedicated gateway + gateway connection string | [E.1](#e1-integrated-cache-dedicated-gateway) |
| Autoscale with the right max RU/s | Pay for 10–100% of max instead of 100% all day | Managed-service only | Database or container throughput | [H.5](#h5-autoscale-limits-and-behaviour) |
| Burst capacity | Absorbs short spikes on small partitions without 429s | Managed-service only | Account features | [H.6](#h6-workload-isolation-burst-priority-and-throughput-buckets) |
| Priority-based execution (low priority for batch jobs) | Keeps user traffic alive when batch jobs saturate RU | Managed-service only | Account flag + per-request priority | [H.6](#h6-workload-isolation-burst-priority-and-throughput-buckets) |
| Throughput buckets | Caps a noisy workload to a percentage of container RU | Managed-service only | Data Explorer → Scale & Settings + SDK request option | [H.6](#h6-workload-isolation-burst-priority-and-throughput-buckets) |
| `EnableContentResponseOnWrite = false` | Network bytes and client CPU on write-heavy paths | Native | SDK request options | [F.8](#f8-bulk-and-write-path-tuning) |
| Bulk mode for loads | Throughput per client, fewer round trips | Native | SDK (`AllowBulkExecution`, Java bulk, Python batch helpers) | [F.8](#f8-bulk-and-write-path-tuning) |
| TTL on transient data | Storage and index cost; no delete RU from the app | Native | Container `defaultTtl` + item `ttl` | [H.8](#h8-ttl-analytical-store-and-storage-cost) |
| Mirroring to Microsoft Fabric for analytics | Keeps heavy scans off the transactional RU budget | Managed-service only | Fabric workspace + Cosmos DB account | [E.5](#e5-analytical-store-and-fabric-mirroring-as-an-offload-cache) |
| Partition merge after a scale-down | Fewer, fuller physical partitions, so each gets more RU/s | Managed-service only | Account feature + container merge command | [G.2](#g2-partition-split-and-merge) |
| Reserved capacity for steady baselines | Discount on provisioned RU/s for 1- or 3-year commitments | Managed-service only | Azure Reservations | [H.9](#h9-reserved-capacity-and-billing-levers) |
| Collapse unneeded regions and multi-region writes | RU and storage are billed per region | Managed-service only | Account locations | [H.10](#h10-regions-egress-and-network-cost) |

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

### A.1 The mental model in one paragraph

Cosmos DB stores JSON items in **containers**. Every container has a **partition key**. Items that share a partition key value live together in one **logical partition**. Cosmos DB packs many logical partitions into a **physical partition**, which is a replicated set of servers with its own slice of CPU, memory and disk. You buy capacity as **Request Units per second (RU/s)**, and that RU/s is split evenly across the physical partitions. Every read, write and query has a price in RU. If a partition is asked to spend more RU in a second than it owns, Cosmos DB answers with **HTTP 429 (Too Many Requests)** and a `x-ms-retry-after-ms` header, and the SDK waits and retries. Almost every performance and cost question in Cosmos DB comes back to two things: *how evenly the partition key spreads the work* and *how many RU each operation costs*.

### A.2 Request flow

| Step | What happens | Where you can tune it |
|---|---|---|
| 1. Client builds a request | The SDK looks up which physical partition owns the partition key, using its **partition key range cache** | Pass the partition key on every call; reuse one client so the cache stays warm |
| 2. Transport | **Direct mode**: TCP straight to the replica that owns the partition. **Gateway mode**: HTTPS to a gateway, which forwards to the replica | `ConnectionMode` (.NET/Java). Python and JS use gateway mode ⚠️ VERIFY (Python direct mode support) |
| 3. Admission | The partition checks whether it has RU left in this second | Throughput, burst capacity, priority level, throughput bucket |
| 4. Execution | The replica runs the read/write/query using the index | Indexing policy, query shape, page size |
| 5. Replication | Writes commit to a quorum of local replicas, then flow to other regions | Consistency level, multi-region writes |
| 6. Response | Response carries `x-ms-request-charge` (RU), session token, continuation token, diagnostics | Log RU per operation; keep diagnostics for slow calls |

### A.3 Partitions: logical, physical, split and merge

- **Logical partition**: all items with the same partition key value. Hard limit **20 GB**. Microsoft support can raise this temporarily, but the raised limit has no SLA. A transactional batch, a stored procedure and a unique key all work *inside one logical partition only*.
- **Physical partition**: an internal unit Cosmos DB manages. Each one serves up to **10,000 RU/s** and holds up to **50 GB** (the 50 GB figure is in the command file). You do not choose how many there are; Cosmos DB creates them from your RU/s and data size.
- **Split**: when you raise RU/s past what current partitions can serve, or data grows past a partition's storage, Cosmos DB splits partitions. A large RU increase beyond what the existing layout supports is asynchronous and can take minutes to hours.
- **Merge**: if you lower RU/s a lot, you can be left with many physical partitions, each owning only a tiny slice of RU/s. **Partition merge** combines them so each partition owns more RU/s again. Label: Managed-service only. Status: ⚠️ VERIFY (preview vs GA, and which APIs support it).
- **Hierarchical partition keys** (sub-partitioning): up to **3 levels** (for example `/tenantId`, `/userId`, `/sessionId`). Lets one large tenant spread over many physical partitions while queries that filter on the first level(s) still route efficiently. Label: Native. Status: ⚠️ VERIFY (GA date).
- **Large partition key**: partition key values up to 2,048 bytes when large partition keys are enabled, otherwise 101 bytes.

### A.4 Replication inside a region

Each physical partition is a **replica set** spread across fault domains. Microsoft describes four replicas per partition in a region, with writes acknowledged by a quorum ⚠️ VERIFY (exact replica count and quorum size). With **availability zones** enabled for a region, those replicas spread across zones. You do not manage replicas; you only choose regions, zone redundancy and the consistency level.

### A.5 Request Units: what costs what

- A **point read** of a 1 KB item by `id` + partition key costs **1 RU**. This is the cheapest operation in Cosmos DB.
- Writes cost more than reads, and the cost grows with item size and with the number of indexed paths. Exact write prices depend on the item; measure them from `x-ms-request-charge` instead of guessing.
- Queries cost the RU of the index lookups plus the RU of loading and returning the matched items. Cross-partition queries pay a little per partition they touch.
- Metadata operations (list databases, read container properties) have their own small budget of **240 RU/s** per account. Hammering metadata (for example calling `CreateIfNotExists` on every request) is a classic cause of throttling.
- Every region you add is billed for the same RU/s again.

### A.6 Consistency and multi-region

Five levels, strongest to weakest: **Strong**, **Bounded Staleness**, **Session** (the default), **Consistent Prefix**, **Eventual**. The command file has the full table. Architect notes:

- Strong and Bounded Staleness reads cost **twice** the RU of the weaker levels, because they read from two replicas ⚠️ VERIFY (the 2× figure for these levels).
- Strong is not available with multi-region writes.
- Clients may *relax* consistency per request (for example Session account, Eventual read), never strengthen it.
- **Multi-region writes** let every region accept writes. Conflicts are resolved by Last Writer Wins on `_ts` (default) or a custom stored procedure.

### A.7 Capacity modes

| Mode | Billing | Scales | Limits | Best for |
|---|---|---|---|---|
| Provisioned, manual | Hourly, for the RU/s you set | You change RU/s | Min 400 RU/s per container (see C.15 for the full formula) | Steady, predictable load |
| Provisioned, autoscale | Hourly, for the highest RU/s reached in the hour (never below 10% of max) | Automatically between 0.1 × max and max | Min max = 1,000 RU/s | Variable load with a known peak |
| Serverless | Per RU consumed + storage | Automatic, no setting | Single region only; 500 databases + containers per account | Dev/test, small or very spiky apps |
| Free tier | First 1,000 RU/s and 25 GB free | Same as provisioned | One account per subscription, chosen at creation, lasts for the account's lifetime | Learning, tiny prod apps |

Throughput can live at **database level** (shared by up to 25 containers) or **container level** (dedicated). Dedicated throughput gives predictable performance per container; shared throughput saves money when you have many small containers.

### A.8 Gateway, direct mode and the dedicated gateway

- **Standard gateway**: shared, multi-tenant HTTPS front door. Used by gateway mode clients, the portal and REST.
- **Direct mode**: the SDK opens TCP connections straight to replicas. Fewer network hops, lower latency. Default in .NET v3 and Java v4.
- **Dedicated gateway**: compute nodes you rent for your account. Required for the **integrated cache**. Clients must use gateway mode and the dedicated gateway connection string to benefit. Label: Native (paid edition / license).

### A.9 The APIs and how they differ

| API | Wire protocol | Capacity model | Key differences from NoSQL | Status as of 2026-12-17 |
|---|---|---|---|---|
| **NoSQL** | Cosmos DB REST / SDK | RU (provisioned, autoscale, serverless) | The reference API; first to get new features (vector, full-text, hierarchical keys, throughput buckets) | Current |
| **MongoDB (RU)** | MongoDB wire protocol | RU | Item limit 16 MB; server idle connection timeout 30 min; 60 s execution limit; index model differs (only `_id` indexed by default on newer server versions ⚠️ VERIFY) | Current |
| **MongoDB (vCore)** | MongoDB wire protocol | vCore cluster tiers, not RU | Behaves like a classic cluster (compute + disk); none of the RU levers in this guide apply. Product naming changed ⚠️ VERIFY (possibly renamed "Azure DocumentDB") | Current, separate product family |
| **Cassandra** | CQL | RU | Partition key = Cassandra partition key; continuous backup **not supported** for restore; consistency mapped from CQL levels | Current |
| **Gremlin** | Apache TinkerPop Gremlin | RU | Graph traversals can fan out across partitions; choose the partition key for vertices carefully | Current ⚠️ VERIFY (any announced retirement) |
| **Table** | Azure Table storage REST | RU | Drop-in for Azure Table storage with global distribution and automatic indexing of all properties | Current |
| **PostgreSQL** | PostgreSQL (Citus) | vCore cluster | Distributed Postgres, not a Cosmos DB engine. ⚠️ VERIFY (announced as not recommended for new projects in favour of Azure Database for PostgreSQL elastic clusters) | ⚠️ VERIFY |

Everything below assumes **API for NoSQL** unless a line says otherwise.

### A.10 Architecture diagram

```mermaid
flowchart LR
    subgraph App["Application (one singleton client per account)"]
        SDK["Cosmos SDK<br/>partition key range cache<br/>retry policy, preferred regions"]
    end

    SDK -- "Direct mode (TCP)" --> P1
    SDK -- "Gateway mode (HTTPS)" --> GW["Standard gateway"]
    SDK -- "Gateway mode + dedicated<br/>connection string" --> DG["Dedicated gateway<br/>integrated cache"]
    GW --> P1
    DG --> P1

    subgraph RegionA["Region A (write region)"]
        P1["Physical partition 1<br/>replica set, ≤10,000 RU/s"]
        P2["Physical partition 2<br/>replica set, ≤10,000 RU/s"]
        AS["Analytical store<br/>(column store, no RU)"]
        P1 -. auto-sync .-> AS
        P2 -. auto-sync .-> AS
    end

    subgraph RegionB["Region B (read or write region)"]
        P1b["Physical partition 1 replica set"]
        P2b["Physical partition 2 replica set"]
    end

    P1 -- "geo-replication<br/>(consistency level)" --> P1b
    P2 -- "geo-replication" --> P2b
    P1 -- "change feed" --> CF["Change feed processor / Functions"]
    P1 -- "mirroring" --> FAB["Microsoft Fabric OneLake"]
    P1 -- "continuous or periodic backup" --> BK["Backup storage (LRS / ZRS)"]
```

### A.11 Retirements and deprecations to know

| Item | Status | Date | What to do |
|---|---|---|---|
| Azure Synapse Link for Cosmos DB | "No longer supported for new projects. Don't use this feature." | Notice on docs page updated 2026-07-20 | Use Mirroring for Microsoft Fabric (GA) |
| Index `kind` Hash / Range and `precision` in indexing policies | Legacy settings; current policies use range by default and ignore these ⚠️ VERIFY (exact deprecation wording) | Legacy | Remove `kind`/`precision` from old policies |
| .NET SDK v2 (`Microsoft.Azure.DocumentDB`) | Retired | 2024-08-31 ⚠️ VERIFY | Move to .NET SDK v3 (`Microsoft.Azure.Cosmos`) |
| Java SDK v2 / v3 / Async Java v2 | Retired ⚠️ VERIFY (date) | ⚠️ VERIFY | Move to Java SDK v4 (`azure-cosmos`) |
| TLS 1.0 and 1.1 | Retired for Cosmos DB ⚠️ VERIFY (date, announced for 2025-08-31) | ⚠️ VERIFY | Set `minimalTlsVersion` to `Tls12` and confirm clients |
| Built-in Jupyter notebooks in Data Explorer | Retired ⚠️ VERIFY (date) | ⚠️ VERIFY | Use Fabric notebooks or local Jupyter with the SDK |
| Cosmos DB for PostgreSQL | ⚠️ VERIFY (not recommended for new projects) | ⚠️ VERIFY | Evaluate Azure Database for PostgreSQL elastic clusters |
| Linux emulator classic image | Superseded by the vnext preview image ⚠️ VERIFY | ⚠️ VERIFY | Use the vnext image for new Linux/macOS dev setups |

**Official docs:** [Resource model](https://learn.microsoft.com/azure/cosmos-db/resource-model) · [Partitioning](https://learn.microsoft.com/azure/cosmos-db/partitioning-overview) · [Request Units](https://learn.microsoft.com/azure/cosmos-db/request-units) · [Consistency levels](https://learn.microsoft.com/azure/cosmos-db/consistency-levels) · [Global distribution under the hood](https://learn.microsoft.com/azure/cosmos-db/global-dist-under-the-hood) · [Service limits](https://learn.microsoft.com/azure/cosmos-db/concepts-limits)

---

## B. Installation & Environment Configuration

Cosmos DB is not installed. You *provision* an account. The only thing you install is the **emulator** for local work, and it is a local tool, not a smaller copy of the cloud service: it has no real RU limits, no multi-region, no backups and no Azure Monitor.

### B.1 Decide these before you create anything

These choices are hard or impossible to change later. Write them down first.

| Decision | Can it change later? | Notes |
|---|---|---|
| API (NoSQL, MongoDB, Cassandra, Gremlin, Table) | No | One API per account |
| Capacity mode: provisioned vs serverless | Serverless → provisioned is supported as a one-way migration ⚠️ VERIFY (current support and direction) | Serverless is single-region only |
| Free tier | No; opt in at creation, one per subscription | |
| Partition key per container | No; migrate to a new container to change | Section F.6 |
| Backup mode: periodic vs continuous | Periodic → continuous is a one-way migration; continuous tier can change (shortening it can lose restore points) | Section G.5 |
| Availability zones per region | Set when the region is added ⚠️ VERIFY (whether you can toggle in place) | |
| Analytical store on the account | ⚠️ VERIFY | Prefer Fabric mirroring for new work |
| Multi-region writes | Yes, but it changes conflict behaviour | Section G.4 |

### B.2 Portal path (for learning)

1. Azure portal → **Create a resource** → **Azure Cosmos DB** → **Azure Cosmos DB for NoSQL**.
2. **Basics**: subscription, resource group, account name (lower-case, globally unique), location, capacity mode (Provisioned or Serverless), free tier discount (opt in once per subscription), "Limit total account throughput" (a safety cap).
3. **Global distribution**: geo-redundancy, multi-region writes, availability zones.
4. **Networking**: all networks, public endpoint with firewall rules, or private endpoint.
5. **Backup policy**: Periodic or Continuous (7-day tier is included in the price; 30/35-day tiers are charged).
6. **Encryption**: service-managed keys or customer-managed keys (CMK needs Key Vault set up first).
7. **Review + create**.

### B.3 Azure CLI

```bash
RG=rg-foodrun-data
ACCT=foodrun-cosmos-prod      # must be globally unique, lower-case
LOC=eastus2

az group create -n $RG -l $LOC

# Provisioned account, Session consistency, two zone-redundant regions,
# service-managed failover, continuous 7-day backup, TLS 1.2, account RU cap.
az cosmosdb create \
  -g $RG -n $ACCT \
  --kind GlobalDocumentDB \
  --default-consistency-level Session \
  --locations regionName=$LOC failoverPriority=0 isZoneRedundant=true \
  --locations regionName=centralus failoverPriority=1 isZoneRedundant=true \
  --enable-automatic-failover true \
  --backup-policy-type Continuous \
  --continuous-tier Continuous7Days \
  --minimal-tls-version Tls12 \
  --total-throughput-limit 20000

# Turn off key-based auth once your apps use Microsoft Entra ID (section I).
az resource update -g $RG -n $ACCT \
  --resource-type "Microsoft.DocumentDB/databaseAccounts" \
  --set properties.disableLocalAuth=true

az cosmosdb sql database create -g $RG -a $ACCT -n foodrun

# Container with autoscale (max 4,000 RU/s => scales 400..4,000) and a trimmed index policy.
az cosmosdb sql container create -g $RG -a $ACCT -d foodrun -n orders \
  --partition-key-path "/customerId" \
  --max-throughput 4000 \
  --idx @orders-index.json \
  --ttl -1
```

Serverless account: add `--capabilities EnableServerless` and give exactly one location. Free tier: add `--enable-free-tier true` at creation.

> ⚠️ Danger: `--total-throughput-limit` is a hard cap. If a later scale-up would exceed it, the scale request fails. Raise the cap first, then scale.

### B.4 Bicep

```bicep
param location string = resourceGroup().location
param accountName string

resource acct 'Microsoft.DocumentDB/databaseAccounts@2024-11-15' = {  // ⚠️ VERIFY latest GA API version
  name: accountName
  location: location
  kind: 'GlobalDocumentDB'
  properties: {
    databaseAccountOfferType: 'Standard'
    consistencyPolicy: { defaultConsistencyLevel: 'Session' }
    locations: [
      { locationName: location, failoverPriority: 0, isZoneRedundant: true }
      { locationName: 'centralus', failoverPriority: 1, isZoneRedundant: true }
    ]
    enableAutomaticFailover: true
    enableMultipleWriteLocations: false
    backupPolicy: {
      type: 'Continuous'
      continuousModeProperties: { tier: 'Continuous7Days' }
    }
    disableLocalAuth: true
    publicNetworkAccess: 'Disabled'
    minimalTlsVersion: 'Tls12'
    capacity: { totalThroughputLimit: 20000 }
    enableBurstCapacity: true          // ⚠️ VERIFY property availability in chosen API version
    enablePartitionMerge: false        // ⚠️ VERIFY
  }
}

resource db 'Microsoft.DocumentDB/databaseAccounts/sqlDatabases@2024-11-15' = {
  parent: acct
  name: 'foodrun'
  properties: { resource: { id: 'foodrun' } }
}

resource orders 'Microsoft.DocumentDB/databaseAccounts/sqlDatabases/containers@2024-11-15' = {
  parent: db
  name: 'orders'
  properties: {
    resource: {
      id: 'orders'
      partitionKey: { paths: [ '/customerId' ], kind: 'Hash', version: 2 }
      defaultTtl: -1
      indexingPolicy: {
        indexingMode: 'consistent'
        includedPaths: [ { path: '/customerId/?' }, { path: '/status/?' }, { path: '/createdAt/?' } ]
        excludedPaths: [ { path: '/*' } ]
      }
    }
    options: { autoscaleSettings: { maxThroughput: 4000 } }
  }
}
```

For hierarchical keys use `kind: 'MultiHash'`, `version: 2` and up to three `paths`.

### B.5 Terraform (azurerm 4.x)

```hcl
resource "azurerm_cosmosdb_account" "acct" {
  name                = var.account_name
  location            = var.location
  resource_group_name = var.rg
  offer_type          = "Standard"
  kind                = "GlobalDocumentDB"

  automatic_failover_enabled       = true
  multiple_write_locations_enabled = false
  local_authentication_disabled    = true
  public_network_access_enabled    = false
  minimal_tls_version              = "Tls12"
  burst_capacity_enabled           = true   # ⚠️ VERIFY argument name in your provider version

  consistency_policy { consistency_level = "Session" }

  geo_location { location = var.location   failover_priority = 0 zone_redundant = true }
  geo_location { location = "centralus"    failover_priority = 1 zone_redundant = true }

  backup {
    type = "Continuous"
    tier = "Continuous7Days"
  }

  capacity { total_throughput_limit = 20000 }
}

resource "azurerm_cosmosdb_sql_database" "db" {
  name                = "foodrun"
  resource_group_name = var.rg
  account_name        = azurerm_cosmosdb_account.acct.name
}

resource "azurerm_cosmosdb_sql_container" "orders" {
  name                  = "orders"
  resource_group_name   = var.rg
  account_name          = azurerm_cosmosdb_account.acct.name
  database_name         = azurerm_cosmosdb_sql_database.db.name
  partition_key_paths   = ["/customerId"]
  partition_key_version = 2
  default_ttl           = -1

  autoscale_settings { max_throughput = 4000 }

  indexing_policy {
    indexing_mode = "consistent"
    included_path { path = "/customerId/?" }
    included_path { path = "/status/?" }
    included_path { path = "/createdAt/?" }
    excluded_path { path = "/*" }
  }
}
```

Argument names changed between azurerm 3.x and 4.x (for example `enable_automatic_failover` became `automatic_failover_enabled`). Pin the provider version.

### B.6 Emulator on Windows (local tool)

- Install the **Azure Cosmos DB Emulator** MSI on Windows. It listens on `https://localhost:8081` and opens Data Explorer at `https://localhost:8081/_explorer/index.html`.
- It uses a fixed, well-known key (shown on the emulator start page). Never use that key pattern anywhere else.
- Supports the NoSQL API by default; MongoDB, Cassandra, Gremlin and Table endpoints can be turned on with start-up flags ⚠️ VERIFY (current flag names).
- Not representative of RU limits, latency, multi-region or partition splits. Use it for functional tests only.

### B.7 Linux / macOS Docker emulator (vnext preview)

The newer Linux-based emulator ("vnext") runs natively on Linux, macOS (including Apple Silicon) and in CI. Status: preview ⚠️ VERIFY (GA status and supported feature list; it supports only a subset of the NoSQL API).

```bash
docker pull mcr.microsoft.com/cosmosdb/linux/azure-cosmos-emulator:vnext-preview   # ⚠️ VERIFY tag
docker run --detach --name cosmos-emu \
  --publish 8081:8081 --publish 1234:1234 \
  mcr.microsoft.com/cosmosdb/linux/azure-cosmos-emulator:vnext-preview
# 8081 = API endpoint, 1234 = Data Explorer UI  ⚠️ VERIFY ports and HTTP/HTTPS default
```

### B.8 Docker Compose (app + emulator)

```yaml
services:
  cosmos:
    image: mcr.microsoft.com/cosmosdb/linux/azure-cosmos-emulator:vnext-preview  # ⚠️ VERIFY tag
    ports: ["8081:8081", "1234:1234"]
    healthcheck:
      test: ["CMD-SHELL", "curl -fsk http://localhost:8081/ || exit 1"]  # ⚠️ VERIFY endpoint/protocol
      interval: 10s
      retries: 20
  api:
    build: .
    environment:
      COSMOS_ENDPOINT: "http://cosmos:8081/"
      COSMOS_KEY: "${COSMOS_EMULATOR_KEY}"   # the published emulator key, kept out of source
      COSMOS_CONNECTION_MODE: "Gateway"      # emulators in containers are simplest in gateway mode
    depends_on:
      cosmos: { condition: service_healthy }
```

### B.9 Kubernetes notes

- There is no Cosmos DB operator that runs the database in your cluster; the database always lives in Azure. In Kubernetes you only run **clients**.
- Use **Microsoft Entra Workload ID** (federated identity) so pods get tokens without keys (section I).
- One client per pod process. Many pods × one client each is fine; many clients per pod is not.
- Watch **SNAT ports** on AKS outbound (load balancer or NAT gateway). Direct mode opens many TCP connections; size outbound ports and prefer a **private endpoint** so traffic stays on the VNet.
- For CI integration tests, run the Linux emulator as a sidecar or service container.

### B.10 Dev, staging and prod

| Setting | Dev | Staging | Prod |
|---|---|---|---|
| Where | Emulator, or free tier / serverless account | Same shape as prod, smaller RU | Provisioned (autoscale or manual) |
| Regions | 1 | 1–2 | 2+ with zones where available |
| Capacity | Serverless | Autoscale, low max | Autoscale or manual, sized from tests |
| Backup | Periodic default | Continuous 7-day | Continuous 7-day (or 30-day for compliance) |
| Auth | Emulator key | Entra ID | Entra ID, `disableLocalAuth = true` |
| Network | Public | Private endpoint | Private endpoint, public access disabled |
| Diagnostics | Off | Resource-specific logs, short retention | Resource-specific logs to Log Analytics |
| Total throughput limit | Low cap | Cap | Cap set above planned peak |

### B.11 Validate the deployment

```bash
az cosmosdb show -g $RG -n $ACCT --query "{
  kind:kind,
  consistency:consistencyPolicy.defaultConsistencyLevel,
  regions:locations[].{name:locationName, prio:failoverPriority, zr:isZoneRedundant},
  autoFailover:enableAutomaticFailover,
  multiWrite:enableMultipleWriteLocations,
  backup:backupPolicy.type,
  localAuthDisabled:disableLocalAuth,
  publicAccess:publicNetworkAccess,
  tls:minimalTlsVersion,
  capabilities:capabilities[].name,
  cap:capacity.totalThroughputLimit
}" -o jsonc

az cosmosdb sql container show -g $RG -a $ACCT -d foodrun -n orders \
  --query "resource.{pk:partitionKey, ttl:defaultTtl, index:indexingPolicy.indexingMode}" -o jsonc

az cosmosdb sql container throughput show -g $RG -a $ACCT -d foodrun -n orders \
  --query "resource.{manual:throughput, autoscaleMax:autoscaleSettings.maxThroughput, minimum:minimumThroughput}" -o jsonc
```

**Official docs:** [Create an account (CLI)](https://learn.microsoft.com/azure/cosmos-db/nosql/manage-with-cli) · [Bicep quickstart](https://learn.microsoft.com/azure/cosmos-db/nosql/quickstart-template-bicep) · [Terraform quickstart](https://learn.microsoft.com/azure/cosmos-db/nosql/quickstart-terraform) · [Emulator](https://learn.microsoft.com/azure/cosmos-db/emulator) · [Linux emulator](https://learn.microsoft.com/azure/cosmos-db/emulator-linux)

---

## C. Configuration Reference

Cosmos DB has no `postgresql.conf` or `mongod.conf`. Settings live in four places, and the **Change scope** column always tells you which one:

- **Account**: Azure resource properties (CLI `az cosmosdb update`, Bicep, Terraform, portal). Some take minutes to apply.
- **Database / container**: throughput, partition key, indexing policy, TTL, unique keys, conflict policy.
- **Client**: SDK options set when you build the client (needs an app restart or new client).
- **Request**: SDK request options set per call.

"Managed" in the Default column means Cosmos DB decides and you cannot change it.

### C.1 Memory

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| Server memory | Replica memory | — | Managed | — | None | — | Cannot be set | Use RU and partitioning instead |
| Dedicated gateway node size | RAM for the integrated cache per node | SKU | None (no dedicated gateway) | Smallest SKU, 1 node; measure hit rate ⚠️ VERIFY SKU names | Account (dedicated gateway resource) | Cache capacity | Hit rate low because of evictions | Billed per node-hour |
| Dedicated gateway node count | Number of cache nodes (each has its own cache) | nodes | 0 | 1 for dev, 2+ for prod HA | Account | Availability; per-node cache is *not* shared | Need HA or more CPU | More nodes = more cold caches |
| `MaxBufferedItemCount` (.NET `QueryRequestOptions`) | Items buffered client-side during parallel cross-partition queries | items | SDK-decided ⚠️ VERIFY | Leave default; lower if client memory spikes | Request | Client RAM, query speed | Client OOM during big fan-out queries | Lower = slower queries |
| `MaxItemCount` (page size) | Items per page returned | items | Up to 100 items or 4 MB per page (service default) ⚠️ VERIFY | 100–1,000 for batch readers, small for UI paging | Request | Client RAM, round trips | Large exports | Bigger pages = more memory, fewer calls |

```csharp
// Client-side memory control for a large cross-partition query (.NET v3)
var opts = new QueryRequestOptions { MaxItemCount = 500, MaxBufferedItemCount = 2000, MaxConcurrency = 4 };
```

### C.2 CPU / Parallelism (throughput)

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| Manual throughput | Fixed capacity | RU/s | None; min 400 per container | Peak measured RU/s × 1.2 | Database or container | Cost, 429 rate | Steady load | Paid 24 × 7 |
| Autoscale max throughput | Ceiling; floor is 10% of it | RU/s | None; min 1,000, in steps of 1,000 | Observed peak ÷ 0.9 rounded up | Database or container | Cost, 429 rate | Variable load | Rate per RU/s is higher than manual ⚠️ VERIFY (1.5× multiplier) |
| Serverless | No throughput setting | RU consumed | Off | Dev/test | Account (creation only) | Cost model | Low, bursty traffic | Single region; no SLA for throughput ⚠️ VERIFY (serverless latency/SLA terms) |
| Burst capacity | Lets idle partitions bank up to 300 s of their RU/s and spend it at up to 3,000 RU/s | flag | Off | On for spiky small partitions | Account (takes 15–20 min) | 429 on short spikes | Short spikes on partitions below 3,000 RU/s | Best effort, not guaranteed |
| Priority-based execution | Throttles low-priority requests first | flag + level | Off; requests default to High | On, batch jobs = Low | Account + request | Isolation | Mixed online + batch traffic | Best effort; no SLA |
| Default priority level | Account-wide default priority | High/Low | High | Low only if most traffic is batch | Account (CLI 2.81+) | Which requests are shed first | Batch-dominated accounts | Online traffic must then opt into High |
| Throughput bucket | Caps a workload to a % of container RU/s | % per bucket (1–5) | None | Bucket for analytics at 20–30% | Container + request | Isolation | Noisy neighbour inside one container | Caps but does not reserve |
| `MaxConcurrency` (.NET) / `max_degree_of_parallelism` | Parallel partitions per cross-partition query | partitions | SDK default (often serial) ⚠️ VERIFY | -1 (let SDK decide) for batch; small for online | Request | Latency vs client CPU | Slow fan-out queries | More concurrency = more client CPU/RAM |

```bash
az cosmosdb update -g $RG -n $ACCT --enable-burst-capacity true
az cosmosdb update -g $RG -n $ACCT --enable-priority-based-execution true
az cosmosdb update -g $RG -n $ACCT --default-priority-level low          # CLI 2.81.0+
az cosmosdb sql container throughput migrate -g $RG -a $ACCT -d foodrun -n orders -t autoscale
az cosmosdb sql container throughput update  -g $RG -a $ACCT -d foodrun -n orders --max-throughput 6000
```

### C.3 Connections

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `ConnectionMode` | Direct (TCP) or Gateway (HTTPS) | enum | Direct (.NET v3, Java v4); Gateway (Python, JS) ⚠️ VERIFY Python | Direct for server apps; Gateway behind strict firewalls or with integrated cache | Client | Latency, ports | Firewalls block TCP 10000–20000 range ⚠️ VERIFY port range | Gateway adds a hop |
| `GatewayModeMaxConnectionLimit` (.NET) | Max HTTP connections in gateway mode | connections | 50 | 100–1,000 under load | Client | Gateway throughput | Gateway-mode client queues requests | More sockets |
| `MaxRequestsPerTcpConnection` (.NET) | Requests multiplexed on one TCP connection | requests | 30 ⚠️ VERIFY | Default | Client | Connection count | Very high concurrency per partition | Higher = more head-of-line waiting |
| `MaxTcpConnectionsPerEndpoint` (.NET) | Connections per replica endpoint | connections | 65,535 ⚠️ VERIFY | Default; lower if SNAT ports are tight | Client | Port use | SNAT exhaustion | Too low = queueing |
| `PortReuseMode` (.NET) | How client ports are reused | enum | `ReuseUnicastPort` ⚠️ VERIFY | `PrivatePortPool` when ports run out | Client | Port exhaustion | Port exhaustion errors | — |
| Java `DirectConnectionConfig` (max connections / requests per connection) | Same as above for Java | various | ⚠️ VERIFY | Defaults | Client | — | — | — |

```csharp
var client = new CosmosClient(endpoint, new DefaultAzureCredential(), new CosmosClientOptions {
    ConnectionMode = ConnectionMode.Direct,
    PortReuseMode = PortReuseMode.PrivatePortPool,
    IdleTcpConnectionTimeout = TimeSpan.FromMinutes(20),
    ApplicationPreferredRegions = new[] { Regions.EastUS2, Regions.CentralUS }
});
```

### C.4 Threads / Workers

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `AllowBulkExecution` (.NET) | Groups concurrent point operations into batched backend calls | flag | false | true for loaders only | Client | Throughput per client | Import, backfill | Higher latency per item; do not mix with latency-sensitive traffic on the same client |
| Change feed processor instances | Workers that share partition leases | instances | — | ≤ number of physical partitions | App deployment | Change feed throughput | Lag grows | Extra instances beyond partitions sit idle |
| Change feed poll interval (.NET `WithPollInterval`) | Wait between empty polls | seconds | 5 s ⚠️ VERIFY | 1–5 s | Client | Latency vs RU of empty polls | Lower latency needed | More empty polls = more RU |
| Change feed `MaxItemCount` | Items per change feed batch | items | ⚠️ VERIFY | 100–1,000 | Client | Batch size | Lag | Larger batches = longer processing per checkpoint |
| .NET server GC (`gcServer`) | Garbage collector mode for the app | flag | Off for many app types | `true` | App config | Client CPU and pauses | High-throughput clients | More memory |

### C.5 Disk / Storage

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| Container storage | Data + index size | GB | Unlimited | — | — | Cost, min RU/s (1 RU/s per GB manual; 10 RU/s per GB autoscale max) | — | — |
| Logical partition size | Per partition key value | GB | 20 GB hard limit | Design to stay well under ~10 GB per key | Container design | Write failures at the limit | Any key approaching the limit | Hierarchical keys spread the load |
| Partition key version | Hash scheme; v2 allows large keys | 1 / 2 | v2 in current portal/SDK ⚠️ VERIFY | 2 | Container (creation only) | Max key size (2,048 vs 101 bytes) | — | — |
| Item size | Per document | MB | 2 MB (NoSQL); 16 MB (MongoDB RU) | Keep items small (KB, not MB) | — | RU per op | Large items | Split into child items |
| Unique keys | Uniqueness within a logical partition | paths | None; max 10 keys, 16 paths each | Only where business needs it | Container (creation only) | Write RU | — | Cannot add later without migration |

### C.6 Cache

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| Dedicated gateway | Hosts integrated cache | nodes × SKU | None | 1 node (dev), 2+ (prod) | Account | Read RU | Read-heavy repeated reads | Node-hour cost |
| `MaxIntegratedCacheStaleness` | Oldest cached result allowed | time | 5 minutes (min 0, max 10 years) | 1–5 min | Request | Hit rate vs freshness | Data changes faster than staleness window | Staler reads |
| `BypassIntegratedCache` | Skip the cache for one request ⚠️ VERIFY option name per SDK | flag | false | true for "must be fresh" reads | Request | Freshness | Read-after-write paths | RU cost |
| Consistency of cached requests | Only Session or Eventual requests use the cache | level | Account default | Session | Account / request | Whether cache is used | — | Strong/Bounded reads always miss |

```csharp
var dedicated = new CosmosClient(dedicatedGatewayConnectionString,   // the *.sqlx.cosmos.azure.com string ⚠️ VERIFY host suffix
    new CosmosClientOptions { ConnectionMode = ConnectionMode.Gateway });
var item = await container.ReadItemAsync<Menu>(id, new PartitionKey(rid),
    new ItemRequestOptions { DedicatedGatewayRequestOptions = new DedicatedGatewayRequestOptions {
        MaxIntegratedCacheStaleness = TimeSpan.FromMinutes(2) } });
```

### C.7 Query execution

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `PartitionKey` on query options | Routes the query to one partition | value | None (fan-out) | Always set when known | Request | RU, latency | Any single-tenant query | — |
| `PopulateIndexMetrics` | Returns used / potential indexes | flag | false | true in dev and while tuning | Request | Extra RU/overhead | Tuning | Do not leave on in prod hot paths |
| `PopulateQueryMetrics` / diagnostics | Returns query execution stats | flag | Varies by SDK ⚠️ VERIFY | On while tuning | Request | — | Tuning | — |
| `EnableScanInQuery` | Allows a scan when a path is excluded from the index | flag | false | Leave false | Request | Prevents silent full scans | One-off admin query | Scans are very expensive |
| `ResponseContinuationTokenLimitInKb` | Caps continuation token size | KB | ⚠️ VERIFY | 1–4 KB for web APIs | Request | Header size | Token too large for HTTP headers | Smaller = slightly more work per page |
| Per-request limits | Server limits | — | 5 s per page, 4 MB response, 512 KB query text, 10 JOINs, 10 UDFs | — | — | Query must page | — | — |

### C.8 Transactions

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| Transactional batch | ACID group in one logical partition | operations | Max 100 ops, 2 MB request, 5 s | Batches of 10–50 | Request | Atomicity | Multi-item updates | Single partition only |
| Stored procedure | Server-side JS transaction in one logical partition | — | 5 s limit; max 100 sprocs per container | Avoid; prefer batch | Container | Atomicity | Rarely | Not restored by continuous backup restore |
| `IfMatchEtag` | Optimistic concurrency on `_etag` | header | Not set | Set on every read-modify-write | Request | Lost update protection | Concurrent writers | Handle 412 by re-reading |

### C.9 Replication

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `defaultConsistencyLevel` | Account default | enum | Session | Session | Account | RU, latency, correctness | Specific correctness need | Stronger = more RU and latency |
| Bounded staleness `maxStalenessPrefix` / `maxIntervalInSeconds` | How far reads may lag | writes / seconds | Min 10 writes / 5 s single-region; min 100,000 writes / 300 s multi-region ⚠️ VERIFY | Minimums | Account | Lag bound | — | Writes throttle if lag hits the bound |
| `enableMultipleWriteLocations` | Multi-region writes | flag | false | false unless you need local writes everywhere | Account | Write latency, availability, cost | Global write latency | Conflicts; no Strong |
| `enableAutomaticFailover` (service-managed failover) | Promote next region on outage | flag | ⚠️ VERIFY (default for new accounts) | true | Account | RTO | Always in prod | — |
| `failoverPriority` | Region order | int | 0 = write region | Nearest-to-users second | Account | Failover target | — | 10 failovers per hour limit |
| `isZoneRedundant` | Spread replicas across zones | flag per region | false | true where supported | Account (region add) | Zonal resilience | Prod | Extra cost per zone-redundant region ⚠️ VERIFY pricing multiplier |
| Conflict resolution policy | LWW path or custom sproc | — | LWW on `/_ts` | LWW on a business timestamp if needed | Container (creation) | Multi-write correctness | Multi-region writes | Custom sprocs are hard to reason about |

```bash
az cosmosdb update -g $RG -n $ACCT --default-consistency-level BoundedStaleness \
  --max-staleness-prefix 100000 --max-interval 300
az cosmosdb failover-priority-change -g $RG -n $ACCT --failover-policies eastus2=0 centralus=1
```

### C.10 Network

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `publicNetworkAccess` | Public endpoint on/off | enum | Enabled | Disabled with private endpoint | Account | Exposure | Prod | Need private DNS |
| IP firewall (`ipRules`) | Allowed public IPs | CIDR list | None (all allowed) | Office/CI IPs only | Account | Exposure | When public access stays on | Portal access needs extra IPs |
| VNet service endpoints | Allow subnets | subnet list | None | Prefer private endpoints | Account | Exposure | — | — |
| Private endpoint | Private IP in your VNet | — | None | One per VNet/region | Account + network | Exposure, SNAT | Prod | DNS setup per region |
| `ApplicationPreferredRegions` / `ApplicationRegion` | Region order the SDK uses | list | Write region only | Nearest region first, then others | Client | Latency, failover | Multi-region | — |
| `minimalTlsVersion` | Lowest TLS allowed | enum | Tls12 for new accounts ⚠️ VERIFY | Tls12 | Account | Security | — | Old clients fail |

```bash
az cosmosdb update -g $RG -n $ACCT --public-network-access Disabled
az network private-endpoint create -g $RG -n pe-cosmos --vnet-name vnet-app --subnet snet-data \
  --private-connection-resource-id $(az cosmosdb show -g $RG -n $ACCT --query id -o tsv) \
  --group-id Sql --connection-name cosmos-sql
```

### C.11 Timeouts

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| Server operation limit | Max time per operation / page | s | 5 s | — | Fixed | Queries must page | — | — |
| `RequestTimeout` (.NET) | Network request timeout | s | 6 s ⚠️ VERIFY | Default | Client | Failover speed | Rarely | Lower = more false timeouts |
| `OpenTcpConnectionTimeout` (.NET) | TCP connect timeout | s | 5 s ⚠️ VERIFY | Default | Client | — | — | — |
| `IdleTcpConnectionTimeout` (.NET) | Close idle TCP connections | min | Not set (kept open) ⚠️ VERIFY | 20 min – 24 h when ports are tight (minimum 10 min) | Client | Port use | Port exhaustion | Reconnect cost |
| HTTPS idle (gateway) | Idle gateway connection close | min | 2 min | — | Service | Reconnects | — | — |
| `MaxRetryAttemptsOnRateLimitedRequests` | 429 retries | count | 9 | 9 online; higher for batch | Client | Latency vs errors | Batch jobs | Hides under-provisioning |
| `MaxRetryWaitTimeOnRateLimitedRequests` | Total time spent retrying 429 | s | 30 s | 30 s online, 60–120 s batch | Client | — | — | — |
| End-to-end timeout (Java `CosmosEndToEndOperationLatencyPolicyConfig`, .NET `CancellationToken`) | Hard deadline per operation | ms | None ⚠️ VERIFY | Match your API SLO | Request | Tail latency | Strict SLOs | Cancels work in flight |
| MongoDB RU idle timeout | Server closes idle connections | min | 30 min server; Azure LB drops at 4 min | Driver `maxIdleTimeMS` 2–3 min | Client (Mongo driver) | Broken connections | Always | — |

### C.12 Background jobs

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| Index transformation | Rebuilds index after a policy change, using spare RU | — | Automatic | Change policies in quiet hours | Container | Query results may be incomplete while it runs | Policy change | Long on big containers |
| TTL deletes | Background delete of expired items, using spare RU | — | Automatic | — | Container | Storage | — | Delayed if RU is saturated |
| Periodic backup interval | Time between snapshots | min | 240 min ⚠️ VERIFY | 60–240 | Account | RPO | Tighter RPO | Extra copies cost |
| Periodic backup retention | How long snapshots are kept | h | 8 h ⚠️ VERIFY | 24–720 h | Account | Restore window | Compliance | Storage cost beyond the free copies ⚠️ VERIFY |
| Continuous backup tier | Restore window | days | — | 7 days | Account | PITR window | Compliance | 30/35-day tiers are charged |
| Analytical store sync | Row → column sync | — | Automatic | — | Container | Freshness of analytics | — | Legacy for new projects |

### C.13 Logging

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| Diagnostic settings | Send logs to Log Analytics / Storage / Event Hubs | categories | None | DataPlaneRequests, QueryRuntimeStatistics, PartitionKeyRUConsumption, PartitionKeyStatistics, ControlPlaneRequests | Account | Visibility, log cost | Always in prod | Log ingestion cost |
| Destination table mode | Resource-specific (`CDB*` tables) vs `AzureDiagnostics` | enum | AzureDiagnostics in older settings | Resource-specific | Diagnostic setting | Query speed, cost | Always | — |
| Full-text query logging | Logs query text with parameters | flag | Off | Off in prod; on briefly to tune | Account (`diagnosticsSettings`) | May log sensitive values | Tuning | Privacy |
| SDK diagnostics thresholds (.NET `CosmosThresholdOptions`, Java diagnostics thresholds) | Log diagnostics only for slow/expensive calls | ms / RU | SDK defaults ⚠️ VERIFY | Point ops > 100 ms, queries > 500 ms | Client | App log volume | Always | — |
| Distributed tracing (OpenTelemetry) | Spans per Cosmos call | flag | Varies by SDK ⚠️ VERIFY | On | Client | Trace cost | Always | — |

```bash
az monitor diagnostic-settings create -n cosmos-logs \
  --resource $(az cosmosdb show -g $RG -n $ACCT --query id -o tsv) \
  --workspace $(az monitor log-analytics workspace show -g $RG -n law-data --query id -o tsv) \
  --export-to-resource-specific true \
  --logs '[{"category":"DataPlaneRequests","enabled":true},
           {"category":"QueryRuntimeStatistics","enabled":true},
           {"category":"PartitionKeyRUConsumption","enabled":true},
           {"category":"PartitionKeyStatistics","enabled":true},
           {"category":"ControlPlaneRequests","enabled":true}]'
```

### C.14 Security

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `disableLocalAuth` | Turn off primary/secondary keys for data plane | flag | false | true | Account | Key leaks no longer matter | After apps use Entra ID | Portal/Data Explorer must use Entra auth |
| `disableKeyBasedMetadataWriteAccess` | Block create/delete of databases/containers with keys | flag | false | true | Account | Prevents app-side schema changes | Prod | Deploy containers via IaC |
| Customer-managed key (`keyVaultKeyUri`) | Encrypt with your key | URI | Service-managed keys | Only if policy requires | Account (creation, or ⚠️ VERIFY on existing) | Compliance | Regulation | Key loss = data loss |
| Data-plane RBAC role assignments | Who can read/write data | assignments | None | Built-in Data Reader / Data Contributor | Account | Least privilege | Always | Max 100 custom roles, 2,000 assignments |
| `minimalTlsVersion` | Minimum TLS | enum | See C.10 | Tls12 | Account | — | — | — |

### C.15 Resource limits (fixed or raisable)

| Limit | Value | Raisable? |
|---|---|---|
| RU/s per container / per database | 1,000,000 | Yes, support ticket |
| RU/s per physical partition | 10,000 | No |
| Storage per logical partition | 20 GB | Temporarily, via support (no SLA while raised) |
| Storage per container | Unlimited | — |
| Manual minimum RU/s per container | MAX(400, GB × 1, highest RU/s ever ÷ 100) | — |
| Shared-throughput database minimum | 400 + MAX(containers − 25, 0) × 100 RU/s | — |
| Autoscale minimum max RU/s | MAX(1,000, GB × 10, highest RU/s ever ÷ 10), rounded up to 1,000 | — |
| Containers per shared-throughput database | 25 | No |
| Databases + containers per account | 500 | No |
| Accounts per subscription | 250 | Yes, to 1,000 |
| Metadata request budget | 240 RU/s per account | No |
| Control-plane rate (per 5 min) | 500 list/get keys; 500 database/container creates; 25 throughput updates | No |
| Regional failovers | 10 per hour | No |
| Item size | 2 MB (NoSQL); 16 MB (MongoDB RU) | No |
| `id` length | 1,023 bytes | No |
| Partition key value | 2,048 bytes (large keys) / 101 bytes | No |
| Nesting depth | 128 | No |
| Request / response size | 2 MB / 4 MB | No |
| Transactional batch | 100 operations | No |
| Index paths | 1,500 included + 1,500 excluded | — |
| Composite index | 8 properties each, 100 composite paths | — |
| Stored procedures / UDFs | 100 / 50 per container | — |
| Unique keys | 10 per container, 16 paths each | — |
| Serverless | 1 region; 500 databases + containers | — |
| Primary (master) token / resource token lifetime | 15 min / 10 min – 24 h | — |

```bash
# See your current minimum and whether a scale-up will be instant
az cosmosdb sql container throughput show -g $RG -a $ACCT -d foodrun -n orders \
  --query "resource.{current:throughput, min:minimumThroughput, autoscaleMax:autoscaleSettings.maxThroughput, pending:offerReplacePending}"
```

**Official docs:** [Service quotas and limits](https://learn.microsoft.com/azure/cosmos-db/concepts-limits) · [Provisioned throughput](https://learn.microsoft.com/azure/cosmos-db/set-throughput) · [Burst capacity](https://learn.microsoft.com/azure/cosmos-db/burst-capacity) · [Priority-based execution](https://learn.microsoft.com/azure/cosmos-db/priority-based-execution) · [Throughput buckets](https://learn.microsoft.com/azure/cosmos-db/nosql/throughput-buckets) · [Diagnostic settings](https://learn.microsoft.com/azure/cosmos-db/monitor-resource-logs) · [ARM template reference](https://learn.microsoft.com/azure/templates/microsoft.documentdb/databaseaccounts)

---

## D. Connection Management & Pooling

Cosmos DB has no "max_connections" setting on the server and no connection pooler to install. The SDK **is** the pool. Your only real job is to create **one client per account per process**, keep it alive for the life of the process, and let it manage TCP or HTTPS connections for you.

### D.1 Native connection pooling

| Question | Answer |
|---|---|
| Supported? | Yes, inside every official SDK. Label: Native. |
| How | **Direct mode** (.NET v3 and Java v4 default): the SDK opens TCP connections to each replica it talks to and multiplexes many requests on each connection. **Gateway mode**: the SDK keeps a pool of HTTPS connections to the gateway. |
| Config | .NET: `ConnectionMode`, `MaxRequestsPerTcpConnection`, `MaxTcpConnectionsPerEndpoint`, `IdleTcpConnectionTimeout`, `PortReuseMode`, `GatewayModeMaxConnectionLimit` (default 50). Java: `DirectConnectionConfig` / `GatewayConnectionConfig` ⚠️ VERIFY defaults. |
| Command | `new CosmosClient(endpoint, credential, options)` once at start-up, registered as a singleton. |

### D.2 External poolers

| Question | Answer |
|---|---|
| Supported? | No. There is no PgBouncer-style pooler for the Cosmos DB NoSQL API, and you do not need one. |
| How | Not applicable. If many short-lived processes (for example serverless functions) each create clients, fix that with a static/global client per worker instead of adding a proxy. |
| Config | — |
| Command | — |

For the **MongoDB vCore** and **PostgreSQL** offerings, normal driver pools apply, and for PostgreSQL a PgBouncer-style pooler is part of the service ⚠️ VERIFY.

### D.3 Proxies and the dedicated gateway

| Question | Answer |
|---|---|
| Supported? | Yes. The **dedicated gateway** is a Microsoft-run proxy layer you size yourself. Label: Native (paid edition / license). |
| How | Clients in gateway mode use the dedicated gateway connection string. Requests flow client → dedicated gateway (with integrated cache) → backend partitions. |
| Config | Provision the dedicated gateway (node size and count) in the portal (**Dedicated Gateway** blade) or with ARM/Bicep (`Microsoft.DocumentDB/databaseAccounts/services`, `serviceType: SqlDedicatedGateway`) ⚠️ VERIFY resource type name. |
| Command | Portal → account → **Dedicated Gateway** → choose SKU and node count. Then point the cache-using client at the dedicated endpoint. |

Use a dedicated gateway when you want the integrated cache (section E.1). Do not route write-heavy traffic through it: writes gain nothing from the cache and you pay for node time.

### D.4 Multiplexing

| Question | Answer |
|---|---|
| Supported? | Yes, automatically. |
| How | In direct mode one TCP connection carries many concurrent requests (.NET `MaxRequestsPerTcpConnection`, default 30 ⚠️ VERIFY). HTTP/2 in gateway mode is SDK-dependent ⚠️ VERIFY. |
| Config | Leave defaults unless diagnostics show waiting on a connection ("channel acquisition" or "transit time" in .NET diagnostics). |
| Command | Read `CosmosDiagnostics` / `diagnostics.ToString()` on a slow response and look at the transport timeline. |

### D.5 Driver and client reuse per language

**Rule: one client per Cosmos DB account per process, created at start-up, never disposed until shutdown.** Creating a client per request causes cold caches (every call re-fetches account and partition metadata), metadata 429s, SNAT port exhaustion and long latencies.

| SDK | Default connection mode | Client type | 429 retry defaults | Notes |
|---|---|---|---|---|
| .NET v3 (`Microsoft.Azure.Cosmos`) | Direct (TCP) | `CosmosClient` (thread-safe) | 9 retries, 30 s total | Reference `Newtonsoft.Json` 13.0.3+ explicitly (13.0.4 recommended) |
| Java v4 (`com.azure:azure-cosmos`) | Direct (TCP) | `CosmosClient` / `CosmosAsyncClient` | ⚠️ VERIFY (same 9 / 30 s pattern via `ThrottlingRetryOptions`) | Use the async client for high throughput |
| Python (`azure-cosmos` 4.x) | Gateway (HTTPS) ⚠️ VERIFY | `CosmosClient` (sync) or `azure.cosmos.aio.CosmosClient` | ⚠️ VERIFY | Keep the client at module level; use `aio` for high concurrency |
| JavaScript (`@azure/cosmos` 4.x) | Gateway (HTTPS) | `CosmosClient` | ⚠️ VERIFY | One client per Node process |
| Go (`azcosmos`) | Gateway (HTTPS) ⚠️ VERIFY | `azcosmos.Client` | ⚠️ VERIFY | Community-sized feature set; check bulk/priority support |

**.NET (ASP.NET Core)**

```csharp
builder.Services.AddSingleton(sp =>
{
    var options = new CosmosClientOptions
    {
        ApplicationName = "foodrun-api",
        ConnectionMode = ConnectionMode.Direct,
        ApplicationPreferredRegions = new List<string> { Regions.EastUS2, Regions.CentralUS },
        MaxRetryAttemptsOnRateLimitedRequests = 9,
        MaxRetryWaitTimeOnRateLimitedRequests = TimeSpan.FromSeconds(30),
        EnableContentResponseOnWrite = false,
        PortReuseMode = PortReuseMode.PrivatePortPool,
        IdleTcpConnectionTimeout = TimeSpan.FromMinutes(20),
    };
    // Warm up connections and caches for the containers you will use.
    return CosmosClient.CreateAndInitializeAsync(
        builder.Configuration["Cosmos:Endpoint"], new DefaultAzureCredential(),
        new List<(string, string)> { ("foodrun", "orders"), ("foodrun", "menus") }, options)
        .GetAwaiter().GetResult();
});
```

**Java v4**

```java
CosmosAsyncClient client = new CosmosClientBuilder()
    .endpoint(endpoint)
    .credential(new DefaultAzureCredentialBuilder().build())
    .directMode(DirectConnectionConfig.getDefaultConfig())
    .preferredRegions(List.of("East US 2", "Central US"))
    .consistencyLevel(ConsistencyLevel.SESSION)
    .contentResponseOnWriteEnabled(false)
    .throttlingRetryOptions(new ThrottlingRetryOptions()
        .setMaxRetryAttemptsOnThrottledRequests(9)
        .setMaxRetryWaitTime(Duration.ofSeconds(30)))
    .buildAsyncClient();   // create once; share across threads
```

**Python**

```python
# cosmos_client.py  -- imported once, reused by every request handler
import os
from azure.identity import DefaultAzureCredential
from azure.cosmos import CosmosClient

_client = CosmosClient(
    url=os.environ["COSMOS_ENDPOINT"],
    credential=DefaultAzureCredential(),
    preferred_locations=["East US 2", "Central US"],
    consistency_level="Session",
)
orders = _client.get_database_client("foodrun").get_container_client("orders")
```

**Node.js**

```javascript
// cosmos.js -- module-level singleton
const { CosmosClient } = require("@azure/cosmos");
const { DefaultAzureCredential } = require("@azure/identity");

const client = new CosmosClient({
  endpoint: process.env.COSMOS_ENDPOINT,
  aadCredentials: new DefaultAzureCredential(),
  connectionPolicy: { preferredLocations: ["East US 2", "Central US"] },
});
module.exports = client.database("foodrun").container("orders");
```

**Go**

```go
// create once in main(), pass the *azcosmos.Client to handlers
cred, _ := azidentity.NewDefaultAzureCredential(nil)
client, err := azcosmos.NewClient(endpoint, cred, &azcosmos.ClientOptions{
    PreferredRegions: []string{"East US 2", "Central US"},   // ⚠️ VERIFY option name in your azcosmos version
})
```

**Azure Functions**: use the Cosmos DB bindings, or create the client in a static field (C#) / module scope (Python, JS), never inside the function body.

### D.6 Idle connections and timeouts

| Question | Answer |
|---|---|
| Supported? | Yes. |
| How | Gateway HTTPS connections close after **2 minutes** idle. Direct-mode TCP connections stay open unless you set `IdleTcpConnectionTimeout`. Azure load balancers drop idle flows after about 4 minutes (this is why MongoDB RU drivers should use `maxIdleTimeMS` of 2–3 minutes). |
| Config | .NET: `IdleTcpConnectionTimeout` of at least 10 minutes; Microsoft recommends 20 minutes to 24 hours when you need to free ports. |
| Command | Look for "connection reset" or transport errors in diagnostics after quiet periods; confirm idle settings match your network appliances. |

### D.7 Limits that affect connections

| Limit | Value | Why it matters |
|---|---|---|
| Server-side connection cap | None published for NoSQL; capacity is governed by RU/s | Throttling shows up as 429, not "too many connections" |
| Metadata RU/s | 240 RU/s per account | Clients created per request flood metadata calls |
| SNAT ports per instance (App Service / AKS outbound) | Platform-dependent | Direct mode opens one or more connections per replica; many clients × many replicas exhausts ports |
| Ports used by direct mode | Gateway 443; direct mode uses a TCP port range on the backend ⚠️ VERIFY (10000–20000) | Firewalls must allow it, or use gateway mode |
| Scale-out point | Microsoft suggests scaling client instances out beyond about 50,000 RU/s from one client | One VM's CPU/network becomes the bottleneck |

### D.8 Monitoring connections

| Question | Answer |
|---|---|
| Supported? | Client side only. Cosmos DB does not expose a per-connection server view. |
| How | Log SDK diagnostics for slow calls (.NET `CosmosThresholdOptions`, Java diagnostics thresholds). Watch host metrics: SNAT port use (App Service "SNAT Port Exhaustion" detector, NAT gateway metrics), TCP connection counts, CPU. |
| Config | Enable OpenTelemetry / Application Insights on the app. |
| Command | `netstat -an \| grep -c ':443\|:10'` on a host to count open sockets; App Service → Diagnose and solve problems → SNAT port exhaustion. |

### D.9 Sizing rule

There is no server-side number to tune, so size the **client side**:

1. **One client per account per process.** Count your processes, not your requests.
2. **Concurrency per client** ≈ target ops/sec × average latency (seconds). For 5,000 ops/s at 5 ms, plan for about 25 in-flight requests per client. Direct mode multiplexes these over a handful of connections per replica.
3. **RU budget**: target ops/sec × average RU per op × 1.2 headroom = RU/s to provision (section H.3).
4. **Scale out** client instances once one client approaches about 50,000 RU/s, or its CPU stays above 70%.
5. **Gateway mode**: raise `GatewayModeMaxConnectionLimit` from 50 to 100–1,000 if diagnostics show requests waiting for a connection.

### D.10 Full example: production client for an order service (.NET)

```csharp
public static class CosmosSetup
{
    public static CosmosClient Build(IConfiguration cfg) =>
        new CosmosClientBuilder(cfg["Cosmos:Endpoint"], new DefaultAzureCredential())
            .WithApplicationName("foodrun-orders")
            .WithConnectionModeDirect(
                idleTcpConnectionTimeout: TimeSpan.FromMinutes(20),
                openTcpConnectionTimeout: TimeSpan.FromSeconds(5),
                maxRequestsPerTcpConnection: 30,
                portReuseMode: PortReuseMode.PrivatePortPool)
            .WithApplicationPreferredRegions(new[] { Regions.EastUS2, Regions.CentralUS })
            .WithAvailabilityStrategy(AvailabilityStrategy.CrossRegionHedgingStrategy(
                threshold: TimeSpan.FromMilliseconds(500),
                thresholdStep: TimeSpan.FromMilliseconds(100)))
            .WithThrottlingRetryOptions(TimeSpan.FromSeconds(30), 9)
            .WithContentResponseOnWrite(false)
            .WithClientTelemetryOptions(new CosmosClientTelemetryOptions {
                CosmosThresholdOptions = new CosmosThresholdOptions {
                    PointOperationLatencyThreshold = TimeSpan.FromMilliseconds(100),
                    NonPointOperationLatencyThreshold = TimeSpan.FromMilliseconds(500) } })
            .Build();
}
// Registered once: services.AddSingleton(sp => CosmosSetup.Build(cfg));
```

Optional partition-level circuit breaker (off by default), set as environment variables before the client is created:

```bash
AZURE_COSMOS_CIRCUIT_BREAKER_ENABLED=true
# Defaults: 10 consecutive read failures / 5 write failures trigger regional failover for that partition,
# partitions stay marked unavailable for 5 s, and are re-checked every 60 s.
```

**Official docs:** [.NET SDK performance tips](https://learn.microsoft.com/azure/cosmos-db/nosql/performance-tips-dotnet-sdk-v3) · [Java SDK performance tips](https://learn.microsoft.com/azure/cosmos-db/nosql/performance-tips-java-sdk-v4) · [Python SDK best practices](https://learn.microsoft.com/azure/cosmos-db/nosql/best-practice-python) · [Connection modes](https://learn.microsoft.com/azure/cosmos-db/nosql/sdk-connection-modes) · [Dedicated gateway](https://learn.microsoft.com/azure/cosmos-db/dedicated-gateway)

---

## E. Caching & Resource Optimization

Cosmos DB has no buffer pool you can size. The caches you can influence are the **integrated cache** (server side, paid), the **SDK's own metadata caches** (client side, free), and **offload stores** (analytical store, Fabric mirroring, Redis, CDN) that keep repeat or heavy reads off your RU budget.

### E.1 Integrated cache (dedicated gateway)

| Aspect | Detail |
|---|---|
| How it works | An in-memory cache inside each dedicated gateway node. **Item cache** for point reads, **query cache** for queries. Read-through and write-through, LRU eviction. Each node has its *own* cache; nodes do not share entries. |
| Label | Native (paid edition / license) |
| Config | Provision dedicated gateway nodes; connect with the dedicated gateway connection string in **gateway mode**; reads must use **Session** or **Eventual** consistency. |
| Enable / disable | Enable by provisioning the dedicated gateway and switching the client. Disable per request with the bypass option, or by pointing the client back at the standard endpoint. |
| Invalidation | Writes through the same gateway node update that node's item cache. There is no explicit "flush" API; entries age out by staleness or LRU ⚠️ VERIFY. |
| TTL | `MaxIntegratedCacheStaleness` per request, default **5 minutes**, min 0, max 10 years. No global TTL. |
| Memory cost | Fixed by node SKU (⚠️ VERIFY SKU sizes and prices on the pricing page). |
| Monitor hit ratio | `IntegratedCacheItemHitRate`, `IntegratedCacheQueryHitRate` (aim for > 0.7–0.8), `IntegratedCacheEvictedEntriesSize`, `IntegratedCacheItemExpirationCount`, `IntegratedCacheQueryExpirationCount`, `DedicatedGatewayRequests`, `DedicatedGatewayCPUUsage`, `DedicatedGatewayMemoryUsage`. |
| When to use | Read-heavy, repeated reads of the same items or queries (menus, product catalogue, config). **Hits cost 0 RU.** |
| When not to use | Write-heavy traffic, change feed reads, Strong/Bounded consistency reads, bulk or transactional batch (these do not populate the cache). |

> ⚠️ Danger: cached reads can be up to `MaxIntegratedCacheStaleness` old. Never serve balances, inventory counts or anything that must be read-your-write through the cache without a short staleness or a bypass.

### E.2 SDK caches (client side)

| Aspect | Detail |
|---|---|
| How it works | The SDK caches account topology (regions, endpoints), container properties (partition key definition) and the **partition key range map**. On a split or failover it gets a "gone"/"partition moved" signal and refreshes. |
| Label | Native |
| Config | None directly. The cache lives inside the client, so it survives only as long as the client does. |
| Enable / disable | Always on. You "disable" it by mistake when you create a client per request. |
| Invalidation | Automatic on split, merge, failover or container recreate. |
| TTL | Managed by the SDK. |
| Memory cost | Small (KB to low MB per container). |
| Monitor | Diagnostics show "address resolution" or "partition key range" calls; many of them on steady traffic means clients are being recreated. |
| When to use | Always. Warm it at start-up with `.NET CosmosClient.CreateAndInitializeAsync` or Java `openConnectionsAndInitCaches` ⚠️ VERIFY Java method name in current SDK. |

> ⚠️ Danger: deleting and recreating a container with the same name while long-lived clients are running can leave stale container metadata in those clients. Restart the apps or use a new container name.

### E.3 Query plan cache

| Aspect | Detail |
|---|---|
| How it works | For cross-partition queries the SDK gets a **query plan** (from the gateway, or locally via the .NET ServiceInterop native library on Windows x64 ⚠️ VERIFY current platform list). Single-partition queries with a partition key set can skip the plan call. |
| Label | Native |
| Config | Set `PartitionKey` in request options whenever you know it. Use parameterised queries so the text stays the same. |
| Enable / disable | Automatic. |
| Invalidation | Not documented as user-visible ⚠️ VERIFY. |
| TTL | — |
| Memory cost | Small. |
| Monitor | Diagnostics show a "query plan" call on each new query; frequent plan calls = un-parameterised queries or missing partition keys. |
| When to use | Always use parameters; never concatenate values into SQL text (also prevents injection). |

### E.4 Partition key range cache

Covered by E.2. The practical rule: **pass the partition key on every point read, write and single-partition query.** Without it, the SDK cannot use the range cache to route and must fan out.

### E.5 Analytical store and Fabric mirroring as an offload cache

| Aspect | Detail |
|---|---|
| How it works | **Analytical store**: a column-store copy of a container, auto-synced from the transactional store, queried by Synapse without using provisioned RU. **Mirroring for Microsoft Fabric**: near-real-time copy into OneLake (Delta format) for Fabric SQL, Spark and Power BI. |
| Label | Managed-service only |
| Status | Synapse Link: *"no longer supported for new projects. Don't use this feature."* Mirroring for Microsoft Fabric: GA (recommended path). |
| Config | Mirroring: Fabric workspace → New → Mirrored Azure Cosmos DB, pick the account and databases. Requires continuous backup on the source account ⚠️ VERIFY. Analytical store (existing users): `analyticalStorageTtl` on the container. |
| Enable / disable | Mirroring: start/stop in Fabric. Analytical store: account-level enable plus container TTL; ⚠️ VERIFY whether it can be turned off once on. |
| Invalidation | Continuous sync; no manual refresh. |
| TTL | Analytical store `analyticalStorageTtl`: -1 = keep forever, n = seconds. |
| Memory / cost | Analytical store: storage + analytical read/write operations. Mirroring: Fabric capacity and OneLake storage (⚠️ VERIFY free mirroring storage allowance per Fabric capacity). |
| Monitor | Fabric mirroring status page (replication lag, rows replicated). |
| When to use | Reports, aggregations and full scans that would otherwise burn transactional RU. |

> ⚠️ Danger: the analytical store is **not** backed up. Customers who disabled Synapse Link cannot migrate to continuous backup. Plan analytics on Fabric mirroring instead.

### E.6 External caches: Redis and CDN

| Aspect | Detail |
|---|---|
| How it works | Cache-aside: the app reads Redis first, falls back to Cosmos DB, writes the result to Redis with a TTL. A CDN can cache public, read-only API responses. |
| Label | External tool (commercial) for Azure Managed Redis / Azure Cache for Redis; External tool (OSS) for self-hosted Redis/Valkey. |
| Config | Key design that mirrors the Cosmos `id` + partition key; TTL per key. |
| Enable / disable | App code. |
| Invalidation | Use the **change feed** to evict or refresh Redis keys when items change: this is the cleanest invalidation path. |
| TTL | Per key; choose by business freshness. |
| Memory cost | Redis tier size. |
| Monitor | Redis hit ratio, evictions; Cosmos read RU should drop after rollout. |
| When to use | Sub-millisecond reads, very hot keys that would otherwise hit one logical partition, or when you need the cache shared across regions or other services. |

| Choose | When |
|---|---|
| Integrated cache | You want zero app code change beyond the connection string, and staleness of minutes is fine |
| Redis | You need sub-ms reads, custom invalidation, shared cache across services |
| Fabric mirroring | You need analytics or large scans, not point reads |

**Official docs:** [Integrated cache](https://learn.microsoft.com/azure/cosmos-db/integrated-cache) · [Configure integrated cache](https://learn.microsoft.com/azure/cosmos-db/how-to-configure-integrated-cache) · [Dedicated gateway](https://learn.microsoft.com/azure/cosmos-db/dedicated-gateway) · [Synapse Link](https://learn.microsoft.com/azure/cosmos-db/synapse-link) · [Mirroring Cosmos DB in Fabric](https://learn.microsoft.com/fabric/database/mirrored-database/azure-cosmos-db)

---

## F. Performance Tuning

In Cosmos DB, "performance" and "cost" are the same dial: every slow pattern is also an expensive pattern, because it burns more RU. Optimise in this order: access pattern → partition key → indexing policy → query shape → client settings.

### F.1 Query and access pattern optimisation

**Cheapest to most expensive way to get data** (NoSQL API):

| Pattern | Typical cost | Example |
|---|---|---|
| Point read (`ReadItem` with `id` + partition key) | About 1 RU for a 1 KB item | `container.ReadItemAsync<Order>("o-1001", new PartitionKey("c-42"))` |
| Single-partition query using an index | A few RU + per-item cost | `SELECT * FROM o WHERE o.customerId = @c AND o.status = 'open'` |
| Cross-partition query with filter on indexed property | Single-partition cost × number of physical partitions touched (minimum) | `SELECT * FROM o WHERE o.status = 'open'` |
| Query with `ORDER BY` / aggregates across partitions | Higher; needs composite indexes | `SELECT VALUE COUNT(1) FROM o WHERE o.status='open'` |
| Full scan (filter on excluded path, `CONTAINS` without full-text index, UDF in `WHERE`) | Grows with container size | `WHERE udf.isLate(o)` |

**Rules that save the most RU:**

1. **Replace queries with point reads** when you know `id` and partition key. `SELECT * FROM c WHERE c.id = @id` is a query and costs more than `ReadItem`.
2. **Always pass the partition key** in query request options when the query targets one partition.
3. **Project only the fields you need**: `SELECT o.id, o.total FROM o` returns fewer bytes (RU also depends on result size).
4. **Avoid UDFs and functions in `WHERE`** that stop index use (`LOWER(o.email) = @e` scans). Store a normalised copy (`emailLower`) instead.
5. **Use `OFFSET … LIMIT` only on small offsets.** For paging use continuation tokens; `OFFSET 10000` still reads and charges the skipped items.
6. **Use `TOP` / `MaxItemCount`** to stop early.
7. **Denormalise for reads.** Put the data a screen needs in one item (or one logical partition) so you avoid joins across items, which Cosmos DB cannot do.
8. **Parameterise** every query (`@name`) for plan reuse and injection safety.

```sql
-- Good: single partition, indexed filter, projection
SELECT o.id, o.status, o.total
FROM orders o
WHERE o.customerId = @customerId AND o.createdAt >= @since
ORDER BY o.createdAt DESC

-- Bad: function on the column forces a scan
SELECT * FROM orders o WHERE LOWER(o.restaurantName) = 'pizza place'
```

### F.2 Indexing policy and index types

By default every property of every item is indexed (consistent mode, `/*` included). That makes any query work but costs **write RU and storage** for paths you never filter on. Trim it.

| Index type | Use for | Label | Notes |
|---|---|---|---|
| Range | Equality, range, `ORDER BY`, `JOIN`, string functions | Native | The default for included paths |
| Spatial | `ST_DISTANCE`, `ST_WITHIN` on GeoJSON | Native | Add per path: Point, Polygon, LineString, MultiPolygon |
| Composite | `ORDER BY` on 2+ properties, filters + `ORDER BY`, multi-filter queries | Native | Max 8 properties per composite, 100 composite paths |
| Vector (`flat`, `quantizedFlat`, `diskANN`) | `VectorDistance()` similarity search | Native | Requires the vector search capability and a vector embedding policy ⚠️ VERIFY GA status per index type |
| Full-text | `FullTextContains`, `FullTextScore` (BM25) | Native | Requires full-text policy; ⚠️ VERIFY GA status and language list |
| Hash (legacy) | — | Retired | Legacy `kind: Hash` and explicit precision settings are ignored; range indexes cover these cases |

**A trimmed policy for the FoodRun `orders` container** (index only what is queried):

```json
{
  "indexingMode": "consistent",
  "automatic": true,
  "includedPaths": [
    { "path": "/customerId/?" },
    { "path": "/restaurantId/?" },
    { "path": "/status/?" },
    { "path": "/createdAt/?" }
  ],
  "excludedPaths": [
    { "path": "/*" },
    { "path": "/\"_etag\"/?" }
  ],
  "compositeIndexes": [
    [ { "path": "/status", "order": "ascending" }, { "path": "/createdAt", "order": "descending" } ]
  ]
}
```

```bash
az cosmosdb sql container update -g rg-foodrun-data -a foodrun-cosmos-prod -d foodrun -n orders \
  --idx @orders-index.json
```

| Setting | Default | Unit | Scope | Starting point |
|---|---|---|---|---|
| `indexingMode` | `consistent` | enum | Container | `consistent`; use `none` only for pure key-value containers |
| `includedPaths` | `/*` | path list | Container | Only queried paths (exclude `/*`) |
| `compositeIndexes` | none | list | Container | One per `ORDER BY` combo you run |
| Max included / excluded paths | 1,500 each | count | Container | — |

> ⚠️ Danger: changing the indexing policy triggers an **online index transformation** that consumes spare RU in the background. While it runs, queries on newly added paths can return incomplete results, and removing a path makes queries that relied on it scan. Track progress with the `x-ms-documentdb-collection-index-transformation-progress` header (SDK: `IndexTransformationProgress`) and roll out in a quiet window.

> ⚠️ Danger: `indexingMode: none` disables all queries except by `id`, and it requires TTL to be off ⚠️ VERIFY. Use only for pure key-value containers.

### F.3 Query and index metrics (with an annotated example)

Enable metrics per query (`.NET: QueryRequestOptions.PopulateIndexMetrics = true`; query metrics are in diagnostics). Index metrics are for troubleshooting only: they add overhead, do not leave them on in production.

```csharp
var opts = new QueryRequestOptions { PartitionKey = new PartitionKey("c-42"), PopulateIndexMetrics = true };
var it = container.GetItemQueryIterator<Order>(query, requestOptions: opts);
var page = await it.ReadNextAsync();
Console.WriteLine($"RU: {page.RequestCharge}");
Console.WriteLine(page.IndexMetrics);
Console.WriteLine(page.Diagnostics.ToString());
```

Annotated output (shape only; field names may differ by SDK version ⚠️ VERIFY):

```text
RU: 48.7                                   <- total charge for this page
Index Utilization Information
  Utilized Single Indexes
    Index Spec: /status/?                  <- index actually used
    Index Impact Score: High
  Potential Single Indexes                 <- indexes the engine wished it had
    Index Spec: /createdAt/?
  Utilized Composite Indexes: (none)
  Potential Composite Indexes
    Index Spec: /status ASC, /createdAt DESC   <- add this composite index
    Index Impact Score: High
Query Metrics
  Retrieved Document Count      : 5,200     <- items the engine loaded
  Output Document Count         : 20        <- items returned
  Index Lookup Time             : 0.4 ms
  Document Load Time            : 31 ms     <- high = loading many docs = scan-like
```

**Read it like this:** if *Retrieved Document Count* is much larger than *Output Document Count*, the filter is not being served by an index. Add the suggested single or composite index, or rewrite the predicate.

### F.4 Diagnostic logs (resource-specific tables)

Send logs to Log Analytics in **resource-specific** mode (not AzureDiagnostics) for cheaper, typed tables:

| Table | Contains | Use for |
|---|---|---|
| `CDBDataPlaneRequests` | Every data-plane request: operation, status, RU, duration, partition key range | 429 analysis, expensive operations |
| `CDBQueryRuntimeStatistics` | Query text (obfuscated unless full-text logging is enabled) | Finding expensive queries |
| `CDBPartitionKeyRUConsumption` | RU per logical partition key | Hot partition detection |
| `CDBPartitionKeyStatistics` | Storage per logical partition key (top keys) | 20 GB limit risk, skew |
| `CDBControlPlaneRequests` | Account/container changes | Audit |

```kusto
// Top 10 most expensive operations in the last day
CDBDataPlaneRequests
| where TimeGenerated > ago(1d)
| summarize totalRU = sum(RequestCharge), count(), p95ms = percentile(DurationMs, 95)
    by OperationName, CollectionName
| top 10 by totalRU desc
```

> ⚠️ Danger: diagnostic logs are billed by Log Analytics ingestion. `CDBDataPlaneRequests` on a busy account can be very large. Sample, filter by category, or set a short retention on the table.

### F.5 Parallelism in queries and the change feed

| Setting | Default | Unit | Scope | Starting point |
|---|---|---|---|---|
| `MaxConcurrency` (.NET) / `setMaxDegreeOfParallelism` (Java) | 0 ⚠️ VERIFY (serial) | partitions in parallel | Per query | `-1` (SDK decides) for cross-partition queries on large containers |
| `MaxBufferedItemCount` | SDK chooses ⚠️ VERIFY | items | Per query | Raise with `MaxConcurrency` for `ORDER BY` fan-out |
| `MaxItemCount` (page size) | 100 ⚠️ VERIFY | items per page | Per query | Raise to 500–1,000 for batch reads; `-1` = dynamic |
| Change feed processor instances | — | instances | Per lease container | Up to one per physical partition (leases are per range) |

Parallel queries finish faster but spend the same total RU in a shorter window, so they make 429s more likely.

### F.6 Partitioning for performance

| Goal | What to do |
|---|---|
| Spread writes | Choose a key with high cardinality and even traffic (`/customerId`, `/deviceId`). Avoid `/status`, `/country`, `/date`. |
| Keep reads single-partition | The key should appear in the `WHERE` of your most frequent queries. |
| Stay under 20 GB per logical partition | Model growth per key value; for big tenants, use **hierarchical partition keys** (`/tenantId`, `/userId`, `/sessionId`, up to 3 levels) or a synthetic key (`customerId-yyyyMM`). |
| Avoid hot partitions | One physical partition serves at most 10,000 RU/s. A key that takes > 10,000 RU/s on its own will throttle no matter how much RU/s you buy. |
| Write-heavy append data | Synthetic suffix (`deviceId-#{random 0..N}`) to spread writes; read with N parallel point queries. |

Hierarchical key example (FoodRun multi-tenant ordering for restaurant chains):

```bash
az cosmosdb sql container create -g rg-foodrun-data -a foodrun-cosmos-prod -d foodrun -n chainOrders \
  --partition-key-path "/chainId" "/storeId" "/orderDay" --partition-key-kind MultiHash --partition-key-version 2 \
  --throughput 4000
```

> ⚠️ Danger: the partition key **cannot be changed** after a container is created. Changing it means a new container plus a copy (container copy job, change feed, or Data Factory). Prototype the key against real traffic before launch.

### F.7 Point reads, `_etag` and optimistic concurrency

Cosmos DB has no locks. Use the item's `_etag` to detect a concurrent update:

```csharp
var resp = await container.ReadItemAsync<Order>("o-1001", new PartitionKey("c-42"));
var order = resp.Resource; order.Status = "delivered";
try {
    await container.ReplaceItemAsync(order, order.Id, new PartitionKey("c-42"),
        new ItemRequestOptions { IfMatchEtag = resp.ETag });
} catch (CosmosException ex) when (ex.StatusCode == HttpStatusCode.PreconditionFailed) {
    // 412: someone else changed it; re-read and retry the business rule
}
```

- **Partial update (Patch)** sends only changed fields (`PatchItemAsync` with `PatchOperation.Set("/status","delivered")`). RU is similar to a replace but saves network and avoids read-modify-write races; can be conditional with a filter predicate.
- **Transactional batch**: up to 100 operations in one logical partition, all-or-nothing.
- **Stored procedures**: transactional within one logical partition, but run with a 5-second budget and are harder to version. Prefer transactional batch.

### F.8 Bulk and write-path tuning

| Lever | How | Effect |
|---|---|---|
| Turn off response bodies on writes | .NET `EnableContentResponseOnWrite = false`; Java `contentResponseOnWriteEnabled(false)` | Less network and CPU; RU unchanged |
| Bulk mode | .NET `AllowBulkExecution = true` then fire many `CreateItemAsync` tasks; Java `executeBulkOperations`; Python ⚠️ VERIFY bulk support | Groups operations per partition into fewer requests; uses RU much more efficiently |
| Trim indexing | Section F.2 | Write RU falls roughly with the number of indexed paths |
| Smaller items | Shorter property names are *not* worth it; dropping unused fields and large blobs is | RU scales with item size (store blobs in Azure Blob Storage, keep a URL) |
| Upsert vs create | Use `Create` when you know it is new; `Upsert` does a lookup | Small RU saving |
| Spread load | Even partition keys; add jitter to batch jobs | Fewer 429s |
| Throughput bucket / priority for bulk jobs | Section H.6 | Bulk loads stop starving user traffic |
| Spark connector | `spark.cosmos.write.strategy` = `ItemOverwrite`, bulk enabled | Big loads from Databricks / Fabric Spark |

```csharp
var client = new CosmosClient(endpoint, cred, new CosmosClientOptions { AllowBulkExecution = true, EnableContentResponseOnWrite = false });
var c = client.GetContainer("foodrun", "orders");
var tasks = orders.Select(o => c.CreateItemAsync(o, new PartitionKey(o.CustomerId)));
await Task.WhenAll(tasks);   // the SDK groups these per partition
```

> ⚠️ Danger: bulk mode makes the client push as fast as RU allows. Without a throughput bucket, a low-priority setting, or a dedicated container, a backfill can throttle your production API for its whole duration.

### F.9 Consistency and latency

| Level | Read RU vs Session | Read latency | When |
|---|---|---|---|
| Strong | About 2× ⚠️ VERIFY (reads two replicas) | Higher; multi-region adds WAN latency on writes | Rarely; financial invariants inside one region |
| Bounded staleness | About 2× ⚠️ VERIFY | Like Strong for reads | Global apps needing a staleness bound |
| Session (default) | 1× | Low | Almost every app (read-your-writes per session) |
| Consistent prefix | 1× | Low | Ordered feeds |
| Eventual | 1× | Lowest | Counters, likes, analytics; required for integrated cache together with Session |

You can **relax** consistency per request (for example Eventual reads in a Session account), but not strengthen it beyond the account default.

### F.10 Change feed efficiency

- Use the **change feed processor** (or Azure Functions trigger) with a separate **lease container**; keep the lease container small (400 RU/s manual or serverless/shared).
- Raise `MaxItemCount` and lower poll frequency for throughput-bound consumers; lower poll interval for latency-bound ones.
- Use **all versions and deletes mode** (requires continuous backup) only when you need deletes and intermediate versions; ⚠️ VERIFY GA status.
- Each processor reading the feed consumes RU on the monitored container (reads are charged).

**Official docs:** [Query performance tips](https://learn.microsoft.com/azure/cosmos-db/nosql/query-metrics-performance) · [Indexing policies](https://learn.microsoft.com/azure/cosmos-db/index-policy) · [Index metrics](https://learn.microsoft.com/azure/cosmos-db/nosql/index-metrics) · [Partitioning](https://learn.microsoft.com/azure/cosmos-db/partitioning-overview) · [Hierarchical partition keys](https://learn.microsoft.com/azure/cosmos-db/hierarchical-partition-keys) · [Bulk executor](https://learn.microsoft.com/azure/cosmos-db/nosql/tutorial-dotnet-bulk-import) · [Diagnostic logs](https://learn.microsoft.com/azure/cosmos-db/monitor-resource-logs) · [Optimistic concurrency](https://learn.microsoft.com/azure/cosmos-db/nosql/database-transactions-optimistic-concurrency)

---

## G. Scalability & High Availability

### G.1 Scaling throughput

| Method | How | Speed | Label |
|---|---|---|---|
| Manual change | `az cosmosdb sql container throughput update --throughput N` | Instant up to the current partitions' capacity; async if new partitions are needed | Native |
| Autoscale | Set max RU/s (Tmax); scales between 0.1×Tmax and Tmax per second | Instant within the range | Native |
| Migrate manual ↔ autoscale | `az cosmosdb sql container throughput migrate -t autoscale` | Minutes | Native |
| Serverless | Pay per RU; no provisioning | — | Native |
| Throughput redistribution across partitions | Move RU/s to hot physical partitions | ⚠️ VERIFY GA status | Native |

Scaling **up beyond** the current physical partitions' capacity (each partition serves up to 10,000 RU/s) triggers a **split**. The SDK and service hide this, but it is asynchronous and can take time (Microsoft: typically 4–6 hours ⚠️ VERIFY).

```bash
# Instant if within current partition capacity
az cosmosdb sql container throughput update -g rg-foodrun-data -a foodrun-cosmos-prod -d foodrun -n orders --throughput 12000
# Check if an async scale-up is in progress
az cosmosdb sql container throughput show -g rg-foodrun-data -a foodrun-cosmos-prod -d foodrun -n orders \
  --query "resource.offerReplacePending"
```

### G.2 Partition split and merge

| Event | Trigger | Effect | Undo |
|---|---|---|---|
| Split (automatic) | Physical partition > 50 GB ⚠️ VERIFY, or RU/s raised beyond partitions × 10,000 | More partitions; RU/s spread across more partitions | Merge |
| Merge (on request) | You run merge after lowering RU/s or deleting data | Fewer partitions; each gets a bigger RU/s share; fewer cross-partition hops | — |

**Why merge matters:** if you once scaled to 100,000 RU/s you have at least 10 physical partitions. Lowering to 10,000 RU/s leaves each partition with only 1,000 RU/s, so hot keys throttle sooner and cross-partition queries cost more. Merging back fixes that.

```bash
# Preview of what merge would do (NoSQL API)
az cosmosdb sql container merge -g rg-foodrun-data -a foodrun-cosmos-prod -d foodrun -n orders
# Requires the account capability EnableMergePartitions / preview flag ⚠️ VERIFY current status and flag
```

> ⚠️ Danger: during merge, the container's throughput cannot be changed and some features are limited ⚠️ VERIFY list. Run in a quiet period and check the docs for unsupported scenarios (for example accounts with certain SDK versions or features).

### G.3 Regions and availability zones

| Option | What you get | Cost impact | Label |
|---|---|---|---|
| Single region, no AZ | Baseline SLA | 1× | Native |
| Single region + availability zones | Replicas spread over zones; higher SLA | Extra charge on provisioned throughput ⚠️ VERIFY current zone-redundancy multiplier | Native |
| Multi-region reads (single write region) | Local reads everywhere; region failover | RU/s and storage × regions | Native |
| Multi-region writes | Write in every region; highest SLA | RU/s × regions (multi-write RU price differs ⚠️ VERIFY) | Native |

```bash
az cosmosdb update -g rg-foodrun-data -n foodrun-cosmos-prod \
  --locations regionName=eastus2 failoverPriority=0 isZoneRedundant=true \
  --locations regionName=centralus failoverPriority=1 isZoneRedundant=true
```

> ⚠️ Danger: zone redundancy for an **existing** region cannot simply be toggled in place in many cases ⚠️ VERIFY; you may need to add a new region with AZ on, fail over, and remove the old one. Plan AZ at account creation.

### G.4 Multi-region writes

| Topic | Detail |
|---|---|
| Enable | `az cosmosdb update -n foodrun-cosmos-prod -g rg-foodrun-data --enable-multiple-write-locations true` |
| Conflicts | Default policy **Last Writer Wins** on `_ts` (or a custom numeric path). Custom: stored procedure resolver or manual conflict feed. |
| Consistency | Strong is not available with multi-region writes. |
| Client | Set `ApplicationPreferredRegions` (or `ApplicationRegion`) to the nearest region; the SDK writes locally. |
| When | Global write latency matters, or you want write availability through a region outage. |
| When not | You need strict ordering of writes to the same item from different regions. |

> ⚠️ Danger: with LWW, two regions updating the same item within the replication window means one update silently disappears. Partition users to a "home" region, or use patch on independent fields.

### G.5 Backups: periodic and continuous

| Aspect | Periodic | Continuous (PITR) |
|---|---|---|
| Default | Yes for older accounts ⚠️ VERIFY whether continuous 7-day is now the portal default | Opt-in (7-day or 30-day tier; 35-day mentioned in docs ⚠️ VERIFY) |
| Interval / granularity | Every 240 minutes by default ⚠️ VERIFY (configurable) | Any second in the window; changes backed up within 100 s |
| Retention | 8 hours default, 2 copies ⚠️ VERIFY (configurable) | 7 / 30 (35 ⚠️ VERIFY) days |
| Storage redundancy | Geo (default) / Zone / Local | LRS, or ZRS when AZ enabled |
| Cost | 2 copies free; extra copies charged ⚠️ VERIFY | 7-day tier free; 30-day tier charged per GB × regions (see the Azure Cosmos DB pricing page); restore charged per GB restored |
| Restore | Support ticket (Microsoft restores) | Self-service: new account, or deleted DB/container back into same account; same region |
| APIs | All | NoSQL, MongoDB, Gremlin, Table (not Cassandra) |
| Label | Native | Native |

```bash
# Switch from periodic to continuous (one-way)
az cosmosdb update -g rg-foodrun-data -n foodrun-cosmos-prod --backup-policy-type Continuous --continuous-tier Continuous30Days

# Find restorable timestamps
az cosmosdb restorable-database-account list --account-name foodrun-cosmos-prod

# Restore to a new account at a point in time
az cosmosdb restore -g rg-foodrun-data --account-name foodrun-cosmos-prod \
  --target-database-account-name foodrun-cosmos-restore \
  --restore-timestamp 2026-12-16T09:30:00Z --location eastus2 --disable-ttl True
```

> ⚠️ Danger: migrating to continuous backup is **one-way**. A restore does **not** bring back firewall/VNet/private endpoint settings, RBAC assignments, stored procedures, triggers or UDFs: script them. Use `--disable-ttl True` or TTL will delete the restored items you are trying to recover. The analytical store is not backed up.

### G.6 Disaster recovery

| Scenario | Protection | RPO | RTO |
|---|---|---|---|
| Accidental delete / bad deploy | Continuous backup PITR | Seconds (100 s backup lag) | Minutes to hours (size-dependent) |
| Zone failure | Availability zones | 0 | 0 (automatic) |
| Region outage, single write region, Session consistency | Multi-region + service-managed failover | Under 15 min per SLA ⚠️ VERIFY | Under 15 min ⚠️ VERIFY |
| Region outage, multi-region writes | Writes continue in other regions | Replication lag (seconds) | 0 |
| Region outage, Strong consistency, 2+ regions | Synchronous | 0 | Minutes |
| Account deleted | Continuous backup keeps restorable accounts for the retention window ⚠️ VERIFY | Retention window | Hours |

```bash
# Turn on service-managed failover (single write region accounts)
az cosmosdb update -g rg-foodrun-data -n foodrun-cosmos-prod --enable-automatic-failover true
# Practice a manual failover (limit: 10 failovers per hour)
az cosmosdb failover-priority-change -g rg-foodrun-data -n foodrun-cosmos-prod \
  --failover-policies centralus=0 eastus2=1
```

> ⚠️ Danger: a manual failover changes your write region. Apps that pinned writes to a region endpoint instead of the global endpoint will break. Always use the global endpoint plus preferred regions.

Also add a **resource lock** (`CanNotDelete`) on production accounts: `az lock create -n nodelete -t CanNotDelete -g rg-foodrun-data --resource foodrun-cosmos-prod --resource-type Microsoft.DocumentDB/databaseAccounts`.

**Official docs:** [Provision throughput](https://learn.microsoft.com/azure/cosmos-db/set-throughput) · [Partition merge](https://learn.microsoft.com/azure/cosmos-db/merge) · [High availability](https://learn.microsoft.com/azure/reliability/reliability-cosmos-db-nosql) · [Multi-region writes](https://learn.microsoft.com/azure/cosmos-db/multi-region-writes) · [Conflict resolution](https://learn.microsoft.com/azure/cosmos-db/conflict-resolution-policies) · [Continuous backup](https://learn.microsoft.com/azure/cosmos-db/continuous-backup-restore-introduction) · [Periodic backup](https://learn.microsoft.com/azure/cosmos-db/periodic-backup-restore-introduction)

---

## H. Resource Utilization & Cost Optimization

Your Cosmos DB bill has four main parts: **throughput** (provisioned RU/s per hour, autoscale peak per hour, or serverless RU consumed), **storage** (transactional GB, plus analytical store, plus backup copies), **extras** (dedicated gateway nodes, multi-region, zone redundancy, continuous 30-day backup) and **network** (cross-region replication and egress). Throughput is almost always the biggest part, so start there.

> All prices below are deliberately left out. Check the [pricing page](https://azure.microsoft.com/pricing/details/cosmos-db/) and the [pricing calculator](https://azure.microsoft.com/pricing/calculator/) for your region and currency.

### H.1 Measure first

| Resource | Signals | How to measure | Investigate when |
|---|---|---|---|
| Provisioned throughput | `ProvisionedThroughput`, `AutoscaleMaxThroughput` | Azure Monitor metrics, per container | Always know these numbers |
| Used throughput | `NormalizedRUConsumption` (0–100% of the busiest partition), `TotalRequestUnits` | Metrics, max per minute, split by PartitionKeyRangeId | Max < 30% for a week (over-provisioned) or frequently 100% (under / hot) |
| Throttling | `TotalRequests` with `StatusCode = 429` | Metrics split by StatusCode and OperationType | 429 rate > 1–5% of requests sustained |
| Storage | `DataUsage`, `IndexUsage`, `DocumentCount` | Metrics per container | Index > 50% of data size |
| Hot keys | `CDBPartitionKeyRUConsumption`, `CDBPartitionKeyStatistics` | Log Analytics | One key > 10–20% of RU or storage |
| Expensive queries | `CDBDataPlaneRequests`, `CDBQueryRuntimeStatistics` | Log Analytics | Single query > 100 RU frequently |
| Idle containers | `TotalRequests` ≈ 0 | Metrics over 30 days | Any provisioned container with no traffic |
| Cost | Cost Management by meter | Cost analysis, group by meter | Month-over-month growth > 20% |

### H.2 Over- and under-provisioned detection

| Finding | Threshold (starting point) | Action |
|---|---|---|
| Over-provisioned (manual) | Max `NormalizedRUConsumption` < 30% over 7 days, no 429s | Lower RU/s step by step (for example 20% per step), or move to autoscale |
| Over-provisioned (autoscale) | Billed RU/s sits at the 10% floor most hours | Lower Tmax; or consider serverless if traffic is tiny and single-region |
| Under-provisioned | `NormalizedRUConsumption` at 100% across **all** partitions, and 429s > 1–5% | Raise RU/s or Tmax |
| Hot partition (not under-provisioned) | 100% on **one** PartitionKeyRangeId while others are low | Fix the key, redistribute throughput, or isolate the hot tenant; buying RU/s won't help much |
| Wasted minimum | Container sits at 400 RU/s with near-zero traffic | Move to a shared-throughput database, or serverless |

### H.3 Right-sizing provisioned throughput

Steps:

1. **Estimate**: ops/sec × RU per op. Use real `RequestCharge` from tests, not guesses. Add about 20% headroom.
2. **Pick the mode** (A.7): steady → manual; spiky with peak/average > ~1.5–2 → autoscale; tiny, bursty, single-region → serverless.
3. **Respect minimums**: manual container minimum = MAX(400, storage GB × 1, highest ever ÷ 100) RU/s. Autoscale lowest Tmax = MAX(1,000, storage GB × 10, highest ever ÷ 10), rounded up to the nearest 1,000.
4. **Use shared database throughput** for many small containers: minimum 400 RU/s + 100 RU/s per container beyond 25 (max 25 containers per shared database).
5. **Review monthly** with the H.1 metrics.

```bash
# What is the lowest RU/s I can set right now?
az cosmosdb sql container throughput show -g rg-foodrun-data -a foodrun-cosmos-prod -d foodrun -n orders \
  --query "{current:resource.throughput, autoscaleMax:resource.autoscaleSettings.maxThroughput, minimum:resource.minimumThroughput}"
```

> ⚠️ Danger: the "highest ever ÷ 100" rule means a one-off scale-up to 1,000,000 RU/s locks the manual minimum at 10,000 RU/s until you merge partitions or recreate the container. Do not test "how high can we go" on production containers.

### H.4 Serverless and free tier

| Option | What it is | Limits | When |
|---|---|---|---|
| Serverless | Pay per RU consumed + storage; no idle cost | Single region only; 500 databases + containers per account; no shared throughput, no priority-based execution, no throughput buckets; per-container RU/s burst and storage caps ⚠️ VERIFY current values | Dev/test, prototypes, sporadic workloads with long idle gaps |
| Free tier | First 1,000 RU/s and 25 GB free, for the life of the account | One free-tier account per subscription; must opt in at creation | Learning, small apps; combine with shared database throughput so many containers fit in 1,000 RU/s |
| Azure free account credit | Separate trial credit | Time-limited | Experiments |

Serverless becomes more expensive than provisioned once traffic is steady. Rough rule: if your workload would keep a provisioned container more than about 10–20% busy around the clock, compare both in the calculator ⚠️ VERIFY breakeven for your region. Migration from serverless to provisioned is supported ⚠️ VERIFY GA status and direction.

```bash
az cosmosdb create -g rg-foodrun-dev -n foodrun-cosmos-dev --capabilities EnableServerless
az cosmosdb create -g rg-foodrun-dev -n foodrun-cosmos-learn --enable-free-tier true
```

### H.5 Autoscale limits and behaviour

| Rule | Value |
|---|---|
| Range | 0.1 × Tmax to Tmax |
| Billing | Per hour, at the highest RU/s the system scaled to in that hour, never below 0.1 × Tmax |
| Unit price | Autoscale RU/s are priced higher than manual RU/s for single-write-region accounts (1.5× ⚠️ VERIFY); same price for multi-region-write accounts ⚠️ VERIFY |
| Lowest Tmax | 1,000 RU/s (or storage GB × 10, or highest ever ÷ 10, whichever is higher) |
| Instant max change | Up to 100 × minimum; higher needs async scale |
| Scales by | Whole container, driven by the busiest partition |

**Break-even rule:** autoscale saves money when the container runs near its peak for only a minority of hours. If it runs above roughly 66% of peak most hours (with a 1.5× price), manual is cheaper ⚠️ VERIFY against current prices.

> ⚠️ Danger: one hot partition at 100% makes autoscale scale the **whole container** up. A single noisy tenant can push the hourly bill to Tmax. Look at per-partition consumption before raising Tmax.

Optional dynamic scaling (per-region, per-partition autoscale): Microsoft lets autoscale scale each region and partition independently on newer accounts ⚠️ VERIFY whether on by default for new accounts and how to enable on old ones.

### H.6 Workload isolation: burst, priority and throughput buckets

Three native features let you share a container between "important" and "background" work without over-buying RU/s.

| Feature | What it does | Config | Limits | Label |
|---|---|---|---|---|
| **Burst capacity** | Each physical partition banks unused RU/s: up to 300 seconds × its RU/s. It can spend the bank at up to 3,000 RU/s when traffic spikes | Account setting: `az cosmosdb update --enable-burst-capacity true` ⚠️ VERIFY flag name; portal → Features | Only partitions provisioned below 3,000 RU/s benefit; best effort, no guarantee; provisioned throughput only (not serverless); 15–20 minutes to take effect; NoSQL, Cassandra, Gremlin, MongoDB, Table | Native |
| **Priority-based execution** | When the container is throttling, Low-priority requests are throttled first so High-priority ones succeed | `az cosmosdb update --enable-priority-based-execution true`; optional `--default-priority-level low` (Azure CLI 2.81.0+); per request `PriorityLevel` | Not serverless; unpredictable on shared-throughput databases; limited effect on reads under Strong/Bounded; GA status ⚠️ VERIFY | Native |
| **Throughput buckets** | Cap a workload at a % of the container's throughput | Data Explorer → container → Scale & Settings → Throughput buckets; per request bucket id | Up to 5 buckets per container; a bucket caps, it does not reserve; not on shared throughput or serverless; status ⚠️ VERIFY | Native |

Minimum SDK versions:

| Feature | .NET | Java | JS | Python | Spark |
|---|---|---|---|---|---|
| Priority-based execution | 3.38.0 | 4.45.0 | 4.0.0 | 4.14.2 | 4.19.0 |
| Throughput buckets | 3.63.0 | 4.83.0 | 4.8.0 | 4.16.4 | ⚠️ VERIFY |

```csharp
// Background re-index job: low priority AND capped by bucket 2
var opts = new ItemRequestOptions { PriorityLevel = PriorityLevel.Low };
// Throughput bucket per request (.NET 3.63.0+)
var bucketed = new ItemRequestOptions { ThroughputBucket = 2 };
await container.UpsertItemAsync(doc, new PartitionKey(doc.CustomerId), bucketed);
```

```python
# Python 4.16.4+: throughput bucket; 4.14.2+: priority
container.upsert_item(body=doc, throughput_bucket=2)
container.read_item(item="o-1001", partition_key="c-42", priority="Low")
```

Notes:

- **Data Explorer** requests use **Low** priority and **throughput bucket 1**, so a portal query cannot starve production when these features are on. Keep bucket 1 for humans.
- Metrics such as `TotalRequestUnits` can be split by the `ThroughputBucket` dimension to see each workload's share.
- Requests that do not set a priority are **High** unless you change the account default.

| Choose | When |
|---|---|
| Burst capacity | Short spikes on small (< 3,000 RU/s per partition) containers; free to turn on |
| Priority-based execution | Mixed critical + background traffic; you accept that background work slows down under pressure |
| Throughput buckets | You want a hard cap on a known noisy workload (ETL, backfill, reporting) |
| Separate container | Workloads with different keys, indexing or retention |

### H.7 Query cost controls

| Control | How |
|---|---|
| Find expensive queries | KQL in J.4 (#5, #6) on `CDBQueryRuntimeStatistics` and `CDBDataPlaneRequests` |
| Read the charge | Log `RequestCharge` from every response in app telemetry; alert on p95 per operation |
| Stop scans | Composite indexes, rewrite predicates (F.1), add partition key |
| Limit pages | `MaxItemCount`, `TOP`, continuation tokens instead of large `OFFSET` |
| Cap the client | Throughput buckets for reporting jobs |
| Move analytics off | Fabric mirroring (E.5) |
| Review the change feed | Fewer, larger reads instead of tight polling |

### H.8 TTL, analytical store and storage cost

| Lever | How | Effect |
|---|---|---|
| Container TTL | `defaultTtl` in seconds (`-1` = on, no default expiry; `n` = expire after n seconds; absent = off) | Expired items are removed in the background using spare RU; storage and index shrink |
| Item TTL | `"ttl": 86400` on the item (needs container TTL on) | Per-item lifetimes (for example 30-day order tracking, 1-day carts) |
| Trim indexing | F.2 | `IndexUsage` drops; also cuts write RU |
| Move blobs out | Store images/receipts in Blob Storage | Large items cost RU on every read/write |
| Analytical store TTL | `analyticalStorageTtl` | Only for existing Synapse Link users; new work goes to Fabric mirroring |
| Archive | Change feed → Data Lake / Fabric, then TTL in Cosmos | Hot data stays small |

```bash
# FoodRun carts expire after 24 hours
az cosmosdb sql container update -g rg-foodrun-data -a foodrun-cosmos-prod -d foodrun -n carts --ttl 86400
```

> ⚠️ Danger: setting a default TTL on a container with old data starts deleting **everything older than the TTL** right away. Export first, and check `_ts` ranges before you turn it on. Restores from continuous backup should use `--disable-ttl True`.

### H.9 Reserved capacity and billing levers

| Lever | What it saves | Notes | Label |
|---|---|---|---|
| Reserved capacity (1 year or 3 years) | Discount on provisioned RU/s versus pay-as-you-go | Bought in 100 RU/s blocks per hour ⚠️ VERIFY unit; applies to manual and autoscale provisioned throughput across accounts in scope; not to serverless; discount % on the pricing page | Native (paid commitment) |
| Shared database throughput | Avoids a 400 RU/s minimum per small container | Up to 25 containers per shared DB | Native |
| Free tier | 1,000 RU/s + 25 GB free | One per subscription | Native |
| Dev/test with serverless or the emulator | No idle RU | Emulator is free (B.6–B.7) | Native |
| Delete idle containers | Each provisioned container bills its minimum | Check 30-day request counts | — |
| Turn off unused regions | Throughput and storage are billed per region | Keep at least the DR region you actually need | — |
| Azure savings plan | ⚠️ VERIFY whether Cosmos DB throughput is eligible | — | — |

Reservation sizing rule: reserve your **lowest steady** provisioned RU/s (the floor across a month), not your peak. Use the reservation recommendations in Cost Management (Advisor) as a starting point.

### H.10 Regions, egress and network cost

| Cost | Where it comes from | Lever |
|---|---|---|
| Per-region throughput and storage | Each added region bills its full RU/s and storage | Add read regions only where users are |
| Geo-replication data transfer | Writes replicated between regions are billed as inter-region data transfer ⚠️ VERIFY current rates | Fewer write-heavy containers in multi-region; TTL to shrink churn |
| Client egress | Apps in another region read across the WAN (latency and egress) | Co-locate apps with a Cosmos region; set preferred regions |
| Private endpoints | Per-hour and per-GB processing | Share endpoints per VNet; still usually worth it for security |
| Dedicated gateway | Per-node hours | Size to cache working set; scale down outside peak if possible |

```bash
# Which regions do we pay for?
az cosmosdb show -g rg-foodrun-data -n foodrun-cosmos-prod --query "locations[].{region:locationName, priority:failoverPriority, az:isZoneRedundant}" -o table
```

### H.11 Waste Hunt checklist

- [ ] **Idle provisioned containers** (no requests in 30 days).
  ```kusto
  AzureMetrics
  | where ResourceProvider == "MICROSOFT.DOCUMENTDB" and MetricName == "TotalRequests" and TimeGenerated > ago(30d)
  | summarize requests = sum(Total) by Resource
  | where requests == 0
  ```
- [ ] **Over-provisioned containers** (max normalized RU under 30% for 7 days).
  ```bash
  az monitor metrics list --resource $(az cosmosdb show -g rg-foodrun-data -n foodrun-cosmos-prod --query id -o tsv) \
    --metric NormalizedRUConsumption --aggregation Maximum --interval PT1H --offset 7d \
    --filter "CollectionName eq '*'" -o table
  ```
- [ ] **Autoscale containers stuck at the 10% floor** (Tmax too high).
  ```bash
  az monitor metrics list --resource <account-id> --metric AutoscaledRU --aggregation Maximum --interval PT1H --offset 7d -o table   # ⚠️ VERIFY metric name
  ```
- [ ] **Containers using the default "index everything" policy.**
  ```bash
  az cosmosdb sql container show -g rg-foodrun-data -a foodrun-cosmos-prod -d foodrun -n orders --query "resource.indexingPolicy.includedPaths"
  ```
- [ ] **Index size larger than half of data size.**
  ```bash
  az monitor metrics list --resource <account-id> --metric IndexUsage DataUsage --aggregation Maximum --interval P1D -o table
  ```
- [ ] **Queries that could be point reads** (`WHERE c.id = @id`).
  ```kusto
  CDBQueryRuntimeStatistics | where TimeGenerated > ago(1d) | where QueryText has "c.id =" | summarize count() by QueryText | top 20 by count_
  ```
- [ ] **Cross-partition queries on hot paths.**
  ```kusto
  CDBDataPlaneRequests | where TimeGenerated > ago(1d) and OperationName == "Query"
  | summarize ru = sum(RequestCharge), calls = count() by CollectionName, PartitionKeyRangeId | top 20 by ru
  ```
- [ ] **Containers with growing data but no TTL.**
  ```bash
  az cosmosdb sql container list -g rg-foodrun-data -a foodrun-cosmos-prod -d foodrun --query "[].{name:name, ttl:resource.defaultTtl}" -o table
  ```
- [ ] **Read regions with no readers.**
  ```bash
  az monitor metrics list --resource <account-id> --metric TotalRequests --aggregation Total --interval P1D --offset 30d --filter "Region eq '*'" -o table
  ```
- [ ] **Partitions left over after a past scale-up** (merge candidates).
  ```bash
  az monitor metrics list --resource <account-id> --metric PhysicalPartitionCount --aggregation Maximum --interval P1D -o table   # ⚠️ VERIFY metric name
  ```
- [ ] **Continuous 30-day backup on non-production accounts.**
  ```bash
  az cosmosdb list --query "[].{name:name, backup:backupPolicy.type, tier:backupPolicy.continuousModeProperties.tier}" -o table
  ```
- [ ] **Dedicated gateway with low cache hit rate** (below 0.5).
  ```bash
  az monitor metrics list --resource <account-id> --metric IntegratedCacheItemHitRate IntegratedCacheQueryHitRate --aggregation Average --interval PT1H -o table
  ```
- [ ] **Diagnostic logs at full volume forever.**
  ```bash
  az monitor diagnostic-settings list --resource <account-id> -o table
  az monitor log-analytics workspace table show -g rg-foodrun-ops --workspace-name law-foodrun -n CDBDataPlaneRequests --query retentionInDays
  ```
- [ ] **Steady RU/s not covered by reserved capacity.**
  ```bash
  az consumption reservation summary list --grain monthly --reservation-order-id <order-id>   # or Cost Management > Reservations > Recommendations
  ```

**Official docs:** [Optimize provisioned throughput cost](https://learn.microsoft.com/azure/cosmos-db/optimize-cost-throughput) · [Optimize storage cost](https://learn.microsoft.com/azure/cosmos-db/optimize-cost-storage) · [Autoscale](https://learn.microsoft.com/azure/cosmos-db/provision-throughput-autoscale) · [Serverless](https://learn.microsoft.com/azure/cosmos-db/serverless) · [Free tier](https://learn.microsoft.com/azure/cosmos-db/free-tier) · [Burst capacity](https://learn.microsoft.com/azure/cosmos-db/burst-capacity) · [Priority-based execution](https://learn.microsoft.com/azure/cosmos-db/priority-based-execution) · [Throughput buckets](https://learn.microsoft.com/azure/cosmos-db/throughput-buckets) · [Reserved capacity](https://learn.microsoft.com/azure/cosmos-db/reserved-capacity) · [TTL](https://learn.microsoft.com/azure/cosmos-db/nosql/time-to-live)

---

## I. Security & Access Management

Cosmos DB has two separate "planes", and each one has its own access model. Keep them apart in your head:

- **Control plane**: managing the account, databases, containers, throughput, keys and backups. This goes through Azure Resource Manager (ARM) and uses **Azure RBAC**.
- **Data plane**: reading and writing items, running queries and reading the change feed. This goes to the Cosmos DB endpoint and uses either **account keys** or **Cosmos DB data-plane RBAC** with Microsoft Entra ID.

A person with "Owner" on the subscription can manage the account but **cannot read items** through Entra ID unless they also hold a data-plane role. Beginners get this wrong all the time.

### I.1 Authentication methods

| Method | Plane | What it is | Label | Recommendation |
|---|---|---|---|---|
| Microsoft Entra ID (managed identity, service principal, user) | Data and control | OAuth tokens from Entra. Apps use `DefaultAzureCredential` or `ManagedIdentityCredential` | Managed-service only | **Default choice for every app** |
| Primary / secondary account keys (read-write) | Data | One shared secret that gives full data access to the whole account | Native | Turn off with `disableLocalAuth` once apps use Entra |
| Primary / secondary read-only keys | Data | Same as above, but read only | Native | Turned off together with the read-write keys |
| Resource tokens (NoSQL API) | Data | Short-lived tokens built from "permission" objects. A middle-tier service hands them to end-user clients | Native | Legacy pattern. Prefer a middle tier with Entra |
| Connection strings | Data | Endpoint + key in one string | Native | Only for local dev and the emulator |
| Native MongoDB users (vCore) / MongoDB RBAC (RU, preview ⚠️ VERIFY) | Data | Username and password or Entra on the MongoDB wire protocol | Native | Use Entra where the API supports it ⚠️ VERIFY (Entra support per API) |
| Cassandra / Gremlin / Table APIs | Data | Mostly key-based. Entra RBAC support varies by API ⚠️ VERIFY | Native | Store keys in Key Vault, rotate them |

Steps to move FoodRun off keys:

```bash
# 1. Give the app's managed identity the built-in Data Contributor role (data plane)
PRINCIPAL_ID=$(az identity show -g rg-foodrun-data -n id-foodrun-api --query principalId -o tsv)

az cosmosdb sql role assignment create \
  --account-name foodrun-cosmos-prod --resource-group rg-foodrun-data \
  --scope "/" \
  --principal-id "$PRINCIPAL_ID" \
  --role-definition-id 00000000-0000-0000-0000-000000000002   # Cosmos DB Built-in Data Contributor

# 2. Deploy the app using DefaultAzureCredential instead of the key.
# 3. Watch CDBDataPlaneRequests for any request still signed with a key (see J.4 #12).
# 4. When no key traffic remains, turn local auth off:
az resource update -g rg-foodrun-data -n foodrun-cosmos-prod \
  --resource-type "Microsoft.DocumentDB/databaseAccounts" \
  --set properties.disableLocalAuth=true
```

> ⚠️ Danger: Setting `disableLocalAuth = true` breaks every client that still uses a key or connection string, at once. That includes old Azure Functions triggers, Data Factory linked services, the portal Data Explorer in key mode and scripts. Find the key users in the logs first, then flip the flag.

**Official docs:** [Data-plane RBAC (NoSQL)](https://learn.microsoft.com/azure/cosmos-db/how-to-setup-rbac) · [Secure access to data](https://learn.microsoft.com/azure/cosmos-db/secure-access-to-data) · [Resource tokens](https://learn.microsoft.com/azure/cosmos-db/secure-access-to-data#resource-tokens)

### I.2 Authorization (RBAC)

**Data-plane built-in roles (API for NoSQL).** These are assigned with `az cosmosdb sql role assignment create`, not with `az role assignment create`.

| Role | Role definition ID | Allows | Use for |
|---|---|---|---|
| Cosmos DB Built-in Data Reader | `00000000-0000-0000-0000-000000000001` | Read metadata, point reads, queries, change feed | Reporting jobs, read-only APIs, analysts |
| Cosmos DB Built-in Data Contributor | `00000000-0000-0000-0000-000000000002` | All of the above plus create, replace, upsert, patch and delete items | Application identities |

**Scope.** A data-plane assignment can be scoped to the whole account (`/`), one database (`/dbs/foodrun`) or one container (`/dbs/foodrun/colls/orders`). Scope it as tightly as the app allows.

**Custom data-plane roles.** You can define your own role with a list of data actions, for example read-only on items but no query. Example:

```bash
cat > ro-orders.json <<'JSON'
{
  "RoleName": "FoodRun Orders Point Reader",
  "Type": "CustomRole",
  "AssignableScopes": ["/dbs/foodrun/colls/orders"],
  "Permissions": [{
    "DataActions": [
      "Microsoft.DocumentDB/databaseAccounts/readMetadata",
      "Microsoft.DocumentDB/databaseAccounts/sqlDatabases/containers/items/read"
    ]
  }]
}
JSON
az cosmosdb sql role definition create -a foodrun-cosmos-prod -g rg-foodrun-data -b @ro-orders.json
```

**Control-plane built-in Azure roles** (assigned with `az role assignment create`):

| Azure role | Allows | Typical holder |
|---|---|---|
| Cosmos DB Account Reader Role | Read account properties and metrics | Monitoring tools, support staff |
| Cosmos DB Operator | Manage accounts, databases, containers and throughput, but **not** read keys or data | Platform / DBA team |
| DocumentDB Account Contributor | Full account management, including reading keys | Break-glass and IaC pipelines only |
| CosmosBackupOperator | Submit a restore request for periodic backup | Backup operators |
| CosmosRestoreOperator | Perform a continuous-backup restore | Backup operators |

> ⚠️ Danger: "DocumentDB Account Contributor" can list keys. When `disableLocalAuth` is false, listing a key means full data access. Treat this role as a data-access role, not just a management role.

**Stop key-based metadata writes.** Set `disableKeyBasedMetadataWriteAccess = true`. Then nobody can create or delete databases and containers, or change throughput, with an SDK and a key. All such changes must go through ARM, where Azure RBAC and the Activity Log apply.

```bash
az cosmosdb update -g rg-foodrun-data -n foodrun-cosmos-prod --disable-key-based-metadata-write-access true
```

That flag also breaks app code that calls `CreateContainerIfNotExistsAsync` at startup. Move container creation into Bicep or Terraform first.

**No row-level security.** Cosmos DB has no RLS. Isolate tenants by giving each tenant its own container or account, or by enforcing the partition key in a middle tier (see I.8).

**Official docs:** [Built-in data-plane roles](https://learn.microsoft.com/azure/cosmos-db/how-to-setup-rbac#built-in-role-definitions) · [Control-plane roles](https://learn.microsoft.com/azure/cosmos-db/role-based-access-control) · [Prevent changes from SDKs](https://learn.microsoft.com/azure/cosmos-db/role-based-access-control#prevent-sdk-changes)

### I.3 Encryption in transit (TLS)

| Setting | Default (version) | Starting point | Label |
|---|---|---|---|
| TLS on every connection | Always on. Plain-text connections are not accepted | — | Managed-service only |
| `minimalTlsVersion` | `Tls12` for accounts created after the TLS 1.0/1.1 retirement ⚠️ VERIFY (older accounts may still say `Tls`) | `Tls12` | Managed-service only |
| TLS 1.3 | Supported ⚠️ VERIFY (per API and per region) | Allow it; let clients negotiate | Managed-service only |

```bash
az cosmosdb show -g rg-foodrun-data -n foodrun-cosmos-prod --query minimalTlsVersion -o tsv
az cosmosdb update -g rg-foodrun-data -n foodrun-cosmos-prod --minimal-tls-version Tls12
```

Clients must trust the public Microsoft certificate chain. Corporate proxies that inspect TLS break direct mode for the SDKs. Exclude `*.documents.azure.com` from inspection, or use private endpoints.

**Official docs:** [Self-serve minimum TLS version](https://learn.microsoft.com/azure/cosmos-db/self-serve-minimum-tls-enforcement)

### I.4 Encryption at rest

| Option | Default | Label | Notes |
|---|---|---|---|
| Service-managed keys | On for all data, indexes, backups and attachments. Cannot be turned off | Managed-service only | No action needed |
| Customer-managed keys (CMK) in Azure Key Vault or Managed HSM | Off | Managed-service only | A second encryption layer with your key. The vault needs soft delete and purge protection. Uses a managed identity through `defaultIdentity` |
| Always Encrypted (client-side encryption) | Off | Native | .NET and Java SDK encryption packages encrypt chosen properties in the client before sending. Cosmos DB never sees plain text. Encrypted properties have limited query support |

```bash
# CMK on an existing account (supported for existing accounts ⚠️ VERIFY current status and limits)
az cosmosdb update -g rg-foodrun-data -n foodrun-cosmos-prod \
  --key-uri "https://kv-foodrun.vault.azure.net/keys/cosmos-cmk"
```

Points to know:

- CMK adds some RU charge to operations ⚠️ VERIFY (the docs mention extra RU consumption, with no fixed figure). Load test after you enable it.
- If the key is deleted, disabled, or the identity loses access, the account becomes unreadable within a short time ⚠️ VERIFY (exact window). Put an alert on Key Vault access failures.
- Analytical store and continuous backup work with CMK, but you must set them up in a specific order with a specific identity. Check the docs before you combine them ⚠️ VERIFY.

> ⚠️ Danger: Purging the CMK key or removing the identity's Key Vault access makes the data unrecoverable for you. Lock the Key Vault with a resource lock and keep purge protection on.

**Official docs:** [Encryption at rest](https://learn.microsoft.com/azure/cosmos-db/database-encryption-at-rest) · [Customer-managed keys](https://learn.microsoft.com/azure/cosmos-db/how-to-setup-cmk) · [Always Encrypted](https://learn.microsoft.com/azure/cosmos-db/how-to-always-encrypted)

### I.5 Secret management

- **Best:** no secrets at all. Use managed identity, Entra RBAC and `disableLocalAuth = true`.
- **If you must use keys:** store them in Azure Key Vault, and give apps a Key Vault reference (App Service, Functions, Container Apps) rather than an environment variable typed into the portal.
- **Rotate keys with the two-key pattern:**
  1. Move apps to the secondary key.
  2. Regenerate the primary key.
  3. Move apps back to the primary key.
  4. Regenerate the secondary key.

```bash
az cosmosdb keys regenerate -g rg-foodrun-data -n foodrun-cosmos-prod --key-kind primary
az cosmosdb keys list -g rg-foodrun-data -n foodrun-cosmos-prod --type keys --query primaryMasterKey -o tsv  # only when you must
```

- Azure Policy has built-in definitions such as "Cosmos DB database accounts should have local authentication methods disabled" ⚠️ VERIFY (exact policy name). Assign it in audit mode first.

> ⚠️ Danger: `az cosmosdb keys regenerate` takes effect at once. Any app still using the old key fails until it reloads the secret.

**Official docs:** [Key rotation](https://learn.microsoft.com/azure/cosmos-db/database-security#key-rotation-and-regeneration) · [Azure Policy for Cosmos DB](https://learn.microsoft.com/azure/cosmos-db/policy-reference)

### I.6 Network restrictions

| Control | What it does | Label | Notes |
|---|---|---|---|
| IP firewall (`ipRules`) | Allows only listed public IPs or CIDR ranges | Managed-service only | Add the Azure portal IPs if people use Data Explorer |
| "Accept connections from within public Azure datacenters" | Allows any Azure IP (`0.0.0.0` rule) | Managed-service only | Wide open to every Azure tenant. Avoid it in production |
| VNet service endpoints | Allow named subnets | Managed-service only | Traffic stays on the Azure backbone, but the endpoint is still public |
| Private endpoints (Private Link) | A private IP for the account in your VNet | Managed-service only | Needs one sub-resource per API (`Sql`, `MongoDB`, `Cassandra`, `Gremlin`, `Table`, plus `Analytical`) and a private DNS zone (`privatelink.documents.azure.com` for NoSQL) |
| `publicNetworkAccess = Disabled` | Shuts the public endpoint | Managed-service only | Use with private endpoints. Portal Data Explorer then needs network access too |
| Network security perimeter | Groups PaaS resources behind one perimeter | Managed-service only | Preview for Cosmos DB ⚠️ VERIFY |

```bash
# Private endpoint for the NoSQL API
az network private-endpoint create -g rg-foodrun-data -n pe-foodrun-cosmos \
  --vnet-name vnet-foodrun --subnet snet-data \
  --private-connection-resource-id $(az cosmosdb show -g rg-foodrun-data -n foodrun-cosmos-prod --query id -o tsv) \
  --group-id Sql --connection-name foodrun-cosmos-pe

# Then close the public door
az cosmosdb update -g rg-foodrun-data -n foodrun-cosmos-prod --public-network-access Disabled
```

Multi-region accounts need the private endpoint to resolve **every regional endpoint**. One private endpoint creates DNS records for all regions of the account. Check that the private DNS zone holds them all, or failover breaks name resolution.

> ⚠️ Danger: Setting `publicNetworkAccess = Disabled` before the private endpoint and DNS work cuts off every app at once. Test name resolution from the app subnet (`nslookup foodrun-cosmos-prod.documents.azure.com` must return a private IP) first.

**Official docs:** [IP firewall](https://learn.microsoft.com/azure/cosmos-db/how-to-configure-firewall) · [VNet service endpoints](https://learn.microsoft.com/azure/cosmos-db/how-to-configure-vnet-service-endpoint) · [Private endpoints](https://learn.microsoft.com/azure/cosmos-db/how-to-configure-private-endpoints)

### I.7 Audit logging

Cosmos DB has no separate "audit log" product. You build an audit trail from these sources:

| Source | Records | Label | How to enable |
|---|---|---|---|
| Azure Activity Log | ARM operations: account changes, key listing and regeneration, failovers, role assignments | Managed-service only | On by default. Kept for 90 days. Export it to Log Analytics to keep it longer |
| `ControlPlaneRequests` diagnostic category (`CDBControlPlaneRequests`) | Control-plane calls made against the account, including those made with keys | Managed-service only | Diagnostic setting |
| `DataPlaneRequests` (`CDBDataPlaneRequests`) | Every data request, with the auth type and the Entra principal ID when Entra was used ⚠️ VERIFY (column names `AadPrincipalId`, `AuthTokenType`, `KeyType`) | Managed-service only | Diagnostic setting. This costs Log Analytics ingestion: sample or filter in busy accounts |
| `QueryRuntimeStatistics` (`CDBQueryRuntimeStatistics`) | Query text. Values are hidden unless you turn on full-text query logging | Managed-service only | Diagnostic setting + `enableFullTextQuery` (see J.1) |
| Microsoft Defender for Azure Cosmos DB | Alerts for possible SQL injection, unusual access locations, data extraction and key misuse | Managed-service only (paid, billed per RU/s ⚠️ VERIFY current pricing model) | Defender for Cloud plan, NoSQL API only ⚠️ VERIFY |

> ⚠️ Danger: Full-text query logging writes the literal values from queries into Log Analytics. If queries contain emails, phone numbers or other personal data, those values end up in the logs. Use parameterised queries and limit who can read the workspace.

**Official docs:** [Audit control-plane operations](https://learn.microsoft.com/azure/cosmos-db/audit-control-plane-logs) · [Monitor with resource logs](https://learn.microsoft.com/azure/cosmos-db/monitor-resource-logs) · [Defender for Azure Cosmos DB](https://learn.microsoft.com/azure/defender-for-cloud/concept-defender-for-cosmos)

### I.8 Data masking, row-level and column-level security

| Need | Cosmos DB answer | Label |
|---|---|---|
| Row-level security | Not available. Use one container per tenant, a middle tier that forces the partition key, or legacy resource tokens scoped to a partition key | — |
| Column-level security | Not available on the server. Use Always Encrypted for sensitive properties (only clients with key access can decrypt) | Native |
| Dynamic data masking | Announced for API for NoSQL as a preview feature ⚠️ VERIFY (status, scope and how to enable) | Managed-service only |
| Restrict the query surface | Custom data-plane roles: for example point reads only, no `executeQuery` | Native |
| PII out of logs | Parameterised queries. Keep full-text query logging off | Native |

For FoodRun, the `customers` container holds phone numbers and addresses. Encrypt `phone` and `address` with Always Encrypted. Give the analytics identity read access only to a Fabric mirror that leaves those fields out.

**Official docs:** [Always Encrypted](https://learn.microsoft.com/azure/cosmos-db/how-to-always-encrypted) · [Multitenancy patterns](https://learn.microsoft.com/azure/cosmos-db/nosql/multi-tenancy-vector-search) ⚠️ VERIFY (best multitenancy page URL)

### I.9 Backup encryption

- Backups are encrypted at rest with Microsoft-managed keys. When the account uses CMK, backups are encrypted with the CMK as well.
- Periodic backups live in storage that Microsoft manages. You choose geo-, zone- or locally-redundant backup storage. Pick zone or local storage when data residency rules forbid copies in the paired region.
- A continuous-backup restore of a CMK account needs a managed identity with Key Vault access on the **target** account. Set it in the restore command ⚠️ VERIFY (exact parameter).

```bash
az cosmosdb show -g rg-foodrun-data -n foodrun-cosmos-prod --query "{backup:backupPolicy, keyUri:keyVaultKeyUri}"
```

**Official docs:** [Periodic backup storage redundancy](https://learn.microsoft.com/azure/cosmos-db/periodic-backup-storage-redundancy) · [CMK with continuous backup](https://learn.microsoft.com/azure/cosmos-db/how-to-setup-cmk#customer-managed-keys-and-continuous-backup)

---

## J. Monitoring & Observability

### J.1 Built-in sources

| Source | What you get | Label | Cost |
|---|---|---|---|
| Azure Monitor platform metrics | RU use, requests by status code, storage, latency, availability, replication latency. 1-minute grain, kept for 93 days | Managed-service only | Free |
| Cosmos DB Insights (Azure Monitor workbook) | Ready-made dashboards built from the metrics | Managed-service only | Free |
| Diagnostic settings → Log Analytics (resource-specific tables) | Per-request logs: `CDBDataPlaneRequests`, `CDBQueryRuntimeStatistics`, `CDBPartitionKeyStatistics`, `CDBPartitionKeyRUConsumption`, `CDBControlPlaneRequests`, plus API tables such as `CDBMongoRequests` and `CDBCassandraRequests` | Managed-service only | Log Analytics ingestion and retention |
| Data Explorer "Query Stats" tab | RU charge, index hit and per-stage timing for one query | Native | Free |
| SDK diagnostics | `CosmosDiagnostics` (.NET `response.Diagnostics`, Java `getDiagnostics()`, Python `response_hook`) with regions contacted, retries and timings | Native | Client CPU and log volume |
| SDK distributed tracing (OpenTelemetry) | Spans per operation. .NET: `CosmosClientTelemetryOptions` (on by default in newer versions ⚠️ VERIFY); Java: built-in tracer | Native | Exporter cost |
| Index metrics | `PopulateIndexMetrics = true` on a query returns used and suggested indexes | Native | A few extra bytes per response |

**Use resource-specific tables, not `AzureDiagnostics`.** Choose "Resource specific" in the diagnostic setting. The old `AzureDiagnostics` table mixes all resources and costs more to query.

```bash
WS=$(az monitor log-analytics workspace show -g rg-foodrun-ops -n law-foodrun --query id -o tsv)
az monitor diagnostic-settings create -n cosmos-to-law \
  --resource $(az cosmosdb show -g rg-foodrun-data -n foodrun-cosmos-prod --query id -o tsv) \
  --workspace "$WS" --export-to-resource-specific true \
  --logs '[{"category":"DataPlaneRequests","enabled":true},
           {"category":"QueryRuntimeStatistics","enabled":true},
           {"category":"PartitionKeyStatistics","enabled":true},
           {"category":"PartitionKeyRUConsumption","enabled":true},
           {"category":"ControlPlaneRequests","enabled":true}]'
```

Full query text (with literal values) needs the account property `diagnosticLogSettings.enableFullTextQuery = True` ⚠️ VERIFY (exact CLI flag). Read the I.7 danger note before you turn it on.

**Official docs:** [Monitor Cosmos DB](https://learn.microsoft.com/azure/cosmos-db/monitor) · [Insights](https://learn.microsoft.com/azure/cosmos-db/insights-overview) · [Diagnostic settings](https://learn.microsoft.com/azure/cosmos-db/monitor-resource-logs) · [Metrics reference](https://learn.microsoft.com/azure/cosmos-db/monitor-reference)

### J.2 Key metrics and what "bad" looks like

| Metric (Azure Monitor name) | Meaning | Healthy | Bad | First action |
|---|---|---|---|---|
| `TotalRequests` split by `StatusCode` | Requests, with 429 = throttled | 429 rate below 1–5% of requests | Sustained 429s on user paths | Check hot partition (J.4 #3) before adding RU |
| `NormalizedRUConsumption` | The busiest partition key range's RU use as a % of its share | Peaks below 70–90%; 100% now and then is fine | 100% for long periods together with 429s | Find the hot partition key; fix the key or raise RU |
| `TotalRequestUnits` | RU consumed | Matches the forecast | A step up after a deploy | Look for new queries in `CDBQueryRuntimeStatistics` |
| `ProvisionedThroughput` / `AutoscaleMaxThroughput` | What you pay for | Average use 40–70% of it | Below 10–20% for weeks | Right-size (H.3) |
| `ServerSideLatencyDirect` / `ServerSideLatencyGateway` ⚠️ VERIFY (names) | Time spent inside the service | Point reads and writes in single-digit ms | Rising with flat RU | Large items, heavy queries, cross-region calls |
| `ServiceAvailability` | Hourly availability | Matches the SLA | Below the SLA | Check Azure Service Health and failover |
| `ReplicationLatency` | Delay between regions (P99) | Steady | Rising, or failover RPO at risk | Check region health; write volume |
| `DataUsage`, `IndexUsage`, `DocumentCount` | Storage | Index below about 20–50% of data for typical policies ⚠️ VERIFY (rule of thumb) | Index larger than data | Trim the indexing policy (F.2) |
| `PhysicalPartitionSizeInfo` / `PhysicalPartitionThroughputInfo` ⚠️ VERIFY (names) | Per-partition size and RU | Even spread | One partition far ahead | Split or redistribute |
| `IntegratedCacheItemHitRate` / `IntegratedCacheQueryHitRate` | Integrated cache efficiency | Above 0.7–0.8 | Below 0.5 | Larger node, longer `MaxIntegratedCacheStaleness` |
| `DedicatedGatewayCPUUsage` / memory ⚠️ VERIFY (names) | Gateway node load | Below 70% | Near 100% | Add nodes or a larger SKU |

Rule: **a 429 is not an error to page on by itself.** The SDK retries 429s. Page when the 429 rate stays high **and** client-side latency or failures rise.

**Official docs:** [Monitor normalized RU](https://learn.microsoft.com/azure/cosmos-db/monitor-normalized-request-units) · [Monitor server-side latency](https://learn.microsoft.com/azure/cosmos-db/monitor-server-side-latency) · [Supported metrics](https://learn.microsoft.com/azure/azure-monitor/reference/supported-metrics/microsoft-documentdb-databaseaccounts-metrics)

### J.3 Integrations

| Tool | How it connects | Label |
|---|---|---|
| Azure Monitor alerts + action groups | Metric alerts on 429 rate, normalized RU, availability | Managed-service only |
| Azure Managed Grafana / Grafana | Azure Monitor data source | External tool (OSS) / Managed-service only |
| Application Insights | SDK OpenTelemetry spans, dependency calls | Managed-service only |
| Datadog, Dynatrace, New Relic | Azure integration pulls metrics; some read logs | External tool (commercial) |
| Microsoft Sentinel | Activity Log, diagnostic logs, Defender alerts | Managed-service only |
| Azure Advisor | Cost and performance recommendations for Cosmos DB | Managed-service only |

Starting alert set for FoodRun:

```bash
ID=$(az cosmosdb show -g rg-foodrun-data -n foodrun-cosmos-prod --query id -o tsv)
az monitor metrics alert create -g rg-foodrun-ops -n cosmos-429-rate --scopes "$ID" \
  --condition "total TotalRequests > 1000 where StatusCode includes 429" \
  --window-size 5m --evaluation-frequency 1m --action ag-foodrun-oncall
az monitor metrics alert create -g rg-foodrun-ops -n cosmos-normalized-ru --scopes "$ID" \
  --condition "max NormalizedRUConsumption > 90" --window-size 15m --evaluation-frequency 5m --action ag-foodrun-oncall
```

The 1000 threshold is an example. Base it on your own request volume.

**Official docs:** [Create alerts](https://learn.microsoft.com/azure/cosmos-db/create-alerts) · [Distributed tracing](https://learn.microsoft.com/azure/cosmos-db/nosql/sdk-observability)

### J.4 Top 15 monitoring queries / commands

The KQL below runs against resource-specific tables in Log Analytics. Column names follow the docs on the verification date. Check any column marked ⚠️ VERIFY in your own workspace with `CDBDataPlaneRequests | getschema`.

```kusto
// 1. Throttled requests (429) per 5 minutes, per container
CDBDataPlaneRequests
| where TimeGenerated > ago(1d) and StatusCode == 429
| summarize throttled = count() by bin(TimeGenerated, 5m), DatabaseName, CollectionName
| render timechart

// 2. RU by operation type — where the money goes
CDBDataPlaneRequests
| where TimeGenerated > ago(1d)
| summarize totalRU = sum(RequestCharge), calls = count(), avgRU = avg(RequestCharge) by OperationName, CollectionName
| order by totalRU desc

// 3. Hot logical partition keys by RU
CDBPartitionKeyRUConsumption
| where TimeGenerated > ago(1d)
| summarize RU = sum(RequestCharge) by DatabaseName, CollectionName, PartitionKey, PartitionKeyRangeId
| top 20 by RU desc

// 4. Largest logical partitions (approaching 20 GB)
CDBPartitionKeyStatistics
| where TimeGenerated > ago(1d)
| summarize sizeGB = max(SizeKb) / 1024.0 / 1024.0 by DatabaseName, CollectionName, PartitionKey
| top 20 by sizeGB desc

// 5. Most expensive single requests
CDBDataPlaneRequests
| where TimeGenerated > ago(6h)
| top 25 by RequestCharge desc
| project TimeGenerated, OperationName, CollectionName, RequestCharge, DurationMs, ActivityId, UserAgent

// 6. Join expensive queries to their text
CDBDataPlaneRequests
| where TimeGenerated > ago(6h) and OperationName == "Query"
| join kind=inner (CDBQueryRuntimeStatistics | project ActivityId, QueryText) on ActivityId
| summarize RU = sum(RequestCharge), calls = count() by QueryText, CollectionName
| top 20 by RU desc

// 7. Slow requests (server side)
CDBDataPlaneRequests
| where TimeGenerated > ago(1h)
| summarize p50 = percentile(DurationMs, 50), p99 = percentile(DurationMs, 99) by OperationName, CollectionName

// 8. Error codes other than 2xx/304/404/409/412/429 (real failures)
CDBDataPlaneRequests
| where TimeGenerated > ago(1d) and StatusCode !in (200, 201, 204, 304, 404, 409, 412, 429)
| summarize n = count() by StatusCode, OperationName, CollectionName

// 9. Who is calling — clients by user agent (finds old SDK versions)
CDBDataPlaneRequests
| where TimeGenerated > ago(1d)
| summarize calls = count(), RU = sum(RequestCharge) by UserAgent
| order by RU desc

// 10. Large payloads (big items cost more RU and latency)
CDBDataPlaneRequests
| where TimeGenerated > ago(1d)
| summarize avgReqKB = avg(RequestLength) / 1024.0, avgRespKB = avg(ResponseLength) / 1024.0 by OperationName, CollectionName

// 11. Control-plane changes (throughput, indexing, keys) — who changed what
CDBControlPlaneRequests
| where TimeGenerated > ago(7d)
| project TimeGenerated, OperationName, HttpMethod, ResourceDetails, ClientIpAddress  // ⚠️ VERIFY column names

// 12. Requests still using keys instead of Entra ID (before disableLocalAuth)
CDBDataPlaneRequests
| where TimeGenerated > ago(7d)
| summarize n = count() by AuthTokenType, KeyType, UserAgent  // ⚠️ VERIFY column names
```

```bash
# 13. Normalized RU, max per minute for the last hour (CLI)
az monitor metrics list --resource $(az cosmosdb show -g rg-foodrun-data -n foodrun-cosmos-prod --query id -o tsv) \
  --metric NormalizedRUConsumption --aggregation Maximum --interval PT1M --offset 1h -o table

# 14. Current throughput and autoscale max for the orders container
az cosmosdb sql container throughput show -g rg-foodrun-data -a foodrun-cosmos-prod -d foodrun -n orders \
  --query "{ru:resource.throughput, autoscaleMax:resource.autoscaleSettings.maxThroughput, min:resource.minimumThroughput}"

# 15. Physical partition count and throughput layout (preview command ⚠️ VERIFY)
az cosmosdb sql container retrieve-partition-throughput -g rg-foodrun-data -a foodrun-cosmos-prod -d foodrun -n orders --all-partitions
```

**Official docs:** [Diagnostic queries (NoSQL)](https://learn.microsoft.com/azure/cosmos-db/nosql/diagnostic-queries) · [Monitor resource logs](https://learn.microsoft.com/azure/cosmos-db/monitor-resource-logs) · [Troubleshoot 429](https://learn.microsoft.com/azure/cosmos-db/nosql/troubleshoot-request-rate-too-large)

---

## K. Maintenance & Administration

Microsoft patches, upgrades and repairs the engine, the OS and the hardware. Your maintenance work is about **backups, indexes, data lifecycle, SDK versions, keys and cost reviews**.

### K.1 Backup and restore commands

```bash
# See the backup policy
az cosmosdb show -g rg-foodrun-data -n foodrun-cosmos-prod --query backupPolicy

# Periodic: change interval and retention (minutes / hours)
az cosmosdb update -g rg-foodrun-data -n foodrun-cosmos-prod \
  --backup-interval 240 --backup-retention 48 --backup-redundancy Zone

# Continuous: list restorable accounts and the earliest restore time
az cosmosdb restorable-database-account list --account-name foodrun-cosmos-prod -o table

# Continuous: restore the account to a new account at a point in time
az cosmosdb restore -g rg-foodrun-data \
  --account-name foodrun-cosmos-prod \
  --target-database-account-name foodrun-cosmos-restore-1217 \
  --restore-timestamp "2026-12-17T08:30:00Z" --location "West Europe" \
  --databases-to-restore name=foodrun collections=orders

# Continuous: bring back a deleted container into the same account
az cosmosdb sql container restore -g rg-foodrun-data -a foodrun-cosmos-prod -d foodrun -n orders \
  --restore-timestamp "2026-12-17T08:30:00Z"
```

| Fact | Value | Label |
|---|---|---|
| Periodic default | Every 240 minutes, 8 hours retention, 2 copies kept ⚠️ VERIFY | Managed-service only |
| Periodic restore | Support request; Microsoft restores into a new account | Managed-service only |
| Continuous restore granularity | Any second inside the window; restore goes to a new account (or back into the same account for deleted resources) | Managed-service only |
| Continuous tiers | 7 days (included) and 30 days (charged) | Managed-service only / Native (paid edition / license) |
| Moving from periodic to continuous | One way. You cannot go back to periodic | Managed-service only |

> ⚠️ Danger: A restore makes a **new** account with new endpoints, keys and **no** firewall, RBAC or diagnostic settings copied in the way you expect ⚠️ VERIFY (which settings carry over). Re-apply IaC to the restored account before pointing apps at it.

**Official docs:** [Backup overview](https://learn.microsoft.com/azure/cosmos-db/online-backup-and-restore) · [Continuous backup](https://learn.microsoft.com/azure/cosmos-db/continuous-backup-restore-introduction) · [Restore with CLI](https://learn.microsoft.com/azure/cosmos-db/restore-account-continuous-backup)

### K.2 Migration tools

| Tool | Use for | Label |
|---|---|---|
| Azure Cosmos DB Data Migration Tool (`dmt`, desktop tool on GitHub) | JSON, CSV, MongoDB, SQL Server, Cosmos-to-Cosmos copies | External tool (OSS) |
| Container copy jobs (`az cosmosdb copy`) | Change partition key, move containers between accounts. Offline GA; online preview ⚠️ VERIFY | Managed-service only |
| Azure Data Factory / Fabric Data Factory | Scheduled bulk copies from many sources | Managed-service only |
| Spark connector (Databricks, Fabric, Synapse) | Very large loads and reshaping | External tool (OSS) |
| Change feed processor or Azure Functions trigger | Online migration to a new container with a new partition key | Native |
| Azure Database Migration Service / MongoDB migration extension for Azure Data Studio or VS Code | MongoDB into API for MongoDB (RU or vCore) ⚠️ VERIFY (current tool name) | Managed-service only |
| Cassandra live migration (dual write + Spark / `cassandra-data-migrator`) | Apache Cassandra into Cosmos DB for Cassandra or Managed Instance | External tool (OSS) |

**Changing a partition key always means copying data.** Pattern: create the new container → copy with a container copy job or the change feed → switch reads → switch writes → delete the old container.

**Official docs:** [Migration options](https://learn.microsoft.com/azure/cosmos-db/migration-choices) · [Container copy](https://learn.microsoft.com/azure/cosmos-db/container-copy) · [Change partition key](https://learn.microsoft.com/azure/cosmos-db/nosql/change-partition-key)

### K.3 Schema-migration tooling

Cosmos DB has no schema and no built-in migration tool. Common patterns:

- **Version field.** Every item has `schemaVersion`. Code reads all versions and writes only the newest.
- **Lazy upgrade.** Upgrade an item to the newest shape when it is next written.
- **Backfill with the change feed or a bulk job.** Run it with **low priority** (H.6) and in a throughput bucket so user traffic is safe.
- **Patch API** (`PatchItemAsync`, partial document update) changes a few properties without sending the whole item.
- **Indexing policy as code.** Keep the policy JSON in Bicep or Terraform. A policy change starts a background re-index that uses spare RU. Track it with the index transformation progress header (`x-ms-documentdb-collection-index-transformation-progress`).

**Official docs:** [Partial document update](https://learn.microsoft.com/azure/cosmos-db/partial-document-update) · [Index transformation progress](https://learn.microsoft.com/azure/cosmos-db/how-to-manage-indexing-policy#indexing-policy-transformations)

### K.4 Index and statistics maintenance

- There are no statistics to update and no index rebuilds. Indexes are kept in sync automatically.
- Review the indexing policy every quarter. Run the top 20 queries (J.4 #6) with `PopulateIndexMetrics = true` and add or remove paths.
- Adding a composite index for an `ORDER BY` on two fields often cuts RU a lot. Removing unused paths cuts write RU.
- While a re-index runs, queries that need the new index may return incomplete results or cost more ⚠️ VERIFY (current behaviour with consistent indexing). Make big changes at quiet times.

> ⚠️ Danger: Setting `indexingMode` to `none` drops the whole index. Queries then scan everything or fail. Use it only for pure key-value containers that are read with point reads.

**Official docs:** [Indexing policies](https://learn.microsoft.com/azure/cosmos-db/index-policy) · [Index metrics](https://learn.microsoft.com/azure/cosmos-db/nosql/index-metrics)

### K.5 Cleanup, archival and compaction

- **TTL** removes expired items in the background using spare RU. Deletes may run late when the container is busy. Filter on `_ts` in queries if exactness matters.
- **Archive** old orders through Fabric mirroring or the change feed to a lakehouse, then let TTL remove them from Cosmos DB.
- **Delete by partition key** (`DeleteAllItemsByPartitionKey`) removes a whole tenant or customer in the background ⚠️ VERIFY (GA status and SDK support).
- **Compaction** is not something you run. Storage is reclaimed by the service.
- **Merge partitions** after big scale-downs (G.2).

**Official docs:** [TTL](https://learn.microsoft.com/azure/cosmos-db/nosql/time-to-live) · [Delete by partition key](https://learn.microsoft.com/azure/cosmos-db/nosql/how-to-delete-by-partition-key)

### K.6 Health-check script

```bash
#!/usr/bin/env bash
# cosmos-health.sh — quick daily look at one account. Needs az CLI + login.
set -euo pipefail
RG=rg-foodrun-data; ACC=foodrun-cosmos-prod; DB=foodrun
ID=$(az cosmosdb show -g $RG -n $ACC --query id -o tsv)

echo "== Account =="
az cosmosdb show -g $RG -n $ACC --query "{locations:locations[].locationName, multiWrite:enableMultipleWriteLocations, autoFailover:enableAutomaticFailover, consistency:consistencyPolicy.defaultConsistencyLevel, backup:backupPolicy.type, localAuthDisabled:disableLocalAuth, tls:minimalTlsVersion, public:publicNetworkAccess}" -o jsonc

echo "== Containers and throughput =="
for C in $(az cosmosdb sql container list -g $RG -a $ACC -d $DB --query "[].name" -o tsv); do
  T=$(az cosmosdb sql container throughput show -g $RG -a $ACC -d $DB -n "$C" \
       --query "resource.autoscaleSettings.maxThroughput || resource.throughput" -o tsv 2>/dev/null || echo "shared/serverless")
  echo "$C : $T"
done

echo "== 429s in last hour =="
az monitor metrics list --resource "$ID" --metric TotalRequests --filter "StatusCode eq '429'" \
  --aggregation Total --interval PT1H --offset 1h --query "value[0].timeseries[0].data[-1].total" -o tsv

echo "== Max normalized RU last hour =="
az monitor metrics list --resource "$ID" --metric NormalizedRUConsumption --aggregation Maximum \
  --interval PT1H --offset 1h --query "value[0].timeseries[0].data[-1].maximum" -o tsv

echo "== Storage (bytes) =="
az monitor metrics list --resource "$ID" --metric DataUsage --aggregation Total --interval PT1H --offset 1h \
  --query "value[0].timeseries[0].data[-1].total" -o tsv
```

**Official docs:** [az cosmosdb reference](https://learn.microsoft.com/cli/azure/cosmosdb) · [az monitor metrics](https://learn.microsoft.com/cli/azure/monitor/metrics)

### K.7 Upgrade paths

| What | How you upgrade | Notes |
|---|---|---|
| Engine | Microsoft does it. No version to pick for NoSQL | No downtime window to plan |
| SDKs | Update the package. Stay on a current minor version | Priority-based execution, throughput buckets, hedging and circuit breaker all need recent SDKs (D.5) |
| API for MongoDB (RU) server version | `az cosmosdb update --server-version <ver>` ⚠️ VERIFY (versions offered) | Test the app on a copy first. Downgrade may be possible within a time limit ⚠️ VERIFY |
| API for MongoDB vCore | Version upgrade in the cluster settings | Managed-service only |
| Periodic → continuous backup | `az cosmosdb update --backup-policy-type Continuous` | One way |
| Synapse Link → Fabric mirroring | Create a mirror in Fabric, move reports, then turn off the analytical store if no longer needed | Synapse Link is not recommended for new projects |
| Retired SDKs and TLS | See A.11 | Find old clients with J.4 #9 |

**Official docs:** [SDK version policy (.NET)](https://learn.microsoft.com/azure/cosmos-db/nosql/sdk-dotnet-v3) · [MongoDB server version upgrade](https://learn.microsoft.com/azure/cosmos-db/mongodb/upgrade-version)

### K.8 Patching and OS work

None for you. Microsoft patches the service with no planned downtime. What you still own:

- Patch the **app hosts** and the SDK packages.
- Keep the **emulator** image up to date on dev machines.
- Watch **Azure Service Health** for Cosmos DB advisories in your regions.

**Official docs:** [Azure Service Health](https://learn.microsoft.com/azure/service-health/overview)

### K.9 Replication health checks

```bash
# Regions, failover priority and which region takes writes
az cosmosdb show -g rg-foodrun-data -n foodrun-cosmos-prod \
  --query "{write:writeLocations[].locationName, read:readLocations[].locationName, failover:failoverPolicies}" -o jsonc

# Replication latency (P99) between regions
az monitor metrics list --resource $(az cosmosdb show -g rg-foodrun-data -n foodrun-cosmos-prod --query id -o tsv) \
  --metric ReplicationLatency --aggregation Maximum --interval PT5M --offset 1h -o table

# DR drill: manual failover (changes the write region!)
az cosmosdb failover-priority-change -g rg-foodrun-data -n foodrun-cosmos-prod \
  --failover-policies "North Europe=0" "West Europe=1"
```

> ⚠️ Danger: `failover-priority-change` moves writes to another region. Run it only in a planned drill, with the app team watching latency and errors.

**Official docs:** [High availability](https://learn.microsoft.com/azure/reliability/reliability-cosmos-db-nosql) · [Manage failover](https://learn.microsoft.com/azure/cosmos-db/how-to-manage-database-account#manual-failover)

### K.10 Maintenance schedule

| When | Task |
|---|---|
| Daily | Run the health check (K.6). Check 429 rate and normalized RU (J.2). Look at the alerts from the last 24 hours |
| Weekly | Top 20 queries by RU (J.4 #6). Hot partition keys (J.4 #3). Largest logical partitions (J.4 #4). Throughput vs use for every container |
| Monthly | Cost review in Cost Management, grouped by account and meter. Right-size or switch capacity mode (H.3–H.5). Check SDK versions by user agent (J.4 #9). Check reserved-capacity use |
| Quarterly | Indexing policy review (K.4). Restore test to a new account (K.1). DR failover drill in non-prod (K.9). Access review of RBAC assignments and key users |
| Yearly | Reserved capacity renewal. Region and consistency review. Check the retirement list (A.11) |

**Official docs:** [Cosmos DB best practices](https://learn.microsoft.com/azure/well-architected/service-guides/cosmos-db)

---

## L. Extensions, Plugins & Ecosystem

Cosmos DB has no server-side extensions. You cannot install code into the engine. Server-side JavaScript (stored procedures, triggers, user-defined functions) is the only code that runs inside it. The ecosystem is SDKs, connectors and tools around the service.

| Name | Category | Purpose | Install | License | Compatibility | Maintained by |
|---|---|---|---|---|---|---|
| .NET SDK v3 `Microsoft.Azure.Cosmos` | SDK | Full-featured client, direct mode, bulk, change feed processor | `dotnet add package Microsoft.Azure.Cosmos` | MIT | .NET Standard 2.0+ | Microsoft |
| Java SDK v4 `azure-cosmos` | SDK | Sync and async client, direct mode, bulk, change feed processor | Maven `com.azure:azure-cosmos` | MIT | Java 8+ ⚠️ VERIFY (minimum) | Microsoft |
| Python `azure-cosmos` | SDK | Sync and `aio` async client, gateway mode | `pip install azure-cosmos` | MIT | Python 3.8+ ⚠️ VERIFY (minimum) | Microsoft |
| JavaScript `@azure/cosmos` | SDK | Node and browser client, gateway mode | `npm i @azure/cosmos` | MIT | Node LTS | Microsoft |
| Go `azcosmos` | SDK | Go client, gateway mode | `go get github.com/Azure/azure-sdk-for-go/sdk/data/azcosmos` | MIT | Go 1.x | Microsoft |
| Rust `azure_data_cosmos` | SDK | Rust client (preview ⚠️ VERIFY) | `cargo add azure_data_cosmos` | MIT | — | Microsoft |
| Always Encrypted packages (`Microsoft.Azure.Cosmos.Encryption`, `azure-cosmos-encryption`) | Security | Client-side property encryption | NuGet / Maven | MIT | .NET, Java | Microsoft |
| Cosmos DB Spark connector (`azure-cosmos-spark_3-x`) | Connector | Bulk read/write, change feed streaming in Spark | Maven coordinate per Spark version | MIT | Spark 3.x | Microsoft |
| Kafka Connect for Cosmos DB | Connector | Source (change feed) and sink connectors | Confluent Hub or JAR | MIT | Kafka Connect | Microsoft |
| Azure Functions Cosmos DB trigger and bindings | Connector | React to change feed, input/output bindings | Functions extension | MIT | Functions v4 | Microsoft |
| Fabric mirroring for Cosmos DB | Analytics | Near-real-time copy to OneLake Delta tables, no RU cost on the source for the copy ⚠️ VERIFY | Fabric workspace | Commercial (Fabric capacity) | NoSQL API | Microsoft |
| Azure Synapse Link | Analytics | Analytical store queried from Synapse | Account setting | Commercial | NoSQL, MongoDB RU | Microsoft (not for new projects) |
| Cosmos DB emulator (Windows) and Linux emulator (Docker, vnext preview) | Dev tool | Local development and CI | MSI / `docker pull mcr.microsoft.com/cosmosdb/linux/azure-cosmos-emulator` | Free (Microsoft license) | Windows, Linux, macOS (Docker) | Microsoft |
| VS Code "Azure Databases" extension | Dev tool | Browse, query and edit items | VS Code marketplace | MIT | VS Code | Microsoft |
| Cosmos DB Desktop Data Migration Tool (`dmt`) | Migration | Import and export many formats | GitHub release | MIT | Windows, Linux, macOS | Microsoft (community repo) |
| Azure Cosmos DB MCP server / Copilot features | AI tooling | Natural-language queries and agent access to data ⚠️ VERIFY (product name and status) | — | — | NoSQL | Microsoft |
| Vector search (DiskANN, quantizedFlat, flat indexes) | Built-in feature | Vector similarity search inside NoSQL containers | Container vector policy | Native | NoSQL API | Microsoft |
| Full-text and hybrid search | Built-in feature | BM25-style full-text scoring and hybrid with vectors ⚠️ VERIFY (GA status) | Container full-text policy | Native | NoSQL API | Microsoft |
| Semantic Kernel / LangChain / LlamaIndex Cosmos integrations | AI framework | Vector store and chat history adapters | pip / NuGet / npm | MIT | — | Community and Microsoft |
| Cosmos DB Profiler / Cosmic Clone / CosmicWorks samples | Community tools | Sample data, cloning, query profiling | GitHub | MIT | — | Community |
| Studio 3T / Robo-style MongoDB GUIs | GUI | GUI for API for MongoDB | Vendor installer | Commercial / mixed | MongoDB API | Vendors |

**Removed or retired.** Built-in Jupyter notebooks in Data Explorer were retired ⚠️ VERIFY (date). The .NET SDK v2 and old Java SDKs are retired (A.11). The "Change Feed Processor library" v2 is replaced by the processor built into the v3/v4 SDKs. Azure Synapse Link for Cosmos DB is not recommended for new projects; use Fabric mirroring. Azure Cosmos DB for PostgreSQL is no longer recommended for new projects; Microsoft points to Azure Database for PostgreSQL elastic clusters ⚠️ VERIFY (exact wording and date).

**Official docs:** [SDK overview](https://learn.microsoft.com/azure/cosmos-db/nosql/sdk-dotnet-v3) · [Spark connector](https://learn.microsoft.com/azure/cosmos-db/nosql/quickstart-spark) · [Kafka connector](https://learn.microsoft.com/azure/cosmos-db/kafka-connector) · [Emulator](https://learn.microsoft.com/azure/cosmos-db/emulator) · [Vector search](https://learn.microsoft.com/azure/cosmos-db/nosql/vector-search) · [Fabric mirroring](https://learn.microsoft.com/fabric/database/mirrored-database/azure-cosmos-db)

---

## M. Workload Profiles (Production-Ready Configurations)

Each profile is a **starting point; validate with load testing**. All RU numbers below are examples for FoodRun-sized traffic, not measured values. Size your own with the capacity planner and a load test.

### M.1 Local development

- **Assumptions:** one developer, a laptop, no cost, data can be thrown away.
- **Config:**

```bash
docker run -d --name cosmos-emu -p 8081:8081 -p 10250-10255:10250-10255 \
  mcr.microsoft.com/cosmosdb/linux/azure-cosmos-emulator:latest   # or the vnext-preview tag ⚠️ VERIFY current tag
```

```csharp
var client = new CosmosClient("https://localhost:8081", emulatorKey, new CosmosClientOptions {
    ConnectionMode = ConnectionMode.Gateway,          // simplest through Docker port mapping
    HttpClientFactory = () => new HttpClient(new HttpClientHandler {
        ServerCertificateCustomValidationCallback = HttpClientHandler.DangerousAcceptAnyServerCertificateValidator })
});
```

- **Why:** free, offline, same SDK and query language.
- **Trade-offs:** the emulator does not reproduce RU limits, regions, burst, priority or backups. Never accept any certificate outside local dev.
- Label: starting point; validate with load testing.

### M.2 Small production

- **Assumptions:** under about 1 million requests a day, traffic idle at night, one region, under 50 GB.
- **Config:** serverless (if bursts stay within serverless limits, H.4) **or** provisioned autoscale with a low max at the database level shared by 3–5 containers. Continuous 7-day backup. Entra ID, `disableLocalAuth = true`, private endpoint or IP firewall. Session consistency. Free tier if this is the subscription's first account.
- **Why:** you pay little when idle; autoscale handles daily peaks.
- **Trade-offs:** serverless is single-region and has a lower per-container limit; shared database throughput gives no per-container guarantee.
- Label: starting point; validate with load testing.

### M.3 Medium production

- **Assumptions:** steady daytime traffic, 50 GB–1 TB, two regions, a 99.99% or better availability target.
- **Config:** dedicated autoscale throughput on the busy containers (`orders`, `carts`), shared database throughput for small reference containers. Two regions with service-managed failover, availability zones on. Session consistency. Continuous 7-day backup (30-day if compliance asks). Burst capacity on. Priority-based execution on, with batch jobs sending low priority. Trimmed indexing policy. Diagnostic logs to Log Analytics.
- **Why:** autoscale covers peaks; zones and a second region cover outages.
- **Trade-offs:** two regions double RU and storage cost.
- Label: starting point; validate with load testing.

### M.4 High-throughput

- **Assumptions:** tens of thousands to hundreds of thousands of RU/s, many physical partitions, a steady baseline.
- **Config:** a partition key with very high cardinality, or a hierarchical key such as `/tenantId` + `/customerId`. Manual throughput sized from load tests for the baseline, with reserved capacity on it. Autoscale only where traffic is spiky. Direct mode SDK clients, one per process, with `EnableContentResponseOnWrite = false`. Bulk mode for loads. Throughput buckets to cap noisy jobs. Partition merge after scale-downs.
- **Why:** even spread across physical partitions is the only way to use all the RU you buy.
- **Trade-offs:** reserved capacity is a commitment; a bad key here is very expensive to fix.
- Label: starting point; validate with load testing.

### M.5 Read-heavy

- **Assumptions:** reads are more than 90% of requests; many repeat reads of the same items (menus, restaurant profiles).
- **Config:** point reads by `id` + partition key wherever possible. Integrated cache on a dedicated gateway, with gateway-mode clients for the cacheable reads and Session or Eventual consistency (the cache needs one of these). Read regions close to users, with `ApplicationPreferredRegions` set. Composite indexes for the common `ORDER BY` queries.
- **Why:** cache hits cost 0 RU; local regions cut latency.
- **Trade-offs:** cached data can be up to `MaxIntegratedCacheStaleness` old; dedicated gateway nodes cost money per hour.
- Label: starting point; validate with load testing.

### M.6 Write-heavy

- **Assumptions:** event or order ingestion, writes far exceed reads, items rarely updated.
- **Config:** a partition key that spreads writes (avoid dates and status values as the key). Indexing policy excludes `/*` and includes only queried paths. TTL on raw events. Bulk mode with `EnableContentResponseOnWrite = false`. Autoscale or manual sized for the peak write rate. Consider multi-region writes only if writers live in several regions and the app can handle conflicts.
- **Why:** index size is the biggest driver of write RU.
- **Trade-offs:** fewer indexed paths means some ad-hoc queries become expensive scans; multi-region writes cost more and need a conflict policy.
- Label: starting point; validate with load testing.

### M.7 Analytics

- **Assumptions:** analysts want SQL over all orders; heavy scans must not touch user traffic.
- **Config:** Fabric mirroring of the `orders` container into OneLake. Reports and notebooks query the mirror, not the container. If you must query the container, use a throughput bucket and low priority. Keep the analytical identity out of the data-plane roles on the transactional account.
- **Why:** analytics runs on separate compute and storage.
- **Trade-offs:** the mirror lags the source a little; Fabric capacity costs money.
- Label: starting point; validate with load testing.

**Official docs:** [Capacity planner](https://learn.microsoft.com/azure/cosmos-db/estimate-ru-with-capacity-planner) · [Well-Architected guide](https://learn.microsoft.com/azure/well-architected/service-guides/cosmos-db) · [Performance tips (.NET)](https://learn.microsoft.com/azure/cosmos-db/nosql/performance-tips-dotnet-sdk-v3)

---

## N. Troubleshooting & Anti-Patterns

Every issue uses the same five steps: **Symptom → Diagnose → Root causes → Fix → Prevent.** Cosmos DB is a managed service, so "CPU", "memory" and "disk" map to RU, partitions and storage. The Diagnose steps use the KQL and CLI from J.4.

### N.1 Connection exhaustion (client side)

- **Symptom:** `SocketException`, "address already in use", timeouts that grow under load, app servers run out of ports.
- **Diagnose:** count `CosmosClient` objects per process (heap dump or logs); check App Service "SNAT port exhaustion" detector; SDK diagnostics show long `TransportRequest` connection times.
- **Root causes:** a new client per request; direct mode with too many hosts; HTTP clients not reused in gateway mode.
- **Fix:** one client per account per process, stored as a singleton (D.5). Lower `MaxRequestsPerTcpConnection` only if told to by support. Use a NAT gateway or private endpoint to raise SNAT capacity.
- **Prevent:** a code-review rule "no `new CosmosClient` outside startup"; an alert on SNAT failures.

### N.2 High "CPU" — normalized RU consumption near 100%

- **Symptom:** `NormalizedRUConsumption` at 100% for one or more partition key ranges; 429s.
- **Diagnose:** J.4 KQL #1 and #3 (429s by partition key range, top RU operations); Insights "Throughput" tab.
- **Root causes:** one hot logical partition; expensive queries; a batch job at full priority; throughput simply too low.
- **Fix:** see N.13 for hot partitions; tune the query (F.1); send batch work at low priority or in a throughput bucket (H.6); raise throughput or autoscale max.
- **Prevent:** load-test with realistic key skew; alerts at 90% for 15 minutes, not at the first spike.

### N.3 Memory pressure (client and gateway)

- **Symptom:** app process memory grows; dedicated gateway nodes evict cache early.
- **Diagnose:** process memory metrics; dedicated gateway `IntegratedCacheEvictedEntriesSize` and hit-rate metrics ⚠️ VERIFY (metric names).
- **Root causes:** reading whole result sets into memory instead of paging; large items; a gateway SKU too small for the working set.
- **Fix:** iterate with `FeedIterator` / continuation tokens and a sensible `MaxItemCount`; project only needed fields in `SELECT`; move to a larger gateway SKU or add nodes.
- **Prevent:** keep items small (aim well under the 2 MB item limit); cap page size in shared helpers.

### N.4 Storage growth

- **Symptom:** `DataUsage` and `IndexUsage` climb steadily; storage bill grows; a logical partition nears 20 GB.
- **Diagnose:** J.4 KQL for data and index usage; `PartitionKeyStatistics` log for the biggest logical partitions.
- **Root causes:** no TTL on short-lived data; index policy that includes `/*` on large documents; old versions kept in the same container.
- **Fix:** set TTL (container default or per item); exclude large unqueried paths from the index; archive old data to Fabric or Blob storage and delete it.
- **Prevent:** decide TTL at design time for every container; review index usage monthly (K.10).

### N.5 Slow queries

- **Symptom:** high p99 latency, high RU per query.
- **Diagnose:** `QueryRuntimeStatistics` log; enable `PopulateIndexMetrics` and query metrics in the SDK; check "Retrieved document count" versus "Output document count".
- **Root causes:** cross-partition queries; missing composite index for `ORDER BY` on two fields; `CONTAINS`/`LOWER` style functions that cannot use the index well; large `OFFSET`.
- **Fix:** add the partition key to the `WHERE` clause; add composite indexes; use continuation tokens instead of `OFFSET`; replace queries with point reads where possible.
- **Prevent:** review the RU charge of each new query in CI against the emulator or a test account.

### N.6 Write conflicts and `_etag` contention ("lock contention")

- **Symptom:** many `412 Precondition Failed` responses; retries pile up on the same items.
- **Diagnose:** J.4 KQL filtered on `statusCode_s == 412`; group by partition key.
- **Root causes:** many writers updating one item (a counter, a "restaurant stats" document); read-modify-write loops.
- **Fix:** use patch operations (`Increment`, `Set`) instead of replace; split hot counters into several items and sum on read; use transactional batch within one partition key.
- **Prevent:** model append-only events instead of shared mutable documents.

### N.7 Replication lag between regions

- **Symptom:** reads in another region show old data; `ReplicationLatency` metric rises.
- **Diagnose:** `ReplicationLatency` metric per source/target region; consistency level in use.
- **Root causes:** expected behaviour under Session/Consistent prefix/Eventual; heavy write bursts; Bounded staleness throttling writes when lag nears its bound.
- **Fix:** route read-your-writes traffic to the write region or use Session tokens correctly; if strong reads are needed, pick a stronger level knowing it costs latency and RU.
- **Prevent:** document which reads may be stale; alert on `ReplicationLatency` above the agreed limit.

### N.8 Integrated cache misses

- **Symptom:** dedicated gateway in place but RU charges do not drop.
- **Diagnose:** `IntegratedCacheItemHitRate` and `IntegratedCacheQueryHitRate` metrics ⚠️ VERIFY (metric names); confirm the client uses the dedicated gateway endpoint.
- **Root causes:** the client uses direct mode or the standard endpoint; consistency is not Session or Eventual; `MaxIntegratedCacheStaleness` is very short; requests land on different gateway nodes (each node has its own cache).
- **Fix:** gateway mode with the `*.sqlx.cosmos.azure.com` endpoint ⚠️ VERIFY; set request consistency to Session/Eventual; set a staleness window that fits the business.
- **Prevent:** only send cache-friendly reads through the gateway client; keep a separate direct-mode client for writes.

### N.9 Connection or resource leaks in long-running apps

- **Symptom:** memory and handle counts grow over days; restarts "fix" it.
- **Diagnose:** handle counts, heap dumps showing many `CosmosClient` or `FeedIterator` objects.
- **Root causes:** clients disposed and recreated in loops; change feed processors started twice and never stopped; responses not disposed in some SDKs.
- **Fix:** dispose iterators and responses; start one change feed processor per host and stop it on shutdown.
- **Prevent:** soak tests of 24 hours or longer before major releases.

### N.10 Excessive indexing

- **Symptom:** write RU much higher than expected (for example, more than about 10 RU for a 1 KB insert); `IndexUsage` close to or above `DataUsage`.
- **Diagnose:** compare write RU before and after excluding paths in a test container; review the indexing policy JSON.
- **Root causes:** default policy indexes every path; large text or array properties indexed for no reason.
- **Fix:** switch to "exclude `/*`, include queried paths"; drop unused composite or spatial indexes. Changing the policy triggers an online index transform (K.4).
- **Prevent:** every container's indexing policy lives in Bicep/Terraform and is reviewed with the queries.

> ⚠️ Danger: Removing an index path makes queries that filter on it fall back to scans or fail with an error for `ORDER BY`. Check every query before you remove a path, and watch the index transform progress before deploying code that depends on new paths.

### N.11 Poor partitioning

- **Symptom:** uneven `NormalizedRUConsumption` across partition key ranges; one logical partition near 20 GB; most queries are cross-partition.
- **Diagnose:** `PartitionKeyRUConsumption` and `PartitionKeyStatistics` logs; Insights storage by partition.
- **Root causes:** low-cardinality key (`/status`, `/country`, `/date`); key that does not appear in common queries.
- **Fix:** pick a new key (high cardinality, in most queries) and migrate into a new container with the change feed or the Spark connector; consider hierarchical partition keys. The key cannot be changed in place.
- **Prevent:** write down the top 5 queries and their partition key before creating the container (A.3, F.6).

### N.12 Background jobs hurting user traffic

- **Symptom:** latency and 429s rise every night or when a report runs.
- **Diagnose:** J.4 KQL #3 grouped by client user agent or by hour; check for bulk loaders and analytical scans.
- **Root causes:** batch, reindex or export jobs share the same throughput at the same priority.
- **Fix:** priority-based execution with low priority for jobs; throughput buckets to cap them; move analytics to Fabric mirroring; schedule jobs off-peak.
- **Prevent:** every job has its own SDK client config with priority and bucket set; job owners see RU dashboards.

### N.13 429 storm from a hot partition

- **Symptom:** sudden 429 spike, but total RU consumption across the container is well below provisioned.
- **Diagnose:** J.4 KQL #1 shows one `partitionKeyRangeId` at 100%; `PartitionKeyRUConsumption` shows one logical key dominating.
- **Root causes:** a viral restaurant or a big tenant sharing one logical partition; a "global" document read by every request.
- **Fix:** short term — burst capacity (if enabled) and raising throughput help only partly, because each physical partition has its own limit (10,000 RU/s per physical partition). Long term — change the key, add a suffix ("synthetic key") to spread writes, cache the global document in the app or integrated cache.
- **Prevent:** model skew in load tests; alert on per-partition normalized RU, not just the container average.

> ⚠️ Danger: Raising throughput to fix a hot logical partition often wastes money. Throughput is split across physical partitions, so the hot one gets only its share. Fix the key first.

### N.14 Logical partition full (20 GB)

- **Symptom:** writes fail with `403` substatus `1014` ("Partition key reached maximum size") ⚠️ VERIFY (substatus code).
- **Diagnose:** `PartitionKeyStatistics` for the key's size.
- **Root causes:** one customer or tenant with unbounded data under one key value.
- **Fix:** delete or archive old items for that key; move to a hierarchical partition key (which allows more than 20 GB per top-level value); add a bucket suffix to the key.
- **Prevent:** alert when any logical partition passes about 15 GB; choose hierarchical keys for multi-tenant data from the start.

### N.15 Cross-partition fan-out

- **Symptom:** queries cost RU roughly in proportion to the number of physical partitions; latency grows as data grows.
- **Diagnose:** query metrics show many partition ranges touched; RU per query rises after a split.
- **Root causes:** the filter does not include the partition key; "list all orders for restaurant X" on a container keyed by `/customerId`.
- **Fix:** add a second container keyed for that query and keep it in sync with the change feed (materialized view); or a hierarchical key that covers both.
- **Prevent:** design one container per main access pattern; review query plans for new features.

### N.16 SNAT exhaustion and client-per-request

- **Symptom:** intermittent `ServiceUnavailable (503)` or request timeouts from App Service or Functions, worse under load.
- **Diagnose:** App Service diagnostics "SNAT Port Exhaustion"; SDK diagnostics show connection-open time.
- **Root causes:** new client per function call; direct mode opening many connections through limited SNAT ports.
- **Fix:** static/singleton client (Functions: a static field or DI singleton); private endpoint or VNet integration plus NAT gateway; use the Functions Cosmos DB binding, which manages the client.
- **Prevent:** same as N.1; alert on SNAT metrics.

### N.17 Change feed lag and lease problems

- **Symptom:** downstream projections (search index, `chainOrders` view) fall minutes or hours behind.
- **Diagnose:** change feed estimator (`GetChangeFeedEstimator`) shows a growing backlog; inspect the lease container for leases owned by dead hosts.
- **Root causes:** handler too slow or throwing errors; too few hosts for the number of leases; lease container throttled; two processors with the same name and lease prefix fighting.
- **Fix:** make the handler idempotent and fast; scale out hosts (one lease per physical partition is the parallelism limit); give the lease container enough RU; use a unique processor name per consumer.
- **Prevent:** export the estimator value as a custom metric and alert on it; handle errors inside the delegate so one bad item does not stall a lease.

### N.18 Anti-patterns at a glance

| Anti-pattern | Why it hurts | Do instead |
|---|---|---|
| New `CosmosClient` per request | Port and memory exhaustion, slow first calls | Singleton client (D.5) |
| Default "index everything" on write-heavy containers | High write RU and storage | Exclude `/*`, include needed paths (F.2) |
| Low-cardinality partition key | Hot partitions, 20 GB limit | High-cardinality or hierarchical key (A.3) |
| Queries instead of point reads by id | 2–10x RU per read | `ReadItem(id, pk)` |
| `SELECT *` on large items | Extra RU and bandwidth | Project only needed fields |
| Using account keys in app config | Key leaks, no per-app audit | Entra ID + RBAC, `disableLocalAuth` (I.1) |
| Strong consistency "just in case" | Higher latency and 2x read RU | Session unless proven necessary |
| Raising RU to fix a hot key | Money wasted | Fix the key (N.13) |
| Analytics scans on the transactional container | Steals RU from users | Fabric mirroring (E.5) |
| Ignoring 429 retry headers | Retry storms | Let the SDK retry; tune `MaxRetryAttemptsOnRateLimitedRequests` |

**Official docs:** [Troubleshoot 429](https://learn.microsoft.com/azure/cosmos-db/nosql/troubleshoot-request-rate-too-large) · [Troubleshoot slow queries](https://learn.microsoft.com/azure/cosmos-db/nosql/troubleshoot-query-performance) · [Troubleshoot SDK availability](https://learn.microsoft.com/azure/cosmos-db/nosql/troubleshoot-sdk-availability) · [Troubleshoot .NET SDK](https://learn.microsoft.com/azure/cosmos-db/nosql/troubleshoot-dotnet-sdk) · [Change feed processor](https://learn.microsoft.com/azure/cosmos-db/nosql/change-feed-processor)

---

## O. Quick Reference & Checklists

The full command list lives in [`01-commands.md`](01-commands.md). This section is the short version for daily use.

### O.1 Most-used admin commands

```bash
RG=rg-foodrun-data; ACC=foodrun-cosmos-prod; DB=foodrun

# Account overview: regions, consistency, backup, auth, network
az cosmosdb show -g $RG -n $ACC -o jsonc

# List databases and containers
az cosmosdb sql database list -g $RG -a $ACC -o table
az cosmosdb sql container list -g $RG -a $ACC -d $DB -o table

# Read and change throughput (container level, autoscale)
az cosmosdb sql container throughput show -g $RG -a $ACC -d $DB -n orders
az cosmosdb sql container throughput update -g $RG -a $ACC -d $DB -n orders --max-throughput 8000

# Switch a container between manual and autoscale
az cosmosdb sql container throughput migrate -g $RG -a $ACC -d $DB -n orders -t autoscale

# Show and update the indexing policy from a file
az cosmosdb sql container show -g $RG -a $ACC -d $DB -n orders --query resource.indexingPolicy
az cosmosdb sql container update -g $RG -a $ACC -d $DB -n orders --idx @orders-index.json

# Set container default TTL (seconds; -1 = on with no default expiry)
az cosmosdb sql container update -g $RG -a $ACC -d $DB -n carts --ttl 86400

# Data-plane role assignment for an app identity
az cosmosdb sql role assignment create -g $RG -a $ACC \
  --role-definition-id 00000000-0000-0000-0000-000000000002 \
  --principal-id "$(az identity show -g rg-foodrun-ops -n id-foodrun-api --query principalId -o tsv)" \
  --scope "/"

# List restorable timestamps / restore (continuous backup)
az cosmosdb restorable-database-account list --account-name $ACC -o table

# Regions and failover priority
az cosmosdb failover-priority-change -g $RG -n $ACC --failover-policies "eastus2=0" "centralus=1"
```

> ⚠️ Danger: `failover-priority-change` that puts a new region at priority 0 causes a planned failover of the write region. Run it only in a change window.

### O.2 Top 20 parameters

| # | Parameter | Default | Scope |
|---|---|---|---|
| 1 | Partition key path | None (you must choose; cannot change later) | Container |
| 2 | Capacity mode | None (chosen at account creation: provisioned or serverless) | Account |
| 3 | Throughput (manual) | None; minimum 400 RU/s container, 1,000 RU/s autoscale max ⚠️ VERIFY (portal default suggestion) | Database or container |
| 4 | Autoscale max RU/s | None; floor is 10% of max | Database or container |
| 5 | Default consistency level | Session | Account |
| 6 | Indexing policy | Consistent mode, all paths `/*` included, range indexes | Container |
| 7 | Default TTL | Off (not set) | Container |
| 8 | Backup policy | Periodic, every 240 min, 8 h retention, 2 copies ⚠️ VERIFY | Account |
| 9 | Multi-region writes (`enableMultipleWriteLocations`) | Off | Account |
| 10 | Service-managed failover (`enableAutomaticFailover`) | Off ⚠️ VERIFY (portal may set on) | Account |
| 11 | Availability zones | Off unless chosen at region add | Region |
| 12 | Burst capacity | Off | Account |
| 13 | Priority-based execution | Off | Account |
| 14 | `disableLocalAuth` | false (keys allowed) | Account |
| 15 | `publicNetworkAccess` | Enabled | Account |
| 16 | `minimalTlsVersion` | Tls12 for new accounts ⚠️ VERIFY | Account |
| 17 | `ConnectionMode` (.NET / Java) | Direct | Client |
| 18 | `MaxRetryAttemptsOnRateLimitedRequests` / wait time | 9 attempts / 30 s | Client |
| 19 | `EnableContentResponseOnWrite` | true | Client or request |
| 20 | `MaxIntegratedCacheStaleness` | 5 minutes | Request |

### O.3 Performance checklist

- [ ] Partition key has high cardinality and appears in most queries.
- [ ] Top queries are point reads (`id` + partition key) where possible.
- [ ] Indexing policy excludes unqueried paths; composite indexes exist for multi-field `ORDER BY`.
- [ ] One `CosmosClient` per account per process; direct mode where the SDK supports it.
- [ ] `ApplicationPreferredRegions` / `preferredLocations` set to the nearest regions.
- [ ] `EnableContentResponseOnWrite = false` on write-heavy paths.
- [ ] Bulk mode for loads; low priority or a throughput bucket for batch jobs.
- [ ] Integrated cache in front of repeat reads that can be slightly stale.
- [ ] RU charge of new queries measured before release.
- [ ] Load test run with realistic key skew and peak traffic.

### O.4 Production readiness checklist

- [ ] Capacity mode chosen deliberately (H.3, H.4); autoscale max or manual RU sized from a test.
- [ ] At least two regions, or zones on, matching the availability target.
- [ ] Service-managed failover enabled and a failover drill done.
- [ ] Continuous backup (7 or 30 day) on; a restore tested into a new account.
- [ ] Resource lock (`CanNotDelete`) on the account.
- [ ] All containers, indexing policies and throughput defined in Bicep or Terraform.
- [ ] TTL set where data is temporary.
- [ ] Change feed processors use a dedicated lease container and unique names.
- [ ] SDK versions are current and not on any retirement list (A.11).
- [ ] Runbooks exist for 429 storms, region outage and accidental delete.

### O.5 Security checklist

- [ ] Apps use managed identity and data-plane RBAC; `disableLocalAuth = true`.
- [ ] `disableKeyBasedMetadataWriteAccess = true` so only ARM changes the schema.
- [ ] Least-privilege roles (Reader where possible, custom roles for narrow needs), scoped to database or container.
- [ ] Private endpoint in `vnet-foodrun` / `snet-data`; `publicNetworkAccess = Disabled`.
- [ ] `minimalTlsVersion = Tls12`.
- [ ] Customer-managed key in `kv-foodrun` if policy requires it; Always Encrypted for sensitive fields.
- [ ] Defender for Azure Cosmos DB enabled.
- [ ] Control-plane and data-plane logs flow to `law-foodrun`.
- [ ] If keys still exist, they are in Key Vault and rotated on a schedule.

### O.6 Monitoring checklist

- [ ] Diagnostic settings send `DataPlaneRequests`, `QueryRuntimeStatistics`, `PartitionKeyRUConsumption`, `PartitionKeyStatistics`, `ControlPlaneRequests` to `law-foodrun` (resource-specific tables).
- [ ] Alerts: normalized RU > 90% for 15 min; 429 rate; availability below SLA; replication latency; server-side latency p99.
- [ ] Alerts route to `ag-foodrun-oncall`.
- [ ] Change feed estimator exported and alerted.
- [ ] Azure Monitor Insights workbook pinned for the team.
- [ ] Monthly review of the Top 15 queries in J.4.

### O.7 Cost checklist

- [ ] Each container's RU is justified by measured peak; unused containers deleted.
- [ ] Small containers share database throughput.
- [ ] Autoscale only where load varies; manual plus reserved capacity for steady baselines.
- [ ] Free tier used on the first eligible account (dev/test).
- [ ] Index paths trimmed to cut write RU and storage.
- [ ] TTL removes expired data; old data archived.
- [ ] Analytics moved to Fabric mirroring, not run on the transactional container.
- [ ] Extra regions justified by availability or latency needs; egress reviewed.
- [ ] Partition merge used after big scale-downs ⚠️ VERIFY (feature status).
- [ ] Azure Advisor cost recommendations reviewed monthly.

### O.8 Tools

| Tool | Use it for | Label |
|---|---|---|
| Azure portal Data Explorer | Ad-hoc queries, item edits, index policy | Managed-service only |
| Azure CLI `az cosmosdb` | Scripting all control-plane changes | Native |
| Azure PowerShell `Az.CosmosDB` | Scripting on Windows estates | Native |
| Bicep / ARM / Terraform `azurerm` | Infrastructure as code | Native (Bicep/ARM), External tool (OSS) (Terraform) |
| Azure Monitor Insights + Log Analytics | Metrics, logs, KQL | Managed-service only |
| Capacity planner | RU estimates | Managed-service only |
| Emulator | Local dev and CI | Native |
| Desktop Data Migration Tool | Imports and exports | External tool (OSS) |
| VS Code Azure Databases extension | Browse and query from the editor | External tool (OSS) |
| Fabric mirroring | Analytics offload | Native (paid edition / license) |

**Official docs:** [Azure CLI `az cosmosdb`](https://learn.microsoft.com/cli/azure/cosmosdb) · [Service quotas](https://learn.microsoft.com/azure/cosmos-db/concepts-limits) · [Security baseline](https://learn.microsoft.com/security/benchmark/azure/baselines/azure-cosmos-db-security-baseline) · [Cost optimization](https://learn.microsoft.com/azure/cosmos-db/optimize-cost-throughput)

---

## Sources

- Azure Cosmos DB overview — https://learn.microsoft.com/azure/cosmos-db/introduction
- Request units — https://learn.microsoft.com/azure/cosmos-db/request-units
- Partitioning and horizontal scaling — https://learn.microsoft.com/azure/cosmos-db/partitioning-overview
- Hierarchical partition keys — https://learn.microsoft.com/azure/cosmos-db/hierarchical-partition-keys
- Partition merge — https://learn.microsoft.com/azure/cosmos-db/merge
- Service quotas and limits — https://learn.microsoft.com/azure/cosmos-db/concepts-limits
- Consistency levels — https://learn.microsoft.com/azure/cosmos-db/consistency-levels
- Global distribution and multi-region writes — https://learn.microsoft.com/azure/cosmos-db/distribute-data-globally
- High availability — https://learn.microsoft.com/azure/reliability/reliability-cosmos-db-nosql
- Provisioned throughput — https://learn.microsoft.com/azure/cosmos-db/set-throughput
- Autoscale — https://learn.microsoft.com/azure/cosmos-db/provision-throughput-autoscale
- Serverless — https://learn.microsoft.com/azure/cosmos-db/serverless
- Free tier — https://learn.microsoft.com/azure/cosmos-db/free-tier
- Reserved capacity — https://learn.microsoft.com/azure/cosmos-db/reserved-capacity
- Burst capacity — https://learn.microsoft.com/azure/cosmos-db/burst-capacity
- Priority-based execution — https://learn.microsoft.com/azure/cosmos-db/priority-based-execution
- Throughput buckets — https://learn.microsoft.com/azure/cosmos-db/nosql/throughput-buckets
- Integrated cache and dedicated gateway — https://learn.microsoft.com/azure/cosmos-db/integrated-cache
- Indexing policies — https://learn.microsoft.com/azure/cosmos-db/index-policy
- Time to live — https://learn.microsoft.com/azure/cosmos-db/nosql/time-to-live
- Change feed — https://learn.microsoft.com/azure/cosmos-db/change-feed
- Change feed processor — https://learn.microsoft.com/azure/cosmos-db/nosql/change-feed-processor
- Analytical store — https://learn.microsoft.com/azure/cosmos-db/analytical-store-introduction
- Fabric mirroring for Cosmos DB — https://learn.microsoft.com/fabric/database/mirrored-database/azure-cosmos-db
- Continuous backup — https://learn.microsoft.com/azure/cosmos-db/continuous-backup-restore-introduction
- Periodic backup — https://learn.microsoft.com/azure/cosmos-db/periodic-backup-restore-introduction
- .NET SDK performance tips — https://learn.microsoft.com/azure/cosmos-db/nosql/performance-tips-dotnet-sdk-v3
- Java SDK performance tips — https://learn.microsoft.com/azure/cosmos-db/nosql/performance-tips-java-sdk-v4
- Python SDK best practices — https://learn.microsoft.com/azure/cosmos-db/nosql/best-practice-python
- Connection modes — https://learn.microsoft.com/azure/cosmos-db/nosql/sdk-connection-modes
- Data-plane RBAC — https://learn.microsoft.com/azure/cosmos-db/how-to-setup-rbac
- Private endpoints — https://learn.microsoft.com/azure/cosmos-db/how-to-configure-private-endpoints
- Customer-managed keys — https://learn.microsoft.com/azure/cosmos-db/how-to-setup-cmk
- Always Encrypted — https://learn.microsoft.com/azure/cosmos-db/how-to-always-encrypted
- Monitoring reference — https://learn.microsoft.com/azure/cosmos-db/monitor-reference
- Diagnostic logs and KQL — https://learn.microsoft.com/azure/cosmos-db/monitor-resource-logs
- Troubleshoot 429 — https://learn.microsoft.com/azure/cosmos-db/nosql/troubleshoot-request-rate-too-large
- Troubleshoot query performance — https://learn.microsoft.com/azure/cosmos-db/nosql/troubleshoot-query-performance
- Vector search — https://learn.microsoft.com/azure/cosmos-db/nosql/vector-search
- Emulator — https://learn.microsoft.com/azure/cosmos-db/emulator
- Pricing — https://azure.microsoft.com/pricing/details/cosmos-db/
- Azure Updates (retirements) — https://azure.microsoft.com/updates/

All accessed 2026-12-17.
