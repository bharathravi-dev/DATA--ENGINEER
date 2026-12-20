# 01: Row vs Columnar Storage ⭐

> Every file format makes one basic choice: store the data **one row after another**, or **one column after another**. That single choice decides how big the file is, how fast a query runs, and what the file is good for. This lesson shows both layouts on real FoodRun orders and measures the difference.

## What you'll learn
- What "row-oriented" and "column-oriented" mean, drawn out on three orders
- Why analytics (few columns, many rows) loves columns, and why apps (one whole row at a time) love rows
- The real size of 200,000 orders in five formats
- How much of each file a `SUM(total_amount)` query has to read

**Lab:** [project/labs/lab_01_file_formats.py](project/labs/lab_01_file_formats.py) · output in [results/labs/lab_01_file_formats.txt](project/results/labs/lab_01_file_formats.txt)

---

## 1. Two ways to write the same table

Take three FoodRun orders with four columns. The lab prints them both ways:

```
ROW-oriented (CSV, JSON, Avro): one order after another
    1 | Bangalore | DELIVERED | 138
    2 | Bangalore | DELIVERED | 125
    3 | Bangalore | DELIVERED | 388
COLUMN-oriented (Parquet, ORC): one column after another
    order_id      1 | 2 | 3
    city          Bangalore | Bangalore | Bangalore
    status        DELIVERED | DELIVERED | DELIVERED
    total_amount  138 | 125 | 388
```

On disk, a file is just a long line of bytes. In the row layout the bytes go `1, Bangalore, DELIVERED, 138, 2, Bangalore, ...`. In the column layout they go `1, 2, 3, Bangalore, Bangalore, Bangalore, DELIVERED, ...`.

| | Row-oriented | Column-oriented |
|---|---|---|
| Bytes next to each other | All the fields of one row | All the values of one column |
| Good at | Reading or writing **whole rows**: "show order 42", "insert this order" | Reading **a few columns of many rows**: "total revenue by city" |
| Bad at | Queries that need 1 column of 10: you still read all 10 | Writing one row at a time; reading one full row |
| Examples | CSV, JSON lines, Avro; the storage inside Postgres and MySQL | Parquet, ORC; inside Snowflake, BigQuery, Redshift, ClickHouse |
| Typical user | An app's database (OLTP, Ch 1 lesson 01) | A warehouse or lakehouse (OLAP, Ch 4) |

---

## 2. Why columns compress so well

Look at the `city` column above: `Bangalore, Bangalore, Bangalore`. Values in one column are the **same type** and often **repeat**. A compressor (lesson 04) and an encoder (lesson 03) can shrink that to "Bangalore × 3". In the row layout, `Bangalore` sits between a number and a status, so repeats are far apart and harder to spot.

Two tricks only columns allow:
- **Dictionary encoding:** store `Bangalore = 0, Mumbai = 1, ...` once, then write tiny numbers. FoodRun has 4 cities, so each city costs a couple of bits instead of 9 bytes.
- **Run-length encoding (RLE):** "0 repeated 812 times" instead of 812 zeros. This works best when similar values sit together, which is why **sorting** data before writing helps so much (lesson 03, section 4).

---

## 3. The size test: 200,000 orders

The lab writes the same 200,000 orders (10 columns) in each format. Real output:

```
format                     size     vs CSV
CSV                     16.6 MB       100%
JSON (lines)            43.1 MB       260%
Avro                     7.9 MB        48%
Avro + deflate           2.7 MB        16%
ORC (zstd)               1.8 MB        11%
Parquet (snappy)         2.6 MB        16%
```

How to read it:
- **JSON is the biggest** because every row repeats every column name: `{"order_id": 1, "order_ts": ...}` 200,000 times.
- **Avro is half of CSV** even without compression. It is binary (a number is stored as a number, not as text) and the schema is written once in the file header, not per row.
- **The columnar formats are 6–9× smaller than CSV.** ORC with ZSTD is the smallest here; Parquet with Snappy, the usual default, is close.
- Avro *with* compression gets close to Parquet on size. Size alone isn't the reason to pick columns. Section 4 is.

---

## 4. What a query must read

The question: `SELECT SUM(total_amount) FROM orders`. It needs 1 of the 10 columns.

```
format                       answer   bytes the reader must go through
CSV                      88,857,371   the whole file: 16.6 MB
JSON (lines)             88,857,371   the whole file: 43.1 MB
Avro                     88,857,371   the whole file: 7.9 MB
ORC (zstd)               88,857,371   only the total_amount streams
Parquet (snappy)         88,857,371   only the total_amount column: 248.6 KB (9% of the file)
```

Same answer everywhere. But with a row format the reader has to go through every byte, because `total_amount` is spread across the whole file. With Parquet it jumps straight to the `total_amount` column and reads **248.6 KB out of 16.6 MB of CSV: about 1.5%** of what CSV makes you read. This is called **column pruning** (or projection pushdown) and Spark does it for you whenever you `select` only some columns.

On cloud storage you pay for every byte read and wait for it too. A 1 TB CSV table where queries need 3 of 40 columns is a slow, expensive table. The same data in Parquet is a fast, cheap one.

---

## 5. So which layout, where?

```
 app writes one order at a time        landing / exchange              analytics
┌──────────────────────────┐   ┌──────────────────────────┐   ┌──────────────────────────┐
│ Postgres / MySQL (rows)  │──►│ JSON, CSV, Avro (rows)   │──►│ Parquet / Delta (columns)│
│ OLTP: "get order 42"     │   │ what sources send you    │   │ OLAP: "revenue by city"  │
└──────────────────────────┘   └──────────────────────────┘   └──────────────────────────┘
```

Rule of thumb for a data engineer: **accept whatever row format sources send into bronze, and store everything from silver onwards as columnar (Parquet inside Delta or Iceberg).** Lesson 02 covers each format's details.

---

## Try it
1. Run the lab: `cd project && python labs/lab_01_file_formats.py`. Do your sizes match within a few percent?
2. Without running anything: a query needs 2 of the 10 columns. Roughly what share of the Parquet file does it read? Why can't you just say "20%"? *(Hint: columns differ in size. Look at lesson 03's column table.)*
3. Your app team stores user profiles that are always read whole by user id. Should they use Parquet? Why not?
4. Open the CSV in `project/work/lab01/` with `head -3`, then try `head -c 300` on the Parquet file. What do you see, and why can't you `grep` a Parquet file?

Solutions: [17-solutions.md](17-solutions.md#01-row-vs-columnar-storage).

---

**Next:** [02: CSV, JSON, Avro, ORC, Parquet: When to Use Each](02-csv-json-avro-orc-parquet.md)
