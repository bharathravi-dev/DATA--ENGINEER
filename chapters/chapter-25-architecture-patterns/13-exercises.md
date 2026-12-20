# 13 · Exercises

Exercises marked ✅ have solutions checked by code in [solutions/solutions.py](project/solutions/solutions.py). The others are design answers; compare yours with [14-solutions.md](14-solutions.md).

## Reference architectures (lessons 01–04)
1. ✅ In lab 01, give the speed layer the refund rule but **not** the QA-restaurant exclusion. Predict the remaining day-2 gap before you run it. What exactly does it equal?
2. Why is lab 01's day-1 lambda gap small (+480.85) but not zero? Which events cause it?
3. ✅ Add a medallion rule: Silver rejects orders whose `restaurant_id` is not in the restaurants dimension. Keep the reconciliation balanced (Bronze = rejects + Silver).
4. Write a layer-registry entry for a new `gold.rider_payouts` table. Riders must be paid by 10:00, the build takes 50 minutes, and you want a 1-hour buffer. What is its SLA, and what must `silver.orders` promise?
5. ✅ Write a data product descriptor for `restaurants.menu_items` that passes every policy in `mesh_policy.py`.
6. FoodRun has 40 data engineers and 6 domains, and two domains (orders, payments) have strong data skills. Recommend a team model and say what you would change at 150 engineers.
7. Add a `rider_assigned` event to lab 04 and a projection that counts assignments per rider. How do you backfill the new read model for orders that happened last month?

## Choosing technology (lessons 05–08)
8. ✅ Delete all Pune rows from a Delta table and from an Iceberg table, then time travel to before the delete in both.
9. ✅ Show with data that SUM and COUNT can be rolled up from minute to day but AVG cannot. Make the AVG error visible (more than 1%).
10. ✅ Using lab 07's model, find the loaded engineer-year cost below which **building** beats managed SaaS at 50M rows/month.
11. Write `decisions/gold_serving.yaml`: warehouse vs lakehouse SQL vs both, for serving Gold to 80 analysts and 3 BI tools. Run `decide.py`. Is it robust?
12. Write ADR 0005 for exercise 11's decision and make it pass `adr.py lint`.

## Serving and sharing (lessons 09–11)
13. ✅ Add `gmv` (value of all placed orders, excluding QA) and `refund_rate` (refunds / delivered amount) to the semantic layer and check them against Python.
14. ✅ Classify each change as breaking or compatible, then check with `contract.diff`:
    a) add optional `coupon_code`; b) drop `city`; c) `amount` float → string; d) `order_id` int → bigint; e) stop sending `cancelled`; f) raise `amount` max to 100,000.
15. Lab 11's reverse ETL job crashes after the CRM accepted a batch but before it recorded the batch as synced. What happens on the next run, and why is it safe?
16. In lab 11, features are published at the end of each hour. Suppose publishing is delayed by 15 minutes. What changes in the ASOF join, and what would a naive join on the hour get wrong?
17. Choose a store for each FoodRun workload and justify it in one line: wallet balance, rider location, menu search, order history per customer (5 years), "similar restaurants" recommendations, CFO monthly report.
18. Design how FoodRun shares daily payout data with a partner bank. Cover what is shared, filtering, protocol, audit and revocation.

## Synthesis
19. FoodRun runs a Hadoop cluster with nightly Hive jobs and a separate Storm job for live counts. Name the pattern, its biggest risk, and a three-step path to a lakehouse.
20. A colleague proposes "Pinot, ClickHouse **and** Druid, to compare in production". Write the two-paragraph response you'd give in an architecture review.

---

**Next:** [14 · Solutions](14-solutions.md)
