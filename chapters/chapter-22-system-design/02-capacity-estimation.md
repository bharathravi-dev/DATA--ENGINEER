# 02: Back-of-the-Envelope Capacity Estimation

> Numbers turn a vague design into a concrete one. Two minutes of arithmetic tells you whether you need 1 Kafka partition or 100, 3 files a day or 300,000, one node or fifty, and whether storage or compute will dominate the bill.

## What you'll learn
- The numbers to memorise
- From events/day to events/s, MB/s, GB/day, TB/year
- Files, partitions and compute from those numbers
- Transfer time for migrations

**Lab:** [project/labs/lab_01_capacity_estimation.py](project/labs/lab_01_capacity_estimation.py) · helpers [project/sizing.py](project/sizing.py) · output [results/labs/lab_01_capacity_estimation.txt](project/results/labs/lab_01_capacity_estimation.txt)

---

## 1. Numbers to memorise
| Fact | Value |
|---|---|
| Seconds per day | 86,400 ≈ 10⁵ |
| 1M events/day | ≈ 12 events/s |
| 1B events/day | ≈ 12,000 events/s |
| 1 KB × 1B | 1 TB |
| JSON → Parquet/Delta compression | 5–10× (assume 8×) |
| Peak / average | 2–10× (food delivery: dinner peak ~3–5×) |
| Good file size in a lake | 128 MB – 1 GB |
| Kafka partition throughput | plan ~5–10 MB/s per partition ⚠️ VERIFY on your cluster |
| Object storage (standard) | ~$0.02/GB-month ⚠️ VERIFY |
| 10 Gbps link | ~1 TB/hour at full speed, less in practice |

## 2. The chain of arithmetic
For **1B events/day at 1 KB**:
```
1e9 / 86,400 s = 11,574 events/s on average; x3 peak = 34,722 events/s
x 1 KB = 1.0 TB raw JSON per day; / 8 compression = 125.0 GB as Parquet/Delta
x 730 days = 91.2 TB -> about $2,099/month at an example 0.023 $/GB-month
one day in 256 MB files = 488 files; peak ingress 35 MB/s -> 7 Kafka partitions at 5 MB/s each
processing 1 day of raw JSON in 60 minutes at ~15 MB/s per core (JSON parsing) needs ~19 cores
```
What each number decides:
| Number | Decides |
|---|---|
| peak events/s and MB/s | Kafka partitions, consumers, API gateway limits, stream cluster size |
| GB/day compressed | storage cost, partitioning (daily partitions of 125 GB are fine; hourly is ~5 GB) |
| files/day | small-file risk, compaction schedule |
| bytes to process / time budget | cluster size for batch; whether one node (DuckDB/Polars) is enough |
| TB retained | storage tier and lifecycle rules (Ch 18) |
Notice the storage bill is small; compute and people cost more. That's normal for data platforms and worth saying.

The lab sizes all the chapter's workloads (clickstream, CDC, e-commerce DW, fraud) the same way.

## 3. Rules for doing it live
- **State assumptions** out loud: "Say 1 KB per event, 3× peak, 8× compression."
- **Round hard**: 86,400 → 100,000 is fine if you say so.
- **Use units** on every number. Write them down.
- **Sanity-check** against something known: "125 GB a day is a few hundred files: easy for Spark."
- **Convert to money** at the end; interviewers love a rough monthly figure.

## 4. Partitions with headroom
Partition count isn't only throughput: consumers in a group can't exceed partitions, and changing partition counts later reshuffles keys. Plan for **2–3 years of growth** or **10× peak**, whichever is larger (7 partitions today → 24–48 is reasonable). Don't go to thousands "just in case": each partition costs memory and recovery time.

## 5. Migration transfer time
```
2 PB over 10 Gbps at 70% utilisation ≈ 26 days of continuous copying
```
So big migrations use offline appliances (AWS Snowball, Azure Data Box, Google Transfer Appliance) or a dedicated link, copy hot data first, and sync the delta at cutover (lesson 08).

## 6. A worked FoodRun example (practise it on paper)
2M orders/day; each order produces ~40 app events (700 bytes) and ~8 CDC changes (400 bytes):
- events: 80M/day ≈ 930/s avg, ~4,600/s peak (×5); 56 GB/day raw → ~7 GB/day compressed → ~2.5 TB/year
- CDC: 16M/day ≈ 185/s; 6.4 GB/day raw
- Conclusion: modest. One small streaming cluster, a few Kafka partitions per topic, daily partitions. The hard parts are correctness and freshness, not scale. Saying that is a senior answer.

## Check yourself
1. 300M events/day at 600 bytes, peak 4×: events/s at peak, GB/day raw, TB/year compressed?
2. How many 256 MB files does 40 GB/day of Parquet make, and why does it matter?
3. Why plan Kafka partitions for future growth rather than today's throughput?
4. How long does 500 TB take over a 10 Gbps link at 70% utilisation?

---

**Next:** [03: Design: A Batch Pipeline for 1 Billion Events per Day](03-batch-pipeline-1-billion-events.md)
