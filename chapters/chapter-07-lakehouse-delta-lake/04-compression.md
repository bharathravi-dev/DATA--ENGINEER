# 04: Compression: Snappy, LZ4, GZIP, ZSTD

> Encoding (lesson 03) shrinks data using what it knows about a column. A **compression codec** then squeezes the encoded bytes further, without knowing anything about them. Every codec trades **size** against **CPU time**. This lab writes the same 1,000,000 orders with each codec so you can see the trade-off yourself.

## What you'll learn
- What the four common codecs are good at
- Real sizes and write times for 1,000,000 FoodRun orders
- ZSTD levels, and why level 19 is almost never worth it
- What Spark, Delta and Databricks use by default, and how to change it

**Lab:** [project/labs/lab_04_compression.py](project/labs/lab_04_compression.py) · output in [results/labs/lab_04_compression.txt](project/results/labs/lab_04_compression.txt)

---

## 1. The codecs

| Codec | Idea | Strength | Weakness |
|---|---|---|---|
| **none** | Store encoded pages as-is | Fastest; useful only for testing | Biggest |
| **Snappy** | Google, 2011. Built for speed, not ratio | Very fast to write and read; Spark's long-time default | Larger files |
| **LZ4** | Similar goals to Snappy | As fast as Snappy, often a bit faster to read | Similar size to Snappy |
| **GZIP** (deflate) | 1990s classic, high ratio | Small files; readable everywhere | Slow to write (5–6× slower here) |
| **ZSTD** (Zstandard) | Facebook, 2016. Tunable levels | GZIP-level size at Snappy-level speed | Very high levels are slow to write |

---

## 2. The real numbers

```
== Parquet, 1,000,000 orders, one file per codec ==
(times are best of 3 on this machine; yours will differ)
codec          size  vs none    write s     read s
none        14.4 MB     100%      0.141      0.017
snappy      10.5 MB      73%      0.151      0.015
lz4         10.5 MB      73%      0.150      0.015
gzip         7.8 MB      54%      0.877      0.017
zstd         7.4 MB      51%      0.155      0.015
```

What to take from it:
- **ZSTD is the smallest and as fast as Snappy to write.** That's why newer platforms are moving to ZSTD as the default.
- **GZIP is almost as small, but 5–6× slower to write.** No reason to pick it for Parquet any more.
- **Read times are all tiny** because the file is small and in memory. On real tables, smaller files usually mean *faster* reads, because the bottleneck is network and disk, not CPU.
- The "none" file is already small (14.4 MB for a million rows) because encoding did most of the work first.

---

## 3. ZSTD levels

```
level          size    write s
1            7.4 MB      0.156
3            7.4 MB      0.161
9            7.3 MB      0.243
19           7.2 MB      3.370
```

Level 19 saves 3% of space and costs **21× the write time** of level 3. The default (3) is the sweet spot. Higher levels make sense only for data written once and read thousands of times from expensive storage, and even then, measure first.

---

## 4. Defaults and how to change them

| Tool | Default Parquet codec | How to change |
|---|---|---|
| Open-source Spark 4 | Snappy | `spark.conf.set("spark.sql.parquet.compression.codec", "zstd")` or `.option("compression", "zstd")` |
| Delta Lake | Inherits Spark's setting | Same config; applies to new files only |
| Databricks | ⚠️ VERIFY on your runtime: newer runtimes have been moving to ZSTD for Delta | Same config |
| pyarrow / pandas | Snappy | `pq.write_table(t, path, compression="zstd")` |

Changing the codec never rewrites old files. Parquet stores the codec per column chunk, so a table can mix Snappy and ZSTD files and every reader handles it. `OPTIMIZE` (lesson 10) rewrites files with the current setting.

---

## 5. Compression on text files

For CSV and JSON, the codec wraps the **whole file**, and that matters for Spark (lesson 02, section 6):

| File | Splittable? | Use when |
|---|---|---|
| `orders.csv` | Yes | Fine for small landing files |
| `orders.csv.gz` | **No** | Only if files are small (< ~256 MB each) |
| `orders.csv.bz2` | Yes, slowly | Rarely worth it |
| `orders.csv.zst` | No (standard ZSTD frames) | Small files only |

---

## Try it
1. Run the lab. Is your ZSTD/Snappy size ratio close to 7.4/10.5 = 70%?
2. A silver table is 4 TB in Snappy. If ZSTD gives the same ratio as the lab, how much storage do you save? At $0.023 per GB-month (a common object-storage list price, ⚠️ check your cloud), what is that per year?
3. Why doesn't changing `spark.sql.parquet.compression.codec` shrink an existing table straight away? What would?
4. Your team asks for "maximum compression" on the gold tables that dashboards hit every minute. What do you answer?

Solutions: [17-solutions.md](17-solutions.md#04-compression).

---

**Next:** [05: Why Table Formats Exist](05-why-table-formats.md)
