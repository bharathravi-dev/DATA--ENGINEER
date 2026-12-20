# 02: CSV, JSON, Avro, ORC, Parquet: When to Use Each

> Lesson 01 showed the size and speed gap. This lesson is the practical guide: what each format is, where you'll meet it, the traps it sets, and a one-page decision table you can take into an interview.

## What you'll learn
- The five formats a data engineer meets every week, and one line on each
- The traps: CSV quoting, JSON type drift, Avro schema evolution, ORC vs Parquet
- Which format belongs in landing, bronze, silver, gold and Kafka
- Splittable vs non-splittable files, and why Spark cares

**Lab:** the same [lab_01_file_formats.py](project/labs/lab_01_file_formats.py) as lesson 01.

---

## 1. The five formats at a glance

| Format | Layout | Schema stored? | Human-readable? | Typical place |
|---|---|---|---|---|
| **CSV** | Row, text | No (maybe a header line) | Yes | Exports from old systems, spreadsheets, vendor drops |
| **JSON / JSON lines** | Row, text | No, each record describes itself | Yes | APIs, app events, logs, NoSQL exports |
| **Avro** | Row, binary | **Yes, in the file header** | No | Kafka messages, CDC streams, data exchange between teams |
| **ORC** | Column, binary | Yes, in the footer | No | Hive (Ch 5), older Hadoop platforms |
| **Parquet** | Column, binary | Yes, in the footer | No | Everything analytical: Spark, Delta, Iceberg, Snowflake, BigQuery, DuckDB, pandas |

---

## 2. CSV: simple, everywhere, and full of traps

```
order_id,city,status,total_amount
1,Bangalore,DELIVERED,138
2,"Mumbai, Andheri",DELIVERED,125
```

Traps you will hit at work:
- **No types.** Is `0042` a number or a string? Is `03/04/2026` 3 April or 4 March? Every reader guesses. Spark's `inferSchema` reads the file twice and can still guess wrong (Ch 6 lesson 06).
- **Quoting and commas.** `"Mumbai, Andheri"` has a comma inside quotes. A naive `split(",")` (or `cut -d,` in Ch 3) breaks the row in two.
- **Newlines inside fields** (a customer note with Enter in it) break line-based tools. Spark needs `multiLine=true`.
- **Encoding.** UTF-8 vs Windows-1252 turns `Café` into `CafÃ©`.
- **No nulls.** Is an empty field NULL or an empty string? Decide with `nullValue` and `emptyValue` options.

Use CSV only at the edges: when a source can't send anything else, or when a human will open the file in Excel.

---

## 3. JSON: flexible, nested, and drifting

```json
{"order_id": 1, "city": "Bangalore", "items": [{"sku": "B12", "qty": 2}], "tip_amount": 20}
```

- **JSON lines** (one object per line, also called NDJSON) is what you want for big data: each line can be read separately, so Spark can split the file. A single big JSON array `[ {...}, {...} ]` can't be split and needs `multiLine=true`.
- **Nesting** is natural: arrays and objects inside a record. Chapter 10 is all about flattening it.
- **Type drift** is the trap: `"total_amount": 138` in one record and `"total_amount": "138.00"` in another. Auto Loader's rescued data column (Ch 6 lesson 08) exists for exactly this.
- **Size:** 2.6× CSV in lesson 01, because every key repeats on every line.

---

## 4. Avro: the format for messages and exchange

Avro is a **binary row format with the schema in the header**. The schema is JSON:

```json
{"type": "record", "name": "Order", "fields": [
  {"name": "order_id", "type": "long"},
  {"name": "city", "type": "string"},
  {"name": "tip_amount", "type": ["null", "int"], "default": null}
]}
```

Why people pick it:
- **Fast to write one record at a time**, because it's row-based. That suits Kafka producers and CDC tools like Debezium (Ch 13–14).
- **Schema evolution rules are built in.** A new field with a `default` can be added without breaking old readers. With a **Schema Registry** (Ch 13) producers and consumers agree on versions.
- **Compact:** 48% of CSV with no compression, 16% with deflate (lesson 01).

Why it's not for analytics: it's row-based, so `SUM(total_amount)` reads the whole file.

---

## 5. ORC vs Parquet

Both are columnar, both store min/max statistics, both compress well. The differences today are mostly about **ecosystem**:

| | ORC | Parquet |
|---|---|---|
| Born in | Hive (Hortonworks, 2013) | Twitter + Cloudera (2013), from Google's Dremel paper |
| Strong in | Hive ACID tables (Ch 5 lesson 13), Trino on Hive | Spark, Delta, Iceberg, Hudi, Snowflake, BigQuery, pandas, DuckDB, Polars |
| Size in lesson 01 | 1.8 MB (zstd) | 2.6 MB (snappy) |

The size gap in lesson 01 is mostly the codec (ZSTD vs Snappy), not the format. Write Parquet with ZSTD and it gets close (lesson 04). **Default to Parquet.** Choose ORC only when the platform you're joining already runs on it.

---

## 6. Splittable files

Spark reads a big file in parallel by giving each task a **split** (a byte range, usually up to 128 MB). That only works if a reader can start in the middle of the file.

| File | Splittable? | Why |
|---|---|---|
| CSV / JSON lines, uncompressed | Yes | A reader skips to the next newline |
| CSV / JSON lines, **gzip** | **No** | gzip must be read from the start. One 10 GB `.csv.gz` = one task |
| CSV / JSON lines, bzip2 | Yes, but slow | bzip2 has block markers |
| Avro, Parquet, ORC (any codec) | Yes | Compression happens inside blocks / row groups, and sync markers or the footer say where each starts |

Interview line: **"A single large gzipped CSV kills parallelism; ask the source for many smaller files or a splittable format."**

---

## 7. The decision table

| Where | Use | Why |
|---|---|---|
| Landing folder | Whatever the source sends (CSV, JSON, Avro, Parquet) | You don't control it. Keep the raw file |
| Bronze | Delta (Parquet inside), with the raw fields kept | Cheap to scan, replayable, ACID |
| Silver and gold | Delta or Iceberg (Parquet inside) | Columnar, statistics, MERGE, time travel |
| Kafka messages | Avro or Protobuf with Schema Registry; JSON for low volume | Row-based, compact, schema evolution |
| Sending data to another team or company | Parquet files, or Delta Sharing (Ch 25) | Typed, compact, readable by every tool |
| A file a human opens | CSV | Excel |

---

## Try it
1. In lesson 01's output, JSON lines is 43.1 MB and CSV is 16.6 MB. Using the column names in [common.py](project/common.py), estimate how many bytes per row JSON spends only on key names. Does it explain most of the gap?
2. A vendor sends one 20 GB `orders.csv.gz` every night. Your Spark job uses 1 task for the first stage and takes 40 minutes. Explain why, and give two fixes.
3. Write an Avro schema for a FoodRun `rider_location` event: `rider_id` (long), `lat` and `lon` (double), `ts` (timestamp in milliseconds), and an optional `battery_pct` (int) that older apps don't send.
4. Your team runs Trino on top of Hive tables stored as ORC. A new team joins with Spark and Delta. Which format would you standardise on for new tables, and what would you do with the old ones?

Solutions: [17-solutions.md](17-solutions.md#02-csv-json-avro-orc-parquet).

---

**Next:** [03: Inside a Parquet File](03-parquet-internals.md)
