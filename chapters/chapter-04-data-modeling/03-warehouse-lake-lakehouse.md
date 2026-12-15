# 03: Data Warehouse, Data Lake, Lakehouse & Architectures

## What you'll learn
- What a data warehouse, a data lake, a lakehouse and a data mart are
- ETL vs ELT
- ⭐ Inmon vs Kimball: the two classic warehouse philosophies (and Data Vault)
- Layered architectures: staging → integration → presentation, and the **medallion** (Bronze/Silver/Gold)
- Where each modeling technique belongs in those layers

---

## 1. Definitions

| | Data warehouse | Data lake | Lakehouse | Data mart |
|---|---|---|---|---|
| What | A central, **structured**, integrated store for analytics | A cheap store of **any** data in raw files | A lake + a table format that adds warehouse features | A **subject-specific** subset (e.g. sales) for one team |
| Storage | Proprietary or managed (Snowflake, BigQuery, Redshift, Synapse) | Object storage (S3, ADLS, GCS) | Object storage + **Delta / Iceberg / Hudi** | Tables or views in the warehouse |
| Schema | **On write** (defined before loading) | **On read** (interpreted when queried) | Enforced, but evolvable | Modeled for its audience |
| Data | Cleaned, modeled | Raw: CSV, JSON, Parquet, images, logs | All of it, in layers | Aggregated or filtered |
| ACID / updates | ✅ | ❌ (files) | ✅ (transaction log) | ✅ |
| Typical users | BI analysts | Data scientists, engineers | Everyone | A department |
| Weakness | Cost, less flexible with unstructured data | Becomes a "data swamp" without governance | Needs good engineering discipline | Silos if built independently |

**The trend:** the lakehouse (Databricks Delta, Iceberg on Snowflake/BigQuery/Athena) combines a lake's low cost and openness with a warehouse's reliability. **Your course is built on it.**

---

## 2. ETL vs ELT

```
ETL:  Source ──Extract──► Transform (on a separate engine: Informatica, SSIS, Spark) ──Load──► Warehouse
ELT:  Source ──Extract──► Load raw into the lake/warehouse ──Transform there (SQL, dbt, Spark)──► models
```
| | ETL | ELT |
|---|---|---|
| Where transformation happens | Before loading, outside the target | **Inside** the target platform |
| Raw data kept? | Often not | ✅ Yes (reprocess any time) |
| Era | Classic on-prem warehouses | Cloud warehouses and lakehouses (cheap storage, elastic compute) |
| Tools | Informatica, SSIS, DataStage, ADF data flows | dbt, Databricks SQL/Spark, Snowflake SQL, BigQuery SQL |

**Modern practice is mostly ELT:** land raw data (Bronze), then transform inside the platform. Saying "ETL" loosely is still common, so it's fine in conversation.

---

## 3. ⭐ Inmon vs Kimball

The two founding approaches to building an enterprise warehouse:
```
INMON (top-down, "Corporate Information Factory")
 Sources ──► Staging ──► ENTERPRISE DATA WAREHOUSE (3NF, integrated, normalized) ──► Data marts (dimensional) ──► BI

KIMBALL (bottom-up, "dimensional bus architecture")
 Sources ──► Staging ──► DIMENSIONAL MODELS (star schemas per business process,
                         linked by CONFORMED dimensions = the "bus") ──► BI
```
| | Inmon | Kimball |
|---|---|---|
| Core layer | A normalized (3NF) enterprise warehouse | Star schemas (facts + dimensions) |
| Build order | Enterprise model first, then marts | One business process at a time, integrated by conformed dimensions |
| Time to first value | Slow (a big upfront design) | **Fast** (deliver one star at a time) |
| Flexibility for new questions | High (normalized core) | High, if the grain is atomic and dimensions are conformed |
| Query simplicity | Marts needed for BI | **Simple for BI** directly |
| Typical in | Large regulated enterprises (banks, telecom) | Most companies, and modern cloud/lakehouse projects |

**Interview answer:** "Kimball's dimensional approach is the most common for analytics because it delivers value incrementally and is easy for BI tools. Inmon builds a normalized enterprise core first, which favours integration and governance. Data Vault (file 09) is a third option for the integration layer when there are many changing sources and strict audit needs. In practice, many lakehouses mix them: a raw layer, an integrated (sometimes Vault-like) Silver layer, and Kimball-style Gold."

---

## 4. Layered architectures

### Classic warehouse layers
| Layer | Purpose | Modeling |
|---|---|---|
| **Staging (landing)** | Raw copies of the sources, minimal changes | Source-shaped |
| **Integration / core / EDW** | Cleaned, deduplicated, conformed, historized | 3NF (Inmon) or Data Vault |
| **Presentation / marts** | Business-ready, easy to query | Dimensional (star schemas), aggregates |

### ⭐ The medallion architecture (lakehouse)
```
 SOURCES                 BRONZE                    SILVER                         GOLD
 OLTP DBs (CDC) ─┐      raw, append-only,         cleaned, typed, deduped,       business-level models:
 APIs, files ────┼────► source-shaped,      ───►  conformed, history (SCD2)  ──►  star schemas (facts/dims),
 events/Kafka ───┘      + ingestion metadata      entity-centric tables          aggregates, feature tables,
                        (_ingested_at, _file)                                    metrics for BI/ML
```
| | Bronze | Silver | Gold |
|---|---|---|---|
| Content | Raw data as received | Validated, standardized, joined/integrated | Modeled for consumption |
| Grain | Source records | Business entities and events (one row per order, per customer version…) | Facts at a declared grain, dimensions, aggregates |
| Typical operations | Append, Auto Loader, COPY INTO | Type casting, dedupe, MERGE/upsert, SCD2, quality checks | Joins to dimensions, aggregations, business rules |
| Consumers | Data engineers | Engineers, data scientists | Analysts, BI, ML, applications |
| Schema changes | Absorbed (`_rescued_data`) | Controlled evolution | Stable contracts |

**Mapping modeling techniques to layers:**
| Technique | Usually lives in |
|---|---|
| Source-shaped tables, CDC logs | Bronze |
| Normalized / entity tables, SCD2 history, Data Vault | Silver |
| Star schemas, OBT/wide tables, aggregates | Gold |

> "Medallion" is a **naming convention for layers**, not a modeling technique. You still have to decide the grain, keys and history inside each layer. That's what the rest of this chapter teaches.

---

## 5. Other architecture terms you'll hear

| Term | Meaning |
|---|---|
| **Operational Data Store (ODS)** | An integrated, near-real-time copy of operational data, the current state only; used for operational reporting |
| **Lambda architecture** | Separate batch and streaming paths merged at query time (complex) |
| **Kappa architecture** | Streaming only; reprocess by replaying the log (Kafka) |
| **Data mesh** | Organisational: domains own their data as "products" with contracts; a central platform team provides the tooling |
| **Reverse ETL** | Push modeled warehouse data back into operational tools (CRM, ads) |
| **Semantic layer** | Business definitions of metrics on top of the models (file 10) |

---

## Common mistakes
1. A "lake" with no layers, ownership or quality: a data swamp
2. Skipping the raw layer (you can't reprocess when logic changes)
3. Putting business logic in Bronze, or building reports on Bronze
4. Calling something "Gold" without a declared grain or tests
5. Independent data marts with their own definitions of customer and revenue (inconsistent numbers)

## Interview questions
1. Data warehouse vs data lake vs lakehouse?
2. ETL vs ELT? Which is more common today, and why?
3. Kimball vs Inmon?
4. Explain the medallion architecture. What belongs in each layer?
5. What is a data mart?
6. Where would you implement SCD Type 2 in a medallion architecture? *(Silver, or the Gold dimension build, depending on the team's convention.)*

## Try it yourself (answers in [18-solutions.md](18-solutions.md#03-warehouse-lake-lakehouse))
1. For the Chapter 1 shop data, describe what the Bronze, Silver and Gold tables would be (names and one-line descriptions).
2. Your company has 5 source systems that each hold "customer" data with different ids. Which layer resolves this, and how?
3. Argue for ELT over ETL for a company moving from on-prem SQL Server + SSIS to Databricks.

**Next:** [04-dimensional-modeling-basics.md](04-dimensional-modeling-basics.md)
