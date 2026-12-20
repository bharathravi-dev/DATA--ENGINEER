# 15: Exercises

Start the emulators (`./emulators.sh up`) and run `python common.py` first. Exercises 1–6 have code-checked answers in [project/solutions/solutions.py](project/solutions/solutions.py); 7–11 are written answers in [16-solutions.md](16-solutions.md); 12 needs a Google Cloud account.

| # | Level | Exercise | Lesson |
|---|---|---|---|
| 1 | 🟢 | Average order value per platform for delivered orders, using UNNEST. Make it a ratio of sums. | 04 |
| 2 | 🟢 | How many orders have 1, 2, 3 and 4 items? Use `ARRAY_LENGTH`. | 04 |
| 3 | 🟡 | With lab 04's model, how many bytes does `SELECT order_id, amount FROM orders` bill, with and without a 30-day partition filter? Explain the numbers by hand. | 05 |
| 4 | 🟡 | Write a Beam pipeline that finds the top SKU by units for each IST day. | 08 |
| 5 | 🟡 | Show that a Pub/Sub subscription created after messages were published doesn't receive them. How would you replay old messages? | 07 |
| 6 | 🟡 | Change lab 07's allowed lateness to 10 minutes. Which panes come out now, and what does it cost? | 08 |
| 7 | 🟡 | Design a Bigtable row key for "all orders of a restaurant in the last hour" and for "a customer's last 20 orders". | 12 |
| 8 | 🔴 | FoodRun clickstream reaches 5 TB/day. Design the BigQuery tables (partitioning, clustering, expiration, nesting) and estimate monthly query cost for 40 analysts. | 03, 05 |
| 9 | 🟡 | Dataflow, Dataproc or BigQuery SQL for: (a) a nightly SQL rollup, (b) real-time fraud scores with 10-minute windows, (c) a 3,000-line PySpark job moving from on-prem Hadoop. | 08, 09 |
| 10 | 🔴 | Give three ways to get exactly-once *results* from Pub/Sub into BigQuery, with trade-offs. | 06, 07 |
| 11 | 🔴 | Design projects, datasets, IAM, row/column security and perimeters for FoodRun with analysts, finance, support and data engineers. | 11 |
| 12 | 🔴 | (Account) Run `gcp_real/00_setup.sh`, `bigquery.sql` and `pubsub_to_bigquery.sh`; compare bytes billed with lab 04's predictions; then `99_cleanup.sh`. | all |

---

**Next:** [16: Solutions](16-solutions.md)
