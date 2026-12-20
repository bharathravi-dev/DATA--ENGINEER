# 02 · Throughput, Latency and Freshness Targets ⭐⭐

> Lab: [lab_01_capacity_estimation.py](project/labs/lab_01_capacity_estimation.py) (parts 3–4)

## 1. Three different numbers

| Term | Meaning | FoodRun example |
|---|---|---|
| **Throughput** | How much per unit time | 31,019 events/s at the dinner peak (10M orders/day) |
| **Latency** | How long one operation takes | A dashboard query returns in 800 ms at p95 |
| **Freshness** | How old the newest data is when someone looks | City-ops dashboard is at most 5 min behind reality, p95 |

Stakeholders say "real time" and mean freshness. Engineers hear latency or throughput. Write all three, as percentiles (p50, p95, p99), never as averages: an average of 30 s hides a p99 of 20 minutes.

## 2. Peak, not average

```
  orders/day   avg ev/s  peak ev/s  peak MB/s  by bytes  by consumers  plan
   1,000,000        775      3,102       0.76         3             4     4
  10,000,000      7,755     31,019       7.57         4            32    32
```

- **Peak factor:** food delivery peaks at lunch and dinner. The lab assumes 4× the daily average. Measure it from hourly counts in production; the lab's own generator is flat (1.03×), a reminder that synthetic data can hide this.
- **Partitions are decided by consumers, not bytes.** 7.6 MB/s fits in 4 partitions, but one consumer instance handles about 2,000 events/s, so 31,000 events/s at 2× headroom needs 32 partitions. A consumer group can't use more consumers than partitions.
- **Plan for the target scale up front.** Adding Kafka partitions later changes which partition a key maps to, which breaks per-key ordering during the change (Ch 13 lesson 07).

`nfr.partitions_needed()` encodes this. FoodRun's spec plans 24 partitions, so the scorecard reports a FAIL (lesson 13).

## 3. Freshness budgets

Freshness is the sum of every stage between the event and the eye. Budget it like money:

```
app -> Kafka (mobile network, batching)        15 s   cumulative   15 s
Kafka -> stream job trigger (30 s)             30 s   cumulative   45 s
stream job processing                          20 s   cumulative   65 s
Delta commit + small-file overhead             10 s   cumulative   75 s
dashboard cache refresh (60 s)                 60 s   cumulative  135 s
safety margin for late peaks                  165 s   cumulative  300 s
```

- The **dashboard cache** is often the biggest single item, and nobody on the data team owns it. Find it.
- If a stage needs more time, another must give some up, or the target moves. That conversation belongs in the design doc (Ch 28).
- Measure freshness end to end in production: write `max(event_time)` per table to a metrics table every minute (Ch 20 lesson 10). That measurement is the SLI in lesson 04.

## 4. Latency targets for serving

| Consumer | Typical target | Implication |
|---|---|---|
| Analyst ad-hoc query | seconds to a minute | SQL warehouse, autoscaling |
| Internal dashboard | < 3 s p95 | Gold tables, caching, clustering (lesson 03) |
| Partner or customer app | < 300 ms p95 at hundreds of QPS | Real-time OLAP or key-value store (Ch 25 lesson 06) |
| ML online features | < 20 ms p99 | Online feature store (Ch 25 lesson 11) |

## Interview angle
"Real-time dashboard": ask what freshness, at which percentile, for whom and why. Size for peak, not average. Choose partitions by consumer parallelism with headroom. Break the freshness target into a stage budget and name the stage you'd watch first.

---

**Next:** [03 · Data Layout That Survives 10× Growth](03-data-layout-for-10x-growth.md)
