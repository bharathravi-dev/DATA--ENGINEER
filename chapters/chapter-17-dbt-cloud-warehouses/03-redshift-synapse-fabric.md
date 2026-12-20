# 03: Redshift, Synapse and Microsoft Fabric (overview)

> You don't need to master all warehouses. Know what makes each one different, what you tune, and how SQL moves between them.

## What you'll learn
- Amazon Redshift: provisioned RA3 vs Serverless, distribution and sort keys, Spectrum
- Azure Synapse Analytics: dedicated vs serverless SQL pools
- Microsoft Fabric: OneLake, Lakehouse and Warehouse, capacity units
- Porting SQL between warehouses (and why automatic translation needs review)

**Lab:** [project/labs/lab_03_sql_dialects.py](project/labs/lab_03_sql_dialects.py) · output [results/labs/lab_03_sql_dialects.txt](project/results/labs/lab_03_sql_dialects.txt)

⚠️ NOT RUN on the real services. The lab translates one query with sqlglot; the service details follow vendor docs as of 2026 ⚠️ VERIFY.

---

## 1. Amazon Redshift
Redshift is a massively parallel (MPP) PostgreSQL-derived warehouse.
- **Provisioned RA3 nodes**: compute nodes with Redshift Managed Storage on S3 (storage scales separately). A leader node plans; compute nodes split into slices that each hold part of every table.
- **Redshift Serverless**: capacity in RPUs (Redshift Processing Units), billed per second while queries run, with a base capacity setting.
- **Distribution style** decides which slice holds each row, which decides how much data moves during joins:
  | Style | Use for |
  |---|---|
  | `AUTO` (default) | Let Redshift choose (it starts ALL for small tables, EVEN as they grow) |
  | `KEY` | Big fact table and its biggest dimension, distributed on the join key, so joins are local |
  | `ALL` | Small dimensions copied to every node |
  | `EVEN` | Round-robin when there is no good join key |
- **Sort keys** give zone maps (min/max per 1 MB block): the same pruning as micro-partitions. Compound sort key on `(order_date, restaurant_city)` for date-filtered dashboards.
- `VACUUM` and `ANALYZE` (mostly automatic now) re-sort and refresh statistics after many deletes and updates.
- **Spectrum** queries files on S3 (Parquet, Iceberg via the Glue catalog) from Redshift; **zero-ETL integrations** replicate Aurora/RDS/DynamoDB into Redshift; **concurrency scaling** adds clusters when queries queue; **data sharing** gives other clusters live read access without copies.
```sql
CREATE TABLE fct_orders (
  order_id BIGINT, restaurant_id INT, order_date DATE, restaurant_city VARCHAR(40), amount_rupees DECIMAL(12,2)
) DISTKEY (restaurant_id) COMPOUND SORTKEY (order_date, restaurant_city);
COPY fct_orders FROM 's3://foodrun-lake/gold/fct_orders/' IAM_ROLE 'arn:aws:iam::123456789012:role/redshift' FORMAT AS PARQUET;
```

## 2. Azure Synapse Analytics
- **Dedicated SQL pool** (formerly Azure SQL Data Warehouse): provisioned MPP with 60 distributions; you choose `HASH(col)`, `ROUND_ROBIN` or `REPLICATE` per table (the same idea as Redshift's KEY/EVEN/ALL); sized in DWUs; can be paused. Clustered columnstore indexes are the default storage.
- **Serverless SQL pool**: pay per TB processed, queries files in ADLS (`OPENROWSET`) without loading. Good for exploration and a logical data warehouse over the lake.
- Synapse also bundles Spark pools and Data Factory-style pipelines.
- Microsoft now positions **Fabric** as the successor for new projects; existing Synapse dedicated pools keep running. ⚠️ VERIFY current roadmap before recommending Synapse for new work.

## 3. Microsoft Fabric
- **OneLake**: one tenant-wide data lake; every Fabric item stores tables as **Delta** (Chapter 7) in OneLake, so Spark, SQL and Power BI read the same files. **Shortcuts** point to data in ADLS, S3 or GCS without copying.
- **Lakehouse**: Spark-first item with Delta tables plus an automatic read-only SQL analytics endpoint.
- **Warehouse**: T-SQL-first item with full DML and multi-table transactions, also stored as Delta.
- Power BI **Direct Lake** mode reads Delta files directly, no import or DirectQuery.
- Pricing: a **capacity** (F2, F4 ... F2048 capacity units) shared by all workloads, with smoothing and throttling when you exceed it.
- Fabric Data Factory (pipelines, dataflows), real-time intelligence (eventstreams, KQL databases) and data science live in the same workspace.

## 4. Porting SQL between warehouses
Lab 03 translates one query (top 3 cities per month with `QUALIFY` and `LIMIT`) from DuckDB into five dialects with sqlglot. Highlights:
- Snowflake, BigQuery, Databricks and Redshift keep `QUALIFY`; T-SQL (Synapse, Fabric) has no QUALIFY, so the query becomes a subquery.
- BigQuery uses `TIMESTAMP_TRUNC(ordered_at, MONTH)`.
- The T-SQL output is **wrong**: `TOP 50` was applied inside the subquery before the `rnk <= 3` filter, `GROUP BY 1, 2` is not valid T-SQL, and `INTERVAL '90' DAY` is not T-SQL. Automatic translation speeds migrations up, but every translated query needs tests (row counts and sums compared on both systems, as in the Chapter 17 mini project).
- dbt's cross-database macros (`{{ dbt.date_trunc('month', 'ordered_at') }}`, `{{ dbt.dateadd(...) }}`) let one project compile correctly for different adapters.

## 5. Which one when
| Situation | Typical choice |
|---|---|
| AWS shop, heavy predictable BI, many joins | Redshift (provisioned RA3 or Serverless) |
| Microsoft / Power BI shop, new platform | Fabric (Warehouse or Lakehouse) |
| Existing Synapse dedicated pool | Keep, plan Fabric migration ⚠️ VERIFY |
| Multi-cloud, low-ops, strong data sharing | Snowflake |
| GCP, serverless, spiky workloads | BigQuery |
| Lakehouse with Spark + SQL on open formats | Databricks SQL warehouses (Chapter 18) |

## 6. Interview answer
> "All of them are MPP columnar engines that prune with min/max metadata; what differs is what you tune. In Redshift and Synapse dedicated pools I choose distribution (key, all/replicate, even/round robin) to keep joins local and sort keys for pruning. Fabric stores everything as Delta in OneLake and bills a shared capacity. When porting SQL I use dbt cross-database macros or a translator like sqlglot as a start, and I verify results on both systems."

---

**Next:** [04: dbt Models, Sources and ref()](04-dbt-models-sources-ref.md)
