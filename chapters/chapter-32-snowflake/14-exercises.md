# 14: Exercises

Exercises 1–6 have code-checked answers in [project/solutions/solutions.py](project/solutions/solutions.py) (runs on fakesnow). 7–10 are written answers in [15-solutions.md](15-solutions.md). 11–12 need a trial account.

| # | Level | Exercise | Lesson |
|---|---|---|---|
| 1 | 🟢 | Top 2 SKUs by units in each restaurant city (FLATTEN + QUALIFY RANK). | 03, 04 |
| 2 | 🟡 | How many orders were refunded after delivery, and how many hours later on average? Use LAG over each order's events. | 04 |
| 3 | 🟢 | Count exact duplicate events with QUALIFY. | 04 |
| 4 | 🟡 | Rebuild order 1's items array from flattened rows with ARRAY_AGG + OBJECT_CONSTRUCT. | 03 |
| 5 | 🟡 | 1,000 BI queries a day, 8 s each on XS, evenly spread over 10 hours. Which size is cheapest and why? | 07 |
| 6 | 🟡 | Add a FINANCE role that reads marts (all cities, masked phones) but can't touch raw. | 08 |
| 7 | 🟡 | A 4 TB fact table is filtered by `order_date` 90% of the time and by `customer_id` for support lookups. What do you set up? | 06 |
| 8 | 🔴 | Design the warehouses, roles and resource monitors for a 40-person data team (loaders, dbt, BI, data science). | 07, 08 |
| 9 | 🟡 | Stream + task or dynamic table for: (a) a revenue mart, (b) SCD2 customers, (c) calling an external API per new row? | 05 |
| 10 | 🔴 | Your Snowflake bill doubled this month. Write the investigation plan with the exact views you'd query. | 07 |
| 11 | 🟡 | (Trial) Run `snowflake_sql/00`–`05`. Make a bad UPDATE, then restore with time travel two different ways. | 09 |
| 12 | 🔴 | (Trial) Build the mini project with Snowpipe → stream → task → dynamic table and match the local numbers. | 13 |

---

**Next:** [15: Solutions](15-solutions.md)
