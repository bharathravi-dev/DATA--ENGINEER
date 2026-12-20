# 15: Exercises (Extend the Platform)

Run `./infra/up.sh` and `./run_demo.sh 7` first. Exercises 1, 2, 4, 5 and 9 have code-checked answers in [project/solutions/solutions.py](project/solutions/solutions.py); exercise 3 has a working implementation in [project/solutions/wap.py](project/solutions/wap.py); the rest are written answers in [16-solutions.md](16-solutions.md).

| # | Level | Exercise | Lesson |
|---|---|---|---|
| 1 | 🟢 | Net revenue for Dec 1–7 by the customer's city **at order time** vs their **current** city. How many orders change city between the two views? | 06, 07 |
| 2 | 🟢 | For each order day, how many orders were refunded **after** that day (late-arriving changes)? Check against Postgres. | 03, 07 |
| 3 | 🔴 | Implement **write-audit-publish**: build the marts somewhere private, run the quality gate there, and publish only if it passes, in one atomic step. | 08 |
| 4 | 🟡 | Funnel conversion by platform for the whole week, from `fct_events` (not the aggregate). Check it equals `agg_funnel_daily`. | 07 |
| 5 | 🟡 | Restaurants with at least 10 ratings and an average below 3.8. Check with pandas on the silver ratings snapshot. | 07 |
| 6 | 🟡 | Run a schema-change drill: `ALTER TABLE orders ADD COLUMN tip NUMERIC(10,2) DEFAULT 0`. What happens in bronze, silver and dbt? What would you change to carry `tip` through? | 03, 06 |
| 7 | 🟡 | Add two dbt tests you think are missing and say what bug each would catch. | 07 |
| 8 | 🔴 | Make bronze and silver run **continuously** with 1-minute freshness. What changes in code, orchestration, cost and the quality gate? | 04, 09 |
| 9 | 🟡 | Compute **Kafka consumer lag** for the bronze stream from its checkpoint and the topic end offsets. After a run, lag should be 0. | 12 |
| 10 | 🔴 | Write a one-page design for running this on one cloud of your choice: services, network and security, IaC, cost estimate, and what you'd drop at small scale. | 13 |

---

**Next:** [16: Solutions](16-solutions.md)
