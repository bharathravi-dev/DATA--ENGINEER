"""Chapter 13 mini project: FoodRun order events through Kafka into a live revenue table, exactly-once in effect.

  app (producer, idempotent, key=order_id) ──► foodrun.order-events (6 partitions, RF 3)
        ──► consumer group "foodrun-revenue" (3 workers, one crashes mid-run and is replaced)
              each batch, in ONE SQLite transaction: apply events to `orders` + save Kafka offsets
              invalid events ──► foodrun.order-events.dlq (with the reason in a header)
  => delivered revenue per city equals the ground truth, even with the crash, re-delivery and bad events.

Why offsets live in the database: the result and "how far I've read" commit together, so a crash can never
leave one without the other. Kafka's own transactions (lab 06) only cover Kafka -> Kafka.
"""
import json
import random
import sqlite3
import sys
import threading
import time
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

TOPIC, DLQ, GROUP = "foodrun.order-events", "foodrun.order-events.dlq", "foodrun-revenue"
CITIES = ["Bengaluru", "Chennai", "Hyderabad", "Mumbai", "Pune"]
NEXT = {None: {"CREATED"}, "CREATED": {"ACCEPTED", "CANCELLED"}, "ACCEPTED": {"DELIVERED", "CANCELLED"},
        "DELIVERED": set(), "CANCELLED": set()}


# ------------------------------------------------------------------ events
def generate_events(n_orders=3000, seed=42, bad_every=500):
    """Per-order sequences CREATED -> ACCEPTED -> DELIVERED|CANCELLED, interleaved across orders (each order's events
    stay in order). Every `bad_every`-th slot also emits a broken event (bad JSON or impossible transition)."""
    rng = random.Random(seed)
    seqs = []
    for oid in range(1, n_orders + 1):
        city, amount = rng.choice(CITIES), round(rng.uniform(120, 1500), 2)
        end = "CANCELLED" if rng.random() < 0.1 else "DELIVERED"
        steps = ["CREATED", "ACCEPTED", end] if not (end == "CANCELLED" and rng.random() < 0.5) else ["CREATED", "CANCELLED"]
        seqs.append([{"order_id": oid, "seq": i + 1, "status": s, "city": city, "amount": amount} for i, s in enumerate(steps)])
    events, cursors = [], [0] * len(seqs)
    live = list(range(len(seqs)))
    while live:
        k = rng.choice(live)
        events.append(json.dumps(seqs[k][cursors[k]]))
        cursors[k] += 1
        if cursors[k] == len(seqs[k]):
            live.remove(k)
        if bad_every and len(events) % bad_every == 0:
            events.append("{not json" if (len(events) // bad_every) % 2 else json.dumps({"order_id": 10**9, "seq": 1, "status": "DELIVERED", "city": "Pune", "amount": 1.0}))
    truth = defaultdict(float)
    for s in seqs:
        if s[-1]["status"] == "DELIVERED":
            truth[s[-1]["city"]] += s[-1]["amount"]
    return events, {c: round(v, 2) for c, v in truth.items()}


def key_of(raw):
    try:
        return str(json.loads(raw)["order_id"])
    except Exception:
        return "unparseable"


# ------------------------------------------------------------------ state store
def init_db(path):
    con = sqlite3.connect(path, timeout=30)
    con.execute("PRAGMA journal_mode=WAL")
    con.executescript("""
        CREATE TABLE IF NOT EXISTS orders (order_id INTEGER PRIMARY KEY, status TEXT, city TEXT, amount REAL, seq INTEGER);
        CREATE TABLE IF NOT EXISTS kafka_offsets (topic TEXT, partition INTEGER, next_offset INTEGER, PRIMARY KEY (topic, partition));
    """)
    con.commit()
    return con


def apply_event(con, ev):
    """Apply one event. Returns 'applied', 'duplicate' (already seen: seq <= stored) or raises ValueError (invalid)."""
    for f in ("order_id", "seq", "status", "city", "amount"):
        if f not in ev:
            raise ValueError(f"missing field {f}")
    row = con.execute("SELECT status, seq FROM orders WHERE order_id = ?", (ev["order_id"],)).fetchone()
    cur_status, cur_seq = (row if row else (None, 0))
    if ev["seq"] <= cur_seq:
        return "duplicate"                                   # re-delivered after a crash: ignore, don't double count
    if ev["status"] not in NEXT.get(cur_status, set()):
        raise ValueError(f"invalid transition {cur_status} -> {ev['status']}")
    con.execute("INSERT INTO orders VALUES (?,?,?,?,?) ON CONFLICT(order_id) DO UPDATE SET status=excluded.status, seq=excluded.seq",
                (ev["order_id"], ev["status"], ev["city"], ev["amount"], ev["seq"]))
    return "applied"


def city_revenue(con):
    return {c: round(v, 2) for c, v in con.execute(
        "SELECT city, sum(amount) FROM orders WHERE status = 'DELIVERED' GROUP BY city ORDER BY city")}


# ------------------------------------------------------------------ worker
class Worker(threading.Thread):
    def __init__(self, name, db_path, stats, crash_after=None, idle_stop=6.0, batch_size=50):
        super().__init__(name=name)
        self.db_path, self.stats, self.crash_after, self.idle_stop, self.batch_size = db_path, stats, crash_after, idle_stop, batch_size

    def run(self):
        from confluent_kafka import TopicPartition
        from common import consumer, producer
        con = init_db(self.db_path)
        dlq = producer(**{"enable.idempotence": True})

        def on_assign(c, parts):
            # Resume from the offsets stored WITH the results, not from Kafka's committed offsets.
            stored = dict(((t, p), o) for t, p, o in con.execute("SELECT topic, partition, next_offset FROM kafka_offsets"))
            for tp in parts:
                tp.offset = stored.get((tp.topic, tp.partition), -2)    # -2 = beginning if nothing stored yet
            c.assign(parts)
            self.stats["assignments"].append((self.name, sorted(tp.partition for tp in parts)))

        c = consumer(GROUP, **{"client.id": self.name})
        c.subscribe([TOPIC], on_assign=on_assign)
        done, last_msg = 0, time.time()
        while time.time() - last_msg < self.idle_stop:
            msgs = c.consume(self.batch_size, timeout=0.5)
            msgs = [m for m in msgs if not m.error()]
            if not msgs:
                continue
            last_msg = time.time()
            if self.crash_after is not None and done + len(msgs) > self.crash_after:
                # crash in the middle of a batch: apply part of it, then die WITHOUT committing
                for m in msgs[: self.crash_after - done]:
                    try:
                        apply_event(con, json.loads(m.value()))
                    except Exception:
                        pass
                con.rollback()
                self.stats["crashed"].append((self.name, done))
                c.close()           # in a real crash the group notices via session timeout; close() is the fast version
                return
            with con:                                            # ONE transaction: results + offsets
                for m in msgs:
                    try:
                        r = apply_event(con, json.loads(m.value()))
                        self.stats[r] += 1
                    except (ValueError, json.JSONDecodeError) as e:
                        dlq.produce(DLQ, key=m.key(), value=m.value(), headers={"error": str(e)[:200], "source_offset": f"{m.partition()}:{m.offset()}"})
                        self.stats["dlq"] += 1
                    con.execute("INSERT INTO kafka_offsets VALUES (?,?,?) ON CONFLICT(topic, partition) DO UPDATE SET next_offset=excluded.next_offset",
                                (m.topic(), m.partition(), m.offset() + 1))
            done += len(msgs)
            self.stats[f"processed:{self.name}"] += len(msgs)
            time.sleep(0.02)                                     # pretend work, so the three workers share the load
        dlq.flush()
        c.close()


def run_demo(n_orders=3000, db_path=None):
    import shutil
    from collections import Counter
    from common import WORK, consumer, consume_all, delete_groups, producer, recreate_topic, watermarks

    db_path = db_path or WORK / "mini" / "revenue.db"
    shutil.rmtree(Path(db_path).parent, ignore_errors=True)
    Path(db_path).parent.mkdir(parents=True)
    recreate_topic(TOPIC, partitions=6, rf=3, config={"min.insync.replicas": "2"})
    recreate_topic(DLQ, partitions=1, rf=3)
    delete_groups(GROUP, "dlq-reader")

    events, truth = generate_events(n_orders)
    p = producer(**{"enable.idempotence": True, "partitioner": "murmur2_random", "linger.ms": 20})
    t0 = time.time()
    for raw in events:
        p.produce(TOPIC, key=key_of(raw), value=raw)
        p.poll(0)
    p.flush()
    print(f"== 1. Produced {len(events)} events ({n_orders} orders + bad events) in {time.time() - t0:.2f}s, keyed by order_id ==")
    print(f"    per partition: {[hi - lo for lo, hi in watermarks(TOPIC, 6).values()]}")

    stats = Counter()
    stats["assignments"], stats["crashed"] = [], []
    workers = [Worker("worker-1", db_path, stats), Worker("worker-2", db_path, stats, crash_after=700), Worker("worker-3", db_path, stats)]
    for w in workers:
        w.start()
    workers[1].join()
    time.sleep(1)
    replacement = Worker("worker-2b", db_path, stats)          # a new pod replaces the crashed one
    replacement.start()
    for w in workers + [replacement]:
        w.join()

    print("\n== 2. Consumer group run ==")
    for name, parts in stats["assignments"]:
        print(f"    assignment {name}: partitions {parts}")
    print(f"    crashed: {stats['crashed']}  (died mid-batch; that batch and its offsets were rolled back)")
    print(f"    processed per worker: { {k.split(':')[1]: v for k, v in stats.items() if isinstance(k, str) and k.startswith('processed:')} }")
    print(f"    applied {stats['applied']}, duplicates ignored {stats['duplicate']}, sent to DLQ {stats['dlq']}")

    con = init_db(db_path)
    got = city_revenue(con)
    print("\n== 3. Result vs ground truth (delivered revenue per city) ==")
    for city in sorted(truth):
        print(f"    {city:10s} lake {got.get(city, 0):12.2f}  truth {truth[city]:12.2f}  {'OK' if abs(got.get(city, 0) - truth[city]) < 0.01 else 'MISMATCH'}")
    print(f"    all match: {all(abs(got.get(c, 0) - truth[c]) < 0.01 for c in truth)} | orders in table {con.execute('SELECT count(*) FROM orders').fetchone()[0]} of {n_orders}")

    c = consumer("dlq-reader")
    c.subscribe([DLQ])
    dl = consume_all(c, max_idle=2)
    c.close()
    print(f"\n== 4. Dead-letter queue: {len(dl)} events ==")
    for m in dl[:4]:
        h = dict((k, v.decode()) for k, v in (m.headers() or []))
        print(f"    {m.value()[:40]!r:44s} error={h.get('error')} from={h.get('source_offset')}")
    return got, truth


if __name__ == "__main__":
    run_demo()
