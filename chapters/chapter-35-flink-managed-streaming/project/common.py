"""Shared data and helpers for Chapter 35 (Flink).

FoodRun order events for one evening: placed -> picked_up -> delivered (or cancelled), with
event time (`ts`, when it happened on the phone) separate from arrival order (when Kafka got it).
Some events arrive a few seconds late, a few arrive minutes late, and some are sent twice.

    python common.py          # writes data/events.jsonl and prints a summary
"""
from __future__ import annotations

import json
import os
import random
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
JARS = ROOT / "jars"
BOOTSTRAP = os.environ.get("KAFKA", "localhost:9092")
PG = dict(host="localhost", port=5433, user="foodrun", password="foodrun", dbname="foodrun")
IST = timezone(timedelta(hours=5, minutes=30))
START = datetime(2026, 12, 4, 13, 30, tzinfo=timezone.utc)      # 19:00 IST
CITIES = ["Bengaluru", "Chennai", "Hyderabad", "Pune"]


def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]


def make_events(minutes: int = 60, seed: int = 35, orders_per_min: int = 6, start_id: int = 70000) -> list[dict]:
    """Events in *arrival* order. Each has event_id, order_id, type, city, amount, customer_id, ts, and
    `delay_s` (how late it arrived). 2% are sent twice; ~1% arrive 3-8 minutes late; ~4% never get delivered."""
    rnd = random.Random(seed)
    evs = []
    oid = start_id
    for m in range(minutes):
        for _ in range(rnd.randint(orders_per_min - 2, orders_per_min + 2)):
            oid += 1
            placed = START + timedelta(minutes=m, seconds=rnd.uniform(0, 60))
            city = rnd.choices(CITIES, weights=[4, 3, 3, 2])[0]
            amount = float(rnd.choice([149, 199, 249, 299, 349, 399, 499, 649]) * rnd.choice([1, 1, 1, 2]))
            cust = rnd.randint(1, 900)
            base = dict(order_id=oid, city=city, amount=amount, customer_id=cust)
            evs.append({**base, "type": "placed", "at": placed})
            r = rnd.random()
            if r < 0.05:
                evs.append({**base, "type": "cancelled", "at": placed + timedelta(minutes=rnd.uniform(1, 5))})
                continue
            pick = placed + timedelta(minutes=rnd.uniform(8, 20))
            evs.append({**base, "type": "picked_up", "at": pick})
            if r < 0.09:                               # stuck: picked up, never delivered (SLA alerts)
                continue
            evs.append({**base, "type": "delivered", "at": pick + timedelta(minutes=rnd.uniform(10, 30))})
    out = []
    for i, e in enumerate(evs):
        e["event_id"] = f"e{i:06d}"
        x = rnd.random()
        delay = rnd.uniform(0, 4) if x < 0.99 else rnd.uniform(180, 480)     # 1% very late
        e["arrive"] = e["at"] + timedelta(seconds=delay)
        e["delay_s"] = round(delay, 1)
        out.append(e)
        if rnd.random() < 0.02:                                              # duplicate send
            out.append({**e, "arrive": e["arrive"] + timedelta(seconds=rnd.uniform(1, 30))})
    out.sort(key=lambda e: e["arrive"])
    horizon = START + timedelta(minutes=minutes + 60)
    return [{"event_id": e["event_id"], "order_id": e["order_id"], "type": e["type"], "city": e["city"],
             "amount": e["amount"], "customer_id": e["customer_id"], "ts": iso(e["at"]), "delay_s": e["delay_s"]}
            for e in out if e["at"] < horizon]


def write_events(evs, path: Path = DATA / "events.jsonl") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(e) for e in evs) + "\n")
    return path


def parse_ts(s: str) -> datetime:
    return datetime.strptime(s, "%Y-%m-%d %H:%M:%S.%f").replace(tzinfo=timezone.utc)


# ---------- Kafka helpers (confluent-kafka) ----------
def recreate_topics(*names, partitions: int = 4):
    from confluent_kafka.admin import AdminClient, NewTopic
    a = AdminClient({"bootstrap.servers": BOOTSTRAP})
    existing = set(a.list_topics(timeout=10).topics)
    drop = [n for n in names if n in existing]
    if drop:
        for f in a.delete_topics(drop).values():
            try:
                f.result()
            except Exception:  # noqa: BLE001
                pass
        for _ in range(50):
            if not set(drop) & set(a.list_topics(timeout=10).topics):
                break
            time.sleep(0.2)
    for _ in range(30):
        fs = a.create_topics([NewTopic(n, partitions, 1) for n in names if n not in a.list_topics(timeout=10).topics])
        try:
            for f in fs.values():
                f.result()
            break
        except Exception:  # noqa: BLE001  (topic still being deleted)
            time.sleep(0.5)


def produce(topic: str, records, key=lambda r: str(r["order_id"])) -> int:
    from confluent_kafka import Producer
    p = Producer({"bootstrap.servers": BOOTSTRAP, "acks": "all", "linger.ms": 5, "enable.idempotence": True})
    n = 0
    for r in records:
        p.produce(topic, key=key(r).encode(), value=json.dumps(r).encode())
        n += 1
        if n % 500 == 0:
            p.poll(0)
    p.flush(30)
    return n


def consume_all(topic: str, committed_only: bool = True, timeout_ms: int = 4000) -> list[dict]:
    """Read a whole topic from the beginning. committed_only=True uses isolation.level=read_committed,
    the setting downstream consumers need to benefit from Flink's exactly-once Kafka sink."""
    from confluent_kafka import Consumer
    c = Consumer({"bootstrap.servers": BOOTSTRAP, "group.id": f"reader-{time.time_ns()}", "auto.offset.reset": "earliest",
                  "enable.auto.commit": False,
                  "isolation.level": "read_committed" if committed_only else "read_uncommitted"})
    c.subscribe([topic])
    out, idle = [], 0.0
    while idle < timeout_ms / 1000:
        m = c.poll(0.5)
        if m is None:
            idle += 0.5
            continue
        if m.error():
            continue
        idle = 0.0
        if m.value():
            out.append(json.loads(m.value()))
    c.close()
    return out


# ---------- PyFlink helpers ----------
def table_env(streaming: bool = True, parallelism: int = 2, jars=("kafka",)):
    """A local (embedded mini-cluster) TableEnvironment with connector jars on the classpath."""
    from pyflink.table import EnvironmentSettings, TableEnvironment
    s = EnvironmentSettings.in_streaming_mode() if streaming else EnvironmentSettings.in_batch_mode()
    t = TableEnvironment.create(s)
    conf = t.get_config()
    conf.set("parallelism.default", str(parallelism))
    conf.set("table.local-time-zone", "UTC")
    if jars:
        files = [p for j in jars for p in JARS.glob(f"*{j}*.jar")]
        conf.set("pipeline.jars", ";".join(f"file://{p}" for p in files))
    return t


def stream_env(parallelism: int = 2, jars=()):
    from pyflink.datastream import StreamExecutionEnvironment
    env = StreamExecutionEnvironment.get_execution_environment()
    env.set_parallelism(parallelism)
    if jars:
        env.add_jars(*[f"file://{p}" for j in jars for p in JARS.glob(f"*{j}*.jar")])
    return env


def rows(result, limit: int | None = None) -> list:
    with result.collect() as it:
        out = []
        for r in it:
            out.append(r)
            if limit and len(out) >= limit:
                break
    return out


if __name__ == "__main__":
    evs = make_events()
    p = write_events(evs)
    orders = {e["order_id"] for e in evs}
    late = [e for e in evs if e["delay_s"] > 60]
    dups = len(evs) - len({e["event_id"] for e in evs})
    print(f"wrote {len(evs)} events for {len(orders)} orders to {p.relative_to(ROOT)}; "
          f"{dups} duplicates, {len(late)} arrive more than a minute late")
