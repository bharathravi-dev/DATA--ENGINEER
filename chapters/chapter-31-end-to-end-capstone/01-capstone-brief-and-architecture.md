# 01: The Capstone Brief and Architecture

> One project that uses almost everything in this course, runs on your laptop, and gives you a 10-minute interview story with real numbers. You build the FoodRun Orders Platform: CDC from Postgres, clickstream and a REST API into a Delta lakehouse, dbt marts, data-quality gates, an Airflow DAG, a dashboard, CI and failure drills.

**Code:** all of [project/](project/). Design doc: [project/docs/architecture.md](project/docs/architecture.md).

---

## 1. The brief
> "Every morning by 06:30 I need yesterday's orders, revenue, cancellations, ratings and app conversion, by city. It must match the orders database exactly. City is the customer's city *when they ordered*. If something breaks, I want to know before I open the dashboard."
> (FoodRun Head of Operations)

Turn that into requirements before you touch code (Ch 28):
| Requirement | Type | How the platform meets it |
|---|---|---|
| Ready by 06:30 IST | Freshness SLA | DAG at 06:00; ~2 min run; `freshness` check |
| Matches the orders DB exactly | Correctness | Log-based CDC; `reconcile` check against Postgres |
| City at time of order | History | SCD2 `customers_scd2` + point-in-time join in `fct_orders` |
| Ratings and app conversion | More sources | REST API pull; Kafka clickstream |
| "Know before I open it" | Observability | Blocking checks, alerts, run log, data-checks panel |

## 2. The architecture
```
 Postgres ──WAL──► Debezium ──► Kafka ──► Spark Structured Streaming ──► bronze (Delta)
 apps ─────────────────────────► Kafka ┘                                     │
 Ratings API ──paged pull, watermark────────────────────────────────────────►┘
                                                                              ▼
                                       silver (Delta): MERGE, SCD2, dedupe, quarantine
                                                                              ▼
                               Parquet snapshot ─► dbt on DuckDB: staging ─► marts
                                                                              ▼
                                      quality gate ─► ops dashboard     alerts ◄─ any failure
                                    (all of it scheduled by one Airflow DAG, 06:00 IST)
```
The rendered diagram (Mermaid) is in [architecture.md](project/docs/architecture.md).

## 3. Why these pieces
| Piece | Chosen | Course chapter | Alternatives you can name in interviews |
|---|---|---|---|
| Source DB | Postgres 17 | 1 | MySQL, SQL Server, Oracle |
| CDC | Debezium 3.7 on Kafka Connect | 14 | AWS DMS, Fivetran/Airbyte, Datastream (GCP), Flink CDC |
| Event bus | Kafka 4.1 (KRaft) | 13 | Kinesis, Event Hubs, Pub/Sub, Redpanda, Confluent Cloud |
| Processing | Spark 4.0 Structured Streaming | 8–11, 14 | Flink, Databricks DLT/Lakeflow, Beam/Dataflow |
| Table format | Delta Lake 4.0 | 6, 25 | Iceberg, Hudi |
| Warehouse | DuckDB + dbt 1.12 | 17 | Snowflake, BigQuery, Databricks SQL, Redshift |
| Orchestration | Airflow 3.4 | 16 | Dagster, Prefect, Databricks Workflows, ADF |
| Quality | dbt tests + Python gate | 20 | Great Expectations, Soda, DLT expectations |
| Dashboard | Static HTML from marts | 30 | Power BI, Looker, Superset |
| CI | ruff + pytest + dbt parse + DAG import | 19 | Any CI; same steps |

## 4. What runs where
| In Docker (`docker-compose.yml`) | On your machine (Python venv) |
|---|---|
| Postgres (logical WAL on) | `source/app_sim.py`, `events_producer.py`, `ratings_api.py` |
| Kafka (one KRaft node) | `pipeline/` (Spark + Delta), `warehouse/` (dbt + DuckDB) |
| Kafka Connect with the Debezium plugin | `dashboard/`, `ops/drills.py`, Airflow (own venv) |

## 5. Lessons in this chapter
02 stack → 03 sources and CDC → 04 bronze → 05 API → 06 silver → 07 dbt → 08 quality → 09 Airflow → 10 dashboard → 11 tests and CI → 12 observability and drills → 13 cloud → 14 presenting it.

## Check yourself
1. Which requirement forces SCD2, and which forces log-based CDC?
2. Why is there a quality gate *between* dbt and the dashboard?
3. Name the cloud equivalent of each box for one cloud you know.

---

**Next:** [02: The Local Stack (Docker Compose)](02-local-stack-docker-compose.md)
