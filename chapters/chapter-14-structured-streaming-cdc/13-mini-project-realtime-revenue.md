# 13: Mini Project: FoodRun Real-time Revenue with CDC ⭐⭐

> Everything in the chapter in one pipeline: order events from Kafka through bronze, silver and gold Delta tables, a restaurants dimension kept current by CDC, deduplication and late data handled with watermarks, restarts from checkpoints, and a final check against a ground truth computed in plain Python.

**Code:** [project/pipeline/foodrun_streaming.py](project/pipeline/foodrun_streaming.py) · output [project/results/mini_project.txt](project/results/mini_project.txt) · tests [project/tests/test_streaming_cdc.py](project/tests/test_streaming_cdc.py)

## 1. Architecture
```
 SQLite restaurants ──triggers (WAL stand-in)──> Debezium envelopes ──> Kafka foodrun.cdc.restaurants.ch14
                                                                              │ foreachBatch apply_cdc_batch (MERGE by LSN)
                                                                              v
                                                                       dim_restaurants (Delta, CDF on)
                                                                              │ stream-static left join
 order events ──> Kafka foodrun.orders.ch14 ──> bronze_orders ──> silver_orders ──────────> gold_city_revenue_15m
   (shuffled, 2% duplicates,                   raw value +       parse, watermark 10 min,    15-min windows per city,
    some late)                                 partition/offset  dropDuplicatesWithinWatermark  watermark 10 min, append
```
Each run starts the four queries with `trigger(availableNow=True)` (dimension first), like an hourly job. Every query has its own checkpoint.

## 2. Run it
```bash
cd project
./run_local.sh            # starts Kafka (Ch 13 cluster), runs 6 tests, runs the pipeline -> results/mini_project.txt
```
Takes about 2 minutes after the first run (which downloads Spark connectors).

## 3. What happened (2026-12-15)
```
== run 1: 20 restaurants via CDC, 4,000 orders 12:00-14:00 ==
    cdc events: 20, order messages: 4075
    tables: {'bronze_orders': 4075, 'silver_orders': 4000, 'gold_city_revenue_15m': 35, 'dim_restaurants': 20}
== run 2 (new SparkSession = restart from checkpoints) ==
    source changes: restaurant 2 moves to Hyderabad, restaurant 7 is deleted, restaurant 21 opens in Pune
    cdc events: 3, order messages: 2587 (incl. 40 late events from 12:30-13:00)
    tables: {'bronze_orders': 6662, 'silver_orders': 6500, 'gold_city_revenue_15m': 75, 'dim_restaurants': 20}
== run 3: one order at 18:00 moves the watermark to 17:50 so every earlier window closes ==
    tables: {... 'silver_orders': 6501, 'gold_city_revenue_15m': 82 ...}
== run 4: no new data (idempotency check) ==
    unchanged: True
== checks against ground truth ==
    order messages sent: 6663  (duplicates 122, late 40)
    silver rows: 6501, distinct order_ids: 6501, expected: 6501, match: True
    every silver row has the city the restaurant had when the order arrived: True
    gold windows: 82, expected: 82, all equal: True
    gold revenue 5,161,306.66 = truth 5,161,306.66
```
Reading it:
- **Bronze keeps everything** (6,663 messages including 122 duplicates and 40 late events). If silver logic changes, replay from bronze.
- **Silver** removed duplicates (dedup within watermark) and dropped the 40 late events (12:30–13:00, older than the watermark of about 13:50 after run 1).
- **Run 1's gold** had 35 windows = 7 closed windows (12:00–13:45) × 5 cities. The 13:45–14:00 window waited in state until run 2 moved the watermark. Append mode never wrote a partial number.
- **CDC → enrichment:** orders after the change got Hyderabad for restaurant 2; orders for the deleted restaurant 7 got `UNKNOWN` (left join), visible in the revenue table. Earlier orders kept their original city: stream-static joins don't rewrite history (that's usually what you want for facts: the city *at order time*).
- **Restart:** run 2 used a brand-new SparkSession; state (open windows, dedup keys) came back from the checkpoints.
- **Exactly-once:** run 4 changed nothing, and gold equals the independent ground truth to the cent.

## 4. Design decisions to defend in an interview
| Decision | Why | Alternative |
|---|---|---|
| availableNow on a schedule | Cost: pay only while running; fine for a 15-min dashboard | Always-on `processingTime` for second-level latency |
| Watermark 10 min | Measured lateness p99 is below it (simulated) | Larger delay = later gold numbers, more state |
| Dedup in silver, by `order_id` | Producer retries create duplicates; downstream sums must be exact | Idempotent MERGE into silver (lesson 09) |
| Left join + `UNKNOWN` | Don't lose revenue if the dimension is missing | Inner join (drops revenue), or quarantine and retry |
| Gold in append mode | Only final windows: dashboards never show a number that later changes | Update mode + MERGE for live but changing numbers |
| CDC MERGE with LSN guard | Re-delivered or out-of-order events can't corrupt the dimension | `AUTO CDC` on Databricks |

## 5. Make it yours
1. Make gold **update** mode with foreachBatch MERGE, so the current window shows live numbers. Compare with append.
2. Change the watermark to 2 minutes and rerun: how many events are dropped? Why does gold no longer match the truth?
3. Run silver as an always-on query with `processingTime="5 seconds"` while a producer script sends orders continuously; watch `lastProgress`.
4. Add a quarantine table for unparseable bronze rows (send a bad message and check it lands there).
5. Make `dim_restaurants` SCD type 2 and join orders to the version valid at `event_time` (batch join in gold).
6. Replace the stream-static join with a stream-stream join on the CDC stream: what changes for late-arriving restaurants?

---

**Next:** [14: Exercises](14-exercises.md)
