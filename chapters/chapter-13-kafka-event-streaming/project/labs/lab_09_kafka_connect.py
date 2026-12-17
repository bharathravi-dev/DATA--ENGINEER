"""Lab 09: Kafka Connect: move data in and out of Kafka with configuration, not code.

Runs a real Connect worker (connect-standalone, shipped with Kafka) with the FileStream source and sink
connectors that come with Kafka:
  work/connect/orders.log  --FileStreamSource-->  topic foodrun.orders-raw.lab09  --FileStreamSink-->  work/connect/orders-copy.log
In production you'd use connectors such as Debezium (DB change logs, Ch 14), JDBC, S3 sink, Snowflake sink,
Elasticsearch, run in distributed mode on several workers, configured through the REST API.
"""
import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import WORK, consumer, consume_all, delete_groups, kafka_home, recreate_topic  # noqa: E402

T = "foodrun.orders-raw.lab09"
recreate_topic(T, partitions=1, rf=3)
d = WORK / "connect"
d.mkdir(parents=True, exist_ok=True)
src, sink = d / "orders.log", d / "orders-copy.log"
src.write_text("".join(f"order-{i},Bengaluru,{100 + i}\n" for i in range(1, 6)))
sink.unlink(missing_ok=True)
offsets = d / "connect.offsets"
offsets.unlink(missing_ok=True)
plugin = next((kafka_home() / "libs").glob("connect-file-*.jar"))

worker = d / "worker.properties"
worker.write_text(f"""bootstrap.servers=localhost:9092
key.converter=org.apache.kafka.connect.storage.StringConverter
value.converter=org.apache.kafka.connect.storage.StringConverter
offset.storage.file.filename={offsets}
offset.flush.interval.ms=1000
plugin.path={plugin}
listeners=http://localhost:8083
""")
(d / "source.properties").write_text(f"""name=orders-file-source
connector.class=org.apache.kafka.connect.file.FileStreamSourceConnector
tasks.max=1
file={src}
topic={T}
""")
(d / "sink.properties").write_text(f"""name=orders-file-sink
connector.class=org.apache.kafka.connect.file.FileStreamSinkConnector
tasks.max=1
file={sink}
topics={T}
""")

env = dict(os.environ, JAVA_TOOL_OPTIONS="", _JAVA_OPTIONS="", KAFKA_HEAP_OPTS="-Xmx256m")
log = open(d / "worker.log", "w")
proc = subprocess.Popen([str(kafka_home() / "bin" / "connect-standalone.sh"), str(worker), str(d / "source.properties"), str(d / "sink.properties")],
                        stdout=log, stderr=subprocess.STDOUT, env=env)
try:
    status = None
    for _ in range(60):
        try:
            with urllib.request.urlopen("http://localhost:8083/connectors?expand=status", timeout=2) as r:
                status = json.loads(r.read())
            if len(status) == 2 and all(v["status"]["connector"]["state"] == "RUNNING" for v in status.values()):
                break
        except Exception:
            pass
        time.sleep(1)
    print("== 1. Connect worker REST API: GET /connectors?expand=status ==")
    for name, v in sorted((status or {}).items()):
        print(f"    {name:20s} {v['status']['type']:6s} connector {v['status']['connector']['state']}, tasks {[t['state'] for t in v['status']['tasks']]}")

    time.sleep(5)
    print("\n== 2. The 5 existing lines were copied file -> topic -> file ==")
    print(f"    sink file has {len(sink.read_text().splitlines()) if sink.exists() else 0} lines")

    with src.open("a") as f:                    # the app keeps writing
        for i in range(6, 9):
            f.write(f"order-{i},Chennai,{100 + i}\n")
    time.sleep(6)
    lines = sink.read_text().splitlines()
    print("\n== 3. Append 3 more lines to the source file: picked up automatically ==")
    print(f"    sink file now has {len(lines)} lines, last: {lines[-1]}")
    delete_groups("lab09")
    c = consumer("lab09")
    c.subscribe([T])
    msgs = consume_all(c, max_idle=2)
    c.close()
    print(f"    topic {T} has {len(msgs)} messages")
    print(f"    source offsets are tracked in {offsets.name} (distributed mode keeps them in a Kafka topic), so a restart")
    print("    continues where it left off instead of re-sending the file.")
finally:
    proc.terminate()
    proc.wait(20)
    log.close()
