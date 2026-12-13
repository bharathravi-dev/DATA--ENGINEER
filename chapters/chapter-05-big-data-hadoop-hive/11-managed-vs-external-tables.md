# 11: Managed vs external tables ⭐

> Hive has two kinds of tables. They look the same when you query them, but they behave completely differently when you **drop** them. Pick the wrong kind and one `DROP TABLE` can delete a week of raw data. This lesson explains the difference, how to check which kind you have, and how to choose.

## What you'll learn
- What a **managed** table is, and what an **external** table is
- What happens to the files when you `DROP` each kind
- How to check a table's kind with `DESCRIBE FORMATTED`
- When to use each kind in a real pipeline
- How to convert one kind into the other

---

## 1. The idea: owning vs borrowing

Remember from lesson 9: a Hive table is two things.

1. **Data:** files in a folder (in HDFS, or in cloud storage like S3).
2. **Metadata:** a row in the Metastore that says "table `orders` has these columns and its files are in this folder".

The two kinds of table differ in **who owns the data files**.

| | Managed table | External table |
|---|---|---|
| Plain-English meaning | Hive **owns** the files | Hive **borrows** the files |
| Where the files live | In Hive's own warehouse folder, chosen by Hive | In a folder **you** choose with `LOCATION` |
| `DROP TABLE` deletes | The metadata **and the files** | Only the metadata. **Files stay.** |

An everyday picture: a managed table is a book you bought. If you throw it away, it's gone. An external table is a library book. You can stop borrowing it, but the library still has it, and other people can keep reading it.

---

## 2. Managed tables

A table is managed when you create it **without** the word `EXTERNAL`:

```sql
USE foodrun;

CREATE TABLE city_totals (
  city   STRING,
  orders INT,
  total  INT
)
STORED AS ORC;
```

You did not say where the files go, so Hive puts them in its **warehouse folder**: one sub-folder per database, one per table. The setting `hive.metastore.warehouse.dir` decides the folder. In the `apache/hive:4.0.0` Docker image it is `/opt/hive/data/warehouse`, so the table lands in:

```
/opt/hive/data/warehouse/foodrun.db/city_totals/
```

(Checked on apache/hive:4.0.0, 2026-12-13. `SET hive.metastore.warehouse.dir;` printed `/opt/hive/data/warehouse`.)

On a real cluster the folder is different. The classic default is `/user/hive/warehouse` in HDFS, and Hortonworks HDP 3 used a separate folder for managed tables, such as `/warehouse/tablespace/managed/hive` (⚠️ VERIFY for your distribution). Do not memorise the path; read it from `DESCRIBE FORMATTED` (section 4).

When you drop a managed table:

```sql
DROP TABLE city_totals;
```

Hive deletes the Metastore row **and** the whole `city_totals/` folder. If HDFS trash is turned on, the files may sit in the trash folder for a while; otherwise they are gone.

Every table you created in lesson 10 (`orders_sample`, `restaurants`, `delivered_orders`, `city_totals`) was managed.

---

## 3. External tables

A table is external when you write `EXTERNAL` and point it at a folder with `LOCATION`. This is `orders_raw` from the mini project ([project/hive/01_create_tables.hql](project/hive/01_create_tables.hql)), sitting on top of the seven daily folders of generated orders:

```sql
CREATE EXTERNAL TABLE orders_raw (
  order_id        INT,
  order_time      STRING,
  city            STRING,
  restaurant_id   INT,
  restaurant_name STRING,
  cuisine         STRING,
  customer_id     INT,
  status          STRING,
  payment_method  STRING,
  total_amount    INT
)
PARTITIONED BY (order_date STRING)
ROW FORMAT DELIMITED FIELDS TERMINATED BY ','
STORED AS TEXTFILE
LOCATION '/tmp/foodrun/raw';
```

(`PARTITIONED BY` is lesson 12's topic. For now, read it as "the files are split into one folder per day".)

The files were there **before** the table, put there by `run_hive_docker.sh` (in a real company, by an ingestion job). Creating the table copies nothing. It only tells the Metastore "here are some files; read them with these columns".

Now drop it:

```sql
DROP TABLE orders_raw;
```

The Metastore forgets the table. The folder `/tmp/foodrun/raw` and its seven `order_date=…` sub-folders are **untouched**. Run the same `CREATE EXTERNAL TABLE` again (plus `MSCK REPAIR TABLE orders_raw;` to find the partitions again, lesson 12) and all 100,000 orders are back instantly.

### Try it: prove the files survive

In the Docker container from the mini project:

```sql
-- in Beeline
DROP TABLE foodrun.orders_raw;
```

```bash
# on your laptop
docker exec hive4 ls /tmp/foodrun/raw
```

You should still see the seven `order_date=2026-03-0N` folders. In the Docker image, `/tmp/foodrun/raw` is on the container's own disk, not in HDFS: `DESCRIBE FORMATTED` shows the location as `file:/tmp/foodrun/raw`, and `file:` means "local disk" (checked on apache/hive:4.0.0, 2026-12-13). On a real cluster the location would start with `hdfs://`.

---

## 4. How to check which kind a table is

```sql
DESCRIBE FORMATTED foodrun.orders_raw;
```

Look for these lines in the output (the layout is shortened here, and the exact spacing will differ):

```
Location:     file:/tmp/foodrun/raw
Table Type:   EXTERNAL_TABLE
Table Parameters:
    EXTERNAL  TRUE
```

For a managed table you would expect `Table Type: MANAGED_TABLE` and a location inside the warehouse folder. Hive 4 has a surprise here, explained in the next box.

> **Hive 4 surprise: a plain `CREATE TABLE` reports itself as external.** In `apache/hive:4.0.0`, a plain `CREATE TABLE city_totals (…) STORED AS ORC` (no `EXTERNAL`, not transactional) shows this in `DESCRIBE FORMATTED`:
>
> ```
> Location:     file:/opt/hive/data/warehouse/foodrun.db/city_totals
> Table Type:   EXTERNAL_TABLE
> Table Parameters:
>     EXTERNAL                TRUE
>     TRANSLATED_TO_EXTERNAL  TRUE
>     external.table.purge    TRUE
> ```
>
> Hive kept only real ACID (transactional) tables as `MANAGED_TABLE`, and quietly turned this one into an external table with **`external.table.purge=TRUE`**. "Purge" means `DROP` deletes the files anyway. So in practice the table still behaves like a managed one:
>
> | Test on apache/hive:4.0.0 (2026-12-13) | Plain `CREATE TABLE` (translated) | `CREATE EXTERNAL TABLE … LOCATION` | `CREATE TABLE … ('transactional'='true')` |
> |---|---|---|---|
> | `Table Type` shown | `EXTERNAL_TABLE` | `EXTERNAL_TABLE` | `MANAGED_TABLE` |
> | `external.table.purge` | `TRUE` (set by Hive) | not set | not set |
> | Folder after `DROP TABLE` | **deleted** | **kept** | (not tested) |
> | `TRUNCATE TABLE` | works | fails: `Cannot truncate non-managed table` | (not tested) |
>
> The lesson for real work: the `Table Type` line alone is not enough in Hive 4. Read `external.table.purge` too. If it is `TRUE`, `DROP` will delete the data.

**Make this a habit:** before you ever run `DROP TABLE` on a table you didn't create, run `DESCRIBE FORMATTED` and read the `Table Type` line.

---

## 5. All the differences in one table

| Question | Managed | External |
|---|---|---|
| Created with | `CREATE TABLE …` | `CREATE EXTERNAL TABLE … LOCATION '…'` |
| Who decides the folder? | Hive | You |
| `DROP TABLE` | Deletes metadata **and** files | Deletes metadata only |
| `TRUNCATE TABLE` (empty the table) | Works | **Not allowed** (Hive 4.0.0 says `Cannot truncate non-managed table`). Delete the files yourself. |
| `ALTER TABLE … DROP PARTITION` | Deletes that partition's files too | Removes the partition from the Metastore; files stay |
| UPDATE / DELETE / MERGE (ACID, lesson 10) | Possible (transactional ORC tables must be managed) | Not supported |
| Other tools (Spark, Presto/Trino) writing the same files | Risky: Hive expects to be the only writer | Normal: that's what external tables are for |
| Typical use | Tables that Hive itself builds | Raw data that lands from outside, shared with other tools |

In Hive 4, the "Managed" column also covers a plain `CREATE TABLE` that Hive translated to external with `external.table.purge=TRUE` (section 4). It shows `EXTERNAL_TABLE`, but `DROP` deleted its files and `TRUNCATE` worked when tested on apache/hive:4.0.0 (2026-12-13).

---

## 6. Which one should I use?

Ask one question: **"If someone drops this table by mistake, should the data disappear?"**

- **No** → external. Raw data that arrived from outside (app logs, CSV exports, files from Kafka) usually can't be recreated. Make it external, so a dropped table loses nothing.
- **Yes, that's fine** → managed. A table that a query builds (like `city_totals`) can always be rebuilt by running the query again. Making it managed means `DROP` cleans up properly and you don't leave forgotten files behind.

The mini project uses exactly this split:

```
/tmp/foodrun/raw  (CSV files)                    Hive warehouse folder (ORC files)
      │                                                    ▲
      ▼                                                    │
  orders_raw   ── INSERT OVERWRITE … SELECT … ──▶   orders
  EXTERNAL                                          MANAGED
  "the source of truth, never delete"              "rebuildable any time from orders_raw"
```

In the `apache/hive:4.0.0` image, `DESCRIBE FORMATTED orders` actually prints `EXTERNAL_TABLE` with `external.table.purge=TRUE`, because of the Hive 4 translation in section 4. It still behaves as the "managed" side of the diagram: Hive picked its folder, and `DROP` deletes the files.

This "raw layer is external, cleaned layers are managed" pattern is the ancestor of the **bronze / silver / gold** layers you will build in Databricks.

---

## 7. Converting between the two

You can switch a table's kind without moving any files:

```sql
-- managed → external (now DROP will keep the files)
ALTER TABLE city_totals SET TBLPROPERTIES ('EXTERNAL' = 'TRUE');

-- external → managed (now DROP will delete the files!)
ALTER TABLE city_totals SET TBLPROPERTIES ('EXTERNAL' = 'FALSE');
```

Run `DESCRIBE FORMATTED` afterwards to confirm the `Table Type` changed.

> ⚠️ VERIFY: in some older Hive versions the value had to be written exactly as uppercase `'TRUE'`/`'FALSE'`; writing `'true'` reportedly did nothing. Use uppercase to be safe. In Hive 3+, turning a table back into a managed table may also be blocked if it doesn't meet the rules for transactional tables.
>
> Also remember the Hive 4 surprise from section 4. In `apache/hive:4.0.0`, `city_totals` is already `EXTERNAL_TABLE`, but with `external.table.purge=TRUE`. Setting `'EXTERNAL'='TRUE'` on it changes nothing you can see, and `DROP` would still delete the files. To make `DROP` keep them, you would also need `'external.table.purge'='FALSE'` (⚠️ VERIFY: not tested).

<details>
<summary><b>Go deeper: Hive 3+ changes and the lakehouse version of this idea</b></summary>

- **Managed tables became ACID by default** in Hive 3 on HDP 3, and other tools can't safely write them directly. That is one reason many teams made almost everything external. In the `apache/hive:4.0.0` Docker image the defaults are different: `hive.create.as.acid=false` and `hive.create.as.insert.only=false`, and a plain `CREATE TABLE` is translated to an external table with purge, as section 4 shows (checked 2026-12-13). Other distributions may set these differently (⚠️ VERIFY for yours).
- **`external.table.purge`**: a table property that makes `DROP` on an external table delete the files too. It exists in Apache Hive 4.0.0, which sets it to `TRUE` automatically on translated tables (checked 2026-12-13). ⚠️ VERIFY which older versions support it. Its existence is a reason to *always* read `DESCRIBE FORMATTED` before dropping.
- **Databricks Unity Catalog** has managed and external tables with the same meaning: managed tables live in storage the catalog controls, and dropping them removes the data; external tables point at a path you own. The details (for example, how long dropped managed data can be recovered) are platform-specific, so check them when you reach the Databricks chapters.
</details>

---

## Common mistakes
1. **Dropping a managed table that holds data nobody can recreate.** Raw data should live in an external table.
2. **Thinking `DROP` on an external table freed up disk space.** It didn't. The files are still there and still cost money in cloud storage.
3. **Two external tables on the same folder with different columns.** Both "work", and one of them returns garbage or NULLs. Keep one table per folder.
4. **Making a typo in `LOCATION`.** Hive does not check that the folder contains data. Queries just return 0 rows.
5. **Trying `TRUNCATE` on an external table.** It is refused. Remove the files, or drop and re-add partitions.

## Interview questions
1. What is the difference between a managed and an external table in Hive?
2. What happens to the data when you drop each one?
3. When would you choose an external table? Give a real example.
4. How do you find out whether an existing table is managed or external?
5. How do you convert a managed table to external?
6. Why can't you run UPDATE on an external table?

## Try it yourself (answers in [16-solutions.md](16-solutions.md#11-managed-vs-external-tables))
1. A teammate runs `DROP TABLE orders_raw;` and then `DROP TABLE orders;` (the tables from the mini project). What happens to the files of each?
2. Managed or external, and why? (a) App-click logs that a Kafka job writes to cloud storage every minute, also read by Spark. (b) A daily summary table that only a Hive job builds from other tables. (c) A restaurants lookup table loaded once from a CSV export that is kept in a backup folder.
3. You create an external table with a typo: `LOCATION '/tmp/foodrun/raws'`. What does `SELECT COUNT(*)` return, and does Hive give an error?
4. `TRUNCATE TABLE orders_raw;` fails. Why, and how would you empty that table?
5. A table's `DESCRIBE FORMATTED` shows `Table Type: MANAGED_TABLE`, and you need to drop the table but keep the files. What do you run first?

**Next:** [12-partitioning-and-bucketing.md](12-partitioning-and-bucketing.md)
