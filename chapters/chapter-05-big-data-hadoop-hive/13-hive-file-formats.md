# 13: Hive file formats ⭐⭐

> A Hive table is files plus metadata, and the **file format** decides how fast those files can be read. Swap CSV for a columnar format and a query can read a fraction of the bytes, with no change to the SQL. This lesson starts with the one idea that matters most, row vs column storage, and then walks through the formats you'll meet: Text, SequenceFile, Avro, RCFile, ORC and Parquet.

## What you'll learn
- Row-based vs column-based storage, with FoodRun rows
- The three tricks columnar formats use: column pruning, statistics, compression
- What's inside an ORC file and a Parquet file
- Compression codecs, and why "splittable" matters
- Which format to choose, and how to convert a table from one to another

---

## 1. Row storage vs column storage

Here are three orders from the sample data:

| order_id | city | status | total_amount |
|---|---|---|---|
| 101 | Bangalore | DELIVERED | 260 |
| 102 | Bangalore | DELIVERED | 778 |
| 103 | Mumbai | DELIVERED | 450 |

(Columns shortened for the picture.) A file is one long line of bytes, so the format has to pick an order to write them in.

**Row storage** writes one whole row, then the next:

```
101,Bangalore,DELIVERED,260 | 102,Bangalore,DELIVERED,778 | 103,Mumbai,DELIVERED,450
```

**Column storage** writes all the values of one column, then the next column:

```
101,102,103 | Bangalore,Bangalore,Mumbai | DELIVERED,DELIVERED,DELIVERED | 260,778,450
```

Same data, different order. Now run a typical analytics query:

```sql
SELECT SUM(total_amount) FROM orders;
```

- **Row storage:** to find every `total_amount`, Hive must read every byte of every row, including the city, status, restaurant name and so on. The real table has 11 columns, so most of what it reads is thrown away.
- **Column storage:** Hive jumps straight to the `total_amount` block and reads only that.

That's the whole idea. **Analytics queries read a few columns of many rows**, so column storage wins. Apps that read or write **whole rows one at a time** (like the FoodRun app saving one new order) suit row storage, which is why PostgreSQL and MySQL store rows. Chapter 4's OLTP vs OLAP split shows up again here, at the file level.

| | Row storage | Column storage |
|---|---|---|
| Good at | Writing a row, reading whole rows | Reading a few columns of many rows |
| Typical user | App database (OLTP) | Analytics, data warehouse (OLAP) |
| Hive formats | TEXTFILE, SequenceFile, Avro | ORC, Parquet (RCFile is the early hybrid) |

---

## 2. Why column storage is even faster than it sounds

Reading fewer columns is trick one. Columnar formats add two more.

### Trick 2: statistics let Hive skip chunks

Column files are cut into chunks of rows, and each chunk stores small **statistics**: the min and max value of each column, plus counts. Ask for:

```sql
SELECT * FROM orders WHERE total_amount > 1000;
```

and a reader can check the stats first. A chunk whose `total_amount` max is 980 can't contain a match, so it is skipped without being read. This is called **predicate pushdown**: the filter is "pushed down" into the file reader. It's partition pruning (lesson 12) at a finer grain, inside the files.

### Trick 3: similar values compress very well

A column holds values of one type, often repeated. FoodRun's `city` column is just 4 distinct words repeated 100,000 times. Columnar formats use **encodings** before general compression:

- **Dictionary encoding:** store `Bangalore=0, Chennai=1, Hyderabad=2, Mumbai=3` once, then store small numbers instead of words.
- **Run-length encoding (RLE):** `DELIVERED, DELIVERED, DELIVERED, DELIVERED` becomes "DELIVERED × 4".

Row storage mixes types in every row, so none of these tricks work as well.

---

## 3. The formats, one at a time

### TEXTFILE (CSV and friends): the default

```sql
STORED AS TEXTFILE     -- with ROW FORMAT DELIMITED FIELDS TERMINATED BY ','
```

Plain text, one row per line. `orders_raw` uses it, because that's how the files arrived.

- ✅ Human-readable. Any tool can produce and read it.
- ❌ Slowest to query. Numbers are stored as characters and must be parsed on every read. No statistics, so no skipping.
- ❌ No real schema: a comma inside a restaurant name breaks the row (lesson 10's "ROW FORMAT" note).

The 100,000 generated orders take **7,494,592 bytes (about 7.5 MB)** as CSV: 7 files of about 1.07 MB each. (Measured with `ls -l` on the generated files.)

### SequenceFile: Hadoop's binary key-value file

A binary file of key-value pairs, made for MapReduce. Faster to parse than text and splittable even when compressed. You'll rarely choose it today. It's listed so you recognise it in old systems.

### Avro: row-based with a schema

Each Avro file carries its **schema** (written in JSON) inside it, then the rows in compact binary form.

- ✅ **Schema evolution:** you can add a column with a default value, and old files still read correctly with the new schema. That's why Avro is popular for **Kafka messages** and for data in transit.
- ✅ Fast to write row by row.
- ❌ Row-based, so analytics queries still read every column.

### RCFile: the first columnar attempt

Record Columnar File. Splits rows into groups, then stores each group column by column. It proved the idea but had limited compression and no rich statistics. **ORC replaced it**, and its name says so: Optimized Row Columnar.

### ORC: Hive's own columnar format

```sql
STORED AS ORC
```

Designed for Hive. The managed `orders` table in the mini project is ORC. Inside an ORC file:

```
┌────────────────────────────────────────┐
│ Stripe 1                               │
│   Index data   (min/max per column,    │
│                 per 10,000 rows)       │
│   Row data     (column by column)      │
│   Stripe footer                        │
├────────────────────────────────────────┤
│ Stripe 2 ...                           │
├────────────────────────────────────────┤
│ File footer   (list of stripes,        │
│                stats per column)       │
│ Postscript    (compression, version)   │
└────────────────────────────────────────┘
```

- **Stripe:** a big group of rows (default target size 64 MB ⚠️ VERIFY; in the mini project each ORC file is far smaller than that, so `orcfiledump` shows just 1 stripe per file), stored column by column. Different stripes can be read by different tasks in parallel.
- **Index data:** min/max (and more) for each column every 10,000 rows by default (`orc.row.index.stride`; checked with `orcfiledump --rowindex` on `apache/hive:4.0.0`: a 14,285-row file had two index entries, 10,000 rows and 4,285 rows). This lets a reader skip row groups *inside* a stripe.
- **Footers:** stats for the whole file and each stripe, so a reader can skip whole stripes or whole files.
- **Bloom filters** (optional, per column): answer "is the value 1046 *possibly* in this chunk?" Good for equality filters on high-cardinality columns like `customer_id`. Turn on with `TBLPROPERTIES ('orc.bloom.filter.columns'='customer_id')`.
- **Compression:** ZLIB by default. SNAPPY and others are options: `TBLPROPERTIES ('orc.compress'='SNAPPY')`.
- **ACID:** Hive's `UPDATE`/`DELETE`/`MERGE` (lesson 10, [03_acid_optional.hql](project/hive/03_acid_optional.hql)) require ORC.

### Parquet: the columnar format everyone else uses

```sql
STORED AS PARQUET
```

Created outside Hive (by Twitter and Cloudera), and today the default columnar format for Spark, Delta Lake, Iceberg, DuckDB, pandas, BigQuery exports and more. The mini project builds `orders_parquet` with CTAS to compare. Inside a Parquet file:

```
┌────────────────────────────────────────┐
│ Row group 1                            │
│   Column chunk: order_id               │
│      Page, Page, ...                   │
│   Column chunk: city                   │
│      Page, Page, ...                   │
│   ...                                  │
├────────────────────────────────────────┤
│ Row group 2 ...                        │
├────────────────────────────────────────┤
│ Footer   (schema, row groups,          │
│           min/max per column chunk)    │
└────────────────────────────────────────┘
```

The names differ, but the design is close to ORC's: **row group ≈ stripe**, **column chunk** = one column inside one row group, **page** = the smallest unit that's encoded and compressed. The footer holds the schema and statistics that enable skipping.

> Note the footer sits at the **end** of both formats. A reader first reads the last few bytes, learns where everything is, then jumps straight to the columns it needs. It's also why you can't stream-append rows to an existing Parquet or ORC file: you write a new file.

---

## 4. ORC vs Parquet

| | ORC | Parquet |
|---|---|---|
| Origin | Hive project | Twitter and Cloudera, for the whole Hadoop ecosystem |
| Best support | Hive (ACID only works on ORC) | Spark, Delta Lake, Iceberg, DuckDB, pandas, cloud warehouses |
| Structure | Stripes → row index → columns | Row groups → column chunks → pages |
| Nested data (ARRAY/MAP/STRUCT) | Supported | Supported, with a design aimed at nested data |
| Default compression in Hive | ZLIB (checked on `apache/hive:4.0.0` with `orcfiledump`) | **Uncompressed** on `apache/hive:4.0.0` (checked by reading the file footer). Set `TBLPROPERTIES ('parquet.compression'='SNAPPY')` to compress it |

**How to choose:**

- Staying in Hive and need ACID → **ORC**.
- Anything that other tools will read, and anything heading towards a lakehouse → **Parquet**. Delta Lake and (by default) Iceberg store their data as Parquet files, so this is the format you'll live with from Chapter 7 onwards.

Benchmarks comparing the two exist in both directions, and the results depend heavily on the data and settings. Don't trust a single "X is 30% faster" claim. Measure on your own data (section 7).

---

## 5. Compression and "splittable"

Compression trades CPU time for fewer bytes on disk and across the network. In big data, reading bytes is usually the slow part, so compression typically pays for itself.

| Codec | Compresses | Speed | Splittable as a plain `.csv.gz`-style file? |
|---|---|---|---|
| gzip / ZLIB (DEFLATE) | Well | Medium | ❌ No |
| bzip2 | Very well | Slow | ✅ Yes |
| Snappy | Moderately | Very fast | ❌ No (as a plain file) |
| LZO | Moderately | Fast | Only with an extra index file |
| ZSTD | Well | Fast | ❌ No (as a plain file) |

### Why "splittable" matters

Remember lesson 6: a big input file is split, and each split goes to its own map task. That only works if a task can **start reading in the middle** of the file.

- A 1 GB `orders.csv` → 8 splits → 8 tasks in parallel.
- A 1 GB `orders.csv.gz` → gzip can only be read from the start → **1 split → 1 task.** Seven of your eight cores sit idle.

**The good news:** ORC and Parquet compress *each chunk separately* (each ORC stream inside a stripe, each Parquet page). The file stays splittable at stripe or row-group boundaries **whatever codec you pick**. So "Snappy isn't splittable" only matters for raw text files, not for Snappy-compressed Parquet.

**Practical rule:** land raw text files with no compression or with bzip2 if you must keep them as text; convert them to ORC or Parquet with Snappy or ZSTD (or ORC's default ZLIB) for querying.

---

## 6. Converting a table to another format

You never edit a file's format in place. You **write a new table** in the new format by reading the old one:

```sql
-- One step: create and fill (CTAS). This is how orders_parquet is made.
CREATE TABLE orders_parquet STORED AS PARQUET AS
SELECT * FROM orders_raw;

-- Two steps: create with full control (partitions, properties), then fill.
CREATE TABLE orders_snappy (
  order_id INT, order_time STRING, city STRING, restaurant_id INT,
  restaurant_name STRING, cuisine STRING, customer_id INT,
  status STRING, payment_method STRING, total_amount INT
)
PARTITIONED BY (order_date STRING)
STORED AS ORC
TBLPROPERTIES ('orc.compress' = 'SNAPPY');

INSERT OVERWRITE TABLE orders_snappy PARTITION (order_date)
SELECT * FROM orders_raw;      -- order_date is already the last column of orders_raw
```

Note that a CTAS from a partitioned table makes `order_date` an ordinary column in `orders_parquet`, not a partition. Use the two-step form when you want to keep the partitions. Hive 4 can do it in one step: on `apache/hive:4.0.0`, `CREATE TABLE t PARTITIONED BY (order_date) STORED AS ORC AS SELECT order_id, total_amount, order_date FROM orders;` made 7 partitions and 100,000 rows. The partition column must come last in the SELECT. That test ran with `hive.exec.dynamic.partition.mode=nonstrict` set, and was not tried without it.

To check which format a table uses:

```sql
DESCRIBE FORMATTED orders;
-- InputFormat:   org.apache.hadoop.hive.ql.io.orc.OrcInputFormat
-- OutputFormat:  org.apache.hadoop.hive.ql.io.orc.OrcOutputFormat
-- SerDe Library: org.apache.hadoop.hive.ql.io.orc.OrcSerde
```

(These are exactly the three class names `DESCRIBE FORMATTED orders` printed on `apache/hive:4.0.0`.)

---

## 7. Measure it yourself

The numbers that matter are the ones you measure. In the mini project's container, after [01_create_tables.hql](project/hive/01_create_tables.hql) has run:

```sql
-- in Beeline: where does each table live?
DESCRIBE FORMATTED orders;            -- read the Location line
DESCRIBE FORMATTED orders_parquet;
```

```bash
# on your laptop: total bytes in each table folder (paste each Location path)
docker exec hive4 du -sb /path/from/orders/Location
docker exec hive4 du -sb /path/from/orders_parquet/Location
```

Fill in this table in your notes:

| Table | Format | Bytes | vs CSV |
|---|---|---|---|
| orders_raw | TEXTFILE (CSV) | 7,494,592 (measured) | 1.0× |
| orders | ORC (ZLIB) | *you measure* | |
| orders_parquet | Parquet | *you measure* | |

**What the author measured** on `apache/hive:4.0.0` (2026-12-13). `du -sb` works there because the warehouse is on the container's local disk (`file:/opt/hive/data/warehouse`). On a real cluster it is in HDFS, so use `hdfs dfs -du -s` instead. Your bytes may differ slightly.

| Table | Format | totalSize (DESCRIBE FORMATTED) | vs CSV |
|---|---|---|---|
| orders_raw | TEXTFILE (CSV) | 7,494,592 | 1.0× |
| orders_parquet | Parquet, **uncompressed** (the image's default) | 2,271,351 | about 3.3× smaller |
| (temporary test table) | Parquet with `'parquet.compression'='SNAPPY'` | 1,612,860 | about 4.6× smaller |
| orders | ORC, ZLIB | 869,719 | about 8.6× smaller |

Two things make this an uneven race. First, the default Parquet table was not compressed at all, while ORC used ZLIB. Second, `orders` is partitioned, so `order_date` is stored in the folder names rather than inside the files, while the CTAS Parquet table stores `order_date` in every row. So don't read this as "ORC is always 2× smaller than Parquet". Read it as: **columnar plus compression is several times smaller than CSV, and you must check which codec you actually got.**

Then compare query speed: run `SELECT SUM(total_amount) FROM orders_raw;` and the same on `orders`, and note Beeline's reported time. With only 7.5 MB, startup time will dominate and the gap will be small. The gap grows with the data.

<details>
<summary><b>Go deeper: tuning knobs and what lakehouse formats add</b></summary>

- **File size matters as much as format.** Thousands of tiny ORC files lose most of the benefit (lesson 5's small-files problem again). Teams run compaction jobs to merge small files into large ones. Delta Lake's `OPTIMIZE` does this for you (Chapter 7).
- **Vectorized reading** (`hive.vectorized.execution.enabled`) processes batches of rows (around 1,024 ⚠️ VERIFY) at a time instead of one row at a time, and works best with ORC. Defaults vary by version. In the `apache/hive:4.0.0` image, `hive.vectorized.execution.enabled` and `hive.vectorized.execution.reduce.enabled` are both `true`.
- **Statistics for the optimizer:** `ANALYZE TABLE orders PARTITION (order_date) COMPUTE STATISTICS FOR COLUMNS;` stores table-level stats in the Metastore, which the cost-based optimizer uses to plan joins. That's different from the file-level stats inside ORC/Parquet.
- **Delta Lake and Iceberg are not new file formats.** They are *table formats*: Parquet files plus a transaction log or metadata tree that adds ACID, time travel and schema enforcement. Think of "Parquet + a smarter Metastore". Chapter 7 builds on exactly what you learned here.
</details>

---

## Common mistakes
1. **Querying raw CSV tables directly in production.** Land as text, convert to ORC/Parquet, query the converted table.
2. **Gzipping big text files before loading.** Each file becomes one split, so one task. Use a splittable codec or convert to a columnar format.
3. **Expecting `ALTER TABLE … SET FILEFORMAT` to convert data.** It changes only the metadata. The old files stay in the old format and become unreadable. Rewrite with `INSERT OVERWRITE` or CTAS.
4. **`SELECT *` on a columnar table.** It throws away trick 1. Select only the columns you need.
5. **Believing one benchmark.** ORC vs Parquet results depend on the data. Measure your own.

## Interview questions
1. What's the difference between row-based and column-based storage? When is each better?
2. What is predicate pushdown, and what in an ORC or Parquet file makes it possible?
3. Describe the structure of an ORC file. Of a Parquet file.
4. ORC or Parquet: which would you choose, and why?
5. What does "splittable" mean for a compression codec? Why is a big `.csv.gz` file a problem?
6. Why is Avro popular for Kafka even though it's row-based?
7. Are Delta Lake and Iceberg file formats?

## Try it yourself (answers in [16-solutions.md](16-solutions.md#13-hive-file-formats))
1. For each workload, row or column storage? (a) The FoodRun app saving each new order as it's placed. (b) "Total revenue per city per month for the last 2 years". (c) Sending each order event to Kafka for other services.
2. An ORC stripe's `total_amount` statistics say min = 90, max = 640. Does Hive need to read that stripe for `WHERE total_amount > 1000`? For `WHERE total_amount = 500`?
3. You receive one 12 GB file `orders_2025.csv.gz`. How many map tasks will read it, and what would you do about it?
4. A teammate runs `ALTER TABLE orders_raw SET FILEFORMAT ORC;` hoping to convert it. What happens when they query the table, and what should they have done?
5. Write the statement that creates a Parquet copy of `orders` containing only DELIVERED orders, with just `order_id`, `city`, `customer_id` and `total_amount`.

**Next:** [14-mini-project-foodrun-orders.md](14-mini-project-foodrun-orders.md)
