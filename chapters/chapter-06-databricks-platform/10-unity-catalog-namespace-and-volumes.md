# 10: Unity Catalog: the namespace and volumes ⭐

> **Unity Catalog** (UC) is the part of Databricks that knows **what data exists, where it lives and who may use it**. Every table, view, volume and function you create has a three-part name in it, like `foodrun_dev.bronze.orders`. This lesson is about that structure: how to organise a lakehouse into catalogs and schemas, and how to find things. Lessons 11 and 12 cover storage and permissions.

## What you'll learn
- The UC hierarchy: metastore → catalog → schema → objects
- Three-level names, and `USE CATALOG` / `USE SCHEMA`
- How to design catalogs and schemas (by environment, by layer)
- The objects a schema can hold: tables, views, volumes, functions, models
- How to explore: Catalog Explorer, `SHOW`, `DESCRIBE`, `information_schema`
- What `hive_metastore` is and why you'll see it in old code

---

## 1. The hierarchy

Think of a library:

| Library | Unity Catalog | FoodRun example |
|---|---|---|
| The whole library system of a city | **Metastore** (one per cloud region for your account) | (set up by the admin) |
| One building | **Catalog** | `foodrun_dev` |
| One floor | **Schema** (also called a database) | `bronze` |
| Books, shelves of loose papers, ... | **Tables, views, volumes, functions, models** | `orders`, `landing` |

```
metastore (region)
└── foodrun_dev                    catalog
    ├── raw                        schema
    │   ├── landing                volume  (files)
    │   ├── checkpoints            volume
    │   └── reference              volume
    ├── bronze
    │   └── orders                 table
    ├── silver
    │   └── orders                 table
    └── gold
        └── daily_city_revenue     table / view
```

This is exactly what the project's [00_unity_catalog_setup.sql](project/databricks/00_unity_catalog_setup.sql) creates (⚠️ NOT RUN YET):

```sql
CREATE CATALOG IF NOT EXISTS foodrun_dev COMMENT 'FoodRun learning lakehouse (dev)';
CREATE SCHEMA  IF NOT EXISTS foodrun_dev.raw    COMMENT 'Files exactly as they arrive';
CREATE SCHEMA  IF NOT EXISTS foodrun_dev.bronze COMMENT 'Raw data as tables, nothing removed';
CREATE SCHEMA  IF NOT EXISTS foodrun_dev.silver COMMENT 'Clean, de-duplicated, joined';
CREATE SCHEMA  IF NOT EXISTS foodrun_dev.gold   COMMENT 'Business-ready aggregates';
```

One metastore is shared by all the workspaces in a region, so the same table is visible from every workspace that is allowed to see its catalog. An admin can **bind** a catalog to chosen workspaces only (for example, `foodrun_prod` only in the production workspace) (⚠️ VERIFY the setting name).

---

## 2. Three-level names

Every object has a full name: `catalog.schema.object`.

```sql
SELECT * FROM foodrun_dev.bronze.orders;           -- always works, from anywhere
```

Typing the full name every time is tiring, so set a current catalog and schema:

```sql
USE CATALOG foodrun_dev;
USE SCHEMA bronze;
SELECT * FROM orders;                              -- means foodrun_dev.bronze.orders
SELECT current_catalog(), current_schema();
```

In Python:

```python
spark.sql("USE CATALOG foodrun_dev")
spark.table("bronze.orders")                       # two parts: schema.table in the current catalog
```

**Good habit for jobs:** use full names, or pass the catalog as a parameter (the project's bronze notebook has a `catalog` widget). Then the same code writes to `foodrun_dev` in development and `foodrun_prod` in production. Lesson 16 does this with bundle variables.

Each workspace has a **default catalog** used when you don't say one. On Free Edition it is probably `workspace` (⚠️ VERIFY).

---

## 3. Designing catalogs and schemas

There is no single right answer, but two patterns are common:

| Pattern | Catalogs | Schemas | Good for |
|---|---|---|---|
| **Environment × layer** (FoodRun) | `foodrun_dev`, `foodrun_prod` | `raw`, `bronze`, `silver`, `gold` | One team, one product |
| **Environment × domain** | `dev`, `prod` | `orders`, `payments`, `marketing` | Many teams sharing a platform |
| **Domain × layer** | `orders`, `payments` | `bronze`, `silver`, `gold` | Data-mesh style ownership (Chapter 25) |

Rules of thumb:
- **Separate dev from prod at the catalog level.** Permissions and workspace bindings are easiest there.
- Keep names lowercase with underscores. Names with dashes need backticks: `` `foodrun-dev` ``.
- Put a `COMMENT` on everything. Catalog Explorer and AI search use them.

---

## 4. What lives in a schema

| Object | What it is | Example |
|---|---|---|
| **Table** | Rows and columns, usually Delta (lesson 11) | `bronze.orders` |
| **View** | A saved query, no data of its own | `gold.v_city_revenue` |
| **Materialized view** | A saved query whose result is stored and refreshed | Lakeflow gold tables (lesson 15) |
| **Streaming table** | A table fed incrementally by a stream | Lakeflow bronze tables |
| **Volume** | A folder for **files** of any kind | `raw.landing` |
| **Function** | A SQL or Python function you can call in queries | a row filter (lesson 12) |
| **Model** | A registered ML model | (not in this chapter) |

### Volumes again

Lesson 04 introduced volumes. Here is where they fit: a volume is just another object in a schema, with a path that mirrors its name.

```
foodrun_dev.raw.landing   →   /Volumes/foodrun_dev/raw/landing/
```

```sql
CREATE VOLUME IF NOT EXISTS foodrun_dev.raw.landing COMMENT 'Upload FoodRun order JSON files here';
LIST '/Volumes/foodrun_dev/raw/landing/orders/';
```

Because a volume is in UC, it gets the same permissions as tables: `READ VOLUME`, `WRITE VOLUME` (lesson 12).

**Tables or volumes?** Tables for data you query with SQL. Volumes for files: incoming raw files, checkpoints, reference CSVs, images, ML training files, JAR files.

---

## 5. Finding things

**Catalog Explorer** (the Catalog icon in the sidebar) shows the tree, each table's columns, sample data, history, lineage and permissions.

In SQL:

```sql
SHOW CATALOGS;
SHOW SCHEMAS IN foodrun_dev;
SHOW TABLES  IN foodrun_dev.bronze;
SHOW VOLUMES IN foodrun_dev.raw;

DESCRIBE TABLE          foodrun_dev.bronze.orders;   -- columns and types
DESCRIBE TABLE EXTENDED foodrun_dev.bronze.orders;   -- plus owner, location, properties
DESCRIBE DETAIL         foodrun_dev.bronze.orders;   -- Delta details: files, size (Chapter 7)
```

Every catalog also has an `information_schema`, a set of views you can query like normal tables:

```sql
SELECT table_schema, table_name, table_type
FROM   foodrun_dev.information_schema.tables
WHERE  table_schema <> 'information_schema'
ORDER  BY 1, 2;

SELECT column_name, data_type
FROM   foodrun_dev.information_schema.columns
WHERE  table_schema = 'bronze' AND table_name = 'orders';
```

This is how you answer "which tables have a column called `customer_id`?" across a whole catalog.

---

## 6. `hive_metastore`: the old way

Before UC, each workspace had its own **Hive metastore** (Chapter 5: the same idea Hive used). In a UC workspace it still shows up as a catalog named `hive_metastore`.

| | `hive_metastore` (legacy) | Unity Catalog |
|---|---|---|
| Scope | One workspace | All workspaces in a region |
| Names | `schema.table` (two levels) | `catalog.schema.table` |
| Permissions | Table ACLs, per workspace, limited | Central, fine-grained, audited |
| Lineage | No | Yes, automatic |
| Files | DBFS, mounts | Volumes, external locations |

If you join a company with old jobs, you will see `hive_metastore.default.orders` or just `default.orders`. Moving them into UC is a common project; Databricks provides tools for it (⚠️ VERIFY current names, e.g. `SYNC`, UCX). New work should always go into UC.

### Try it (Free Edition, ⚠️ NOT RUN YET)
1. Run the setup notebook. If `CREATE CATALOG` is refused, use the catalog you are given and change `foodrun_dev` in the project files.
2. Run `SHOW SCHEMAS IN foodrun_dev` and `SHOW VOLUMES IN foodrun_dev.raw`.
3. After lesson 08's notebook has run, query `information_schema.columns` for `bronze.orders`. Do you see `_rescued_data`, `_source_file` and `_ingested_at`?
4. Sketch the catalogs and schemas for FoodRun with three teams: orders, payments and marketing. Which pattern from section 3 did you choose and why?

---

## Summary

- UC hierarchy: **metastore → catalog → schema → table / view / volume / function / model**.
- Full names are `catalog.schema.object`; `USE CATALOG` and `USE SCHEMA` set defaults.
- Split dev and prod by catalog; keep the catalog a parameter in code.
- Volumes are schema objects for files, at `/Volumes/catalog/schema/volume/`.
- Explore with Catalog Explorer, `SHOW`, `DESCRIBE` and `information_schema`.
- `hive_metastore` is the legacy per-workspace catalog; new work goes into UC.

**Next:** [11: Managed vs external tables and locations](11-managed-vs-external-tables-and-locations.md)
