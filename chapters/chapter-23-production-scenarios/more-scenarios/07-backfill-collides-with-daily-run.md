# More Scenarios 07: A Backfill Collided With the Daily Run

> "We backfilled December to fix tax, and now 1 December is missing the late orders." Two writers on one partition is a race you must design out.

**Lab:** [../project/labs/more_07_backfill_collides_with_daily_run.py](../project/labs/more_07_backfill_collides_with_daily_run.py) · output [../project/results/more/more_07_backfill_collides_with_daily_run.txt](../project/results/more/more_07_backfill_collides_with_daily_run.txt)

---

## 1. The reproduction
```
Plain Parquet:  rows for 1 Dec: 1000 (expected 1040): 40 late orders silently lost
Delta:          backfill commit rejected: ... a concurrent transactions added new data.
                after retry: 1040 rows for 1 Dec (late orders kept)
```
The backfill read the partition, the daily job appended late orders, then the backfill overwrote the partition with its stale copy. Plain files lose data silently; Delta's optimistic concurrency rejects the stale commit, and a retry from the latest version keeps everything.

## 2. The answer
- **Clarify:** which dates did both jobs touch, and when? Which writes are overwrites?
- **Contain:** stop the backfill; protect current dates.
- **Diagnose:** table history (`DESCRIBE HISTORY`) shows interleaved commits; orchestrator logs show overlapping runs.
- **Fix:** restore the partition or re-run the daily load for the affected dates, then re-run the backfill serially.
- **Prevent:** one writer per partition at a time (orchestrator pools, locks, or a "partition owner" rule); backfills skip dates the daily job still owns (e.g. last 3 days); table formats with conflict detection; row-count checks after backfills.

## 3. Follow-ups
- *"Delta raised ConcurrentAppendException in production. Bug?"* No, protection; retry the job from fresh data, and partition writes so jobs touch disjoint partitions.
- *"Iceberg?"* Same optimistic concurrency with snapshot validation.

## Check yourself
1. Draw the timeline of the race.
2. Why does Delta reject the backfill's commit?
3. Two orchestration rules that prevent this.
