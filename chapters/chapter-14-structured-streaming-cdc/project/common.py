"""Shared helpers for Chapter 14: Spark Structured Streaming (+ Delta, + Kafka source) and small Kafka utilities.

Kafka: the Chapter 13 cluster (./kafka.sh start). Spark downloads the Kafka and Delta connectors on first run.
"""
import json
import os
import shutil
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORK = HERE / "work"
BOOTSTRAP = os.environ.get("BOOTSTRAP", "localhost:9092,localhost:9093,localhost:9094")


def get_spark(app="ch14", cores=4, conf=None):
    import pyspark
    from pyspark.sql import SparkSession
    from delta import configure_spark_with_delta_pip

    os.environ.setdefault("PYARROW_IGNORE_TIMEZONE", "1")
    b = (SparkSession.builder.master(f"local[{cores}]").appName(app)
         .config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension")
         .config("spark.sql.catalog.spark_catalog", "org.apache.spark.sql.delta.catalog.DeltaCatalog")
         .config("spark.sql.shuffle.partitions", "4")
         .config("spark.sql.session.timeZone", "UTC")
         .config("spark.ui.showConsoleProgress", "false")
         .config("spark.sql.streaming.stateStore.stateSchemaCheck", "true"))
    for k, v in (conf or {}).items():
        b = b.config(k, v)
    kafka_pkg = f"org.apache.spark:spark-sql-kafka-0-10_2.13:{pyspark.__version__}"
    spark = configure_spark_with_delta_pip(b, extra_packages=[kafka_pkg]).getOrCreate()
    spark.sparkContext.setLogLevel("ERROR")
    return spark


def fresh(*paths):
    """Delete and recreate work/<path> folders (checkpoints, tables) so a lab starts clean."""
    out = []
    for p in paths:
        d = WORK / p
        shutil.rmtree(d, ignore_errors=True)
        d.parent.mkdir(parents=True, exist_ok=True)
        out.append(str(d))
    return out if len(out) > 1 else out[0]


# ------------------------------------------------------------------ Kafka helpers (confluent-kafka)
def recreate_topic(name, partitions=3, rf=3, config=None):
    from confluent_kafka.admin import AdminClient, NewTopic
    a = AdminClient({"bootstrap.servers": BOOTSTRAP})
    if name in a.list_topics(timeout=10).topics:
        a.delete_topics([name])[name].result()
        for _ in range(50):
            if name not in a.list_topics(timeout=10).topics:
                break
            time.sleep(0.2)
    for _ in range(20):
        try:
            a.create_topics([NewTopic(name, partitions, rf, config=config or {})])[name].result()
            break
        except Exception as e:
            if "already exists" not in str(e) and "marked for deletion" not in str(e):
                raise
            time.sleep(0.5)
    for _ in range(50):
        md = a.list_topics(name, timeout=10).topics[name]
        if md.partitions and all(p.leader >= 0 for p in md.partitions.values()):
            return
        time.sleep(0.2)


def send(topic, records, key_field=None):
    """Produce dicts as JSON (idempotent, murmur2 like Java clients)."""
    from confluent_kafka import Producer
    p = Producer({"bootstrap.servers": BOOTSTRAP, "enable.idempotence": True, "partitioner": "murmur2_random", "log_level": 2})
    for r in records:
        key = str(r[key_field]) if key_field and r.get(key_field) is not None else None
        p.produce(topic, key=key, value=json.dumps(r) if r is not None else None)
    p.flush()


def kafka_up():
    import socket
    try:
        socket.create_connection(("localhost", 9092), timeout=1).close()
        return True
    except OSError:
        return False


def show_rows(df_or_rows, indent="    ", limit=20):
    rows = df_or_rows.collect() if hasattr(df_or_rows, "collect") else df_or_rows
    for r in rows[:limit]:
        d = r.asDict() if hasattr(r, "asDict") else r
        print(indent + ", ".join(f"{k}={v}" for k, v in d.items()))
    if len(rows) > limit:
        print(indent + f"... ({len(rows)} rows)")
