# 04: Triggers: Default, processingTime, availableNow, once

> The trigger decides *when* the next micro-batch starts. It's the main cost lever in streaming: a query that runs 24/7 on a cluster costs 24 hours a day; the same query with `availableNow` on a schedule costs only while it runs.

## What you'll learn
- The four triggers and what each one does to batch count and size
- "Streaming as incremental batch" with `availableNow`
- How to choose a trigger for a latency SLA and a budget

**Lab:** [project/labs/lab_04_triggers.py](project/labs/lab_04_triggers.py) · output in [results/labs/lab_04_triggers.txt](project/results/labs/lab_04_triggers.txt)

---

## 1. Lab results
```
default (ASAP)         batches in 8 s:   8 | rows per batch [50, 50, 50, 50, 50, 50]...
processingTime=3s      batches in 8 s:   3 | rows per batch [100, 150]
6 files, maxFilesPerTrigger=2 -> 3 batches [2, 2, 2], then the query ended by itself after 7.9s
```
(The rate source gives 50 rows/s; batch sizes depend on when batches start.)

| Trigger | Code | Behaviour | Use for |
|---|---|---|---|
| Default | (none) | Next batch starts as soon as the previous one ends | Lowest latency; many tiny commits |
| Fixed interval | `.trigger(processingTime="1 minute")` | A batch every interval (or right after a slow batch) | Most always-on pipelines: fewer, bigger commits |
| **Available now** | `.trigger(availableNow=True)` | Process everything available now, in as many batches as rate limits allow, then **stop** | Scheduled incremental jobs (hourly/daily), backfills |
| Once (deprecated) | `.trigger(once=True)` | One batch with everything, ignoring rate limits, then stop | Replaced by availableNow |
| Continuous | `.trigger(continuous="1 second")` | Experimental, ~ms latency, map-only queries | Rarely used |

## 2. Streaming as incremental batch
```
cron / Airflow / Databricks Job, every hour:
  spark-submit job.py   # readStream ... .trigger(availableNow=True) ... awaitTermination()
```
You keep everything streaming gives you (checkpointed offsets, exactly-once, state for windows and dedup) without a cluster running all day. The chapter's mini project runs this way. Trade-off: latency = schedule interval + run time.

## 3. Choosing
| SLA for freshness | Typical choice |
|---|---|
| Seconds | Always-on, default or `processingTime="5 seconds"` |
| A few minutes | Always-on, `processingTime="1-5 minutes"` (smaller files, cheaper commits) |
| 15 min to daily | `availableNow` on a schedule |

Small triggers make **small files** in Delta: plan `OPTIMIZE` / auto-compaction (Ch 7) for always-on queries.

## 4. Interview answer
> "Triggers trade latency for cost. For a seconds-level SLA I run continuously with a processingTime trigger; for anything hourly I use availableNow on a schedule, so I only pay while it runs and still get checkpointed exactly-once processing. once is deprecated because it ignores rate limits."

---

**Next:** [05: Checkpointing and Fault Tolerance](05-checkpointing-fault-tolerance.md)
