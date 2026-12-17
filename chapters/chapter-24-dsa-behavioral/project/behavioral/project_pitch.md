# Explain your project end to end

## The 2-minute version (memorise the shape, not the words)
1. **Problem (15 s):** "FoodRun, a food-delivery app, needed trustworthy daily revenue and a live view of orders per city."
2. **Architecture (45 s):** "Orders come from Postgres through CDC into Kafka; a Spark Structured Streaming job writes bronze and silver Delta tables; nightly jobs build gold marts with dbt; Airflow orchestrates; everything deploys with Asset Bundles and GitHub Actions."
3. **The hard part (30 s):** pick ONE: late data and idempotent reruns, CDC ordering with tombstones, or skew in the restaurant join. Say what went wrong and how you fixed it, with a number.
4. **Result (15 s):** "Daily revenue reconciles with the payment gateway within 0.1%, the live view is under a minute behind, and reruns are safe."
5. **What next (15 s):** "I'd add data contracts with the app team and move the ops dashboard to a real-time OLAP store if we needed sub-second slicing."

## The 10-minute version (with a diagram)
| Minute | Cover |
|---|---|
| 0-1 | Problem, users, requirements (freshness, correctness, volume) |
| 1-3 | Architecture diagram: sources, ingestion, layers, orchestration, serving |
| 3-5 | Data model: grain of the facts, SCD2 dimensions, why |
| 5-7 | Two deep dives: idempotency and late data; one performance issue (skew/small files) with before/after numbers |
| 7-8 | Quality and monitoring: tests, reconciliation, freshness alerts |
| 8-9 | Deployment and environments: CI/CD, IaC |
| 9-10 | Results, trade-offs you'd revisit, what you learned |

## Tips
- Draw the diagram from memory; practise until it takes under a minute.
- Every claim gets a number: rows/day, runtime before/after, cost, freshness.
- Say "I" for what you did; credit others by name/role for what they did.
- Expect "why X and not Y?" for every box. Have one sentence ready for each (Ch 25 trade-offs).
