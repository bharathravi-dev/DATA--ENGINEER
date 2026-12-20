# 03 · Data Layout That Survives 10× Growth ⭐⭐

> Lab: [lab_02_layout_for_10x_growth.py](project/labs/lab_02_layout_for_10x_growth.py) · output: [results](project/results/labs/lab_02_layout_for_10x_growth.txt)

A layout chosen at 1× is usually still running at 10×, because rewriting petabytes is expensive. Choose one that is right now and stays right.

## 1. The small-file test for partition schemes

Partition only when each partition is large: about **1 GB or more** of data, so files can be 128 MB–1 GB each. Lab 02 tests four schemes for the orders table (about 56 bytes per order):

```
scheme                  1x (1M/day, 6 cities)   10x (10M/day, 40 cities)   100x (100M/day, 200 cities)
date                    1 x 56.0 MB  small!      1 x 560.0 MB  ok           1 x 5,600.0 MB  ok
date + city             6 x 9.3 MB   small!     40 x 14.0 MB   small!     200 x 28.0 MB    small!
date + hour            24 x 2.3 MB   small!     24 x 23.3 MB   small!      24 x 233.3 MB   ok
date + restaurant_id 5,000 x 0.0 MB  small!  50,000 x 0.0 MB   small!  300,000 x 0.0 MB    small!
```

- At 1×, **even daily partitions are small**. Don't partition yet, or use month, and rely on clustering.
- `date` becomes right at 10× and stays right at 100×.
- Partitioning by a **high-cardinality** column (restaurant_id) never works: 50,000 restaurants × 365 days is 18 million directories. Listing, the Delta log and query planning all degrade with file count (Ch 7 lesson 12, Ch 23 lesson 09).
- Note: the lab sizes only the orders table. The ping and click tables are 30× bigger (lesson 01), so they reach "partition by date + hour" much sooner. Size each table separately.

## 2. Cluster inside files for everything else

Readers skip data using min/max statistics per file and per row group. That only works if similar values sit together. Measured on 2 million rows:

```
layout                           row groups  scanned (rid=1234)  scanned (day=7,rid=1234)  query ms
random order                            100        100 (100%)              100 (100%)      10.8
sorted by restaurant_id                 100          1 (  1%)                1 (  1%)       3.0
sorted by (day, restaurant_id)          100         59 ( 59%)                3 (  3%)       7.2
```

- Random order: every row group spans all restaurants, so nothing is skipped.
- Sorted by restaurant_id: 1 row group of 100 is read.
- A linear sort serves its **leading** column best. `(day, restaurant_id)` helps "day + restaurant" queries but not "restaurant only" (59% scanned).
- **Z-order and liquid clustering** interleave several columns, so each filter skips reasonably well, and liquid clustering lets you change clustering keys without rewriting partitions (Ch 7 lessons 10–11).

Clustering scales with data volume without creating more directories, which is why it survives 10×.

## 3. A layout decision checklist

1. List the top 5 queries by frequency and by cost (query history).
2. Partition by at most one low-cardinality column, usually date, and only if partitions are ≥ 1 GB at today's size.
3. Cluster by the filter columns of those queries (restaurant_id, city, customer_id).
4. Plan compaction: streaming writers create small files (Ch 25 lab 01 made 44 in a day). Schedule `OPTIMIZE` or use auto-compaction.
5. Write it in an ADR with a review trigger, such as "revisit partitioning when daily volume passes 1 GB for this table".

## Interview angle
"How would you partition this table?" First compute the partition size at today's and 10× volume. Partition coarsely, cluster for the real filter columns, and explain row-group skipping with min/max statistics. Name the anti-pattern: high-cardinality partitions and the small-file problem.

---

**Next:** [04 · SLA vs SLO vs SLI, and Error Budgets](04-sla-slo-sli-error-budgets.md)
