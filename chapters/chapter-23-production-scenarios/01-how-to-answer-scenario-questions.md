# 01: How to Answer Production Scenario Questions

> "A pipeline failed halfway. What do you do?" Scenario questions check whether you've been on call. A strong answer has the same shape every time: clarify, contain, diagnose, fix, prevent. This lesson gives you that shape; the next twelve fill it with real reproductions.

## What you'll learn
- The five-step answer structure, and how long each part should be
- A debugging method that works on any data incident
- How to make answers concrete (numbers, tools, evidence)
- The 12 scenarios and which lab reproduces each

---

## 1. The structure
| Step | Say | Example (job failed halfway) |
|---|---|---|
| **Clarify** | 1–2 questions that change the answer | "Is the job's write idempotent today? Have consumers already read partial data?" |
| **Contain** | stop the damage first | pause downstream jobs, mark the partition as incomplete, tell consumers |
| **Diagnose** | evidence, not guesses | logs, Spark UI, table history, row counts per layer |
| **Fix** | the immediate repair | rerun with partition overwrite; clean duplicates in one atomic write |
| **Prevent** | the systemic fix | make every write idempotent, add a uniqueness test, alert on row-count anomalies |
Aim for 60–90 seconds, then let the interviewer pick where to go deeper. Ending on **prevent** is what separates seniors from juniors.

## 2. A debugging method for any data incident
1. **Pin down the symptom**: which table/metric, which dates, compared with what, since when.
2. **Find what changed**: code deploys, source schema, data volume, cluster config, upstream timing. Most incidents start with a change.
3. **Walk the layers**: same metric at dashboard → gold → silver → bronze → source; the bug is between the last layer that's right and the first that's wrong (lab 12).
4. **Read the evidence**: table history (`DESCRIBE HISTORY`), audit columns (`_batch`, `_ingested_at`, source file), Spark UI task metrics, orchestrator logs.
5. **Reproduce small**: one partition, one key, a unit test.
6. **Fix, verify against the source, restate, communicate.**
7. **Write it down**: a short incident note with cause, impact, fix, prevention.

## 3. Make it concrete
- Use numbers: "one task had 3.7M rows while the median was 150k" beats "there was skew".
- Name tools: Spark UI stages tab, `DESCRIBE HISTORY`, `replaceWhere`, `MERGE`, AQE, `OPTIMIZE`.
- Mention communication: who you told and when. Data incidents are as much about trust as code.
- If you've lived it, say so briefly (STAR, Ch 24). If not, the labs here give you true stories at small scale.

## 4. The scenarios
| # | Scenario | Lesson | Lab |
|---|---|---|---|
| 1 | Pipeline failed halfway; rerun without duplicates | [02](02-rerun-without-duplicates.md) | lab 01 |
| 2 | Source added, removed or renamed a column | [03](03-schema-evolution.md) | lab 02 |
| 3 | Data arrived 2 days late | [04](04-late-data.md) | lab 03 |
| 4 | Backfill one year of history | [05](05-backfill-one-year.md) | lab 04 |
| 5 | 20-minute job now takes 2 hours | [06](06-slow-job.md) | lab 05 |
| 6 | Executor OOM errors | [07](07-executor-oom.md) | lab 06 |
| 7 | Duplicate records in the target table | [08](08-duplicates-in-target.md) | lab 07 |
| 8 | The small-file problem | [09](09-small-files.md) | lab 08 |
| 9 | Reduce cloud cost by 30% | [10](10-reduce-cloud-cost.md) | lab 09 |
| 10 | Full vs incremental load | [11](11-full-vs-incremental.md) | lab 10 |
| 11 | Dev → prod deployment | [12](12-dev-to-prod-deployment.md) | (Ch 19 labs) |
| 12 | Wrong numbers on a dashboard | [13](13-mini-project-wrong-dashboard-numbers.md) | lab 12 |
Labs are numbered by scenario, so scenario 11 (deployment) has no lab here: it reuses Chapter 19's CI/CD labs.

## Check yourself
1. Recite the five steps and give a one-line example of each for "duplicates in the target".
2. What's the first question in the debugging method, and why?
3. Why end every answer with prevention?

---

**Next:** [02: A Pipeline Failed Halfway: Rerun Without Duplicates](02-rerun-without-duplicates.md)
