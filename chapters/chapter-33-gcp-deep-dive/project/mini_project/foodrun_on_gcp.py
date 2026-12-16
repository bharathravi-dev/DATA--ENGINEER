"""Mini project: FoodRun order events on GCP, end to end on local emulators.

  app ──publish──► Pub/Sub topic "order-events"
                     │ subscription "lake-writer" (at-least-once)
                     ▼
  consumer: validate ─ bad ─► Pub/Sub "order-events-dlq"
                     │ good
                     ▼
  Cloud Storage  gs://foodrun-lake/order_events/dt=YYYY-MM-DD/batch-<n>.jsonl
                     │ load job (all files)
                     ▼
  "BigQuery" (DuckDB via sqlglot, BigQuery SQL):
     raw.order_events  ─QUALIFY+MERGE─►  core.orders  ──►  mart.daily_city

Day 1: new orders, 2% duplicate publishes, 2 poison messages.
Day 2: new orders, refunds of 5 day-1 orders (late changes), and a consumer crash
that makes Pub/Sub redeliver a batch it already wrote.
Checks after each day: mart reconciles with what the app sent; rerunning the build
changes nothing; the DLQ holds exactly the poison messages.
"""
from __future__ import annotations

import json
import random
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import duckdb  # noqa: E402
from google.cloud import pubsub_v1, storage  # noqa: E402

from common import PROJECT, bq, bq_df, make_data, order_total  # noqa: E402

RUN = uuid.uuid4().hex[:6]
BUCKET = f"foodrun-lake-{RUN}"
REQUIRED = {"event_id", "event_type", "order_id", "event_ts"}

BUILD = [
    """CREATE SCHEMA IF NOT EXISTS core""",
    """CREATE SCHEMA IF NOT EXISTS mart""",
    """CREATE TABLE IF NOT EXISTS core.orders (order_id INT64, city STRING, status STRING, total NUMERIC,
         placed_at TIMESTAMP, order_date DATE, updated_at TIMESTAMP)""",
    # 1) one row per event_id (dedupe redeliveries and duplicate publishes), 2) latest event per order
    """MERGE core.orders AS t
       USING (
         WITH events AS (
           SELECT * FROM raw.order_events WHERE TRUE
           QUALIFY ROW_NUMBER() OVER (PARTITION BY event_id ORDER BY loaded_at) = 1),
         placed AS (SELECT order_id, city, total, event_ts AS placed_at FROM events WHERE event_type = 'placed'),
         latest AS (
           SELECT order_id, status, event_ts FROM events WHERE TRUE
           QUALIFY ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY event_ts DESC) = 1)
         SELECT l.order_id, p.city, l.status, p.total, p.placed_at,
                DATE(p.placed_at, 'Asia/Kolkata') AS order_date, l.event_ts AS updated_at
         FROM latest AS l JOIN placed AS p USING (order_id)) AS s
       ON t.order_id = s.order_id
       WHEN MATCHED AND s.updated_at > t.updated_at THEN
         UPDATE SET status = s.status, updated_at = s.updated_at
       WHEN NOT MATCHED THEN
         INSERT (order_id, city, status, total, placed_at, order_date, updated_at)
         VALUES (s.order_id, s.city, s.status, s.total, s.placed_at, s.order_date, s.updated_at)""",
    """CREATE OR REPLACE TABLE mart.daily_city AS
       SELECT order_date, city, COUNT(*) AS orders,
              CAST(COUNTIF(status = 'delivered') AS INT64) AS delivered,
              ROUND(SUM(IF(status = 'delivered', total, 0)), 2) AS net_revenue
       FROM core.orders GROUP BY order_date, city""",
]


def events_for_day(day: int, orders: list[dict], rnd: random.Random, refund_ids: list[int]) -> list[dict]:
    evs = []
    for o in orders:
        placed = datetime.fromisoformat(o["placed_at"])
        evs.append({"event_id": str(uuid.UUID(int=rnd.getrandbits(128))), "event_type": "placed",
                    "order_id": o["order_id"], "city": o["city"], "total": order_total(o),
                    "status": "placed", "event_ts": placed.isoformat()})
        final = o["status"]
        evs.append({"event_id": str(uuid.UUID(int=rnd.getrandbits(128))), "event_type": "status",
                    "order_id": o["order_id"], "status": final,
                    "event_ts": (placed + timedelta(minutes=rnd.randint(25, 50))).isoformat()})
    for oid in refund_ids:   # refunds of the previous day's orders, a day later
        evs.append({"event_id": str(uuid.UUID(int=rnd.getrandbits(128))), "event_type": "status",
                    "order_id": oid, "status": "refunded",
                    "event_ts": datetime(2026, 12, day, 10, 0, tzinfo=timezone.utc).isoformat()})
    return evs


class Lake:
    def __init__(self):
        self.pub = pubsub_v1.PublisherClient()
        self.sub = pubsub_v1.SubscriberClient()
        self.topic = self.pub.topic_path(PROJECT, f"order-events-{RUN}")
        self.dlq = self.pub.topic_path(PROJECT, f"order-events-dlq-{RUN}")
        self.s_lake = self.sub.subscription_path(PROJECT, f"lake-writer-{RUN}")
        self.s_dlq = self.sub.subscription_path(PROJECT, f"dlq-inspect-{RUN}")
        for t in (self.topic, self.dlq):
            self.pub.create_topic(name=t)
        self.sub.create_subscription(request={"name": self.s_lake, "topic": self.topic, "ack_deadline_seconds": 30})
        self.sub.create_subscription(request={"name": self.s_dlq, "topic": self.dlq})
        self.gcs = storage.Client(project=PROJECT)
        self.bucket = self.gcs.create_bucket(BUCKET, location="asia-south1")
        self.batch_no = 0
        self.seen: set[str] = set()      # Pub/Sub message ids, only to report redeliveries

    def publish(self, payloads: list[bytes]) -> None:
        for f in [self.pub.publish(self.topic, p) for p in payloads]:
            f.result()

    def consume(self, day: str, crash_after_write: bool = False) -> dict:
        """Pull, validate, write good messages to GCS in batches, send bad ones to the DLQ, then ack.
        crash_after_write: the first batch is written but never acked, so Pub/Sub redelivers it."""
        stats = {"written": 0, "dead": 0, "batches": 0, "redelivered": 0}
        crashed = False
        while True:
            r = self.sub.pull(subscription=self.s_lake, max_messages=100, timeout=5)
            if not r.received_messages:
                break
            good, acks = [], []
            for m in r.received_messages:
                try:
                    e = json.loads(m.message.data)
                    if not REQUIRED <= e.keys():
                        raise ValueError("missing fields")
                    good.append(e)
                except ValueError:
                    self.pub.publish(self.dlq, m.message.data, reason="invalid").result()
                    stats["dead"] += 1
                acks.append(m.ack_id)
                if m.message.message_id in self.seen:
                    stats["redelivered"] += 1
                self.seen.add(m.message.message_id)
            self.batch_no += 1
            blob = self.bucket.blob(f"order_events/dt={day}/batch-{self.batch_no:04d}.jsonl")
            blob.upload_from_string("".join(json.dumps(e) + "\n" for e in good))
            stats["written"] += len(good)
            stats["batches"] += 1
            if crash_after_write and not crashed:
                crashed = True              # wrote the file, died before ack -> redelivery after the deadline
                self.sub.modify_ack_deadline(subscription=self.s_lake, ack_ids=acks, ack_deadline_seconds=0)
                continue
            self.sub.acknowledge(subscription=self.s_lake, ack_ids=acks)
        return stats

    def load(self, con) -> int:
        """Load job: every file in the lake into raw.order_events (BigQuery would use a load job or
        an external/BigLake table over gs://foodrun-lake/order_events/*)."""
        rows = []
        for b in self.gcs.list_blobs(BUCKET, prefix="order_events/"):
            for line in b.download_as_text().splitlines():
                e = json.loads(line)
                rows.append((e["event_id"], e["event_type"], e["order_id"], e.get("city"), e.get("total"),
                             e["status"], e["event_ts"], b.name))
        con.execute("CREATE SCHEMA IF NOT EXISTS raw")
        con.execute("""CREATE OR REPLACE TABLE raw.order_events (event_id VARCHAR, event_type VARCHAR, order_id BIGINT,
                       city VARCHAR, total DECIMAL(12,2), status VARCHAR, event_ts TIMESTAMPTZ, source_file VARCHAR,
                       loaded_at TIMESTAMPTZ DEFAULT now())""")
        con.executemany("INSERT INTO raw.order_events (event_id, event_type, order_id, city, total, status, event_ts,"
                        " source_file) VALUES (?, ?, ?, ?, ?, ?, ?, ?)", rows)
        return len(rows)

    def dlq_messages(self) -> list[str]:
        out = []
        while True:
            r = self.sub.pull(subscription=self.s_dlq, max_messages=100, timeout=5)
            if not r.received_messages:
                return out
            out += [m.message.data.decode()[:40] for m in r.received_messages]
            self.sub.acknowledge(subscription=self.s_dlq, ack_ids=[m.ack_id for m in r.received_messages])

    def cleanup(self):
        for s in (self.s_lake, self.s_dlq):
            self.sub.delete_subscription(subscription=s)
        for t in (self.topic, self.dlq):
            self.pub.delete_topic(topic=t)


def build(con) -> None:
    for sql in BUILD:
        bq(con, sql)


def expected(orders: list[dict], refunded: set[int]) -> dict:
    exp = {}
    for o in orders:
        status = "refunded" if o["order_id"] in refunded else o["status"]
        d = datetime.fromisoformat(o["placed_at"]).astimezone(timezone(timedelta(hours=5, minutes=30))).date()
        k = (str(d), o["city"])
        n, rev = exp.get(k, (0, 0.0))
        exp[k] = (n + 1, rev + (order_total(o) if status == "delivered" else 0))
    return exp


def check(con, orders, refunded, label) -> bool:
    mart = bq_df(con, "SELECT CAST(order_date AS STRING) AS d, city, orders, net_revenue FROM mart.daily_city")
    got = {(r.d, r.city): (int(r.orders), float(r.net_revenue)) for r in mart.itertuples()}
    exp = expected(orders, refunded)
    ok = got.keys() == exp.keys() and all(got[k][0] == exp[k][0] and abs(got[k][1] - exp[k][1]) < 0.01 for k in exp)
    print(f"   check {label}: mart has {sum(v[0] for v in got.values())} orders, ₹{sum(v[1] for v in got.values()):,.2f} "
          f"delivered revenue; matches what the app sent: {ok}")
    return ok


def main() -> dict:
    rnd = random.Random(31)
    all_orders = make_data(days=2)
    day1 = [o for o in all_orders if o["placed_at"][:10] == "2026-12-01"]
    day2 = [o for o in all_orders if o["placed_at"][:10] == "2026-12-02"]
    con = duckdb.connect()
    con.execute("SET TimeZone = 'UTC'")
    lake = Lake()
    results = {}

    print("== Day 1 (2026-12-01)")
    evs = events_for_day(1, day1, rnd, [])
    payloads = [json.dumps(e).encode() for e in evs]
    dups = rnd.sample(payloads, len(payloads) // 50)           # publisher retries -> duplicate publishes
    payloads += dups + [b'{"event_id": "x1", "order_id": ', b'{"hello": "no order here"}']
    rnd.shuffle(payloads)
    lake.publish(payloads)
    print(f"   published {len(payloads)} messages ({len(evs)} events, {len(dups)} duplicates, 2 poison)")
    st = lake.consume("2026-12-01")
    print(f"   consumer: {st['written']} events written in {st['batches']} files, {st['dead']} to DLQ")
    n = lake.load(con)
    build(con)
    print(f"   load job: {n} raw rows; built core.orders and mart.daily_city")
    results["day1"] = check(con, day1, set(), "day 1")
    before = bq(con, "SELECT COUNT(*), SUM(net_revenue) FROM mart.daily_city")[0]
    build(con)
    results["rerun"] = bq(con, "SELECT COUNT(*), SUM(net_revenue) FROM mart.daily_city")[0] == before
    print(f"   rebuild without new data changes nothing: {results['rerun']}")

    print("\n== Day 2 (2026-12-02)")
    delivered1 = [o["order_id"] for o in day1 if o["status"] == "delivered"]
    refund_ids = rnd.sample(delivered1, 5)
    evs = events_for_day(2, day2, rnd, refund_ids)
    lake.publish([json.dumps(e).encode() for e in evs])
    print(f"   published {len(evs)} events, including refunds of 5 day-1 orders")
    st = lake.consume("2026-12-02", crash_after_write=True)
    print(f"   consumer crashed once after writing a file: {st['redelivered']} messages redelivered, "
          f"{st['written']} events written in {st['batches']} files")
    n = lake.load(con)
    raw_dups = bq(con, "SELECT COUNT(*) - COUNT(DISTINCT event_id) FROM raw.order_events")[0][0]
    build(con)
    print(f"   load job: {n} raw rows ({raw_dups} duplicate event_ids, removed by QUALIFY on event_id)")
    results["day2"] = check(con, day1 + day2, set(refund_ids), "days 1-2")
    ids = ",".join(map(str, refund_ids))
    late = bq(con, f"SELECT COUNT(*) FROM core.orders WHERE status = 'refunded' AND order_id IN ({ids})")[0][0]
    print(f"   late refunds applied to day-1 rows by MERGE: {late} of 5")
    results["late"] = late == 5

    dead = lake.dlq_messages()
    print(f"\n   DLQ holds {len(dead)} messages: {dead}")
    results["dlq"] = len(dead) == 2
    print("\n" + bq_df(con, "SELECT * FROM mart.daily_city ORDER BY order_date, city").to_string(index=False))
    lake.cleanup()
    print(f"\nall checks pass: {all(results.values())}")
    return results


if __name__ == "__main__":
    main()
