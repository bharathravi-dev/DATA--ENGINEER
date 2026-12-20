# 13: Medallion Architecture: Bronze → Silver → Gold ⭐

> You've built bronze, silver and gold tables in Chapter 6 and you'll build them again in this chapter's mini project. This lesson steps back and states the rules: what each layer holds, what it must guarantee, who may read it, and the mistakes that turn a neat medallion into a mess.

## What you'll learn
- The **lakehouse** idea in one picture
- What belongs in bronze, silver and gold, with FoodRun examples
- The guarantees each layer gives (and the ones it doesn't)
- Naming, ownership and access per layer
- Common anti-patterns and how architects adapt the pattern

---

## 1. The lakehouse in one picture

```
 sources                         one copy of the data in open files (Delta / Iceberg)              users
┌────────────┐   ┌──────────────────────┬──────────────────────┬──────────────────────┐   ┌─────────────────┐
│ app DB     │──►│ BRONZE               │ SILVER               │ GOLD                 │──►│ BI dashboards   │
│ order JSON │   │ raw, as it arrived   │ clean, conformed,    │ business-ready:      │   │ SQL analysts    │
│ Kafka      │   │ + load metadata      │ one row per entity   │ aggregates, marts,   │   │ ML features     │
│ partner CSV│   │ append-only          │ deduplicated, typed  │ metrics              │   │ APIs, reverse   │
└────────────┘   └──────────────────────┴──────────────────────┴──────────────────────┘   │ ETL             │
                    governed by one catalog (Unity Catalog / Glue / Polaris) + one security model  └─────────────────┘
```

A **lakehouse** = cheap object storage + an open table format (ACID, time travel, MERGE) + one catalog for governance + engines for SQL, Python and ML on the same copy. "Medallion" is just the most common way to organise the tables inside it.

---

## 2. The three layers

| | Bronze | Silver | Gold |
|---|---|---|---|
| **Holds** | Data exactly as received, plus `_source_file`, `_ingested_at`, rescued data | Cleaned, typed, deduplicated, joined to reference data; one row per business entity (order, customer) | Aggregates, star schemas (Ch 4), feature tables, metric tables built for a use |
| **FoodRun example** | `bronze.order_events`: every event line, duplicates and all | `silver.orders`: one row per order with its latest status | `gold.daily_city_revenue`, `gold.restaurant_leaderboard`, `gold.fct_orders` + `dim_customer` |
| **Write pattern** | Append only (Auto Loader, COPY INTO) | `MERGE` (upsert), SCD2 for dimensions | Overwrite by partition / `replaceWhere`, `MERGE`, or materialized views |
| **Schema** | Loose; evolves with the source (lesson 09) | Explicit, reviewed | Fixed, documented, a contract |
| **Quality rules** | Almost none: never drop data here | Strong: bad rows quarantined with a reason | Business checks: totals reconcile, no gaps |
| **Who reads it** | Data engineers only (debugging, replays) | Data engineers, analytics engineers, data scientists | Analysts, BI tools, business users, apps |
| **Retention** | Long (it's the replay point), but watch PII | Long | As long as it's used |

### Why keep bronze at all?
Because **you'll get silver wrong**, and when you fix the code you need to rebuild silver from the original data. Bronze is the replay point. It also answers "what exactly did the source send us on 3 March?" when someone disputes a number.

---

## 3. Guarantees: what each layer promises

Write these down for your team; they make the layers useful.

- **Bronze:** every record the source sent is here exactly once per file, with where and when it came from. *Not promised:* correctness, uniqueness, stable schema.
- **Silver:** one row per key; types and formats are standard (UTC timestamps, ISO currency codes); bad records are in a quarantine table, not silently dropped; re-running produces the same result (idempotent).
- **Gold:** numbers match the agreed business definitions (one definition of "revenue", Ch 25's semantic layer); refreshed by an agreed time (an SLA, Ch 26).

---

## 4. Naming, ownership and access

A common Unity Catalog layout (Ch 6 lesson 10):

```
foodrun_prod                 ← catalog per environment (foodrun_dev, foodrun_prod)
├── bronze                   ← schema per layer
│   └── order_events
├── silver
│   ├── orders
│   └── orders_quarantine
└── gold
    ├── daily_city_revenue
    └── restaurant_leaderboard
```

Alternatives: a catalog per domain (`orders`, `riders`, `payments`) with layer schemas inside, the data mesh way (Ch 25). Pick one convention and stick to it.

| Layer | Typical grants |
|---|---|
| Bronze | Pipeline service principal: write. Data engineers: read. Nobody else |
| Silver | Pipeline: write. Engineers, scientists: read. PII columns masked for most (Ch 6 lesson 12) |
| Gold | Pipeline: write. Analysts, BI service accounts: read |

---

## 5. Anti-patterns

| Anti-pattern | Why it hurts | Better |
|---|---|---|
| Cleaning in bronze (dropping bad rows on ingest) | Data lost forever; can't replay | Keep everything; clean in silver with a quarantine table |
| Dashboards reading silver or bronze | Business logic gets copied into 20 dashboards, each slightly different | Build a gold table; one definition |
| A "gold" for every request | Hundreds of near-duplicate tables nobody owns | Shared conformed gold (facts + dimensions); a semantic layer for metrics |
| Full rebuilds of every layer every run | Cost and time grow with history | Incremental: Auto Loader, `MERGE`, Change Data Feed (lesson 15) |
| Silver that isn't idempotent | Re-runs create duplicates | Deterministic dedup + guarded `MERGE` (lesson 08) |
| Layer names as dogma | Teams argue about "is this silver or gold?" | Layers are a guide. Some add a "platinum" or "staging"; some skip gold for ML |

---

## 6. How architects adapt it

- **Streaming:** the same layers, fed continuously (Ch 14). Bronze from Kafka, silver via `foreachBatch` + `MERGE`, gold via streaming aggregates or materialized views.
- **Data mesh:** each domain owns its own bronze → silver → gold and publishes gold as a **data product** (Ch 25).
- **Warehouse + lake:** bronze and silver in the lakehouse, gold served from Snowflake or BigQuery when BI teams require it (Ch 17).
- **Cost:** bronze on cheaper storage tiers after N days; gold small and fast.

---

## Try it
1. For FoodRun's **riders** domain (GPS pings every 5 seconds, shift start/end events, a riders CSV from HR), name one bronze, two silver and two gold tables, with the write pattern for each.
2. A finance analyst wants raw access to bronze "to check the numbers themselves". What do you offer instead, and why?
3. Silver has a bug that dropped all Mumbai orders for a week. Using only the layers, describe how you recover. Which layer makes it possible?
4. Write three "guarantee" sentences for `gold.daily_city_revenue`.

Solutions: [17-solutions.md](17-solutions.md#13-medallion-architecture).

---

**Next:** [14: Apache Iceberg, Apache Hudi, and Choosing a Table Format](14-iceberg-hudi-and-choosing-a-format.md)
