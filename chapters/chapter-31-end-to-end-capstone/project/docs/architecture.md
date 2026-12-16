# FoodRun Orders Platform: architecture

## Context
FoodRun's app writes orders, customers and restaurants to **Postgres**. The mobile and web apps send **clickstream events**. A partner sends **customer ratings** through a REST API. Leadership wants a daily operations view that is correct (it matches the source system), fresh (by 06:00 IST), and explainable (every number traces to a source).

## Diagram
```mermaid
flowchart LR
  subgraph Sources
    PG[(Postgres<br/>orders, customers,<br/>restaurants)]
    APP[Mobile / web apps]
    API[Ratings REST API]
  end
  subgraph Streaming
    DBZ[Debezium on<br/>Kafka Connect]
    K[(Kafka<br/>foodrun.public.*<br/>app.events)]
  end
  subgraph Lakehouse["Lakehouse (Delta Lake)"]
    B[(bronze.kafka_raw<br/>bronze.ratings_raw)]
    S[(silver: orders, restaurants,<br/>customers_scd2, events, ratings<br/>+ quarantine tables)]
  end
  subgraph Warehouse["Warehouse (DuckDB + dbt)"]
    STG[staging views]
    M[(marts: fct_orders, dim_customer,<br/>dim_restaurant, fct_events,<br/>agg_daily_city, agg_funnel_daily)]
    DQ[(ops.dq_results)]
  end
  DASH[Ops dashboard]
  ALERT[Slack alerts]
  AF{{Airflow DAG<br/>06:00 IST daily}}

  PG -- WAL / pgoutput --> DBZ --> K
  APP --> K
  K -- Spark Structured Streaming<br/>availableNow --> B
  API -- paged pull, watermark --> B
  B -- streaming read + MERGE --> S
  S -- Parquet snapshot --> STG --> M
  M --> DQ
  M --> DASH
  DQ --> DASH
  AF -.runs.-> B & S & M & DQ & DASH
  AF -.on failure.-> ALERT
```

## Layers and their contracts
| Layer | Holds | Guarantee |
|---|---|---|
| Kafka | Every change and event, 7 days | Ordered per key; replayable |
| Bronze | Exactly what Kafka/the API sent, plus offsets and ingest time | Append-only; never edited; rebuild anything from here |
| Silver | Typed, deduplicated, current state; SCD2 history; quarantined bad records | Idempotent MERGE; out-of-order safe (LSN) |
| Marts | Star schema at stated grains; additive rollups | dbt tests pass; reconciles to Postgres |
| Dashboard | KPIs, trend, funnel, ratings, data checks, run times | Built only after checks pass |

## Key decisions
| Decision | Choice | Why | ADR |
|---|---|---|---|
| How to get changes out of Postgres | Log-based CDC (Debezium) | Captures updates and deletes, no load on app queries, no missed rows | [0001](adr/0001-log-based-cdc.md) |
| Streaming or batch into the lake | Structured Streaming with `availableNow` | Same code for "every 5 minutes" and "once a day"; checkpoints give exactly-once into Delta | [0002](adr/0002-availablenow-streaming.md) |
| Where SCD2 lives | Silver (Spark MERGE) | One place for history; every consumer sees the same versions | [0003](adr/0003-scd2-in-silver.md) |
| Quality gate | Blocking checks after dbt, before the dashboard | Wrong numbers are worse than late numbers | [0004](adr/0004-blocking-quality-gate.md) |

## Non-functional targets
| Target | Value | How it's checked |
|---|---|---|
| Freshness | Data for day D ready by 06:30 IST on D+1 | `freshness` check, 26 h limit |
| Correctness | Orders and delivered revenue equal Postgres for day D | `reconcile` check |
| Recovery | Any task rerunnable; replay from bronze gives identical results | `ops/drills.py replay` |
| Data loss | None during a CDC outage up to slot WAL retention | `ops/drills.py cdc-outage` |
| Run time | Under 3 minutes per day locally | `lake/_runs/*.jsonl`, dashboard panel |

## Scale path
Local: about 160 orders and 2,500 events a day. At 1M orders and 50M events a day the same design holds with: Kafka partitions by key (≥ 12), Spark on a cluster with the stream running continuously (`processingTime='1 minute'`), silver tables clustered on keys and dates, the warehouse moved to Snowflake/BigQuery/Databricks SQL reading Delta or Iceberg directly (no Parquet copy), and dbt incremental models for the facts.
