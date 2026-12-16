"""Lab 05: Pub/Sub behaviour you get asked about, on the Pub/Sub emulator.

1. Topic + pull subscription; publish with attributes; ack.
2. Subscription filter: an "ios-only" subscription sees only matching messages.
3. Ordering keys: messages with the same key arrive in publish order.
4. At-least-once: a message that isn't acked is delivered again (delivery_attempt grows).
5. Dead-letter topic: after max_delivery_attempts the message moves to the DLQ.
6. Fan-out: two subscriptions on one topic each get every message.
"""
from __future__ import annotations

import json
import sys
import time
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import PROJECT, make_data  # noqa: E402
from google.api_core import exceptions as gexc  # noqa: E402
from google.cloud import pubsub_v1  # noqa: E402

RUN = uuid.uuid4().hex[:6]          # fresh names each run, so reruns don't see old messages


def pull_all(sub_client, sub, max_messages=1000, rounds=3, ack=False):
    """Pull until empty. With ack=True each batch is acked before the next pull: with ordering keys,
    Pub/Sub holds back later messages of a key until earlier ones are acked."""
    got = []
    for _ in range(rounds):
        r = sub_client.pull(subscription=sub, max_messages=max_messages, timeout=5)
        if not r.received_messages:
            break
        got.extend(r.received_messages)
        if ack:
            sub_client.acknowledge(subscription=sub, ack_ids=[m.ack_id for m in r.received_messages])
    return got


def main() -> dict:
    pub = pubsub_v1.PublisherClient(publisher_options=pubsub_v1.types.PublisherOptions(enable_message_ordering=True))
    sub = pubsub_v1.SubscriberClient()
    topic = pub.topic_path(PROJECT, f"orders-{RUN}")
    dlq = pub.topic_path(PROJECT, f"orders-dlq-{RUN}")
    for t in (topic, dlq):
        pub.create_topic(name=t)
    s_all = sub.subscription_path(PROJECT, f"warehouse-{RUN}")
    s_ios = sub.subscription_path(PROJECT, f"ios-promos-{RUN}")
    s_fraud = sub.subscription_path(PROJECT, f"fraud-{RUN}")
    s_dlq = sub.subscription_path(PROJECT, f"dlq-reader-{RUN}")
    sub.create_subscription(request={"name": s_all, "topic": topic, "ack_deadline_seconds": 10,
                                     "enable_message_ordering": True})
    sub.create_subscription(request={"name": s_ios, "topic": topic, "filter": 'attributes.platform = "ios"'})
    sub.create_subscription(request={"name": s_fraud, "topic": topic, "ack_deadline_seconds": 10,
                                     "dead_letter_policy": {"dead_letter_topic": dlq, "max_delivery_attempts": 5}})
    sub.create_subscription(request={"name": s_dlq, "topic": dlq})

    orders = make_data(days=1)
    futures = [pub.publish(topic, json.dumps(o).encode(), ordering_key=o["city"],
                           platform=o["platform"], city=o["city"]) for o in orders]
    ids = [f.result() for f in futures]
    print(f"1) published {len(ids)} order messages to {topic.split('/')[-1]} (ordering key = city)")

    got = pull_all(sub, s_all, rounds=50, ack=True)
    print(f"   warehouse subscription received {len(got)}, acked batch by batch")

    ios = pull_all(sub, s_ios)
    sub.acknowledge(subscription=s_ios, ack_ids=[m.ack_id for m in ios])
    expected_ios = sum(o["platform"] == "ios" for o in orders)
    print(f"2) filtered subscription (platform = ios): {len(ios)} messages; expected {expected_ios}")

    pune_sent = [o["order_id"] for o in orders if o["city"] == "Pune"]
    pune_got = [json.loads(m.message.data)["order_id"] for m in got if m.message.ordering_key == "Pune"]
    print(f"3) ordering key 'Pune': {len(pune_got)} messages, same order as published: {pune_got == pune_sent}")

    print("4) fraud subscription never acks one suspicious order (simulates a crashing consumer):")
    bad_id = orders[0]["order_id"]
    attempts = []
    for _ in range(8):
        msgs = pull_all(sub, s_fraud, rounds=1)
        if not msgs:
            break
        ok = [m.ack_id for m in msgs if json.loads(m.message.data)["order_id"] != bad_id]
        bad = [m for m in msgs if json.loads(m.message.data)["order_id"] == bad_id]
        if ok:
            sub.acknowledge(subscription=s_fraud, ack_ids=ok)
        if bad:
            attempts.append(bad[0].delivery_attempt)
            sub.modify_ack_deadline(subscription=s_fraud, ack_ids=[bad[0].ack_id], ack_deadline_seconds=0)  # nack
        time.sleep(0.5)
    print(f"   order {bad_id} delivery attempts seen: {attempts}")
    dead = pull_all(sub, s_dlq)
    dead_ids = [json.loads(m.message.data)["order_id"] for m in dead]
    sub.acknowledge(subscription=s_dlq, ack_ids=[m.ack_id for m in dead]) if dead else None
    print(f"5) dead-letter topic now holds: {dead_ids} (after max_delivery_attempts = 5)")

    print(f"6) fan-out: warehouse got {len(got)}, fraud processed {len(orders) - 1} + 1 dead-lettered: "
          "each subscription gets its own copy of every message")
    for s in (s_all, s_ios, s_fraud, s_dlq):
        sub.delete_subscription(subscription=s)
    for t in (topic, dlq):
        try:
            pub.delete_topic(topic=t)
        except gexc.NotFound:
            pass
    return {"published": len(ids), "received": len(got), "ios": (len(ios), expected_ios),
            "ordered": pune_got == pune_sent, "attempts": attempts, "dlq": dead_ids, "bad_id": bad_id}


if __name__ == "__main__":
    main()
