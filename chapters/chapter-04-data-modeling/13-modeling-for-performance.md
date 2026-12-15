# 13: Modeling for Performance & Cost

## What you'll learn
- How modeling decisions drive query speed and cloud cost
- Normalize vs denormalize trade-offs, revisited for columnar engines
- Physical design per platform: partitioning, clustering, distribution, sort keys
- Aggregates, materialized views and pre-computation
- Data types, keys and file layout choices
- A performance checklist for reviewing a model

---

## 1. Why the model matters for performance

On columnar warehouses and lakehouses, **cost ≈ data scanned + compute time**. A model decides:
| Decision | Performance effect |
|---|---|
| **Grain** | Too fine for the question → scanning billions of rows for a monthly KPI (add aggregates); too coarse → you can't answer at all |
| **Number of joins** | Each join is a potential shuffle (Spark) or a large hash join |
| **Width of fact rows** | Text columns in facts bloat every scan (move them to dimensions) |
| **Key types** | Integer keys join and compress far better than long strings |
| **Physical layout** | Partitioning/clustering lets engines **skip** most files |
| **Pre-computation** | Aggregates and materialized views turn repeated heavy queries into cheap lookups |

---

## 2. Normalize vs denormalize, on modern engines

| Pattern | Speed | Maintenance | Use for |
|---|---|---|---|
| 3NF (many joins) | Slowest for analytics | Easiest updates | OLTP sources, integration layers |
| **Star schema** | Fast: small dimensions get **broadcast** (Spark) or hash-joined cheaply | Moderate | **The default analytical model** |
| Snowflake | Slightly slower (extra joins) | Shared hierarchies in one place | Rarely needed |
| OBT / wide table | Fastest for its intended queries (no joins; column pruning) | Rebuilds on dimension changes; redundancy | Hot dashboards, ML features |

**Rule of thumb:** keep **stars** as the governed core; add **OBTs and aggregates** where measured query patterns justify them.

---

## 3. Physical design by platform

| Platform | Main layout tools | Modeling guidance |
|---|---|---|
| **Databricks / Delta** | Liquid clustering (`CLUSTER BY`), partitioning, `OPTIMIZE`, data skipping stats, Photon | Cluster facts by date + a frequent filter; leave small dims unpartitioned (broadcast); avoid tiny files |
| **Snowflake** | Automatic micro-partitions; optional **clustering keys** on huge tables; search optimization; result cache | Load facts in date order (natural clustering); add clustering keys only for multi-TB tables with selective filters |
| **BigQuery** | `PARTITION BY` date/ingestion time/integer range; `CLUSTER BY` up to 4 columns; `require_partition_filter` | Partition facts by date, cluster by common filters; nested/repeated fields (STRUCT/ARRAY) can replace some joins |
| **Redshift** | **DISTKEY / DISTSTYLE**, **SORTKEY**, materialized views | DISTKEY on the most common large join key (fact + big dim); `DISTSTYLE ALL` for small dims; sort key = date |
| **Synapse / Fabric** | Hash/round-robin/replicated distribution, columnstore, partitions | Replicate small dims; hash-distribute facts on a join key |
| **PostgreSQL** (small warehouses) | B-tree/BRIN indexes, declarative partitioning | Index FK columns on facts; BRIN on date for append-only facts |

Details per platform: [Chapter 1's database-commands](../chapter-01-sql/database-commands/README.md).

---

## 4. Pre-computation: aggregates & materialized views

| Option | Freshness | Effort |
|---|---|---|
| Aggregate tables (file 08) | Rebuilt by your pipeline | You manage them |
| Materialized views (Databricks, Snowflake, BigQuery, Redshift) | Refreshed by the platform (often incrementally) | Low |
| BI-tool aggregations / extracts (Power BI, Tableau) | Scheduled refresh | Low, but logic lives in the BI tool |
| OLAP cubes (SSAS, Kylin) | Scheduled | High (legacy) |

Pick aggregate grains from **real query logs**: the top dashboards' group-bys (e.g. `day × store × category`).

---

## 5. Data types & key choices

| Choice | Better | Why |
|---|---|---|
| Surrogate keys | `INT`/`BIGINT` (or a 64-bit hash) | Faster joins, better compression than 32-character strings |
| Money | `DECIMAL(18,2)` | Exact; compresses well |
| Flags | `BOOLEAN` | Tiny |
| Dates | `DATE` / integer `date_key` | Pruning, partitioning |
| Text in facts | Avoid: move it to dimensions | Facts stay narrow |
| Low-cardinality strings in dims | Fine (dictionary encoding in Parquet/Delta) | Compresses to almost nothing |

---

## 6. Performance review checklist for a model

- [ ] The grain is documented and as atomic as needed (plus aggregates for hot coarse queries)
- [ ] Facts are narrow: keys + measures + degenerate dims; no long text
- [ ] Dimensions are flat (star), and small dimensions are broadcastable
- [ ] Integer/hash surrogate keys; join keys have matching types on both sides
- [ ] Facts are partitioned/clustered by the main date filter (and one more frequent filter)
- [ ] No over-partitioning; files are hundreds of MB; compaction is scheduled
- [ ] Hot dashboards use aggregates/materialized views, reconciled with the detail
- [ ] Incremental loads (MERGE / REPLACE WHERE) instead of full rebuilds
- [ ] Queries in the BI layer filter on partition/cluster columns (sargable: Chapter 1, file 14)

---

## Common mistakes
1. Text-heavy fact tables
2. String natural keys as join keys on billion-row facts
3. Partitioning by high-cardinality columns
4. One giant OBT for every purpose
5. Aggregates nobody uses (build them from evidence)
6. Ignoring distribution in MPP warehouses (Redshift/Synapse), which causes data shuffles on every join

## Interview questions
1. How do modeling choices affect query cost on Snowflake/BigQuery/Databricks?
2. When would you denormalize into a wide table?
3. Explain distribution and sort keys in Redshift.
4. How do you decide which aggregate tables to build?
5. Why prefer integer surrogate keys for joins?

## Try it yourself (answers in [18-solutions.md](18-solutions.md#13-modeling-for-performance))
1. A dashboard queries `fact_sales` (5 billion rows) for "revenue by day by store for the last 90 days" every 5 minutes. Propose two model or physical changes.
2. Choose DISTKEY/SORTKEY settings for `fact_sales`, `dim_customer` (50M rows) and `dim_date` on Redshift.
3. Which columns would you cluster `gold.fact_sales` by on Databricks, given that most queries filter by date and region?

**Next:** [14-naming-documentation-contracts.md](14-naming-documentation-contracts.md)
