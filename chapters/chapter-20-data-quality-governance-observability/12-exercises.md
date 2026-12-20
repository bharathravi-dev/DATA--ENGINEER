# 12: Exercises

> 22 exercises. Run from `project/` with the virtualenv active. Solutions in [13-solutions.md](13-solutions.md); exercises 5, 11, 14, 18 and 20 are checked by `python solutions/solutions.py`.

## A. Quality dimensions and tools (lessons 01–03)
1. For FoodRun's `restaurants` table, write one SQL query that reports completeness, validity and uniqueness metrics. Which columns would you check, and what thresholds?
2. Explain the difference between accuracy and validity with a FoodRun example where data is valid but inaccurate.
3. Lab 01's 2026-03-06 consistency "failure" was noise. Propose a rule that avoids it but still catches a real consistency problem.
4. Add two expectations to the GX suite: `city` must be in the six known cities, and the mean `amount` must be between 700 and 850. Validate 2026-03-02 and 2026-03-03. Which fails, and why is the mean expectation useful?
5. Add a `customer_exists` rule to `ORDER_RULES`, first as warn, then as drop. How many orphans on 2026-03-02, and how do valid row counts differ?
6. Write a Soda check that fails if more than 8% of orders on a day are `refunded` (the normal rate is about 5%), and a schema check that warns if any new column appears.
7. GX reported 300 unexpected rows for uniqueness and Soda reported 150 duplicates on the same day. Explain both numbers.

## B. Quarantine and dbt (lesson 04)
8. Design the quarantine table schema for FoodRun orders, including the columns needed for reprocessing and audit.
9. Rewrite the five `ORDER_RULES` as dbt tests on `stg_orders`, with the right severities.
10. A teammate wants to make `city_present` a fail rule "to be safe". Argue for or against.

## C. Governance (lessons 05–08)
11. Using `catalog.py`, list every column downstream of `raw_orders.amount`. Which owners do you notify before changing its type to DECIMAL?
12. Add a new model `sql/mart_city_customers.sql` that counts distinct customers per city. Does any PII tag propagate? Should it?
13. Your table hashes phone numbers with plain SHA-256 "for privacy". Explain the risk to a product manager in three sentences and propose a fix.
14. Check k-anonymity of `customers` for the quasi-identifiers (city, signup year) and (city, signup date). Which grouping is safe to publish with k ≥ 5?
15. Write the Unity Catalog SQL to mask `phone` for everyone outside group `support`, and a row filter so the Pune operations team sees only Pune orders.
16. An erasure request arrives for customer 7. List every place in this chapter's mini project their data exists and the steps to erase it, including what you'd do differently with deletion vectors enabled.
17. A security reviewer asks: "Is the lake encrypted at rest and in transit?" Give the full answer for an AWS or Azure lake, including key management.

## D. Observability (lessons 09–10)
18. Run the same-weekday volume monitor over the last 21 days with thresholds 0.10, 0.20 and 0.35. What does each flag? Which would you choose?
19. Write the log line (JSON) and the metrics your pipeline should emit when it holds a day at the circuit breaker.
20. With a 99% freshness SLO over 30 days, what's the error budget? What happens to it after one late day, and what does that tell you about choosing targets?
21. Define 3 SLOs for the `gold.city_revenue` data product, with SLIs and how you'd measure them from this chapter's run table.
22. Make it yours: do one item from the mini project's "Make it yours" list and write a 5-line postmortem for the incident it simulates.

---

**Next:** [13: Solutions](13-solutions.md)
