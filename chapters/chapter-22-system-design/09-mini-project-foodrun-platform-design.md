# 09: Mini Project: Design FoodRun's Data Platform (a Full Mock Interview)

> Put the whole chapter together: one 45-minute design, written down, checked, and defended against follow-ups. This is the exercise that turns reading into interview performance.

**Files:** sample answer [project/designs/foodrun_platform.md](project/designs/foodrun_platform.md) · reviewer [project/design_review.py](project/design_review.py) · output [results/design_review.txt](project/results/design_review.txt)

---

## 1. The prompt
> FoodRun has 1M orders a day and is growing fast. Design the data platform that powers (a) a live operations dashboard per city, (b) the finance revenue mart that must reconcile to the payment gateway, (c) analyst self-service, and (d) features for a delivery-time model. You have 45 minutes.

## 2. Do it yourself first
1. Set a 45-minute timer. Use paper or a whiteboard tool.
2. Follow lesson 01's phases: clarify (write assumptions), estimate (lesson 02), draw, deep-dive two areas, wrap up.
3. Afterwards, type it up as Markdown in `project/designs/my_design.md` (15 minutes max).
4. Run the reviewer:
```bash
cd project
python design_review.py designs/my_design.md
```
It checks 13 things interviewers probe: requirements, volume with units, storage, latency targets, schema evolution, failure handling, idempotency, cost, security, monitoring, a diagram, trade-offs, backfill/replay. Fix the gaps, then compare with the sample.

## 3. The sample answer, annotated
Read [foodrun_platform.md](project/designs/foodrun_platform.md) after your attempt. What makes it work:
| Section | Why it's there |
|---|---|
| Functional + non-functional requirements | Separates *what* from *how well*: freshness < 60 s for ops vs 06:00 for finance drives two paths |
| Estimates | 300M events/day ≈ 3,500/s avg, 15k/s peak, ~30 GB/day compressed: modest scale, so the hard part is correctness |
| One diagram | Streaming path (ops), batch path (finance), features, governance: all on one page |
| Trade-offs with alternatives | Lakehouse vs warehouse, Spark vs Flink, kappa-ish restatement, why not query Postgres |
| Schema evolution | Registry with BACKWARD compatibility + data contracts |
| Failure + idempotency + backfill | Checkpoints, MERGE by key + LSN, `replaceWhere` partition overwrites, DLQ, replay from offsets |
| Security, monitoring, cost | Masks/row filters, private endpoints; freshness SLOs; a rough monthly figure |
| 10× evolution | What changes when it grows (clustering, a real-time OLAP store) |

## 4. Defend it: follow-ups to practise out loud
Answer each in under 2 minutes, pointing at your diagram:
1. Orders grow to 10M a day. What breaks first, and what do you change?
2. The payment gateway file is late by 5 hours on the 3rd business day. What happens to the finance mart and who finds out?
3. The app team renames `restaurant_id` to `store_id` in an event. Walk through what your design does.
4. A bug double-counted revenue for 3 days last week. How do you fix the history?
5. The ops dashboard is 4 minutes behind at dinner peak. Where do you look?
6. Finance asks why the dashboard's revenue differs from the mart's. What do you say?
7. Cut the platform's cost by 30% without hurting SLOs.
8. A customer requests erasure. Which tables, files and backups are touched?
The labs give you material: lesson 03 (reruns, late data), 04 (watermarks, restatement), 05 (CDC ordering), 06 (grain, SCD2, reconciliation), 07 (online features), 08 (reconciliation levels).

## 5. Rubric (how a senior interviewer scores it)
| Score | Looks like |
|---|---|
| Weak | Tool list without requirements; no numbers; one path for everything; failures ignored |
| OK | Reasonable components, some numbers, mentions idempotency when asked |
| Strong | Requirements drive two paths; numbers with units; clear trade-offs; idempotency, late data and backfills designed in; monitoring and cost unprompted |
| Senior+ | All of the above, plus: what to build first (phasing), what to buy, how the team operates it, what it costs per order |

## 6. Extend it
- Write ADRs for the three biggest decisions (Ch 25 shows the format).
- Redo the design for 10M orders/day and a 5-second ops freshness target; note every change.
- Do the same exercise for each of lessons 03–08 and run the reviewer on all of them.

---

**Next:** [10: Exercises](10-exercises.md)
