"""Lab 08: stream-static and stream-stream joins.

1. orders stream JOIN restaurants (a Delta table): each micro-batch reads the CURRENT version of the table
2. orders stream JOIN deliveries stream within 60 minutes: watermarks on both sides bound the state;
   a LEFT OUTER join emits orders with no delivery once the watermark says none can arrive any more
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pyspark.sql import functions as F  # noqa: E402
from common import BOOTSTRAP, fresh, get_spark, recreate_topic, send  # noqa: E402

ORD, DEL = "foodrun.orders-j.lab14", "foodrun.deliveries-j.lab14"
recreate_topic(ORD, partitions=2)
recreate_topic(DEL, partitions=2)
spark = get_spark("ch14-lab08")


def kafka_json(topic, schema):
    return (spark.readStream.format("kafka").option("kafka.bootstrap.servers", BOOTSTRAP).option("subscribe", topic)
            .option("startingOffsets", "earliest").load()
            .select(F.from_json(F.col("value").cast("string"), schema).alias("x")).select("x.*"))


print("== 1. Stream-static join: enrich orders with the restaurants Delta table ==")
rest_path = fresh("lab08/restaurants")
spark.createDataFrame([(1, "Dosa Corner", "South Indian"), (2, "Biryani House", "Mughlai")], "restaurant_id INT, name STRING, cuisine STRING") \
     .write.format("delta").save(rest_path)
ck1, out1 = fresh("lab08/ck_static", "lab08/enriched")
send(ORD, [{"order_id": 1, "restaurant_id": 1, "order_time": "2026-03-01T10:00:00Z"},
           {"order_id": 2, "restaurant_id": 2, "order_time": "2026-03-01T10:01:00Z"},
           {"order_id": 3, "restaurant_id": 3, "order_time": "2026-03-01T10:02:00Z"}], key_field="order_id")
oschema = "order_id INT, restaurant_id INT, order_time TIMESTAMP"


def run_static():
    q = (kafka_json(ORD, oschema).join(spark.read.format("delta").load(rest_path), "restaurant_id", "left")
         .writeStream.format("delta").option("checkpointLocation", ck1).trigger(availableNow=True).start(out1))
    q.awaitTermination()


run_static()
print(f"    batch 1: {sorted((r.order_id, r.name) for r in spark.read.format('delta').load(out1).collect())}")
spark.createDataFrame([(3, "Pizza Planet", "Italian")], "restaurant_id INT, name STRING, cuisine STRING").write.format("delta").mode("append").save(rest_path)
send(ORD, [{"order_id": 4, "restaurant_id": 3, "order_time": "2026-03-01T10:05:00Z"}], key_field="order_id")
run_static()
print(f"    after adding restaurant 3 and order 4: {sorted((r.order_id, r.name) for r in spark.read.format('delta').load(out1).collect())}")
print("    Order 3 stays unmatched (it was joined before restaurant 3 existed); order 4 sees the new row. Stream-static")
print("    joins don't revisit old results: late-arriving dimension rows need a different design (lesson 12, mini project).")

print("\n== 2. Stream-stream join: orders x deliveries, delivered within 60 minutes ==")
ck2, out2 = fresh("lab08/ck_ss", "lab08/order_delivery")
dschema = "delivery_order_id INT, rider_id STRING, delivered_time TIMESTAMP"


def run_ss():
    o = kafka_json(ORD, oschema).withWatermark("order_time", "30 minutes")
    d = kafka_json(DEL, dschema).withWatermark("delivered_time", "30 minutes")
    j = o.join(d, F.expr("delivery_order_id = order_id AND delivered_time BETWEEN order_time AND order_time + INTERVAL 60 MINUTES"), "leftOuter")
    q = (j.select("order_id", "rider_id", F.date_format("order_time", "HH:mm").alias("ordered"), F.date_format("delivered_time", "HH:mm").alias("delivered"))
         .writeStream.format("delta").outputMode("append").option("checkpointLocation", ck2).trigger(availableNow=True).start(out2))
    q.awaitTermination()
    return sorted((r.order_id, r.rider_id, r.ordered, r.delivered) for r in spark.read.format("delta").load(out2).collect()) \
        if Path(out2, "_delta_log").exists() else []


send(DEL, [{"delivery_order_id": 1, "rider_id": "rd-7", "delivered_time": "2026-03-01T10:35:00Z"},
           {"delivery_order_id": 2, "rider_id": "rd-9", "delivered_time": "2026-03-01T11:30:00Z"}], key_field="delivery_order_id")
print(f"    run 1: {run_ss()}")
print("    order 1 matched (35 min). Order 2's delivery came after 89 min: outside the condition, so no match.")
send(ORD, [{"order_id": 99, "restaurant_id": 1, "order_time": "2026-03-01T13:00:00Z"}], key_field="order_id")
send(DEL, [{"delivery_order_id": 99, "rider_id": "rd-1", "delivered_time": "2026-03-01T13:20:00Z"}], key_field="delivery_order_id")
print(f"    run 2 (later events move the watermark to 12:30, the minimum of both streams): {run_ss()}")
print("    Now unmatched orders 2, 3, 4 are emitted with NULL rider: the watermark guarantees no delivery can still")
print("    match them. Without watermarks + a time bound, Spark would have to keep every order in state forever.")
spark.stop()
