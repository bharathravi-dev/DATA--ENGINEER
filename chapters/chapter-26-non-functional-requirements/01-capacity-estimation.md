# 01 · Capacity Estimation ⭐⭐

> Lab: [lab_01_capacity_estimation.py](project/labs/lab_01_capacity_estimation.py) (parts 1–2) · output: [results](project/results/labs/lab_01_capacity_estimation.txt)

Ch 22 lesson 02 taught back-of-the-envelope arithmetic for interviews. At work, the same arithmetic decides budgets and cluster sizes, so two things change: **measure the inputs**, and **size every stream, not just the famous one.**

## 1. Measure, don't guess

Lab 01 writes 39,589 real FoodRun order events three ways:

```
json        8.1 MB   205.1 B/event  ratio vs JSON  1.0x
snappy      1.6 MB    41.1 B/event  ratio vs JSON  5.0x
zstd        1.1 MB    28.1 B/event  ratio vs JSON  7.3x
```

"Parquet compresses about 10×" is a rule of thumb; your data gave 5× with snappy and 7.3× with zstd. A 30% error in compression is a 30% error in the storage budget. Measure on a day of real (or realistic) data before you estimate. It takes ten minutes.

## 2. The chain

```
orders/day × events per order × bytes per event        = raw bytes/day   (per stream)
raw/day ÷ compression × (1 + time-travel overhead)      = lake bytes/day
lake/day × 365 × years                                  = lake total
raw/day × Kafka replicas × retention days               = Kafka disk
```

Write every assumption next to the number, as the lab does:

```python
ASSUME = dict(order_events_per_order=2.0, rider_ping_bytes=180, pings_per_order=40,
              click_bytes=350, clicks_per_order=25, kafka_replicas=3, kafka_retention_days=7,
              lake_years=3, time_travel_overhead=0.15)
```

## 3. FoodRun from 1,000 to 10 million orders a day

```
  orders/day     raw/day    lake/day   lake 3 yr  kafka disk
       1,000     16.4 MB      2.6 MB      2.8 GB    343.6 MB
     100,000      1.6 GB    258.1 MB    282.6 GB     34.4 GB
   1,000,000     16.4 GB      2.6 GB      2.8 TB    343.6 GB
  10,000,000    163.6 GB     25.8 GB     28.3 TB      3.4 TB
At every scale the mix is the same: orders 3%, pings 44%, clicks 53%.
```

What to take away:
- **The orders table is 3% of the bytes.** Rider pings and app clicks drive storage, Kafka and compute. A design review that sizes only "orders" is off by 30×.
- **Kafka disk exceeds the lake per day** because of 3 replicas × 7 days of raw (uncompressed or lightly compressed) data. Tiered storage changes this (Ch 13 lesson 05).
- **Hidden multipliers:** time-travel versions (+15% here), Bronze + Silver + Gold copies (often 2–3× the Silver size), dev and test copies, backups and replicas (lesson 06). Add them explicitly or the bill surprises you.
- 28 TB in 3 years at 10M orders a day is **not big** for object storage. Storage is rarely the expensive part; compute that scans it repeatedly is (lesson 11).

## 4. Turning estimates into requirements

An estimate becomes an NFR when it has a target and an owner:

| NFR | FoodRun value | Source |
|---|---|---|
| Lake storage at target scale, 3 years | ≤ 40 TB (finance plan) | lab 01 says 28.2 TB: pass |
| Kafka partitions planned | 24 | lesson 02 says 32 needed: fail |
| Growth assumption | 10× in 3 years | business plan |

The mini project (lesson 13) checks these automatically from `nfr_spec.yaml`.

## Interview angle
"Size this pipeline." List the streams, measure or state bytes per event, show the chain with units, and include replicas, retention and layer copies. Then say which stream dominates and what you'd measure first in production to correct the estimate.

---

**Next:** [02 · Throughput, Latency and Freshness Targets](02-throughput-latency-freshness.md)
