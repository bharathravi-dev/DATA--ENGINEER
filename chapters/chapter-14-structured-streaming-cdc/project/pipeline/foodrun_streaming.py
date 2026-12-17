"""Chapter 14 mini project: FoodRun real-time revenue with Kafka, Structured Streaming, CDC and Delta.

  Kafka foodrun.orders.ch14  --> bronze_orders (raw, append) --> silver_orders (parsed, deduplicated, enriched)
                                                                      --> gold_city_revenue_15m (windowed, append)
  SQLite restaurants --CDC (Debezium envelopes)--> Kafka foodrun.cdc.restaurants.ch14 --> dim_restaurants (MERGE)

Each "run" starts the four streaming queries with trigger(availableNow=True), the way a scheduled streaming job runs
(cheap, but still exactly-once thanks to checkpoints). Run 2 uses a brand-new SparkSession, as after a crash or deploy.
At the end the gold table is compared with a ground truth computed in plain Python.
"""
import random
import sys
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pyspark.sql import functions as F  # noqa: E402
from common import BOOTSTRAP, WORK, fresh, get_spark, recreate_topic, send  # noqa: E402
from pipeline.cdc import SourceDB, apply_cdc_batch, publish_debezium  # noqa: E402

ORDERS_T, CDC_T = "foodrun.orders.ch14", "foodrun.cdc.restaurants.ch14"
WATERMARK = "10 minutes"
WINDOW = "15 minutes"
ORDER_SCHEMA = "order_id LONG, restaurant_id INT, amount DOUBLE, event_time TIMESTAMP"
CITIES = ["Pune", "Chennai", "Mumbai", "Delhi", "Bengaluru"]
T0 = datetime(2026, 3, 1, 12, 0, 0)


def paths(base=None):
    base = Path(base or WORK / "mini")
    return {k: str(base / k) for k in ["bronze_orders", "silver_orders", "gold_city_revenue_15m", "dim_restaurants",
                                       "ck_bronze", "ck_silver", "ck_gold", "ck_dim"]}


# ------------------------------------------------------------------ data generator (also keeps the ground truth)
class Simulator:
    def __init__(self, db_path, seed=14):
        self.rng = random.Random(seed)
        self.db = SourceDB(db_path)
        self.next_id = 1
        self.lsn = 0
        self.truth_orders = {}        # order_id -> (city, amount, event_time) for every order that SHOULD count
        self.late = 0
        self.dupes = 0

    def restaurants_initial(self):
        for rid in range(1, 21):
            self.db.insert(rid, f"Restaurant {rid}", CITIES[rid % 5], round(self.rng.uniform(3.5, 4.9), 1))

    def publish_cdc(self):
        ev = self.db.debezium_events(self.lsn)
        if ev:
            self.lsn = ev[-1]["value"]["source"]["lsn"]
            publish_debezium(CDC_T, ev)
        return len(ev)

    def orders(self, n, start, minutes, restaurant_ids, late=0, late_start=None, dupe_rate=0.02):
        """n orders spread over [start, start+minutes); `late` extra orders with times around late_start
        (older than the watermark, so the pipeline must drop them); ~dupe_rate re-sent duplicates."""
        snap = self.db.snapshot()
        out = []
        for _ in range(n):
            rid = self.rng.choice(restaurant_ids)
            t = start + timedelta(seconds=self.rng.randrange(minutes * 60))
            o = {"order_id": self.next_id, "restaurant_id": rid, "amount": round(self.rng.uniform(80, 1500), 2),
                 "event_time": t.strftime("%Y-%m-%d %H:%M:%S")}
            self.next_id += 1
            out.append(o)
            city = snap[rid][1] if rid in snap else "UNKNOWN"
            self.truth_orders[o["order_id"]] = (city, o["amount"], t)
        for _ in range(late):
            t = late_start + timedelta(seconds=self.rng.randrange(30 * 60))
            out.append({"order_id": self.next_id, "restaurant_id": self.rng.choice(restaurant_ids),
                        "amount": 999.0, "event_time": t.strftime("%Y-%m-%d %H:%M:%S")})
            self.next_id += 1
            self.late += 1
        for o in list(out):
            if self.rng.random() < dupe_rate:
                out.append(dict(o))           # the producer retried: same event twice
                self.dupes += 1
        self.rng.shuffle(out)                 # arrival order != event-time order
        send(ORDERS_T, out, key_field="restaurant_id")
        return len(out)

    def truth_gold(self, final_watermark):
        g = defaultdict(lambda: [0, 0.0])
        for city, amount, t in self.truth_orders.values():
            ws = t.replace(minute=t.minute // 15 * 15, second=0)
            if ws + timedelta(minutes=15) <= final_watermark:   # only windows the watermark has closed
                g[(ws, city)][0] += 1
                g[(ws, city)][1] += amount
        return {k: (v[0], round(v[1], 2)) for k, v in g.items()}


# ------------------------------------------------------------------ the four streaming queries
def run_dim(spark, p):
    (spark.readStream.format("kafka").option("kafka.bootstrap.servers", BOOTSTRAP).option("subscribe", CDC_T)
     .option("startingOffsets", "earliest").load()
     .writeStream.queryName("dim_restaurants")
     .foreachBatch(lambda df, bid: apply_cdc_batch(spark, df, p["dim_restaurants"]))
     .option("checkpointLocation", p["ck_dim"]).trigger(availableNow=True).start().awaitTermination())


def run_bronze(spark, p):
    (spark.readStream.format("kafka").option("kafka.bootstrap.servers", BOOTSTRAP).option("subscribe", ORDERS_T)
     .option("startingOffsets", "earliest").load()
     .select(F.col("key").cast("string"), F.col("value").cast("string"), "topic", "partition", "offset",
             F.col("timestamp").alias("kafka_ts"), F.current_timestamp().alias("ingested_at"))
     .writeStream.queryName("bronze_orders").format("delta").outputMode("append")
     .option("checkpointLocation", p["ck_bronze"]).trigger(availableNow=True).start(p["bronze_orders"]).awaitTermination())


def run_silver(spark, p):
    dim = spark.read.format("delta").load(p["dim_restaurants"]).select("restaurant_id", "city")   # static side
    (spark.readStream.format("delta").load(p["bronze_orders"])
     .select(F.from_json("value", ORDER_SCHEMA).alias("o"), "partition", "offset").select("o.*", "partition", "offset")
     .filter("order_id IS NOT NULL")
     .withWatermark("event_time", WATERMARK)
     .dropDuplicatesWithinWatermark(["order_id"])
     .join(dim, "restaurant_id", "left")
     .withColumn("city", F.coalesce("city", F.lit("UNKNOWN")))
     .writeStream.queryName("silver_orders").format("delta").outputMode("append")
     .option("checkpointLocation", p["ck_silver"]).trigger(availableNow=True).start(p["silver_orders"]).awaitTermination())


def run_gold(spark, p):
    (spark.readStream.format("delta").load(p["silver_orders"])
     .withWatermark("event_time", WATERMARK)
     .groupBy(F.window("event_time", WINDOW), "city")
     .agg(F.count("*").alias("orders"), F.round(F.sum("amount"), 2).alias("revenue"))
     .select(F.col("window.start").alias("window_start"), F.col("window.end").alias("window_end"), "city", "orders", "revenue")
     .writeStream.queryName("gold_city_revenue_15m").format("delta").outputMode("append")
     .option("checkpointLocation", p["ck_gold"]).trigger(availableNow=True).start(p["gold_city_revenue_15m"]).awaitTermination())


def run_all(spark, p):
    run_dim(spark, p)          # dimension first, so new orders join against fresh restaurant data
    run_bronze(spark, p)
    run_silver(spark, p)
    run_gold(spark, p)


def counts(spark, p):
    c = {k: spark.read.format("delta").load(p[k]).count() for k in ["bronze_orders", "silver_orders", "gold_city_revenue_15m", "dim_restaurants"]}
    return c


def main():
    recreate_topic(ORDERS_T, partitions=3)
    recreate_topic(CDC_T, partitions=3)
    base = fresh("mini")
    Path(base).mkdir(parents=True, exist_ok=True)
    p = paths(base)
    sim = Simulator(Path(base) / "foodrun_source.db")

    print("== run 1: 20 restaurants via CDC, 4,000 orders 12:00-14:00 ==")
    sim.restaurants_initial()
    print(f"    cdc events: {sim.publish_cdc()}, order messages: {sim.orders(4000, T0, 120, list(range(1, 21)))}")
    spark = get_spark("ch14-mini")
    run_all(spark, p)
    print(f"    tables: {counts(spark, p)}")
    print("    gold has only windows that the watermark (max event time - 10 min, about 13:50) has closed.")
    spark.stop()

    print("\n== run 2 (new SparkSession = restart from checkpoints) ==")
    print("    source changes: restaurant 2 moves to Hyderabad, restaurant 7 is deleted, restaurant 21 opens in Pune")
    sim.db.update(2, city="Hyderabad")
    sim.db.delete(7)
    sim.db.insert(21, "Restaurant 21", "Pune", 4.0)
    rids = [r for r in range(1, 22) if r != 7] + [7] * 1      # a few orders still reference the deleted restaurant
    n = sim.orders(2500, T0 + timedelta(hours=2), 90, rids, late=40, late_start=T0 + timedelta(minutes=30))
    print(f"    cdc events: {sim.publish_cdc()}, order messages: {n} (incl. 40 late events from 12:30-13:00)")
    spark = get_spark("ch14-mini")
    run_all(spark, p)
    print(f"    tables: {counts(spark, p)}")

    print("\n== run 3: one order at 18:00 moves the watermark to 17:50 so every earlier window closes ==")
    flush_t = T0 + timedelta(hours=6)
    sim.orders(1, flush_t, 1, [1], dupe_rate=0)
    run_all(spark, p)
    print(f"    tables: {counts(spark, p)}")
    g = spark.read.format("delta").load(p["gold_city_revenue_15m"]).agg(F.max("window_end")).first()[0]
    print(f"    latest closed window in gold ends at {g}; the 18:00 window stays open (its state waits in the checkpoint)")

    print("\n== run 4: no new data (idempotency check) ==")
    before = counts(spark, p)
    run_all(spark, p)
    print(f"    unchanged: {counts(spark, p) == before}")

    print("\n== checks against ground truth ==")
    silver = spark.read.format("delta").load(p["silver_orders"])
    s_ids = {r.order_id for r in silver.select("order_id").collect()}
    print(f"    order messages sent: {sim.next_id - 1 + sim.dupes}  (duplicates {sim.dupes}, late {sim.late})")
    print(f"    silver rows: {silver.count()}, distinct order_ids: {len(s_ids)}, expected: {len(sim.truth_orders)}, "
          f"match: {s_ids == set(sim.truth_orders)}")
    city_ok = all(sim.truth_orders[r.order_id][0] == r.city for r in silver.select("order_id", "city").collect())
    print(f"    every silver row has the city the restaurant had when the order arrived: {city_ok}")
    gold = {(r.window_start, r.city): (r.orders, r.revenue)
            for r in spark.read.format("delta").load(p["gold_city_revenue_15m"]).collect()}
    truth = sim.truth_gold(flush_t - timedelta(minutes=10))
    print(f"    gold windows: {len(gold)}, expected: {len(truth)}, all equal: {gold == truth}")
    total_g = round(sum(v[1] for v in gold.values()), 2)
    print(f"    gold revenue {total_g:,.2f} = truth {round(sum(v[1] for v in truth.values()), 2):,.2f}")
    print("    revenue by city (gold):")
    by_city = defaultdict(float)
    for (ws, city), (o, r) in gold.items():
        by_city[city] += r
    for city, r in sorted(by_city.items()):
        print(f"      {city:10s} {r:12,.2f}")
    print(f"    dim_restaurants rows: {spark.read.format('delta').load(p['dim_restaurants']).count()} (source: {len(sim.db.snapshot())})")
    spark.stop()


if __name__ == "__main__":
    main()
