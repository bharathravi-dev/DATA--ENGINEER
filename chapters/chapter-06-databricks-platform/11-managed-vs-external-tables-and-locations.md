# 11: Managed vs external tables and locations

> A table in Unity Catalog has two parts: the **metadata** (name, columns, owner) kept in UC, and the **data files** kept in your cloud storage. Who manages those files decides whether a table is **managed** or **external**, and it changes what `DROP TABLE` does. This lesson also explains how Databricks is allowed to touch your storage at all: **storage credentials** and **external locations**.

## What you'll learn
- Managed versus external tables, and what `DROP TABLE` does to each
- Where managed data is stored (metastore, catalog or schema level)
- Storage credentials and external locations, and why they exist
- External volumes
- Which kind to choose, and why the answer is usually "managed"

> Read-along: Free Edition is serverless with storage managed for you, so you can create managed tables but probably not storage credentials or external locations (⚠️ VERIFY). The SQL here follows the Databricks docs and has not been run.

---

## 1. Two kinds of table

Hive had the same split (Chapter 5): managed tables, where Hive owned the folder, and external tables, where you did.

| | **Managed table** | **External table** |
|---|---|---|
| Who chooses the folder | Unity Catalog | You (`LOCATION '...'`) |
| Who manages the files | UC (cleans up, optimises) | You |
| `DROP TABLE` | Data is deleted too (after a short recovery window) | Only the metadata goes; files stay |
| Format | Delta (or Iceberg, ⚠️ VERIFY) | Delta, Parquet, CSV, JSON, ... |
| Extra optimisations | Yes (e.g. predictive optimisation, ⚠️ VERIFY which are automatic) | No |

Analogy: a managed table is a **hotel room**: the hotel cleans it, and when you check out it is cleared. An external table is **your own flat**: you clean it, and when you stop renting a parking space for it (drop the table) the flat is still there.

```sql
-- Managed: no LOCATION
CREATE TABLE foodrun_dev.silver.orders (order_id BIGINT, total_amount INT, order_date DATE);

-- External: you give the folder (must be inside an external location, section 3)
CREATE TABLE foodrun_dev.bronze.orders_legacy (order_id BIGINT, total_amount INT)
LOCATION 's3://foodrun-lake/legacy/orders/';
```

Check which one you have:

```sql
DESCRIBE TABLE EXTENDED foodrun_dev.silver.orders;   -- look at the "Type" row: MANAGED or EXTERNAL
```

### Dropping, and getting it back

For a managed table, `DROP TABLE` marks the data for deletion. Within a short window you can bring it back:

```sql
DROP TABLE foodrun_dev.silver.orders;
UNDROP TABLE foodrun_dev.silver.orders;       -- ⚠️ VERIFY: available for 7 days for managed tables
SHOW TABLES DROPPED IN foodrun_dev.silver;    -- ⚠️ VERIFY syntax
```

For an external table, the files never went away; recreate the table with the same `LOCATION`.

---

## 2. Where managed data lives

Managed data still goes to cloud storage; UC just chooses the folder. You can set the storage root at three levels, and the most specific wins:

```
metastore storage root      (optional; set by the account admin)
└── catalog MANAGED LOCATION 's3://foodrun-dev-bucket/'      ← most teams set it here
    └── schema MANAGED LOCATION 's3://foodrun-dev-bucket/gold/'   (optional override)
```

```sql
CREATE CATALOG foodrun_dev MANAGED LOCATION 's3://foodrun-dev-bucket/managed/';
```

Why it matters: dev and prod data in **separate buckets or storage accounts**, with separate cloud permissions and separate bills. On Free Edition you don't choose; it is handled for you.

Inside the folder, UC names files by IDs, not table names. **Never read or write managed table files directly** with cloud tools; always go through the table.

---

## 3. Storage credentials and external locations

How is Databricks allowed to read `s3://foodrun-lake/`? Not with keys in notebooks. UC uses two objects:

| Object | What it holds | Analogy |
|---|---|---|
| **Storage credential** | A cloud identity: an AWS IAM role, an Azure managed identity, or a GCP service account | A **key** that opens a building |
| **External location** | A storage path + the credential to use for it | "**This key** is for **this floor**" |

```sql
-- Created by an admin, usually once (the credential itself is often set up in the UI)
CREATE EXTERNAL LOCATION foodrun_lake
URL 's3://foodrun-lake/'
WITH (STORAGE CREDENTIAL foodrun_lake_role)
COMMENT 'FoodRun raw and legacy data';

-- Then permissions decide who can use it (lesson 12)
GRANT READ FILES, CREATE EXTERNAL TABLE ON EXTERNAL LOCATION foodrun_lake TO `data_engineers`;
```

```
user ──(UC permission)──► external location s3://foodrun-lake/ ──(IAM role)──► S3 bucket
```

The user never sees the IAM role. UC checks the permission, then uses the credential on the user's behalf. That is why lesson 04 called mounts and keys in notebooks the old way.

Also used for: external volumes, Auto Loader file events (lesson 08), and managed storage roots (section 2).

---

## 4. External volumes

Volumes have the same split:

```sql
-- Managed volume: UC picks the folder (what the project uses)
CREATE VOLUME foodrun_dev.raw.landing;

-- External volume: an existing folder, e.g. where a partner drops files
CREATE EXTERNAL VOLUME foodrun_dev.raw.partner_drop
LOCATION 's3://foodrun-lake/partner-drop/';
```

Use an **external volume** when files are written by something outside Databricks (an app, a partner, an SFTP sync) into a folder you don't want to move.

---

## 5. Which one should I use?

| Situation | Choose |
|---|---|
| New tables you create with Databricks (bronze, silver, gold) | **Managed** |
| Data that other engines (outside Databricks) must write to the same files | External |
| Existing data in a fixed folder that you can't move yet | External (migrate later) |
| You want `DROP` to never delete data | External, but use permissions and `UNDROP` instead |
| Landing zone written by outside systems | External **volume** |

Databricks' current advice is **managed by default** (⚠️ VERIFY wording); managed tables get automatic maintenance and are easier to govern. Other engines can still **read** managed Delta tables through open APIs (Chapter 7).

### Try it
1. On Free Edition, create a small managed table and run `DESCRIBE TABLE EXTENDED`. Find the `Type` and `Location` rows.
2. Drop it, then try `UNDROP TABLE`. Did it come back? Write down what happened (this is a ⚠️ VERIFY point).
3. On paper: FoodRun's payments team writes Parquet files from a non-Databricks app into `s3://foodrun-payments/`. Which objects does an admin create so you can read them as a table? (Answer in [19-solutions.md](19-solutions.md), group C.)

---

## Summary

- A table = **metadata in UC** + **files in cloud storage**.
- **Managed**: UC chooses the folder and cleans up; `DROP` deletes data (with an `UNDROP` window).
- **External**: you choose the folder; `DROP` keeps the files.
- Managed storage roots can be set on the metastore, catalog or schema; set them per environment.
- **Storage credential** = cloud identity; **external location** = path + credential; permissions decide who uses it.
- Default to managed tables; use external tables and volumes for data other systems write.

**Next:** [12: Permissions, row filters, masks and lineage](12-permissions-row-filters-masks-lineage.md)
