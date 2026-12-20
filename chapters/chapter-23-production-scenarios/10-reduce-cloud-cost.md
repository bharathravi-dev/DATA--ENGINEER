# 10: Reducing Cloud Cost by 30%

> Cost questions test whether you can measure before cutting, pick low-risk wins first, and keep the savings. Interviewers like numbers and a plan, not a list of tips.

**Lab:** [project/labs/lab_09_reduce_cloud_cost.py](project/labs/lab_09_reduce_cloud_cost.py) · output [results/labs/lab_09_reduce_cloud_cost.txt](project/results/labs/lab_09_reduce_cloud_cost.txt) (synthetic billing data; prices illustrative ⚠️ VERIFY)

---

## 1. The reproduction
A month of FoodRun's (synthetic) jobs: compute ~$250k (97%), storage ~$7k (3%). Batch is the biggest slice, then always-on streams, then interactive clusters. Savings sized from the data:
```
spot workers for batch (on-demand driver)                   22.6%
hourly jobs that only feed daily reports -> daily           21.7%
delete jobs nobody reads (0 consumers in 30 days)           18.8%
right-size low-CPU batch jobs                               15.8%
auto-terminate idle interactive clusters                     6.0%
bronze -> cool tier; expire old snapshots                    1.4%
```
A plan ordered by lowest risk first (idle clusters, unused jobs, storage, then spot) passes 30% in four steps. Savings overlap, so the plan discounts later items and recomputes.

## 2. The answer
- **Clarify:** which bill (compute, storage, egress, a SaaS platform)? Constraints (SLAs, reserved commitments)? Is spend tagged by team/job?
- **Measure first:** tag everything (team, job, environment); break down by service, team, job; find the top 10 items (usually most of the bill).
- **Low-risk wins:** auto-terminate idle clusters; delete unused jobs/tables (check consumers in the last 30–90 days); storage lifecycle (cool/archive tiers, VACUUM old versions, drop unused copies).
- **Medium-risk wins:** spot/preemptible workers for batch (on-demand driver, retries on); right-size from CPU/memory metrics; serverless or job clusters instead of all-purpose clusters; reduce schedule frequency where consumers don't need it.
- **Engineering wins:** incremental instead of full reloads (lesson 11); partition pruning and clustering; fix skew and small files (faster = cheaper); fewer shuffles; compress and drop unused columns.
- **Commercial:** reserved instances / savings plans / committed use for steady load.
- **Keep it saved:** budgets and alerts, cluster policies (max size, auto-termination, spot by default), showback/chargeback per team, a monthly cost review (Ch 26 FinOps).

## 3. Follow-ups
- *"Storage is 3% of the bill, why bother?"* Mostly don't; say so. Spend effort where the money is.
- *"Streaming jobs are always on."* Can they run as `availableNow` triggers every 15 minutes instead? Does the consumer need seconds?
- *"How do you avoid breaking SLAs?"* One change at a time, measure duration and freshness after each, roll back if an SLO slips.

## Check yourself
1. What's step zero before any saving?
2. List three low-risk and three medium-risk savings.
3. How do you stop costs creeping back?

---

**Next:** [11: Full Load vs Incremental Load: When to Use Each](11-full-vs-incremental.md)
