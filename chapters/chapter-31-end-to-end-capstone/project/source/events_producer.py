"""Sends one day of FoodRun app clickstream to Kafka topic app.events.

    python source/events_producer.py --day 2026-12-01

Sessions follow the funnel app_open -> view_menu -> add_to_cart -> checkout -> order_placed.
order_placed events carry real order ids from Postgres, so clicks and orders join.
Real-world mess on purpose: ~1% duplicates (a client retry), ~1% events with no
user_id and a few non-JSON messages. Bronze keeps them; silver quarantines them.
"""
from __future__ import annotations

import argparse
import json
import os
import random
import uuid
from datetime import date, datetime, timedelta, timezone

import psycopg
from confluent_kafka import Producer

IST = timezone(timedelta(hours=5, minutes=30))
TOPIC = "app.events"
DSN = os.environ.get("FOODRUN_PG_DSN", "postgresql://foodrun:foodrun@localhost:5433/foodrun")
BOOTSTRAP = os.environ.get("KAFKA_BOOTSTRAP", "localhost:9092")


def day_events(day: date) -> list[str]:
    rnd = random.Random(day.toordinal() * 7)
    base = datetime(day.year, day.month, day.day, tzinfo=IST)
    with psycopg.connect(DSN) as con:
        orders = con.execute("""SELECT order_id, customer_id, placed_at FROM orders
                                WHERE placed_at >= %s AND placed_at < %s ORDER BY order_id""",
                             (base, base + timedelta(days=1))).fetchall()
    msgs: list[dict] = []

    def ev(user, session, name, ts, platform, **extra):
        msgs.append({"event_id": str(uuid.UUID(int=rnd.getrandbits(128))), "user_id": user, "session_id": session,
                     "event_name": name, "event_ts": ts.isoformat(), "platform": platform, **extra})

    def platform():   # one platform per session
        return rnd.choices(["android", "ios", "web"], weights=[55, 30, 15])[0]

    for oid, cid, placed in orders:             # sessions that end in an order
        sid = f"s-{day:%Y%m%d}-{oid}"
        t, pf = placed - timedelta(minutes=rnd.randint(4, 12)), platform()
        for name in ["app_open", "view_menu", "add_to_cart", "checkout"]:
            ev(cid, sid, name, t, pf); t += timedelta(minutes=rnd.randint(1, 3))
        ev(cid, sid, "order_placed", placed, pf, order_id=oid)
    for k in range(len(orders) * 5):              # sessions that drop off
        cid, sid = rnd.randint(1, 600), f"s-{day:%Y%m%d}-x{k}"
        t = base + timedelta(minutes=rnd.randint(8 * 60, 23 * 60))
        depth, pf = rnd.choices([1, 2, 3, 4], weights=[45, 35, 12, 8])[0], platform()
        for name in ["app_open", "view_menu", "add_to_cart", "checkout"][:depth]:
            ev(cid, sid, name, t, pf); t += timedelta(minutes=rnd.randint(1, 3))
    out = [json.dumps(m) for m in msgs]
    out += rnd.sample(out, k=len(out) // 100)                                   # client retries: duplicates
    for m in rnd.sample(msgs, k=len(msgs) // 100):                              # broken client build
        bad = dict(m, event_id=str(uuid.UUID(int=rnd.getrandbits(128))), user_id=None)
        out.append(json.dumps(bad))
    out += ["{not json", "", '{"event_id": 42']                                 # garbage
    rnd.shuffle(out)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--day", required=True, type=date.fromisoformat)
    args = ap.parse_args()
    msgs = day_events(args.day)
    p = Producer({"bootstrap.servers": BOOTSTRAP, "enable.idempotence": True, "acks": "all", "linger.ms": 20})
    for m in msgs:
        try:
            key = str(json.loads(m).get("user_id")).encode()
        except (ValueError, AttributeError):
            key = None
        p.produce(TOPIC, value=m.encode(), key=key)
        p.poll(0)
    left = p.flush(30)
    print(f"{args.day}: sent {len(msgs) - left} messages to {TOPIC}")


if __name__ == "__main__":
    main()
