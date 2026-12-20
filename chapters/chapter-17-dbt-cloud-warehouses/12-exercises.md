# 12: Exercises

> 24 exercises. Work in `project/` with the dbt venv active. Reset the warehouse any time with `python -c "import common; common.reset()"` (day 1 data, nothing built). Run dbt as `cd foodrun_dbt && DBT_PROFILES_DIR=. FOODRUN_DUCKDB=../work/foodrun.duckdb dbt build`. Solutions in [13-solutions.md](13-solutions.md).

## A. Warehouses (lessons 01–03)
1. Explain Snowflake's three layers and what you pay for in each. Why can the ELT job and analysts query the same table without slowing each other?
2. A Snowflake query on a 5 TB table filtered by `order_date` scans 95% of micro-partitions. Give three possible causes and fixes.
3. Write the Snowflake SQL to (a) query `fct_orders` as of 2 hours ago, (b) restore a table dropped by mistake, (c) create a dev database from prod in seconds.
4. In lab 01, change the row group size to 10,000 and rerun. How do the clustered numbers change, and what's the trade-off of smaller blocks?
5. Using lab 02's assumptions, at how many dashboard queries per day does 100 baseline slots (24 h) become cheaper than on-demand for the partitioned + clustered table?
6. Design the BigQuery DDL for a 20 TB `events` table queried mostly by `event_date` and `country`, with a guard against full scans.
7. Redshift: pick a distribution style and sort key for `fct_orders` (2 B rows), `dim_restaurants` (50 k rows) and `dim_customers` (80 M rows), joined on restaurant_id and customer_id.
8. Translate lab 03's query to T-SQL by hand, correctly (fix the three errors sqlglot made).

## B. dbt basics (lessons 04–05)
9. Add a model `stg_payments`-style staging model for a new source table `raw.refund_requests (id, order_id, requested_at, reason)`. Declare the source, write the model, add tests.
10. What does `dbt build --select +mart_city_daily_revenue` build? And `dbt build --select stg_orders+ --exclude dim_customers`?
11. Someone writes `from marts.fct_orders` instead of `{{ ref('fct_orders') }}` in a new model. List what breaks.
12. Make `dim_customers` incremental. Is that a good idea? Why or why not?
13. Add a 3-day lookback to `fct_orders`'s incremental filter and show (with an ingested late row) that it catches a late-arriving order the current filter misses.
14. What does `on_schema_change='ignore'` do when you add a column to `fct_orders`? Try it.

## C. Tests, snapshots, Jinja (lessons 06–08)
15. Write a custom generic test `not_in_future(column_name)` and apply it to `ordered_at`.
16. Write a singular test: no customer has more than 50 orders in a day.
17. Add a unit test for `mart_city_daily_revenue` with three input orders in `fct_orders` (two delivered upi/card, one cancelled).
18. Change the snapshot to the `check` strategy on `city, cuisine`. What changes in `dbt_valid_from` after day 2 and why?
19. Write a macro `limit_in_dev(n)` that adds `limit n` only when `target.name == 'dev'`.
20. Use `run_query` in a macro to print the row count of every model in `marts`.

## D. Production (lessons 09–10)
21. Write the profiles.yml `prod` output for Databricks using OAuth M2M (service principal). Which values go in environment variables?
22. In lab 09, change `stg_orders` instead of the mart. Which models does `state:modified+` select? Why is that more than one?
23. A Fivetran connector syncs `orders` with incremental dedup. The app team starts hard-deleting test orders. What do you see in the warehouse and how do you fix it?
24. Design FoodRun's modern data stack: sources (Postgres app DB, Salesforce, Stripe, Kafka clickstream), ingestion, warehouse, dbt environments, orchestration, CI, data quality and cost controls. One page, with a diagram.

---

**Next:** [13: Solutions](13-solutions.md)
