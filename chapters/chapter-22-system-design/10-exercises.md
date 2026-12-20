# 10: Exercises

Work in [project/](project/). ⭐ = core, ⭐⭐ = stretch. ✅ = checked solution in [solutions/solutions.py](project/solutions/solutions.py).

## Framework and estimation (lessons 01–02)
1. ⭐ Write the clarifying questions you'd ask for "design a pipeline for restaurant menu changes". Mark which answers would change the design most.
2. ✅ ⭐ Size rider GPS pings: 300k riders, 60% online at peak, 35% on average over 14 operating hours, one ping every 4 s, 120 bytes each, 90 days retention. Peak/s, pings/day, GB/day, TB retained, Kafka partitions.
3. ⭐ 500 TB must move from on-prem to the cloud. Compute copy time over 1, 10 and 40 Gbps at 70% utilisation and propose a plan.
4. Use `sizing.py` to size a notification system: 50M push notifications/day, 500 bytes each, peak ×10 at 19:00.

## Batch and streaming (lessons 03–04)
5. ⭐ In lab 02, change the job to process by ingest **hour**. What changes in partition rewrites and cost?
6. ✅ ⭐ Implement hopping windows (5 minutes, every 1 minute) and check them against brute force.
7. ⭐⭐ Add session windows (30-minute gap) per user to lab 03's processor. How does state grow?
8. ⭐ For lab 03, pick a watermark for a dashboard that must be 99% complete within 2 minutes. Justify it with the lab's numbers.

## CDC, warehouse, fraud (lessons 05–07)
9. ✅ ⭐ Extend the CDC apply to handle delete-then-re-create of the same key arriving out of order.
10. ⭐ Add a `products` CDC stream to lab 04 and build an SCD2 table with `valid_from`/`valid_to` timestamps instead of LSNs.
11. ⭐ In lab 05, add an order-grain `fact_order` with a delivery fee and show the double-counting bug if you put the fee on order lines.
12. ✅ ⭐ Write a point-in-time lookup over an SCD2 dimension with half-open ranges; test the boundary.
13. ⭐⭐ In lab 06, add a device-sharing feature (cards seen on the same device in 24 h) and inject a fraud ring. Report precision/recall changes.
14. Design the label pipeline for fraud: chargebacks arrive 2–8 weeks later as daily files from the processor. Tables, joins, and how training sets stay point-in-time.

## Migration (lesson 08)
15. ⭐ Add a fourth migration bug to lab 07 (e.g. `amount` rounded to 1 decimal) and show which reconciliation level catches it.
16. ✅ ⭐⭐ Given a mismatched partition, drill down from bucketed hashes to the exact differing rows.
17. Write the cutover runbook for one consumer (a finance dashboard): preconditions, steps, checks, rollback.

## Whole designs (lesson 09)
18. ⭐ Do the 45-minute FoodRun mock interview and pass `design_review.py` on your write-up.
19. ⭐ Write a design for each of lessons 03–08 in `designs/` and run the reviewer on all of them.
20. ⭐⭐ Redesign FoodRun for 10M orders/day and 5-second ops freshness. List every change and its cost impact.
21. ⭐⭐ Design a data platform for a ride-hailing company's surge pricing (needs supply/demand per area every 30 s). Present it to a friend in 10 minutes.
22. Record yourself answering one follow-up from lesson 09 section 4. Listen back: did you state assumptions and trade-offs?

---

**Next:** [11: Solutions](11-solutions.md)
