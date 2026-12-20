# 01 · Lambda vs Kappa vs Lakehouse ⭐⭐

> Lab: [lab_01_lambda_kappa_lakehouse.py](project/labs/lab_01_lambda_kappa_lakehouse.py) · output: [results](project/results/labs/lab_01_lambda_kappa_lakehouse.txt)

FoodRun's CEO wants a revenue dashboard that is **correct** (matches finance at month end) and **live** (updates during dinner). These two wishes pull apart. Correct means reprocessing everything with the full rules. Live means processing each event as it arrives. Each architecture below is a different answer to "how do we get both?".

## 1. Lambda architecture (Nathan Marz, about 2011)

```
                ┌──────────────── batch layer (Spark/Hive, nightly) ────────────────┐
 events ──► log ┤                                                                   ├─► serving: batch view + speed view
                └──────────────── speed layer (Storm/Flink, real time) ─────────────┘
```

- **Batch layer:** recomputes the full history on a schedule. It's slow, but correct and easy to rerun.
- **Speed layer:** covers only the hours since the last batch run. It's fast, approximate and thrown away after each batch run.
- **Serving layer:** answers each query with the batch view plus the speed view.

**Why it existed:** in 2011, streaming engines could not be trusted to be correct (no exactly-once, no event-time windows), and Hadoop could not be fast. Lambda used each where it was good.

**The problem (lab 01 shows it):** the business rule lives in **two codebases**, usually written by two teams in two languages.

| Day | Lambda dashboard | Truth | Gap |
|---|---|---|---|
| 2026-03-01 (batch + late events through speed) | 19,491,093.90 | 19,490,613.05 | +480.85 |
| 2026-03-02 (speed layer only) | 17,071,398.27 | 16,511,250.06 | **+560,148.21** |

The speed team never learned about refunds or about QA test restaurants. Tonight's batch run will make the day-2 number **drop by ₹560k**. Users see that drop and stop trusting the dashboard. The day-1 gap is small but not zero: late events for day 1 went through the drifted speed code.

## 2. Kappa architecture (Jay Kreps, 2014)

```
 events ──► Kafka (keep everything) ──► ONE stream processor ──► serving tables
                     │
                     └── reprocess = start a NEW consumer from offset 0, then switch readers to its output
```

- One code path. Batch is just a stream replayed fast.
- Changing logic means you replay the log into a new output, compare it with the old one, and then switch over.
- In lab 01, v1 forgot the QA restaurants. v2 replayed 108,293 events in about 0.1 s and **matched the truth for both days**.

**What kappa needs:**
- **Retention:** the log must keep everything. Kafka tiered storage or a copy of the log in the lake makes this affordable (Ch 13 lesson 05).
- **Replay speed:** months of events must replay in hours, not weeks.
- **Event-time correctness:** watermarks and late data handling (Ch 14 lesson 06). Otherwise a replay and a live run give different answers.

## 3. Lakehouse ("unified batch and streaming")

```
 events ──► streaming job appends micro-batches ──► Delta table ◄── batch jobs, SQL, BI, ML read the same table
```

- One storage layer with ACID (Ch 7), so a streaming writer and batch readers can share a table safely.
- One business definition, written in SQL as a view or a dbt model (Ch 17), serves the "live" and the "monthly" numbers.
- Reprocessing: rerun the SQL, or use time travel to compare versions (Ch 7 lesson 07).
- Freshness is the micro-batch interval. Lab 01 used 1 hour; real systems use seconds to minutes (Ch 14 lesson 04).

Lab 01 appended 44 hourly micro-batches and got **44 small files**. That is fine for a lab and a real cost in production: plan compaction (`OPTIMIZE`, auto-compaction; Ch 7 lesson 10).

## 4. Choosing

| Question | Lambda | Kappa | Lakehouse |
|---|---|---|---|
| Code paths for one rule | 2 | 1 | 1 (SQL) |
| Freshness | seconds (speed layer) | milliseconds to seconds | seconds to minutes |
| Reprocessing | rerun batch | replay the log | rerun SQL / time travel |
| Hardest part | keeping two codebases equal | long retention, fast replay | small files, streaming state |
| Fits FoodRun? | only if forced by legacy | for the per-event fraud rule | **yes, for analytics** |

**Rule of thumb in 2026:** new platforms are lakehouse-first, with kappa-style streaming jobs writing into the lakehouse. Lambda survives mostly in older Hadoop estates. Before you call something lambda, check whether it really has two codebases: "a nightly job that fixes up a streaming table" is lambda's main weakness under another name.

## Interview angle
"Lambda vs kappa?" Explain the two-codebase problem with an example (refunds missing from the speed layer). Then explain what made kappa possible: exactly-once processing, event-time windows and long log retention. Finish with what you'd build today: streaming into Delta or Iceberg, with one SQL definition on top.

## Try it
In the lab, give the speed layer the refund rule but not the QA exclusion. Predict the gap before you run it (exercise 1).

---

**Next:** [02 · Medallion at Company Scale](02-medallion-at-company-scale.md)
