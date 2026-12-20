# 03: Inside a Parquet File ⭐

> A Parquet file is not a mystery blob. It has a fixed structure: **row groups** that hold **column chunks** that hold **pages**, and a **footer** at the end with the schema and statistics. Once you can picture that structure, you can explain why `SELECT` of one column is cheap, why sorting speeds up filters, and why tiny files are bad. This lab opens a real FoodRun Parquet file and prints every layer.

## What you'll learn
- The layout: file → row groups → column chunks → pages → footer
- Why the footer is at the **end** of the file
- Encodings: plain, dictionary, run-length (RLE)
- Min/max statistics and how a reader **skips row groups** (predicate pushdown)
- Why sorting the data first makes the same filter skip 3 of 4 row groups

**Lab:** [project/labs/lab_03_parquet_internals.py](project/labs/lab_03_parquet_internals.py) · output in [results/labs/lab_03_parquet_internals.txt](project/results/labs/lab_03_parquet_internals.txt)

---

## 1. The layout

```
orders.parquet
┌──────────────────────────────────────────────────────────────┐
│ "PAR1"  (4 magic bytes)                                      │
├──────────────────────────────────────────────────────────────┤
│ Row group 0   (rows 0 – 49,999)                              │
│   ├─ column chunk: order_id      [page][page]...             │
│   ├─ column chunk: order_ts      [dict page][page][page]...  │
│   ├─ column chunk: city          [dict page][page]           │
│   └─ ... one chunk per column                                │
├──────────────────────────────────────────────────────────────┤
│ Row group 1   (rows 50,000 – 99,999)                         │
│ Row group 2 ...                                              │
│ Row group 3 ...                                              │
├──────────────────────────────────────────────────────────────┤
│ FOOTER: schema, row group list, for every column chunk:      │
│         offset, size, codec, encodings, min, max, null count │
├──────────────────────────────────────────────────────────────┤
│ footer length (4 bytes)  "PAR1"                              │
└──────────────────────────────────────────────────────────────┘
```

| Part | What it is | Typical size |
|---|---|---|
| **Row group** | A horizontal slice of the table: some rows, all columns | Spark writes up to 128 MB; pyarrow defaults to 1M rows (the lab sets 50,000 to show four) |
| **Column chunk** | One column's values inside one row group, stored together | |
| **Page** | The unit that's encoded and compressed | ~1 MB |
| **Footer** | Metadata for the whole file | A few KB |

**Why the footer is at the end:** the writer only knows the sizes and statistics after it has written the data. Putting the footer last means it can stream data out in one pass. A reader does the opposite: it reads the last 8 bytes, learns the footer length, reads the footer, and only then decides which byte ranges to fetch. On cloud storage that's a couple of small range requests before any data is read.

---

## 2. The real footer

```
file size        : 3.3 MB
rows             : 200,000
row groups       : 4
columns          : 10
footer size      : 5.5 KB
created by       : parquet-cpp-arrow version 21.0.0

row group        rows     compressed
0              50,000       833.6 KB
1              50,000       833.4 KB
...
```

5.5 KB of footer describes 3.3 MB of data. That's the "table of contents" a query engine reads first.

---

## 3. Column chunks in row group 0

```
column          type       codec          raw    on disk  encodings                  min .. max
order_id        INT64      SNAPPY    488.5 KB   293.3 KB  PLAIN,RLE,RLE_DICTIONARY   1 .. 50000
order_ts        INT64      SNAPPY    346.5 KB   304.6 KB  PLAIN,RLE,RLE_DICTIONARY   2026-03-01 08:00:00 .. 2026-03-01 22:59:58
order_date      INT32      SNAPPY        78 B       82 B  PLAIN,RLE,RLE_DICTIONARY   2026-03-01 .. 2026-03-01
city            BYTE_ARRAY SNAPPY     12.4 KB    12.4 KB  PLAIN,RLE,RLE_DICTIONARY   Bangalore .. Mumbai
customer_id     INT64      SNAPPY    118.6 KB    99.0 KB  PLAIN,RLE,RLE_DICTIONARY   1 .. 5000
status          BYTE_ARRAY SNAPPY     11.2 KB     9.4 KB  PLAIN,RLE,RLE_DICTIONARY   CANCELLED .. OUT_FOR_DELIVERY
total_amount    INT64      SNAPPY     69.2 KB    65.2 KB  PLAIN,RLE,RLE_DICTIONARY   80 .. 1100
...
```

Things to notice:
- **Physical types are few:** `INT32`, `INT64`, `BYTE_ARRAY` (strings), `DOUBLE`, `BOOLEAN`, ... A **logical type** on top says how to read them: `order_ts` is an `INT64` holding microseconds, shown as a timestamp; `order_date` is an `INT32` holding days since 1970.
- **`order_date` is 78 bytes for 50,000 rows.** Every value is the same day, so it's one dictionary entry plus "repeat 50,000 times".
- **`order_id` is the biggest column.** Every value is different, so dictionaries and repeats don't help. Unique IDs are always the expensive column.
- **`city`: raw = on disk.** It's already tiny after encoding, so Snappy finds nothing more to squeeze.
- Every chunk has **min and max**. Section 5 uses them.

---

## 4. Encodings: dictionary and RLE

```
city         distinct=4        dictionary page=True  raw=49.7 KB   on disk=49.7 KB
status       distinct=3        dictionary page=True  raw=45.0 KB   on disk=37.7 KB
customer_id  distinct=5,000    dictionary page=True  raw=474.4 KB  on disk=396.2 KB
order_id     distinct=200,000  dictionary page=True  raw=1.9 MB    on disk=1.1 MB
city column alone, no compression: plain=2.3 MB  with dictionary=49.7 KB
```

**Dictionary encoding** writes each distinct value once in a dictionary page, then stores each row as a small integer index. Those indexes are then **run-length / bit-packed** (RLE): 4 cities fit in 2 bits each, and runs of the same city collapse further.

The last line is the headline: the `city` column for 200,000 rows is **2.3 MB plain** and **49.7 KB with a dictionary**, a 47× saving, *before* any compression codec. Low-cardinality columns (city, status, payment method, country) are almost free in Parquet.

Writers fall back to plain encoding when the dictionary gets too big (high-cardinality columns like `order_id`), which is why that column barely shrinks.

---

## 5. Min/max statistics and skipping

Query: `WHERE total_amount > 1000`. 4,504 of 200,000 rows match.

```
  UNSORTED file (orders in time order):
    row group 0: min=80     max=1100   -> must read
    row group 1: min=80     max=1100   -> must read
    row group 2: min=80     max=1100   -> must read
    row group 3: min=80     max=1100   -> must read
    => 0 of 4 row groups skipped
  SORTED by total_amount:
    row group 0: min=80     max=263    -> SKIP (no row can match)
    row group 1: min=263    max=381    -> SKIP (no row can match)
    row group 2: min=381    max=606    -> SKIP (no row can match)
    row group 3: min=606    max=1100   -> must read
    => 3 of 4 row groups skipped
  pyarrow read with filter -> 4,504 rows (same answer, fewer bytes read)
```

The reader checks each row group's min and max **in the footer** before reading it. If `max ≤ 1000`, no row in that group can match, so it skips it. This is **predicate pushdown**.

But stats only help if values are **clustered**. In the unsorted file, every row group has cheap and expensive orders, so every min is 80 and every max is 1,100, and nothing can be skipped. Sorted by `total_amount`, each row group covers a narrow range, and 3 of 4 are skipped.

That's the whole idea behind Delta's `ZORDER` and liquid clustering (lessons 10–11): **arrange the data so that min/max ranges are narrow for the columns people filter on.** Delta also keeps the same min/max per *file* in its log, so it can skip whole files before even opening a footer.

---

## 6. What this means for you

| Fact | Consequence |
|---|---|
| Columns are stored apart | `select` only the columns you need. `SELECT *` on a 200-column table is a waste |
| Statistics are per row group (and per file in Delta) | Filter on columns the data is sorted or clustered by |
| Low-cardinality columns are tiny | Don't "normalise away" status or city strings to save space in Parquet; the dictionary does it |
| The footer has to be read first | Many tiny files = many footers + many requests. Lesson 12 measures it |
| Files are written once | You can't change a row in place. Lesson 05 shows why that's a problem, and Delta's answer |

---

## Try it
1. Run the lab and find the row group size the lab sets. Change it to 10,000 and re-run. How many row groups now, and how big is the footer?
2. Use `pyarrow.parquet.ParquetFile(path).metadata.row_group(0).column(5).statistics` on `work/lab03/orders.parquet` and print the stats for `customer_id`. Would `WHERE customer_id = 4321` skip any row group in the unsorted file? Why not?
3. Which FoodRun column would you sort by if most queries filter on `order_ts` ranges? What about if they filter on `customer_id`? Can you sort by both? *(Lesson 10 has the answer: Z-order.)*
4. Explain to a non-technical friend why a 47× smaller `city` column doesn't make the whole file 47× smaller.

Solutions: [17-solutions.md](17-solutions.md#03-parquet-internals).

---

**Next:** [04: Compression: Snappy, LZ4, GZIP, ZSTD](04-compression.md)
