"""Code-checked answers for Chapter 33 exercises 1-6. Needs the emulators (./emulators.sh up).

    python solutions/solutions.py
"""
from __future__ import annotations

import json
import sys
import time
import uuid
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import duckdb  # noqa: E402

from common import PROJECT, bq_df, load_orders, make_data, order_total, write_data  # noqa: E402

RESULTS = []


def show(n, title, ok, body):
    RESULTS.append((n, ok))
    print(f"\n=== Exercise {n}: {title}  [{'OK' if ok else 'MISMATCH'}]")
    print(body)


orders = make_data()
write_data(orders)
con = duckdb.connect()
con.execute("SET TimeZone = 'UTC'")
load_orders(con)

# 1. AOV per platform, delivered orders (ratio of sums)
df = bq_df(con, """
    WITH t AS (SELECT o.order_id, o.platform, SUM(i.qty * i.price) AS total
               FROM orders AS o, UNNEST(o.items) AS i WHERE o.status = 'delivered'
               GROUP BY o.order_id, o.platform)
    SELECT platform, COUNT(*) AS orders, ROUND(SUM(total) / COUNT(*), 2) AS aov
    FROM t GROUP BY platform ORDER BY platform""")
py = defaultdict(list)
for o in orders:
    if o["status"] == "delivered":
        py[o["platform"]].append(order_total(o))
ok = all(abs(sum(py[r.platform]) / len(py[r.platform]) - r.aov) < 0.01 and len(py[r.platform]) == r.orders
         for r in df.itertuples())
show(1, "AOV per platform (UNNEST, ratio of sums)", ok, df.to_string(index=False))

# 2. Orders by number of items (ARRAY_LENGTH)
df = bq_df(con, "SELECT ARRAY_LENGTH(items) AS n_items, COUNT(*) AS orders FROM orders GROUP BY 1 ORDER BY 1")
pyc = Counter(len(o["items"]) for o in orders)
show(2, "Orders by number of items", dict(zip(df.n_items, df.orders, strict=True)) == dict(pyc), df.to_string(index=False))

# 3. Bytes billed for one query, with lab 04's model
from labs import lab_04_bq_cost as cost  # noqa: E402

c4 = duckdb.connect()
cost.build(c4)
b_all = cost.bytes_for(c4, ["order_id", "amount"])
b_30 = cost.bytes_for(c4, ["order_id", "amount", "order_date_b"], days=30)
n30 = c4.execute("SELECT COUNT(*) FROM orders WHERE order_date > DATE '2026-12-31' - 30").fetchone()[0]
ok = b_all == 3_000_000 * 16 and b_30 == n30 * 24
show(3, "Bytes billed: SELECT order_id, amount ... last 30 days", ok,
     f"no filter: {b_all:,} bytes (3,000,000 rows x 2 INT64/FLOAT64 x 8 bytes)\n"
     f"last 30 days: {b_30:,} bytes ({n30:,} rows x 3 columns x 8 bytes)  -> {b_all / b_30:.1f}x less")

# 4. A Beam batch pipeline: top SKU by units per IST day
import apache_beam as beam  # noqa: E402
from apache_beam.options.pipeline_options import PipelineOptions  # noqa: E402
from labs.lab_06_beam_batch import Parse  # noqa: E402

out = ROOT / "data" / "out" / "ex4"
out.mkdir(parents=True, exist_ok=True)
with beam.Pipeline(options=PipelineOptions(["--runner=DirectRunner"])) as p:
    parsed = (p | beam.io.ReadFromText(str(ROOT / "data" / "out" / "orders.jsonl"))
                | beam.ParDo(Parse()).with_outputs(Parse.DEAD, main="good"))
    (parsed.good
       | beam.FlatMap(lambda o: [((o["order_date"], i["sku"]), i["qty"]) for i in o["items"]])
       | beam.CombinePerKey(sum)
       | beam.Map(lambda kv: (kv[0][0], (kv[1], kv[0][1])))
       | beam.CombinePerKey(max)                       # (units, sku) max per day
       | beam.Map(lambda kv: json.dumps({"day": kv[0], "sku": kv[1][1], "units": kv[1][0]}))
       | beam.io.WriteToText(str(out / "top_sku"), file_name_suffix=".jsonl", shard_name_template=""))
got = sorted((json.loads(line) for line in (out / "top_sku.jsonl").read_text().splitlines()), key=lambda r: r["day"])
from datetime import datetime, timedelta, timezone  # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))
units = defaultdict(Counter)
for o in orders:
    d = datetime.fromisoformat(o["placed_at"]).astimezone(IST).date().isoformat()
    for i in o["items"]:
        units[d][i["sku"]] += i["qty"]
exp = {d: max((u, s) for s, u in c.items()) for d, c in units.items()}
ok = all(exp[r["day"]] == (r["units"], r["sku"]) for r in got) and len(got) == len(exp)
show(4, "Beam: top SKU by units per IST day", ok, "\n".join(f"{r['day']}  {r['sku']:18s} {r['units']}" for r in got))

# 5. A subscription only receives messages published after it exists
from google.cloud import pubsub_v1  # noqa: E402

pub, sub = pubsub_v1.PublisherClient(), pubsub_v1.SubscriberClient()
run = uuid.uuid4().hex[:6]
topic = pub.topic_path(PROJECT, f"ex5-{run}")
pub.create_topic(name=topic)
early = sub.subscription_path(PROJECT, f"ex5-early-{run}")
sub.create_subscription(name=early, topic=topic)
for k in range(3):
    pub.publish(topic, f"before-{k}".encode()).result()
late = sub.subscription_path(PROJECT, f"ex5-late-{run}")
sub.create_subscription(name=late, topic=topic)
for k in range(2):
    pub.publish(topic, f"after-{k}".encode()).result()
time.sleep(1)


def drain(s):
    msgs = []
    while True:
        r = sub.pull(subscription=s, max_messages=50, timeout=5)
        if not r.received_messages:
            return sorted(m.message.data.decode() for m in msgs)
        msgs += r.received_messages
        sub.acknowledge(subscription=s, ack_ids=[m.ack_id for m in r.received_messages])


e, la = drain(early), drain(late)
for s in (early, late):
    sub.delete_subscription(subscription=s)
pub.delete_topic(topic=topic)
show(5, "A new subscription doesn't see older messages", len(e) == 5 and la == ["after-0", "after-1"],
     f"early subscription: {e}\nlate subscription:  {la}\n(to replay old messages: seek a subscription to a "
     "snapshot or timestamp, which needs message retention on the subscription or topic)")

# 6. Allowed lateness 10 minutes instead of 5
from labs import lab_07_beam_streaming_windows as w  # noqa: E402

panes5 = w.main(5, quiet=True)
panes10 = w.main(10, quiet=True)
pune10 = [(r[2], r[3]) for r in panes10 if r[0] == 0 and r[1] == "Pune"]
ok = pune10 == [(3, "ON_TIME"), (4, "LATE"), (5, "LATE")] and len(panes10) == len(panes5) + 1
show(6, "Beam: allowed lateness 10 minutes", ok,
     "Pune 19:00-19:10 panes: " + ", ".join(f"{n} {t}" for n, t in pune10) +
     "\nThe 19:05 order (arrived at watermark 19:16) is now within 19:10 + 10 min, so a second LATE pane "
     "brings the count to the true 5. Cost: the runner keeps window state 5 minutes longer.")

print(f"\nSummary: {sum(ok for _, ok in RESULTS)} of {len(RESULTS)} exercises check out")
sys.exit(0 if all(ok for _, ok in RESULTS) else 1)
