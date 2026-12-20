# 05 · Warehouse vs Lakehouse; Delta vs Iceberg vs Hudi ⭐⭐

> Lab: [lab_05_table_formats_delta_iceberg.py](project/labs/lab_05_table_formats_delta_iceberg.py) · output: [results](project/results/labs/lab_05_table_formats_delta_iceberg.txt) · decision: [table_format.yaml](project/decisions/table_format.yaml) · ADR: [0001](project/adrs/0001-use-delta-lake-as-the-table-format.md)

## 1. Warehouse vs lakehouse vs both

| | Cloud data warehouse (Snowflake, BigQuery, Redshift; Ch 17) | Lakehouse (Databricks, or open formats + engines; Ch 6–7) |
|---|---|---|
| Storage | Managed by the vendor, proprietary format (open-format options exist) | Your object storage, open format (Delta / Iceberg / Hudi) |
| Engines | Mostly the vendor's | Many: Spark, Trino, DuckDB, Flink, warehouses |
| Strength | SQL analytics, concurrency, near-zero ops, governance built in | ML and data science on the same data, streaming, cheap storage, no lock-in on data |
| Weakness | Cost grows with compute; ML / unstructured data less natural; data lives in the vendor | More moving parts; you tune files (compaction, clustering) |
| Typical buyer | SQL-heavy analytics teams | Engineering-heavy teams with ML and streaming |

**"Both" is common and fine** when the boundary is clear. Example: the lakehouse holds Bronze/Silver and ML features, and the warehouse serves Gold to analysts. The anti-pattern is copying the same Gold tables into both and letting them drift (lesson 09 is the cure for the metrics side).

**The trend to know (2024–2026):** warehouses read and write open table formats (Snowflake and BigQuery support Iceberg tables), and lakehouses added warehouse-grade SQL. The choice increasingly becomes "which engine for which workload over one copy of open data". ⚠️ VERIFY current feature support for your vendors.

## 2. Table formats: same idea, different metadata

All three are **Parquet data files plus a metadata layer** that gives ACID transactions, snapshots, schema evolution and time travel (Ch 7 lesson 05). Lab 05 builds the same table in Delta and in Iceberg and runs the same four steps on each:

```
Delta:   version 2, rows now 3050, columns [..., 'tip']; time travel to version 0: 2000 rows
         _delta_log/00000000000000000000.json, ...001.json, ...002.json + 3 parquet files
Iceberg: 3 snapshots, rows now 3050, columns [..., 'tip']; time travel to first snapshot: 2000 rows
         metadata/00000...00004-*.metadata.json, snap-*.avro (manifest lists), *-m0.avro (manifests)
         + a catalog row pointing at the current metadata.json
total amount: Delta 2,495,962.73  Iceberg 2,495,962.73
```

| | Delta Lake | Apache Iceberg | Apache Hudi |
|---|---|---|---|
| Metadata | Ordered JSON commit log + Parquet checkpoints | metadata.json → manifest list → manifests; a **catalog** holds the current pointer | Timeline of instants + file groups |
| Origin | Databricks (2019), Linux Foundation | Netflix (2018), Apache | Uber (2016), Apache |
| Strength | Deepest Spark / Databricks integration; liquid clustering; CDF | Broadest multi-engine support; hidden partitioning; partition evolution; column IDs make renames safe | Record-level upserts and incremental pulls; copy-on-write and merge-on-read table types |
| Watch out | Best features land first in Databricks | You must run a catalog (REST, Glue, Nessie, Polaris, Unity) | Smaller community; more configuration |

**Interoperability:**
- Delta UniForm writes Iceberg metadata next to Delta's.
- Apache XTable translates metadata between all three formats.
- Iceberg's REST catalog spec is becoming the common catalog API.

⚠️ VERIFY versions and support before you rely on any of these. Hudi was not run here because it has no lightweight Python writer; use Spark with the Hudi bundle if you want to try it.

## 3. Avoiding lock-in: where it really lives

1. **Data format:** solved by open table formats. Your Parquet files are readable by anything.
2. **Catalog and governance:** permissions, lineage and tags live in the catalog. Moving catalogs is the hard migration now.
3. **Compute-specific features:** proprietary SQL functions, DLT pipelines, Snowflake tasks.
4. **People and process:** skills, runbooks, CI pipelines.

Open formats remove lock-in level 1 only. An honest ADR (0001's "Negative" section) says which other levels you accept.

## 4. Scoring the choice

`decide.py` on `decisions/table_format.yaml` (FoodRun's weights, judgement as of 2026-12):

```
Delta Lake       4.60   Apache Iceberg   3.87   Apache Hudi   3.13
robust: no single weight change of +/-30% changes the winner
```

Change the context and the answer changes. With "the main engine is Trino and Snowflake, Spark is minor", Iceberg wins. Exercise 11 asks you to score warehouse vs lakehouse yourself.

## Interview angle
"Delta or Iceberg?" Don't pick a winner in general. Name the deciding factors: the main engine, how many engines must read, which catalog, and the team. Say the data files are Parquet in both, so the difference is the metadata and catalog layer. Mention interop (UniForm, XTable) as a hedge, and give the concrete lock-in you still accept.

---

**Next:** [06 · Batch vs Streaming, and Real-time Analytics Stores](06-batch-streaming-realtime-olap.md)
