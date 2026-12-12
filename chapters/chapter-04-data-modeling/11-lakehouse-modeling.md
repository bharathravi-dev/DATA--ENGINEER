# 11: Modeling on the Lakehouse (Delta Lake / Databricks) ⭐

> How the concepts from files 04–10 become real tables on **Databricks + Delta Lake**, your course platform. The SQL here is Databricks SQL (not run in this environment). The PostgreSQL versions of the same logic are verified in files 04–08 and 15.

## What you'll learn
- Mapping Bronze/Silver/Gold to concrete table designs for the shop data
- Keys on Delta: identity columns vs hash keys; informational PK/FK constraints
- Incremental loads: `MERGE` for dimensions and facts, Change Data Feed, idempotency
- Physical design: liquid clustering vs partitioning, file sizes, `OPTIMIZE`
- Schema evolution, constraints and data quality expectations
- Unity Catalog naming and governance for models
- Streaming tables and materialized views (Lakeflow Declarative Pipelines)

---

## 1. Medallion design for the shop data

| Layer | Table | Grain / content | How it's loaded |
|---|---|---|---|
| Bronze | `bronze.shop_orders_raw` | Raw CDC/JSON records + `_ingested_at`, `_source_file` | Auto Loader (append) |
| Bronze | `bronze.shop_customers_raw` | Raw customer changes | Auto Loader (append) |
| Silver | `silver.orders` | One row per order (latest state), typed, deduped | `MERGE` on `order_id` |
| Silver | `silver.order_items` | One row per order line | `MERGE` on `(order_id, product_id)` |
| Silver | `silver.customers_history` | SCD2 versions of each customer | SCD2 `MERGE` / `AUTO CDC … STORED AS SCD TYPE 2` |
| Gold | `gold.dim_date`, `gold.dim_customer`, `gold.dim_product` | Conformed dimensions | Rebuild (date) / MERGE |
| Gold | `gold.fact_sales` | One row per order line | Incremental `MERGE` or `REPLACE WHERE` by date |
| Gold | `gold.agg_sales_monthly`, `gold.obt_sales` | Aggregates / wide tables for BI | Materialized views |

Unity Catalog naming: `catalog.schema.table`, e.g. `prod.gold.fact_sales`, with separate catalogs per environment (`dev`, `test`, `prod`) or per domain.

---

## 2. Keys on Delta Lake

```sql
-- Databricks: identity surrogate key (unique and increasing, but NOT consecutive)
CREATE TABLE gold.dim_customer (
  customer_key   BIGINT GENERATED ALWAYS AS IDENTITY,
  customer_id    INT NOT NULL,
  customer_name  STRING,
  city           STRING,
  valid_from     DATE NOT NULL,
  valid_to       DATE NOT NULL,
  is_current     BOOLEAN NOT NULL,
  CONSTRAINT dim_customer_pk PRIMARY KEY (customer_key)        -- informational (NOT enforced)
) CLUSTER BY (customer_id);
```
```sql
-- Databricks: hash surrogate key: deterministic, so fact and dimension pipelines can compute it independently
SELECT xxhash64(customer_id, valid_from) AS customer_key, *           -- or md5(concat_ws('|', ...)), sha2(…, 256)
FROM silver.customers_history;
```
| | Identity column | Hash key |
|---|---|---|
| Parallel/distributed loads | Serialised per table write | ✅ Fully parallel |
| Fact load needs a lookup join? | Yes | No (compute the same hash) |
| Size | 8-byte BIGINT | BIGINT (`xxhash64`) or a 32/64-character string (md5/sha2) |
| Collision risk | None | Very low (`xxhash64` 64-bit: fine for billions; use sha2 for stricter needs) |
| Reproducible after a rebuild | ❌ New numbers | ✅ Same keys |

⚠️ **PK/FK constraints in Unity Catalog are informational**: they document the model and help some optimizations and BI tools, but **duplicates are not rejected**. Enforce uniqueness in the pipeline (dedupe before `MERGE`, plus tests).
Enforced on Delta: `NOT NULL` and `CHECK` constraints:
```sql
-- Databricks
ALTER TABLE gold.fact_sales ADD CONSTRAINT positive_qty CHECK (quantity > 0);
ALTER TABLE gold.fact_sales ALTER COLUMN date_key SET NOT NULL;
```

---

## 3. Incremental loads with MERGE

### Dimension (SCD1 attributes)
```sql
-- Databricks
MERGE INTO gold.dim_product t
USING silver.products s
ON t.product_id = s.product_id
WHEN MATCHED AND (t.product_name <> s.product_name OR t.category <> s.category) THEN
  UPDATE SET t.product_name = s.product_name, t.category = s.category
WHEN NOT MATCHED THEN
  INSERT (product_id, product_name, category) VALUES (s.product_id, s.product_name, s.category);
```
For SCD2, see [file 07, section 8](07-slowly-changing-dimensions.md#8-scd2-on-other-platforms) (the MERGE with the UNION trick, or `AUTO CDC … STORED AS SCD TYPE 2`).

### Facts: two idempotent patterns
```sql
-- Databricks: (a) MERGE on the grain key (good for late or changed rows)
MERGE INTO gold.fact_sales t
USING (
  SELECT … FROM silver.order_items i JOIN silver.orders o USING (order_id)
  WHERE o._updated_at >= current_date() - INTERVAL 3 DAYS          -- lookback window for late data
) s
ON t.order_id = s.order_id AND t.product_key = s.product_key
WHEN MATCHED THEN UPDATE SET *
WHEN NOT MATCHED THEN INSERT *;

-- Databricks: (b) replace a whole date slice (simple and fast for daily batch facts)
INSERT INTO gold.fact_sales REPLACE WHERE date_key BETWEEN 20260301 AND 20260331
SELECT … FROM silver.order_items i JOIN silver.orders o USING (order_id)
WHERE o.order_date BETWEEN '2026-03-01' AND '2026-03-31';
```
Both are **idempotent**: rerunning a day or a month gives the same result, which makes reruns and backfills safe (Chapters 1–3 all lean on this idea).

### Change Data Feed: process only what changed
```sql
-- Databricks
ALTER TABLE silver.orders SET TBLPROPERTIES (delta.enableChangeDataFeed = true);
SELECT * FROM table_changes('silver.orders', 42)          -- changes since table version 42
WHERE _change_type IN ('insert', 'update_postimage');
```
CDF lets Gold pipelines read **only the rows that changed in Silver**, instead of rescanning everything.

---

## 4. Physical design: clustering, partitioning, files

| Technique | What it does | Use when |
|---|---|---|
| **Liquid clustering** `CLUSTER BY (cols)` | Co-locates data by the given columns; can be changed later; incremental | **The default recommendation** for new Delta tables (facts: the date key + a frequent filter; dimensions: the natural key) |
| `PARTITIONED BY (col)` | Physical folders per value | Only for very large tables with a low-cardinality filter column (a date), and partitions ≥ ~1 GB each |
| `OPTIMIZE` (+ `ZORDER BY` for non-liquid tables) | Compacts small files; clusters data | Scheduled maintenance (predictive optimization can automate it) |
| `VACUUM` | Removes old unreferenced files | Scheduled; keep ≥ 7 days for time travel |

Modeling guidance for lakehouses:
- **Small dimensions** (< a few GB) don't need partitioning. Spark **broadcasts** them in joins.
- **Facts**: cluster on `date_key` (most queries filter on time) and a common filter (`customer_key`, `store_key`).
- **Avoid over-partitioning** (`PARTITIONED BY customer_id` creates millions of tiny files: the small-file problem).
- Wide OBTs work well on Delta/Photon (columnar storage + data skipping), so the "denormalize for speed" argument is even stronger here.

---

## 5. Schema evolution, quality, governance

```sql
-- Databricks: allow new source columns to flow into Silver (controlled)
SET spark.databricks.delta.schema.autoMerge.enabled = true;     -- or MERGE WITH SCHEMA EVOLUTION
-- Gold tables should change deliberately: ALTER TABLE … ADD COLUMNS (…) after review

-- Databricks: data quality expectations in Lakeflow Declarative Pipelines (DLT)
CREATE OR REFRESH MATERIALIZED VIEW gold.fact_sales_mv (
  CONSTRAINT valid_customer EXPECT (customer_key IS NOT NULL) ON VIOLATION DROP ROW,
  CONSTRAINT positive_amount EXPECT (sales_amount >= 0) ON VIOLATION FAIL UPDATE
) AS SELECT … ;

-- Databricks: governance on models
COMMENT ON TABLE gold.fact_sales IS 'Grain: one row per order line. Source: silver.order_items + silver.orders.';
ALTER TABLE gold.dim_customer ALTER COLUMN customer_name COMMENT 'Customer full name (SCD1)';
GRANT SELECT ON TABLE prod.gold.fact_sales TO `analysts`;
```
Document the **grain** in the table comment, and tag PII columns (Unity Catalog tags, column masks; syllabus Chapter 13).

---

## 6. Streaming tables & materialized views

In **Lakeflow Declarative Pipelines** (formerly DLT), you declare tables and Databricks manages the incremental processing:
```sql
-- Databricks
CREATE OR REFRESH STREAMING TABLE bronze.orders_raw AS
SELECT *, current_timestamp() AS _ingested_at FROM STREAM read_files('/Volumes/prod/landing/orders/', format => 'json');

CREATE OR REFRESH MATERIALIZED VIEW gold.agg_sales_monthly AS
SELECT d.year_month, p.category, SUM(f.sales_amount) AS revenue
FROM gold.fact_sales f JOIN gold.dim_date d USING (date_key) JOIN gold.dim_product p USING (product_key)
GROUP BY ALL;
```
| Object | Use for |
|---|---|
| Streaming table | Append-heavy ingestion (Bronze), incremental Silver |
| Materialized view | Gold aggregates and joins, refreshed incrementally where possible |
| `AUTO CDC` / `APPLY CHANGES` | SCD1/SCD2 dimensions from CDC feeds |

---

## Common mistakes
1. Assuming Unity Catalog PK constraints stop duplicates
2. Partitioning small tables, or by high-cardinality columns
3. Non-idempotent fact loads (plain `INSERT INTO` on reruns)
4. Uncontrolled schema evolution reaching Gold tables
5. No documented grain, comments or owners on Gold tables
6. Rebuilding huge facts daily instead of incremental MERGE / REPLACE WHERE

## Interview questions
1. How do you implement a star schema on Delta Lake?
2. Identity columns vs hash keys on Databricks?
3. Are primary keys enforced in Delta / Unity Catalog?
4. How do you make a fact table load idempotent on Delta?
5. Liquid clustering vs partitioning: when do you use each?
6. What is Change Data Feed, and how does it help modeling pipelines?
7. Which layer holds SCD2 history in your medallion design?

## Try it yourself (answers in [18-solutions.md](18-solutions.md#11-lakehouse-modeling))
1. Write the Databricks DDL for `gold.fact_sales` (columns from file 04) with liquid clustering and two CHECK constraints.
2. Write a `REPLACE WHERE` statement that reloads only 2026-03-05's slice of `gold.fact_sales`.
3. Explain how you'd compute `customer_key` in the fact pipeline without joining to `dim_customer` (hint: hash keys plus the SCD2 validity rule).

**Next:** [12-nosql-and-other-models.md](12-nosql-and-other-models.md)
