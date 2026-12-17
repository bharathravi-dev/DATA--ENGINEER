# Design: FoodRun order analytics and operations platform

## 1. Requirements
**Functional requirements**
- Ingest orders, payments, rider GPS pings and app clickstream from the apps and the Postgres OLTP database.
- Live operations dashboard: orders, delays and rider supply per city, refreshed within a minute.
- Daily finance-grade revenue mart that reconciles to payment gateway settlements within 0.1%.
- Ad-hoc analytics for 200 analysts; ML features for delivery-time prediction.

**Non-functional requirements**
- Volume today: 1 million orders per day, 300 million events per day (clicks + GPS); plan for 10x.
- Freshness: ops dashboard end-to-end latency under 60 seconds; finance mart ready by 06:00 IST.
- Correctness: finance numbers exact and reproducible; ops numbers may be ~1% off for minutes.
- Availability: ops dashboard 99.9%; RPO 15 minutes, RTO 4 hours for the platform.
- Privacy: customer PII (phone, address) masked for analysts; erasure within 30 days (DPDP).

## 2. Estimates
- Events: 300M/day ≈ 3,500 events/s average, ~15,000 events/s at dinner peak (x4). At ~700 bytes each: 210 GB/day raw, ~30 GB/day compressed; ~11 TB per year.
- Orders CDC: 1M orders/day with ~8 updates each ≈ 8M changes/day ≈ 100 changes/s.
- Kafka: ~10 MB/s peak ingress → 12 partitions per high-volume topic gives headroom for 10x consumers; 3 replicas, 7-day retention ≈ 3 x 7 x 210 GB ≈ 4.4 TB.

## 3. Architecture
```
apps --events--> API gateway -> Kafka (clicks, gps, payments)  --+--> Spark Structured Streaming -> Delta bronze/silver
Postgres OLTP --Debezium CDC--> Kafka (orders.*)                 |        -> gold_ops_minute (Delta) -> Databricks SQL -> ops dashboard
                                                                 +--> raw archive (bronze, append-only, kept 2 years)
nightly: Workflows/Airflow -> batch jobs on silver -> gold finance marts (dbt) -> reconciliation -> BI
features: silver -> feature tables (point-in-time) -> online store (Redis) for the ETA model
governance: Unity Catalog (lineage, masks, row filters), quality checks between layers, monitors -> PagerDuty
```

## 4. Key decisions and trade-offs
- **Lakehouse (Delta + Databricks SQL) instead of** a separate warehouse: one copy of data for streaming, batch and ML; the trade-off is more platform engineering than a fully managed warehouse.
- **Spark Structured Streaming instead of Flink**: the team already knows Spark and minute-level latency is enough; Flink would win for sub-second, complex event processing.
- **Kappa-ish**: the same Delta tables serve streaming and batch; nightly batch restates yesterday from bronze for exactness (late GPS pings from phones offline).
- Why not query Postgres directly for the dashboard? It would load the OLTP database and couple analytics to the app schema.

## 5. Schema evolution
- Avro + a schema registry on Kafka with BACKWARD compatibility; producers can add optional fields, never rename.
- Delta tables use additive schema evolution in bronze; silver has an explicit schema and a data contract with the app team; breaking changes go through a new versioned topic.

## 6. Failure handling and idempotency
- Streaming jobs use checkpoints; sinks are idempotent (Delta MERGE on order_id + LSN, foreachBatch with batch ids).
- Bad records go to a dead-letter table with the reason; retries with exponential backoff for external calls.
- Batch jobs overwrite whole partitions (replaceWhere) so a rerun is safe; backfill = rerun for a date range from bronze; replay = reset the stream checkpoint to an offset/timestamp.

## 7. Security
- PII columns tagged in Unity Catalog with masks; row-level filters by city for regional ops teams.
- Private endpoints for storage and Kafka; encryption at rest with customer-managed keys; TLS in transit; IAM roles per job (least privilege), no long-lived keys.

## 8. Monitoring
- Freshness and volume monitors per gold table (alert if ops gold is more than 5 minutes behind); data quality checks between layers; Kafka consumer lag alerts.
- SLOs: ops dashboard freshness < 2 minutes for 99% of minutes; finance mart by 06:00 on 99% of days.

## 9. Cost
- Storage: ~11 TB/year at ~$0.023 per GB-month ≈ $250/month in year one ⚠️ VERIFY prices.
- Compute dominates: one always-on streaming cluster (~$3-5k/month) + nightly batch on job clusters/serverless + a SQL warehouse with auto-stop. Tag everything by team for showback.

## 10. Evolution to 10x
- Partition Kafka topics and Delta tables for 10x (liquid clustering on city/date); move the ops dashboard to a real-time OLAP store (Pinot/ClickHouse) if sub-second slice-and-dice is needed.
