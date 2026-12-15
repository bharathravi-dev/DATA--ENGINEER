# 17: Practice Exercises

> **30 exercises** in four groups: identifying grain and types, SQL on a star schema, designing models, and critiquing bad models. Solutions: [18-solutions.md](18-solutions.md#exercise-solutions).
> The SQL exercises (B1–B10) use the warehouse built by the setup block at the top of the solutions file (the same model as [file 15](15-case-study-ecommerce-warehouse.md)): `dw.dim_date`, `dw.dim_customer` (SCD2), `dw.dim_product`, `dw.fact_sales` (order-line grain, with the customer version as of the order date). Unless stated otherwise, **exclude cancelled orders**.

---

## A. Grain, fact types & measures (A1–A8)

| # | Question |
|---|---|
| A1 | A hospital records every medication dose given to a patient. State a sensible grain for the fact table. |
| A2 | A telecom company wants "number of active subscribers at the end of each day". Which fact type, and what grain? |
| A3 | A logistics company tracks each parcel through picked → in transit → out for delivery → delivered. Which fact type? Name its date columns. |
| A4 | Classify each as additive / semi-additive / non-additive: `bytes_downloaded`, `account_balance`, `conversion_rate`, `inventory_on_hand`, `number_of_items`, `average_rating`. |
| A5 | Which dimension type is each: (a) `order_id` stored in a fact, (b) `dim_date` used for both "order date" and "ship date", (c) a table combining `is_gift`, `payment_type` and `device`, (d) `dim_customer` shared by sales and support facts? |
| A6 | Choose the SCD type for each `dim_employee` attribute: `name` (fixing typos), `department`, `date_of_birth`, `salary_band`, `personal_email`. |
| A7 | A fact table has `order_id, product_id, order_total, line_amount`. What's wrong with its grain? |
| A8 | Students attend lectures; no numbers are recorded, only attendance. What kind of fact table is this, and how do you answer "attendance rate per course"? |

## B. SQL on the star schema (B1–B10)

| # | Question |
|---|---|
| B1 | The top customer (by revenue) in each month. |
| B2 | Revenue by city "as was" and "as is", side by side in one result. |
| B3 | Month-over-month revenue growth % (from the fact table). |
| B4 | Customers who bought from **both** product categories. |
| B5 | For each customer: the number of SCD2 versions and the current city. |
| B6 | The number of distinct orders attached to each customer **version** (customer_key, city), including versions with zero orders. |
| B7 | The share (%) of revenue from weekend orders. |
| B8 | Customers who ordered before March but not in March ("lapsed"). |
| B9 | Cumulative (running) revenue by month. |
| B10 | A "customer 360" query: name, current city, first and last order date, number of orders, revenue, and favourite category (by revenue), for **all** customers. |

## C. Design (C1–C6): answer with grain, facts, dimensions, SCD choices and a diagram

| # | Scenario |
|---|---|
| C1 | An online food-delivery platform: orders, delivery partners, restaurants, ratings. Report delivery times by restaurant and area, and partner performance. |
| C2 | A SaaS subscription business: monthly recurring revenue (MRR), upgrades/downgrades, churn by plan and country. |
| C3 | An airline: flight segments, bookings, seat class, loyalty tier; on-time performance by route. |
| C4 | A university: enrollments, course grades, attendance; reporting by department, semester and student cohort. |
| C5 | An e-commerce returns process, which must be analysed together with sales by product and month. |
| C6 | IoT temperature sensors in 2,000 warehouses (a reading every minute); dashboards show hourly averages, alerts and long-term trends. |

## D. Critique (D1–D6): what's wrong, and how would you fix it?

| # | Model |
|---|---|
| D1 | `fact_sales(order_id, customer_name, customer_city, product_name, category, amount)`: the only table, used by BI. |
| D2 | `fact_sales` joins to `dim_customer` on `customer_id` (the natural key); `dim_customer` is SCD2. |
| D3 | `fact_account_balance_daily` is summed over a month to report "monthly balance". |
| D4 | Facts whose customer isn't found in `dim_customer` are inner-joined away during the load. |
| D5 | A `fact_marketing` table stores `ctr` (click-through rate) per ad per day, and dashboards show `AVG(ctr)` per campaign. |
| D6 | The warehouse has `dim_customer_sales`, `dim_customer_support` and `dim_customer_marketing`, each built by a different team with different customer ids. |

**Next:** [18-solutions.md](18-solutions.md)
