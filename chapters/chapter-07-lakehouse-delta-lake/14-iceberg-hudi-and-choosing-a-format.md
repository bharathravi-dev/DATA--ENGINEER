# 14: Apache Iceberg, Apache Hudi, and Choosing a Table Format

> Delta isn't the only open table format. **Apache Iceberg** (from Netflix) is the main alternative and is spreading fast: Snowflake, BigQuery, AWS (S3 Tables, Athena, Glue) and Databricks all support it. **Apache Hudi** (from Uber) is strong for streaming upserts. This lesson builds an Iceberg table without Spark, opens its metadata tree, and then compares the three formats the way an interviewer or architect would.

## What you'll learn
- Iceberg's metadata tree: `metadata.json` → manifest list → manifests → data files
- **Hidden partitioning** (`day(order_ts)`) and partition evolution
- Snapshots, time travel and schema evolution in Iceberg
- Hudi in one page: copy-on-write vs merge-on-read, the timeline
- Delta vs Iceberg vs Hudi, the catalog question, and Delta UniForm

**Lab:** [project/labs/lab_14_iceberg.py](project/labs/lab_14_iceberg.py) (PyIceberg, no Java) · output in [results/labs/lab_14_iceberg.txt](project/results/labs/lab_14_iceberg.txt)

---

## 1. Hidden partitioning

In Hive and Delta, if you partition by date you need an `order_date` column, you must fill it correctly on every write, and readers must filter on `order_date` (not `order_ts`) to get pruning. Iceberg instead stores a **transform** of an existing column:

```python
spec = PartitionSpec(PartitionField(source_id=2, field_id=1000, transform=DayTransform(), name="order_day"))
```
```sql
-- the Spark SQL equivalent
CREATE TABLE sales.orders (...) USING iceberg PARTITIONED BY (day(order_ts));
```

```
== 1. Hidden partitioning: day(order_ts) ==
    partition spec: [ 1000: order_day: day(2) ]
    filter on order_ts for 1 March -> data files to read: 1 of 2
    rows: 1000
```

The query filtered on **`order_ts`**, the column people naturally use, and Iceberg still pruned to 1 of 2 files. Nobody had to know about a partition column. Transforms include `year`, `month`, `day`, `hour`, `bucket(N, col)` and `truncate(W, col)`.

**Partition evolution:** you can change the spec later (say from `day` to `hour` as volume grows). Old files keep the old layout, new files use the new one, and queries handle both. No rewrite. In Delta, changing partition columns means rewriting the table (or switching to liquid clustering).

---

## 2. The metadata tree

```
== 2. The files on disk ==
    data/order_day=2026-03-01/00000-0-d58399bf-....parquet                  13.3 KB
    data/order_day=2026-03-02/00000-0-273af626-....parquet                  13.0 KB
    metadata/00000-75491343-....metadata.json                               1.0 KB
    metadata/00001-a6ef1bc6-....metadata.json                               2.1 KB
    metadata/00002-0261d56d-....metadata.json                               3.0 KB
    metadata/273af626-...-m0.avro                                           4.7 KB   ← manifest
    metadata/d58399bf-...-m0.avro                                           4.7 KB   ← manifest
    metadata/snap-1219468228982664676-0-....avro                            1.8 KB   ← manifest list
    metadata/snap-7374537932783564538-0-....avro                            1.9 KB   ← manifest list
    format-version: 2 | current-snapshot-id: 7374537932783564538
```

```
catalog ("sales.orders" → current metadata.json)        ← the ONLY pointer that changes on commit
   │
   ▼
00002-....metadata.json   schemas, partition specs, list of snapshots, current snapshot
   │
   ▼
snap-7374...avro          manifest LIST: one row per manifest, with partition ranges
   │
   ├──► d583...-m0.avro   manifest: data files + per-file stats (row count, min/max, nulls)
   └──► 273a...-m0.avro
            │
            ▼
       data/order_day=.../*.parquet
```

| Iceberg | Delta equivalent |
|---|---|
| `metadata.json` (one per commit) | Commit JSON + checkpoint |
| Manifest list + manifests (Avro) | `add` actions with stats |
| Snapshot | Version |
| **Catalog** holds the pointer to the current `metadata.json`; a commit = atomic swap of that pointer | Creating the next `0000N.json` file in `_delta_log` |

The big difference: **Iceberg needs a catalog to commit.** Delta's log is self-contained in the table folder; an Iceberg table's "current version" is whatever the catalog points at. The lab uses a SQLite file; in real life it's AWS Glue, a REST catalog (Apache Polaris, Unity Catalog, Nessie/Project Nessie, Snowflake Open Catalog), or Hive Metastore.

---

## 3. Snapshots, time travel, schema evolution

```
== 3. Snapshots and time travel ==
    snapshot 1219468228982664676  op=append  added-records=1000  total-records=1000
    snapshot 7374537932783564538  op=append  added-records=1000  total-records=2000
    rows now: 2000 | rows at first snapshot: 1000

== 4. Schema evolution: add a column ==
    schema now: ['order_id', 'order_ts', 'city', 'status', 'total_amount', 'tip_amount']
    old row reads tip_amount as: None
    parquet files rewritten by ADD COLUMN: 0
    snapshots after schema change: 2 (schema changes make new metadata, not new data)
```

Iceberg tracks columns by **id** (`NestedField(1, "order_id", ...)` in the lab), so rename, drop and reorder are safe from day one. Delta needs column mapping for that (lesson 09). Expiring old snapshots (`expire_snapshots`) and removing orphan files is Iceberg's `VACUUM`; compaction is `rewrite_data_files`.

Row-level changes: Iceberg v2 supports copy-on-write and merge-on-read with **delete files** (position or equality deletes). The **v3** spec (2025) adds **deletion vectors** (the same idea as Delta's), row lineage, a `variant` type and default column values. ⚠️ VERIFY engine support for v3 before relying on it.

---

## 4. Apache Hudi in one page

Hudi (Hadoop Upserts Deletes and Incrementals) was built at Uber for **fast upserts from streams**.

| Concept | Meaning |
|---|---|
| **Record key** + precombine field | Every table has a primary key; when two versions of a key arrive, the one with the larger precombine value (e.g. `event_ts`) wins. Dedup is built in |
| **Timeline** (`.hoodie/` folder) | The log of instants: commits, delta commits, compactions, cleans |
| **Copy-on-Write (CoW)** | Updates rewrite Parquet files (like Delta without DVs). Fast reads, slower writes |
| **Merge-on-Read (MoR)** | Updates go to small row-based **log files** (Avro) next to the Parquet base files; a **compaction** job merges them later. Fast writes, reads must merge |
| **Indexes** | Bloom, record-level index, etc., to find which file holds a key fast |
| **Incremental queries** | "Give me records changed since instant T", like Delta's CDF |

Hudi shines for CDC-heavy, near-real-time upsert workloads, and is common on AWS EMR. Its community is smaller than Delta's or Iceberg's.

---

## 5. Delta vs Iceberg vs Hudi

| | **Delta Lake** | **Apache Iceberg** | **Apache Hudi** |
|---|---|---|---|
| Started at | Databricks (2019, Linux Foundation) | Netflix (2017, Apache) | Uber (2016, Apache) |
| Metadata | `_delta_log` JSON + Parquet checkpoints in the table folder | metadata.json → manifest list → manifests; **catalog** holds the pointer | `.hoodie` timeline |
| Commit needs | Atomic put-if-absent on storage (or a catalog with coordinated commits) | A catalog that does atomic swaps | Timeline + locks for multi-writer |
| Partitioning | Hive-style columns, or **liquid clustering** | **Hidden partitioning**, partition evolution | Hive-style |
| Row-level changes | Copy-on-write + **deletion vectors** | CoW and MoR (delete files; DVs in v3) | **CoW or MoR** with log files |
| Change feed | Change Data Feed | Incremental reads between snapshots; changelog views | Incremental queries |
| Schema evolution | Yes; rename/drop need column mapping | Yes, id-based from the start | Yes |
| Strongest with | Databricks, Spark | Multi-engine: Spark, Trino, Flink, Snowflake, BigQuery, Athena, DuckDB | Streaming upserts, EMR |

**The honest summary for interviews:** the three converged on features. The real differences are **ecosystem and catalog**. Delta is the native, best-optimised format on Databricks. Iceberg is the most engine-neutral and is what Snowflake, AWS and Google push for open tables. Hudi fits upsert-heavy streaming.

### Interoperability: you don't always have to choose
- **Delta UniForm** writes Iceberg (and Hudi) metadata alongside the Delta log, so Iceberg readers can read a Delta table without copying data. Turn on with `delta.universalFormat.enabledFormats = 'iceberg'` (needs certain features off/on, ⚠️ VERIFY current requirements).
- **Unity Catalog** can expose tables over the **Iceberg REST catalog API**, and Databricks supports **managed Iceberg tables** (⚠️ VERIFY GA status in your region).
- **Apache XTable** (incubating) translates metadata between all three.

### How to choose (architect view)
1. Which engines must read and write it? One main engine (Databricks) → Delta. Many engines → Iceberg, or Delta with UniForm.
2. Which catalog will be the source of truth? The catalog decision often decides the format.
3. Workload: heavy streaming upserts → consider Hudi MoR or Delta with DVs.
4. Team skills and vendor support.
5. Write the decision down as an ADR (Ch 25).

---

## Try it
1. Run `python labs/lab_14_iceberg.py` (no Java needed). Open the newest `metadata.json` and find `current-snapshot-id` and the `snapshots` list.
2. Explain to a colleague why, with Iceberg, "the catalog is part of the table" but with Delta it isn't.
3. FoodRun's analysts use Snowflake, the data team uses Databricks, and the ML team uses Trino. Propose a format and catalog strategy in five lines.
4. Why does Iceberg's hidden partitioning make the "forgot to filter on the partition column" mistake impossible?

Solutions: [17-solutions.md](17-solutions.md#14-iceberg-hudi-choosing-a-format).

---

**Next:** [15: Mini Project: An Incremental FoodRun Delta Lakehouse](15-mini-project-foodrun-delta-lakehouse.md)
