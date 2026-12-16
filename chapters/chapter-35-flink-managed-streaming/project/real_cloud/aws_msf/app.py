"""FoodRun 5-minute city revenue on Amazon Managed Service for Apache Flink (Flink 2.2, Python 3.12).
NOT RUN here. MSF passes runtime properties in /etc/flink/application_properties.json."""
import json
import os

from pyflink.table import EnvironmentSettings, TableEnvironment

PROPS = "/etc/flink/application_properties.json"


def props(group: str) -> dict:
    if not os.path.exists(PROPS):                       # local run
        return {"bootstrap": "localhost:9092", "in": "foodrun.order_events", "out": "foodrun.city_revenue_5min"}
    for g in json.load(open(PROPS)):
        if g["PropertyGroupId"] == group:
            return g["PropertyMap"]
    raise KeyError(group)


p = props("FoodRun")
t = TableEnvironment.create(EnvironmentSettings.in_streaming_mode())
# MSF sets checkpointing and parallelism from the application configuration; don't set them in code
# (MSF 2.2 rejects env.getConfig().set() for settings it manages).
msk = (f"'properties.bootstrap.servers' = '{p['bootstrap']}', 'properties.security.protocol' = 'SASL_SSL', "
       "'properties.sasl.mechanism' = 'AWS_MSK_IAM', "
       "'properties.sasl.jaas.config' = 'software.amazon.msk.auth.iam.IAMLoginModule required;', "
       "'properties.sasl.client.callback.handler.class' = 'software.amazon.msk.auth.iam.IAMClientCallbackHandler'")
t.execute_sql(f"""CREATE TABLE order_events (
    event_id STRING, order_id BIGINT, type STRING, city STRING, amount DOUBLE, customer_id INT, ts TIMESTAMP(3),
    pt AS PROCTIME(), WATERMARK FOR ts AS ts - INTERVAL '30' SECOND
) WITH ('connector' = 'kafka', 'topic' = '{p['in']}', {msk}, 'properties.group.id' = 'foodrun-msf',
        'scan.startup.mode' = 'group-offsets', 'properties.auto.offset.reset' = 'earliest', 'format' = 'json')""")
t.execute_sql(f"""CREATE TABLE city_revenue_5min (window_start TIMESTAMP(3), city STRING, orders BIGINT, revenue DOUBLE)
WITH ('connector' = 'kafka', 'topic' = '{p['out']}', {msk}, 'format' = 'json',
      'sink.delivery-guarantee' = 'exactly-once', 'sink.transactional-id-prefix' = 'foodrun-msf',
      'properties.transaction.timeout.ms' = '900000')""")
t.execute_sql("""INSERT INTO city_revenue_5min
SELECT window_start, city, COUNT(*), SUM(amount)
FROM TABLE(TUMBLE(TABLE (SELECT * FROM (SELECT *, ROW_NUMBER() OVER (PARTITION BY event_id ORDER BY pt) rn
                                         FROM order_events) WHERE rn = 1), DESCRIPTOR(ts), INTERVAL '5' MINUTES))
WHERE type = 'placed' GROUP BY window_start, window_end, city""")
