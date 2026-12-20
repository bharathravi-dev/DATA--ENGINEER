# 21: Iceberg v3 Deep Dive: Deletion Vectors, Row Lineage, VARIANT

> Lesson 14 built Iceberg tables in **format v2**, the version most tables used until 2025. **Format v3** is the 2025–2026 update, and engines are now switching it on (see [Ch 17 · What's new 2026](../chapter-17-dbt-cloud-warehouses/16-whats-new-2026.md)). This lesson takes the FoodRun `orders` table, makes the same changes on a v2 table and a v3 table, and shows what is really different on disk. One idea per section.

## What you'll learn
- How a DELETE is stored: v2 **position-delete files** vs v3 **deletion vectors** in Puffin files
- **Row lineage**: a stable `_row_id` per row and a "last changed at" sequence number
- The **VARIANT** type for semi-structured JSON
- **Default values** in the spec, and why your engine may not support them yet
- Upgrading v2 → v3 in place, and why there is no way back
- A checklist for "should we turn on v3?"

**Lab:** [project/labs/lab_21_iceberg_v3.py](project/labs/lab_21_iceberg_v3.py) (Spark 4.0 + Iceberg 1.10.1, Java 17) · output in [results/labs/lab_21_iceberg_v3.txt](project/results/labs/lab_21_iceberg_v3.txt)

> The lab downloads the Iceberg runtime jar (about 45 MB) the first time. If you have a system-wide `SPARK_HOME` (for example Homebrew's Spark), the lab ignores it, because a different Spark version breaks the Iceberg jar.

---

## 0. The one-line idea

The **format version** is a number in `metadata.json` (`"format-version": 3`). It tells every engine which features the table may use. You choose it when you create the table:

```sql
CREATE TABLE lake.foodrun.orders (order_id BIGINT, city STRING, amount DOUBLE)
USING iceberg
TBLPROPERTIES ('format-version' = '3');
```

Everything else in this lesson follows from that number.

---

## 1. Deletes: position-delete files vs deletion vectors

FoodRun deletes one cancelled order. The table is set to **merge-on-read** (`write.delete.mode = merge-on-read`), so Iceberg does not rewrite the data file. It writes a small "these rows are gone" note instead, and readers skip those rows.

```
== 1. The same DELETE on a v2 table and a v3 table ==
  format v2:
    delete file: position deletes format=PARQUET  rows marked deleted=1
    on disk: ...-deletes.parquet
    rows left: 3
  format v3:
    delete file: position deletes format=PUFFIN   rows marked deleted=1
    on disk: ...-deletes.puffin
    rows left: 3
```

| | v2 | v3 |
|---|---|---|
| What the note is | A Parquet file of `(file_path, row_position)` rows | A **deletion vector**: a compressed bitmap (roaring bitmap) of deleted row positions |
| Stored in | Its own `.parquet` file | A **Puffin** file (`.puffin`), Iceberg's small file format for blobs like bitmaps and statistics |
| How many per data file | Any number (the spec allows many) | **At most one** per data file (the spec's rule) |
| Reader's job | Read and merge every delete file that might apply | Read one bitmap per data file |

If this sounds familiar, it is: Delta's deletion vectors from [lesson 11](11-liquid-clustering-cdf-deletion-vectors.md) are the same idea, and v3 uses a compatible bitmap layout. ⚠️ VERIFY the exact compatibility claim for your engines.

### What happens on a second delete?

```
  after a 2nd delete on the same data file:
    v2: delete files in the current snapshot=1 (marking 2 rows) | written in total=2
    v3: delete files in the current snapshot=1 (marking 2 rows) | written in total=2
```

Both tables show **one** delete file. The second DELETE wrote a new file that holds both rows and replaced the old one. For v3 that is the rule. For v2 it is just this writer being careful (Spark with Iceberg 1.7 and later). Older or other v2 writers leave one more delete file per DELETE, and every reader must merge them all. So v3 turns "good behaviour by some writers" into "a promise every reader can rely on".

> v3 also says new position-delete files should no longer be written to v3 tables: deletion vectors replace them. ⚠️ VERIFY in the spec before you rely on it.

---

## 2. Row lineage: every row gets an ID

In v3, each row gets two hidden columns:

- **`_row_id`**: a number given once, when the row is first written. It stays the same when the row is updated.
- **`_last_updated_sequence_number`**: the commit (sequence number) that last changed the row.

The lab runs three commits on a v3 table `lake.foodrun.orders`: INSERT orders 1–4 (sequence 1), DELETE order 4 (sequence 2), and UPDATE order 2's amount to 200 (sequence 3).

```sql
SELECT order_id, city, amount, _row_id, _last_updated_sequence_number
FROM lake.foodrun.orders;
```

```
== 2. Row lineage: _row_id and _last_updated_sequence_number (v3 only) ==
    order 1 Bengaluru  amount= 250.0  _row_id=0  last_updated_seq=1
    order 2 Chennai    amount= 200.0  _row_id=1  last_updated_seq=3
    order 3 Pune       amount= 320.0  _row_id=2  last_updated_seq=1
  order 2 was UPDATEd: its _row_id stayed 1, its sequence number moved to 3.
  Incremental read: 'rows changed after sequence 1' -> [2]
  the same column on the v2 table: [UNRESOLVED_COLUMN.WITH_SUGGESTION] A column, variable, or function parameter with name `_row_id` cannot be resolved. ...
```

Why it matters: a downstream job can ask "which rows changed since I last ran?" with a plain filter:

```sql
SELECT * FROM lake.foodrun.orders
WHERE _last_updated_sequence_number > 1;   -- 1 = the sequence I processed last time
```

| | Delta Change Data Feed (lesson 11) | Iceberg v3 row lineage |
|---|---|---|
| Turn on | `delta.enableChangeDataFeed = true` | Comes with v3 |
| What you get | Change rows with `_change_type` (insert, update_preimage, update_postimage, delete) | The current rows, with a stable ID and "last changed at" |
| Sees deleted rows? | Yes | No: a deleted row is simply gone. You need snapshot diffs for deletes |

---

## 3. VARIANT: JSON in one column

FoodRun's app sends a different bag of extras with each order: a coupon, the device, the list of dishes. Before v3 you either stored a JSON **string** (slow to query, no types) or a fixed **struct** (breaks when the app adds a field). v3 adds **VARIANT**: semi-structured data stored in an efficient binary form.

```sql
ALTER TABLE lake.foodrun.orders ADD COLUMN payload VARIANT;

INSERT INTO lake.foodrun.orders VALUES
  (5, 'Bengaluru', 410.0,
   parse_json('{"coupon": "FIRST50", "device": "ios", "items": [{"dish": "dosa", "qty": 2}]}'));

SELECT order_id,
       variant_get(payload, '$.coupon', 'string')        AS coupon,
       variant_get(payload, '$.device', 'string')        AS device,
       variant_get(payload, '$.items[0].dish', 'string') AS first_dish
FROM lake.foodrun.orders WHERE payload IS NOT NULL;
```

```
== 3. VARIANT: semi-structured data in one column (v3 only) ==
    order 5  coupon=FIRST50  device=ios      first_dish=dosa
    order 6  coupon=None     device=android  first_dish=None
  rows 1-3 have payload NULL: adding the column did not rewrite old files.
  VARIANT on the v2 table: Invalid schema for v2: Invalid type for payload: variant is not supported until v3
```

Order 6 has no coupon and no items, and that is fine: a missing path returns NULL. The same VARIANT type exists in Delta and Spark 4.0, so the SQL is the same in both.

---

## 4. Default values: in the spec, not everywhere yet

v3 lets a column have defaults:

- **`initial-default`**: the value old rows show for a column added later (instead of NULL)
- **`write-default`**: the value new rows get when the writer leaves the column out

```
== 4. Default values (in the v3 spec) ==
    Spark + Iceberg 1.10: Cannot add column tip since setting default values in Spark is currently unsupported
  The spec supports them; engines are still catching up. Check YOUR engine before you rely on it.
```

This is a useful lesson in itself: **"the format supports X" is not the same as "my engine supports X"**. Always test on the engines you actually use. ⚠️ VERIFY: newer Iceberg releases may add Spark support.

---

## 5. Upgrade v2 → v3 in place (one way only)

You don't need to rebuild an existing table. One property change upgrades it:

```sql
ALTER TABLE lake.foodrun.riders SET TBLPROPERTIES ('format-version' = '3');
```

```
== 5. Upgrade v2 -> v3 in place ==
    format-version now: 3 | data files before/after the upgrade: 4/4 (nothing rewritten, metadata only)
    old rows after the upgrade -> [(101, None), (102, None)] (rider_id, _row_id)
    (rows written before the upgrade have no lineage yet: _row_id is NULL until they are rewritten)
    downgrade to v2: Unsupported table change: Cannot downgrade v3 table to v2
```

Three things to notice:
1. **Cheap.** Only a new `metadata.json` is written. The 4 data files are untouched.
2. **Old rows have no lineage yet.** In this lab, rows written before the upgrade show `_row_id` NULL. ⚠️ VERIFY: the spec describes giving old rows IDs from the file's first row ID; what your engine shows may differ by version.
3. **No way back.** Once any engine has written v3 features (a deletion vector, a VARIANT column), a v2-only reader cannot read the table. So Iceberg refuses the downgrade.

---

## 6. What `metadata.json` says

```
== 6. What metadata.json says ==
    format-version: 3
    next-row-id:    7 (the next new row gets this _row_id)
    last-sequence-number: 4
    schema columns: [('order_id', 'long'), ('city', 'string'), ('amount', 'double'), ('payload', 'variant')]
    files in data/: *-deletes.puffin, *.parquet
```

`next-row-id` is new in v3: the table remembers the next free row ID, the same way a database sequence does. Open the file yourself (path in the lab output folder `project/work/lab21/warehouse/`) and find these fields.

---

## 7. Other v3 additions, and who supports it

v3 adds more than this lab shows. ⚠️ VERIFY each against the spec and your engine:
- **Geometry and geography** types for map data (rider locations, delivery zones)
- **Nanosecond timestamps** (`timestamp_ns`, `timestamptz_ns`)
- An **`unknown`** type for columns whose type isn't known yet
- **Multi-argument partition transforms**
- Groundwork for **table encryption**

Engine support (late 2026):

| Engine | v3 status |
|---|---|
| Spark + Iceberg 1.10 | Reads and writes v3 (this lab, verified). Default values not settable |
| PyIceberg 0.10 | Cannot write v3 (verified: `NotImplementedError`) |
| Snowflake | v3 GA, May 2026 (per [Ch 17](../chapter-17-dbt-cloud-warehouses/16-whats-new-2026.md)) ⚠️ VERIFY |
| Trino, Flink, Athena, BigQuery, Databricks | ⚠️ VERIFY in each engine's current docs |

### Should FoodRun turn on v3? A checklist
1. List **every** engine that reads or writes the table (Spark jobs, Snowflake, Trino dashboards, Python scripts, the catalog).
2. Check each one supports v3 **reads**, and every writer supports v3 **writes**. One old reader is enough to say "not yet".
3. Pick the feature you actually need: faster deletes on a table with many updates (deletion vectors), "what changed?" queries (row lineage), or app JSON (VARIANT).
4. Try it on a **copy** of the table first. The upgrade can't be undone.
5. Write the decision down as an ADR (Ch 25).

---

## Try it
1. Run the lab (`./run_labs.sh 21` from `project/`). In `work/lab21/warehouse/`, find a `.puffin` file and a `-deletes.parquet` file. Which table did each come from (`orders_v2` or `orders_v3`)?
2. Change the lab's section 2 to update order 3 as well. Predict its new `_row_id` and `_last_updated_sequence_number` before you run it.
3. FoodRun's Trino cluster can only read v2 tables. The data team wants v3 for the `orders` table. What do you tell them, and what would you check first?
4. Explain, in two sentences, why v3 allows "at most one deletion vector per data file" and why that helps readers.

Solutions: [17-solutions.md](17-solutions.md#21-iceberg-v3).

---

**Next chapter:** [Chapter 8: Spark Architecture & Core](../chapter-08-spark-architecture-core/README.md)
