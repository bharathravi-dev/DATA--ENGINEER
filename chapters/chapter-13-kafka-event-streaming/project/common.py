"""Shared helpers for Chapter 13. Needs the local cluster: ./kafka/start_cluster.sh"""
import os
import re
import subprocess
import time
from pathlib import Path

from confluent_kafka import Consumer, Producer, TopicPartition
from confluent_kafka.admin import AdminClient, NewTopic

HERE = Path(__file__).resolve().parent
WORK = HERE / "work"
BOOTSTRAP = os.environ.get("BOOTSTRAP", "localhost:9092,localhost:9093,localhost:9094")
DATA = WORK / "kafka-data"


def kafka_home():
    env = os.environ.get("KAFKA_HOME")
    if env:
        return Path(env)
    found = sorted(WORK.glob("kafka_2.13-*"))
    if not found:
        raise SystemExit("Kafka not found: run ./kafka/start_cluster.sh first")
    return found[-1]


def cli(tool, *args, check=True):
    """Run a Kafka CLI tool (bin/<tool>.sh) and return its stdout lines, without JVM noise."""
    env = dict(os.environ, JAVA_TOOL_OPTIONS="", _JAVA_OPTIONS="", KAFKA_HEAP_OPTS="-Xmx256m")
    out = subprocess.run([str(kafka_home() / "bin" / f"{tool}.sh"), *args], capture_output=True, text=True, env=env)
    if check and out.returncode != 0:
        raise RuntimeError(out.stderr[-2000:])
    return [l for l in out.stdout.splitlines() if l.strip() and not l.startswith("Picked up")]


def admin():
    return AdminClient({"bootstrap.servers": BOOTSTRAP})


QUIET = {"log_level": 2}   # librdkafka logs only critical problems; errors still reach callbacks


def producer(**conf):
    return Producer({"bootstrap.servers": BOOTSTRAP, **QUIET, **conf})


def consumer(group, **conf):
    base = {"bootstrap.servers": BOOTSTRAP, "group.id": group, "auto.offset.reset": "earliest", "enable.auto.commit": False, **QUIET}
    return Consumer({**base, **conf})


def recreate_topic(name, partitions=3, rf=3, config=None):
    a = admin()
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
        except Exception as e:  # deletion still in progress
            if "already exists" not in str(e) and "marked for deletion" not in str(e):
                raise
            time.sleep(0.5)
    for _ in range(50):         # wait until every partition has a leader
        md = a.list_topics(name, timeout=10).topics[name]
        if md.partitions and all(p.leader >= 0 for p in md.partitions.values()):
            return
        time.sleep(0.2)


def describe(name):
    """[(partition, leader, replicas, isr)] from cluster metadata."""
    md = admin().list_topics(name, timeout=10).topics[name]
    return [(p.id, p.leader, list(p.replicas), sorted(p.isrs)) for p in sorted(md.partitions.values(), key=lambda p: p.id)]


def watermarks(topic, partitions):
    c = consumer("wm-probe")
    out = {p: c.get_watermark_offsets(TopicPartition(topic, p), timeout=10) for p in range(partitions)}
    c.close()
    return out


def consume_all(c, max_idle=3.0, max_msgs=10_000, first_timeout=20.0):
    """Poll until no message arrives for max_idle seconds (waiting up to first_timeout for the first one,
    because joining a consumer group takes a few seconds)."""
    msgs, start = [], time.time()
    last = None
    while len(msgs) < max_msgs:
        idle_limit = first_timeout if last is None else max_idle
        if time.time() - (last or start) > idle_limit:
            break
        m = c.poll(0.5)
        if m is None:
            continue
        if m.error():
            continue
        msgs.append(m)
        last = time.time()
    return msgs


def deliver_report(results):
    """Delivery callback: appends (err, partition, offset, key, value). Callbacks arrive per batch, not in produce order."""
    def cb(err, msg):
        results.append((err, msg.partition(), msg.offset(), msg.key(), msg.value()))
    return cb


def node_pid(node):
    f = DATA / f"node{node}.pid"
    return int(f.read_text()) if f.exists() else None


def stop_node(node):
    pid = node_pid(node)
    if pid:
        os.kill(pid, 15)
        for _ in range(60):
            try:
                os.kill(pid, 0)
                time.sleep(0.5)
            except OSError:
                break
        (DATA / f"node{node}.pid").unlink(missing_ok=True)


def start_cluster():
    env = dict(os.environ, JAVA_TOOL_OPTIONS="", _JAVA_OPTIONS="")
    out = subprocess.run([str(HERE / "kafka" / "start_cluster.sh")], capture_output=True, text=True, env=env)
    return out.stdout.strip().splitlines()[-1] if out.stdout else out.stderr[-500:]


def short(s, n=70):
    s = re.sub(r"\s+", " ", str(s))
    return s if len(s) <= n else s[: n - 3] + "..."


def delete_groups(*groups):
    """Delete consumer groups (and their committed offsets) so a lab starts from scratch. Missing groups are ignored."""
    a = admin()
    for g, f in a.delete_consumer_groups(list(groups), request_timeout=10).items():
        try:
            f.result()
        except Exception:
            pass
