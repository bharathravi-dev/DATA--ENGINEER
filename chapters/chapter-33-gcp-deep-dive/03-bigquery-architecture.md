# 03: BigQuery Architecture

> BigQuery separates storage (columnar files in Google's distributed file system) from compute (thousands of workers called **slots**), joined by a petabit network. You never size a cluster; you choose how to pay for slots and how to lay out tables so queries read less.

---

## 1. The pieces
| Layer | What it is | Why you care |
|---|---|---|
| Storage | Capacitor columnar format on Colossus, replicated in the region | Reads only the columns a query names |
| Compute | **Slots**: units of CPU + memory, assigned per query stage by the Dremel engine | More slots = more parallel work; slot-time is what editions bill |
| Shuffle | In-memory shuffle tier between stages | Joins and GROUP BY at scale without spilling to your disks |
| Network | Jupiter (petabit) | Storage and compute can be separate without being slow |
| Control | Metadata, jobs, IAM, the optimizer | Dry runs, caching, `INFORMATION_SCHEMA` |

## 2. Objects
```
project
└── dataset (has a location; holds IAM, default expiration)
    ├── table (native: managed storage)
    ├── view, materialized view
    ├── external / BigLake table (files in GCS, Iceberg, or other clouds)
    ├── routine (UDF, stored procedure, table function)
    └── model (BigQuery ML)
```

## 3. Partitioning and clustering
| | Partitioning | Clustering |
|---|---|---|
| Splits by | A DATE/TIMESTAMP column (hour, day, month, year), ingestion time, or an integer range | Up to 4 columns, sorted within each partition into blocks |
| Prunes | Whole partitions, known **before** the query runs (dry run shows it) | Blocks, decided while the query runs |
| Limit | 10,000 partitions per table | none practical |
| Good for | Date filters, expiring old data (`partition_expiration_days`), per-day rewrites | High-cardinality filters and join keys (`customer_id`, `city`) |
| Extras | `require_partition_filter = TRUE` refuses queries that would scan everything | Re-clustered automatically, free |

Rule of thumb: partition by the date people filter on, cluster by the 1–4 columns they filter or join on next. Don't partition small tables (under about 1 GB): each partition adds metadata and small files.

## 4. Storage billing
- **Logical** bytes (uncompressed) or **physical** bytes (compressed, includes time travel) per dataset. Physical is often cheaper for well-compressed data; check before switching.
- **Long-term** storage: a table or partition not modified for 90 days costs about half. Rewriting a whole table every day resets that clock; appending new partitions doesn't.
- **Time travel** (2–7 days, default 7) and **fail-safe** (7 more days) protect against bad writes: `FOR SYSTEM_TIME AS OF`.

## 5. Ways to pay for compute
| Model | You pay | Good for |
|---|---|---|
| **On-demand** | Bytes processed, $6.25 per TiB (first 1 TiB a month free) | Spiky, small or unpredictable use |
| **Editions** (Standard, Enterprise, Enterprise Plus) | Slot-hours ($0.04 / $0.06 / $0.10 pay as you go in the US), autoscaling with an optional baseline and 1- or 3-year commitments | Steady heavy use, predictable bills, workload isolation |
Lab 04 shows where the break-even is. Prices are US list prices on the [pricing page](https://cloud.google.com/bigquery/pricing); check your region.

## 6. Features that matter for a data engineer
| Feature | One line |
|---|---|
| Streaming ingestion (Storage Write API) | Rows queryable within seconds; exactly-once with committed streams |
| Change data capture into tables | `_CHANGE_TYPE` upserts through the Storage Write API |
| Continuous queries | A SQL statement that runs forever over new rows and writes to Pub/Sub, Bigtable or a table |
| BigLake / Iceberg tables | Open-format tables in your GCS bucket, governed like native ones |
| BI Engine | In-memory acceleration for dashboards |
| Multi-statement transactions, scripting, procedures | `BEGIN TRANSACTION ... COMMIT`, variables, loops |
| Search indexes, vector search | `SEARCH()` on text and logs; `VECTOR_SEARCH` for embeddings |
| BigQuery ML and AI functions | Train models and call Gemini from SQL (lesson 13) |

## Check yourself
1. Why can BigQuery scale a single query to thousands of workers without you managing a cluster?
2. A table is filtered by `order_date` and then by `customer_id`. How would you partition and cluster it?
3. Why might rewriting a whole table nightly double your storage bill over time?

---

**Next:** [04: BigQuery SQL: Nested Data, QUALIFY and MERGE](04-bigquery-sql-nested-data.md)
