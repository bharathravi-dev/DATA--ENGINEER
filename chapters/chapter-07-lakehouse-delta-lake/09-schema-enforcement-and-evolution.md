# 09: Schema Enforcement and Schema Evolution ⭐

> A Delta table knows its schema (it's in the log's `metaData` action) and **refuses writes that don't fit**. That's enforcement. When you *mean* to change the schema, you say so: `mergeSchema`, `overwriteSchema`, MERGE auto-merge, or `ALTER TABLE`. That's evolution. This lab tries each one on FoodRun orders.

## What you'll learn
- What enforcement blocks: extra columns, wrong types
- What happens to a **missing** column (it becomes NULL)
- `mergeSchema` to add columns on write; `overwriteSchema` to change types
- Schema evolution inside `MERGE` (`spark.databricks.delta.schema.autoMerge.enabled`)
- `ALTER TABLE` add / rename / drop, and why rename needs **column mapping**
- Type widening, and a policy for each medallion layer

**Lab:** [project/labs/lab_09_schema.py](project/labs/lab_09_schema.py) · output in [results/labs/lab_09_schema.txt](project/results/labs/lab_09_schema.txt)

---

## 1. Enforcement: refused writes

```
== 1. Schema enforcement ==
    append with an extra column            REFUSED [_LEGACY_ERROR_TEMP_DELTA_0007] A schema mismatch detected when writing to the Delta table ...
    append total_amount as STRING          REFUSED [DELTA_FAILED_TO_MERGE_FIELDS] Failed to merge fields 'total_amount' and 'total_amount'
    rows still: 100
```

Plain Parquet would have happily written both, leaving a folder where some files have a `tip_amount` column and some have `total_amount` as text. Readers would break weeks later. Delta stops it at write time, and the table is untouched (still 100 rows).

Rules of enforcement:
- **Extra column** in the data → refused.
- **Different type** that can't be safely cast → refused.
- **Missing column** in the data → **allowed**; it's filled with NULL (unless the column is `NOT NULL`).
- Column names are compared **case-insensitively**, but you can't have two columns differing only in case.

---

## 2. Evolution: add a column on purpose

```python
df_with_tip.write.format("delta").mode("append").option("mergeSchema", "true").save(path)
```

```
== 2. Schema evolution with mergeSchema ==
    append extra column + mergeSchema      OK
    last 3 columns now: items:int, total_amount:int, tip_amount:int
+-----------+---+
|tip_is_null|  n|
+-----------+---+
|      false|  5|
|       true|100|
+-----------+---+
    append WITHOUT payment_method          OK
    rows with NULL payment_method: 5
```

- The new column goes **at the end**. The 100 old rows read `tip_amount` as NULL. **No old file was rewritten**: the log's schema changed, and readers fill missing columns with NULL.
- Appending without `payment_method` just works and stores NULLs.

---

## 3. Changing a type: overwriteSchema

`mergeSchema` only adds columns (and allows a few safe widenings, section 6). It can't turn INT into STRING. For that you rewrite the table:

```python
(df.withColumn("total_amount", F.col("total_amount").cast("decimal(10,2)"))
   .write.format("delta").mode("overwrite").option("overwriteSchema", "true").save(path))
```

```
    mergeSchema, total_amount INT->STRING  REFUSED [DELTA_FAILED_TO_MERGE_FIELDS] ...
    overwrite + overwriteSchema            OK
    total_amount is now: ['decimal(10,2)']
```

`overwriteSchema` is a full rewrite and a breaking change for every reader. Old versions keep the old schema, so time travel still works.

---

## 4. Evolution inside MERGE

A source with a new `rating` column:

```
    MERGE, new rating column, autoMerge off OK
    last 3 columns: items:int, total_amount:decimal(10,2), tip_amount:int
    same MERGE with autoMerge on           OK
    last 3 columns: total_amount:decimal(10,2), tip_amount:int, rating:int
```

With auto-merge **off**, `UPDATE SET *` / `INSERT *` silently **ignore** the extra source column. The `MERGE` succeeds, and `rating` is dropped. That's a quiet data-loss trap. With it **on**, the column is added.

```python
spark.conf.set("spark.databricks.delta.schema.autoMerge.enabled", "true")
```

Newer Delta and Databricks versions also support `MERGE WITH SCHEMA EVOLUTION INTO ...` to turn it on for one statement. ⚠️ VERIFY the syntax for your version.

---

## 5. ALTER TABLE

```sql
ALTER TABLE orders ADD COLUMNS (coupon STRING);
ALTER TABLE orders RENAME COLUMN items TO item_count;   -- needs column mapping
ALTER TABLE orders DROP COLUMN coupon;                  -- needs column mapping
ALTER TABLE orders ALTER COLUMN status COMMENT 'latest order status';
```

```
    ADD COLUMNS (coupon STRING)            OK
    RENAME COLUMN items TO item_count      REFUSED [DELTA_UNSUPPORTED_RENAME_COLUMN] Column rename is not supported for your Delta table.
    RENAME after column mapping on         OK
```

**Why rename is refused at first:** Parquet files store column **names**. If the log says `item_count` but old files say `items`, readers can't match them. **Column mapping** gives every column a stable internal id (or physical name) so the logical name can change freely:

```sql
ALTER TABLE orders SET TBLPROPERTIES (
  'delta.columnMapping.mode' = 'name',
  'delta.minReaderVersion' = '2', 'delta.minWriterVersion' = '5');
```

The lab's history shows that as `SET TBLPROPERTIES` (v7) before `RENAME COLUMN` (v8). Turning on column mapping **upgrades the table protocol**, so very old readers can no longer read the table. Iceberg has had id-based columns from the start (lesson 14).

---

## 6. Type widening

Some changes are safe because every old value fits in the new type: `BYTE → SHORT → INT → LONG`, `FLOAT → DOUBLE`, a wider `DECIMAL`. Delta 4.0 and recent Databricks runtimes support the **type widening** table feature (`delta.enableTypeWidening = true`), which allows these with `ALTER TABLE ... ALTER COLUMN ... TYPE` or automatically during schema evolution, without rewriting files. ⚠️ VERIFY which widenings your version allows.

---

## 7. A policy per layer

| Layer | Policy | Why |
|---|---|---|
| Bronze | Accept new fields: Auto Loader `addNewColumns` or `rescue` (Ch 6 lesson 08); `mergeSchema` on | Never lose source data; bronze is the replay point |
| Silver | **Explicit schema**; changes go through code review; enforcement on | Many teams read silver; surprises here spread |
| Gold | Fixed, documented columns; changes announced to consumers | Dashboards and APIs break on renames |

Schema changes are a **contract** question as much as a technical one. Ch 25 covers data contracts between teams.

---

## Try it
1. Run the lab. Then append a DataFrame where `order_id` is a `STRING`. What error do you get?
2. FoodRun's app starts sending `tip_amount` on day 3. Write the bronze append and the silver change that adds the column there. Which needs a code review?
3. Your `MERGE INTO silver.orders ... UPDATE SET * INSERT *` has run for a month. The source gained `delivery_partner` three weeks ago. Auto-merge is off. What's in silver, and how do you recover the data?
4. Why can `ADD COLUMNS` run without column mapping but `DROP COLUMN` can't?

Solutions: [17-solutions.md](17-solutions.md#09-schema-enforcement-and-evolution).

---

**Next:** [10: OPTIMIZE, ZORDER and VACUUM](10-optimize-zorder-vacuum.md)
