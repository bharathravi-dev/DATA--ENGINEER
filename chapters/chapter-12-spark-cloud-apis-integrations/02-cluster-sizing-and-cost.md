# 02: Cluster Sizing and Cost

> "How big a cluster would you use for 1 TB a day?" is a standard question. There's no single right number, but there is a **method**: size executors per node, estimate cores from data volume and target task size, then price it and tune. This lesson walks through it with a calculator you can change.

## What you'll learn
- The classic executor layout per node (5 cores per executor, leave room for the OS, account for overhead)
- Cores from data size: tasks of ~128 MB, a few waves
- Cost per run, spot discounts, and why tuning is the biggest cost lever

**Lab:** [project/labs/lab_02_cluster_sizing.py](project/labs/lab_02_cluster_sizing.py) (plain Python, no Spark) · output in [results/labs/lab_02_cluster_sizing.txt](project/results/labs/lab_02_cluster_sizing.txt)

---

## 1. Executors per node (YARN / EMR / Dataproc style)
```
m-16x64 (general purpose)      3 executors x 5 cores | --executor-memory 19g  overhead ~2.0g | unified memory/core ~2.2 GB
r-16x128 (memory optimised)    3 executors x 5 cores | --executor-memory 38g  overhead ~4.3g | unified memory/core ~4.5 GB
c-16x32 (compute optimised)    3 executors x 5 cores | --executor-memory 9g  overhead ~1.3g | unified memory/core ~1.0 GB
```
The recipe for a 16 vCPU / 64 GB node:
1. Leave **1 core and ~1 GB** for the OS and node daemons → 15 cores, 63 GB.
2. **~5 cores per executor**: enough parallelism per JVM, not so many that HDFS/S3 client throughput and GC suffer → 3 executors.
3. 63 GB / 3 = 21 GB per executor **including overhead**. Overhead is max(384 MB, 10%), so heap = 21 / 1.1 ≈ **19 GB** (`--executor-memory 19g`).
4. Memory per core decides what fits: ~2 GB of unified memory per core on general-purpose nodes. Joins with big hash tables or wide rows → memory-optimised nodes.

On **Databricks**, there is one executor per worker using the whole node, so you pick the node type and worker count; the arithmetic of "memory per core" still applies.

## 2. Cores from data volume
```
input    10 GB ->     80 tasks of 128 MB ->    27 cores for 3 waves -> ~2 nodes of 15 usable cores
input   100 GB ->    800 tasks of 128 MB ->   267 cores for 3 waves -> ~18 nodes of 15 usable cores
input  1000 GB ->   8000 tasks of 128 MB ->  2667 cores for 3 waves -> ~178 nodes of 15 usable cores
```
- Tasks = data / ~128 MB (Ch 11 lesson 03).
- A **wave** is one round of tasks across all cores. 2–4 waves keeps cores busy without huge clusters; fewer nodes simply means more waves and a longer run.
- This is a **starting point**. The real number comes from running the job, reading the Spark UI (Ch 11) and adjusting: CPU-bound stages want more cores; spill wants more memory per core; one long task wants a skew fix, not more nodes.
- Columnar formats + pruning often read far less than "input size". Size from what the scan stage actually reads.

## 3. Cost per run
```
10 nodes x 2.0 h (before tuning)     VM $ 15.40 + platform ~$ 7.70 = $ 23.10/run  -> $ 693.00/month
10 nodes x 0.5 h (after tuning)      VM $  3.85 + platform ~$ 1.93 = $  5.78/run  -> $ 173.25/month
4 nodes x 1.0 h (smaller cluster)    VM $  3.08 + platform ~$ 1.54 = $  4.62/run  -> $ 138.60/month
```
Prices in the lab are **illustrative** (⚠️ VERIFY real prices for your region and platform; Databricks bills DBUs on top of VMs, EMR adds a per-instance fee, Glue bills per DPU-hour, serverless bills per unit of compute used).

What the numbers say:
- **Tuning is the biggest lever**: a 4× faster job is a 4× cheaper job on the same cluster (Ch 11: 15.84 s → 3.37 s).
- **Bigger isn't always more expensive**: if 10 nodes finish in a quarter of the time of 2 nodes, cost is lower and the SLA is safer. Scaling stops paying when stages stop speeding up (skew, a single-threaded step, driver-side work).
- Include start-up time for job clusters (minutes of billed VM time per run) and idle time for interactive clusters.

## 4. Spot / preemptible
```
10 on-demand nodes, 1 h: $7.70   | driver on-demand + 9 spot workers: $3.54 (54% cheaper)
```
Rules: driver (and maybe a few core workers) on-demand, the rest spot with fallback to on-demand. Good for batch that can retry lost tasks; risky for tight-SLA or long-running streaming jobs. Spark recomputes lost shuffle data, so losing nodes mid-shuffle costs time.

## 5. A sizing answer for an interview
> "1 TB/day of raw JSON, daily batch, 2-hour SLA. The scan reads ~1 TB, so ~8,000 tasks at 128 MB. I'd start with ~20 workers of 16 cores (≈300 cores, ~27 waves, well under 2 hours for simple transforms), general-purpose nodes, autoscaling 10–30, spot workers with an on-demand driver, AQE on. Then I'd run it, look at the Spark UI for spill and skew, and right-size: if stages are CPU-bound I'd add workers; if they spill, memory-optimised nodes. I'd track cost per run as a metric."

## Try it
1. Change `NODES` in the lab to a 32 vCPU / 128 GB node. How many executors, what heap?
2. A job reads 300 GB and must finish in 30 minutes; each task takes ~40 s. How many cores? (Hint: tasks × 40 s / 1,800 s.)
3. Price your answer with today's on-demand price for one node type in your cloud ⚠️ look it up.

## Key takeaways
- Executors: ~5 cores each, leave room for the OS, heap = memory / 1.1 for overhead.
- Cores ≈ (data / 128 MB) / waves. Start there, then tune from the Spark UI.
- Compare cost per successful run. Faster jobs are cheaper jobs; spot workers halve batch costs.

Next: [03: spark-submit](03-spark-submit.md)
