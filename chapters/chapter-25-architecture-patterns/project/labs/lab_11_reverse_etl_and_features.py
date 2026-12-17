"""Lab 11 (lesson 11): getting data OUT of the lakehouse, correctly.

A. Reverse ETL: sync a Gold customer-segment table into a mock CRM API (local HTTP server).
   Only changed rows are sent (row hashes), writes are idempotent upserts, 429s are retried with backoff.
B. Feature serving for ML: a naive join leaks the future into training data; a point-in-time
   (ASOF) join doesn't. We measure how much the leak flatters the offline result.
Delta Sharing and warehouse data sharing need a sharing server or a vendor account: not run (see lesson).
"""
import hashlib
import json
import random
import sqlite3
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import duckdb
import numpy as np
import pandas as pd
from common import order_events, title

# ------------------------------------------------------------------ A. reverse ETL
CRM = {}
STATS = {"requests": 0, "throttled": 0}


class FakeCRM(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        STATS["requests"] += 1
        if STATS["requests"] % 7 == 0:                      # the SaaS API rate-limits us now and then
            STATS["throttled"] += 1
            self.send_response(429)
            self.send_header("Retry-After", "0")
            self.end_headers()
            return
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        for c in body:
            CRM[c["customer_id"]] = c                       # upsert by external id: replays are harmless
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps({"upserted": len(body)}).encode())


server = ThreadingHTTPServer(("127.0.0.1", 0), FakeCRM)
threading.Thread(target=server.serve_forever, daemon=True).start()
URL = f"http://127.0.0.1:{server.server_port}/contacts/batch"


def gold_segments(events):
    df = pd.DataFrame(events)
    df = df[df["type"] == "delivered"].assign(customer_id=lambda d: d["order_id"] % 3000 + 1)
    g = df.groupby("customer_id").agg(orders=("order_id", "count"), ltv=("amount", "sum")).reset_index()
    g["segment"] = np.select([g["ltv"] >= 6000, g["orders"] >= 5], ["vip", "regular"], "occasional")
    g["ltv"] = g["ltv"].round(2)
    return g


def post(batch, tries=5):
    data = json.dumps(batch).encode()
    for attempt in range(tries):
        req = urllib.request.Request(URL, data=data, headers={"Content-Type": "application/json"})
        try:
            urllib.request.urlopen(req, timeout=5).read()
            return attempt
        except urllib.error.HTTPError as e:
            if e.code != 429:
                raise
            time.sleep(0.01 * 2 ** attempt)                 # exponential backoff
    raise RuntimeError("gave up after retries")


state = sqlite3.connect(":memory:")
state.execute("CREATE TABLE synced (customer_id INT PRIMARY KEY, row_hash TEXT)")


def sync(gold, batch_size=200):
    rows = gold[["customer_id", "segment", "ltv", "orders"]].to_dict("records")
    known = dict(state.execute("SELECT customer_id, row_hash FROM synced"))
    changed = []
    for r in rows:
        r = {k: (int(v) if isinstance(v, (np.integer,)) else v) for k, v in r.items()}
        h = hashlib.sha256(json.dumps(r, sort_keys=True).encode()).hexdigest()
        if known.get(r["customer_id"]) != h:
            changed.append((r, h))
    retries = 0
    for i in range(0, len(changed), batch_size):
        chunk = changed[i:i + batch_size]
        retries += post([r for r, _ in chunk])
        with state:                                         # mark as synced only after the API said OK
            state.executemany("INSERT OR REPLACE INTO synced VALUES (?, ?)",
                              [(r["customer_id"], h) for r, h in chunk])
    return len(changed), retries


title("A. Reverse ETL: Gold segments -> CRM")
events = order_events(20_000, seed=111, days=1)
gold = gold_segments(events)
print(f"  gold table: {len(gold):,} customers, segments {gold['segment'].value_counts().to_dict()}")
sent, retries = sync(gold)
print(f"  run 1: sent {sent:,} rows, {retries} retried batches after 429; CRM has {len(CRM):,} contacts")
sent, retries = sync(gold)
print(f"  run 2 (nothing changed): sent {sent} rows")
more = order_events(300, seed=112, days=1)
for e in more:
    e["order_id"] = e["order_id"] * 10                     # new orders for some existing customers
gold2 = gold_segments(events + more)
sent, retries = sync(gold2)
moved = (gold2.merge(gold, on="customer_id", suffixes=("", "_old"))
         .query("segment != segment_old").shape[0])
print(f"  run 3 (after 300 new orders): sent {sent} changed rows; {moved} customers changed segment")
assert all(CRM[c]["ltv"] == l for c, l in zip(gold2["customer_id"], gold2["ltv"]))
print(f"  CRM matches Gold exactly. Total API calls {STATS['requests']}, throttled {STATS['throttled']}.")
server.shutdown()

# ------------------------------------------------------------------ B. point-in-time features
title("B. Feature serving: point-in-time correctness")
rnd = np.random.default_rng(3)
n = 40_000
orders = pd.DataFrame({
    "order_id": np.arange(n),
    "restaurant_id": rnd.integers(1, 101, n),
    "order_time": pd.Timestamp("2026-03-01") + pd.to_timedelta(rnd.uniform(0, 7 * 86400, n), unit="s"),
})
kitchen_speed = rnd.normal(18, 4, 101)                      # each restaurant's typical prep minutes
busy = 1 + 0.5 * np.sin(orders["order_time"].dt.hour / 24 * 2 * np.pi)     # rush-hour effect
orders["prep_minutes"] = (kitchen_speed[orders["restaurant_id"]] * busy + rnd.normal(0, 6, n)).clip(3)

# feature: each restaurant's mean prep time in each hour, published at the END of that hour
orders["hour"] = orders["order_time"].dt.floor("h")
feat = (orders.groupby(["restaurant_id", "hour"])["prep_minutes"].mean().reset_index()
        .rename(columns={"prep_minutes": "avg_prep_last_hour"}))
feat["available_at"] = feat["hour"] + pd.Timedelta(hours=1)

con = duckdb.connect()
con.register("orders", orders)
con.register("feat", feat)
naive = con.execute("""SELECT o.prep_minutes, f.avg_prep_last_hour FROM orders o
    JOIN feat f ON f.restaurant_id = o.restaurant_id AND f.hour = o.hour""").df()
pit = con.execute("""SELECT o.prep_minutes, f.avg_prep_last_hour FROM orders o
    ASOF JOIN feat f ON f.restaurant_id = o.restaurant_id AND f.available_at <= o.order_time""").df()
c_naive = naive.corr().iloc[0, 1]
c_pit = pit.corr().iloc[0, 1]
mae_naive = (naive["prep_minutes"] - naive["avg_prep_last_hour"]).abs().mean()
mae_pit = (pit["prep_minutes"] - pit["avg_prep_last_hour"]).abs().mean()
print(f"  naive join (same hour's average, which includes this order): corr {c_naive:.2f}, error {mae_naive:.2f} min")
print(f"  point-in-time ASOF join (latest value published BEFORE the order): corr {c_pit:.2f}, error {mae_pit:.2f} min")
print(f"  rows with a feature: naive {len(naive):,}, pit {len(pit):,} (first hour per restaurant has no history)")
assert c_naive > c_pit
print("  The naive model looks better offline and is worse in production, because at prediction time the")
print("  current hour isn't finished. Feature stores do the ASOF join for training and serve the latest")
print("  published value online, so training and serving see the same thing.")
