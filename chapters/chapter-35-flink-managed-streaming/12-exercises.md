# 12: Exercises

Run `python common.py` first; exercise 6 needs Kafka (`infra/up.sh`). Exercises 1–6 have code-checked answers in [project/solutions/solutions.py](project/solutions/solutions.py) (output in [results/solutions_output.txt](project/results/solutions_output.txt)); 7–11 are written answers in [13-solutions.md](13-solutions.md); 12 needs a cloud account.

| # | Level | Exercise | Lesson |
|---|---|---|---|
| 1 | 🟢 | Flink SQL: delivered orders per city per 15-minute tumbling window (deduplicate first). Which window and city is busiest? | 03 |
| 2 | 🟡 | `SESSION` windows per order with a 25-minute gap: how many orders split into two or more sessions, and what does that tell you about the order's timeline? | 03 |
| 3 | 🟡 | Window Top-N: the top 2 cities by placed revenue in each 15-minute window. | 06 |
| 4 | 🟡 | With a 30-second watermark, how many placed events do 5-minute windows drop? Predict it with lab 03's simulation before running it. | 03 |
| 5 | 🟡 | `OVER` window: for each placed order, how many orders did the same customer place in the previous 60 minutes? How many customers reach 2 and 3? | 06 |
| 6 | 🟡 | Write running placed counts per city to an `upsert-kafka` topic. How many messages are written, and how do you read the answer from the topic? | 06 |
| 7 | 🟡 | A KeyedProcessFunction keeps "last 20 GPS points per rider" for 400,000 active riders, 50 bytes per point. Estimate the state size, choose a backend and TTL, and say what happens to a rider who goes offline. | 04, 08 |
| 8 | 🟡 | Your job's Kafka source has 12 partitions; 3 of them receive no data at night. What happens to windows and timers, and what do you configure? | 03 |
| 9 | 🔴 | Design a fraud rule: flag a customer who places 3+ orders from 2+ different cities within 10 minutes, with results in under a second. SQL (`MATCH_RECOGNIZE` or windows) or DataStream? Write the core logic. | 04, 06 |
| 10 | 🔴 | You must change a production job's aggregation key from `city` to `city, zone`. Plan the deployment so the dashboard has no gap and no double counting. | 05, 08 |
| 11 | 🔴 | FoodRun asks: Flink, Spark Structured Streaming or Kafka Streams for (a) live ETA updates per order, (b) streaming the orders table into Delta every minute, (c) a coupon microservice reacting to cart events? Justify each. | 10 |
| 12 | 🔴 | (Account) Deploy `real_cloud/aws_msf/` or run `real_cloud/confluent_cloud.sql` on the same events; compare window results with lab 03 and note the monthly cost. Clean up. | 09 |

---

**Next:** [13: Solutions](13-solutions.md)
