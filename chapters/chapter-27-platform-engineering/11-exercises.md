# 11 · Exercises

> ✅ = the solution is checked by code in [solutions/solutions.py](project/solutions/solutions.py). Others are design or writing exercises; compare with [12-solutions.md](12-solutions.md).

## Golden paths and environments (lessons 01–02)
1. List everything a team would have to build without the golden path to get one table into production. Estimate days for each. Compare with `cli new` + 11 lines.
2. ✅ Add a policy rule: a bucket's `classification` tag must be one of public, internal, confidential, restricted. Write it in Python on top of `policies.deny`, and test it with a plan where one bucket has `classification = "secret-ish"`.
3. Add a readiness item to `cli.ready`: "SLO freshness is at most 24 hours for confidential products". Make the scaffold pass it by default.
4. FoodRun has 5 domains and plans 3 environments. Propose an account/workspace/catalog layout. How many accounts? Where do CI runners, logs and the catalog live?
5. ✅ Write `deep_merge(base, override)` for layered config: nested dicts merge, other values replace, and the base dict is not changed.
6. Write a promotion check that fails when any key other than an allow-list (`cluster.*`, `lake.*`, `alerts.*`, `source.*`) differs between test and prod.

## Governance (lesson 08)
7. ✅ Implement `route(kind, classification, critical_consumers, checks_pass)` returning auto, steward or board, with hard stops: restricted data and PII changes never auto-approve, and failing checks never auto-approve.
8. Classify these tests as unit, integration or data: (a) `parse_amount("₹1,234.50") == 1234.5`; (b) yesterday's Gold row count within 20% of the 7-day average; (c) the full pipeline on two fixture files produces the expected Gold table; (d) no `order_id` is null in Silver; (e) `normalise_city("bombay") == "Mumbai"`; (f) the Kafka consumer and the Delta writer agree on the schema in a container.
9. ✅ Write a RACI validator that returns every decision without exactly one A, and every decision without an R.
10. Catalog KPIs show 70% of tables with an owner. Propose three actions that would get it to 100% in a quarter without a big manual campaign.

## AI platform (lesson 09)
11. ✅ Given old content hashes and the current documents, return which documents to embed and which to delete.
12. Extend lab 05's blast radius to score each change by `sum(criticality of downstream tables)` and route changes above a threshold to the board.
13. ✅ Compute recall@k from search results, and a gate that allows at most a 5-point drop.
14. ✅ A support copilot gets 3M requests a month, 1,500 input and 300 output tokens each. Compare all-large-model with 30% cache hits and 15% of the rest on the large model (lab 09 placeholder prices).

## Multi-cloud and migrations (lessons 06–07)
15. FoodRun acquires a grocery startup that runs on another cloud and has 40 TB of data. Write the decision (ADR style): consolidate, connect, or stay separate? What do you measure first?
16. ✅ Write a cutover gate (the last N daily differences all within tolerance, and at least N days) and show that rollback is a route change.
17. Plan a migration of 300 Hive tables and 120 Oozie jobs to a lakehouse in waves. How do you pick wave 1? What's the exit criterion for each wave?
18. ✅ Compute the monthly cost of dashboards scanning 200 GB across clouds 30 times a day versus replicating a 300 GB Gold layer with 10 GB of daily changes (egress $0.09/GB, storage $0.023/GB-month, placeholders).

## Writing
19. Write a one-page charter for FoodRun's platform team: mission, users, what's in and out of scope, three OKRs with numbers.
20. Stretch: add a `deprecate` command to `platform_kit/cli.py` that marks a product deprecated in `product.yaml`, lists downstream tables from a lineage file, and refuses if any critical table still reads it.

---

**Next:** [12 · Solutions](12-solutions.md)
