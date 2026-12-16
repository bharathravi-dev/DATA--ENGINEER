"""Lab 07: KQL on the Kusto emulator (the engine behind Fabric Eventhouse and Azure Data Explorer).

1. Raw JSON events land in a one-column table; an UPDATE POLICY parses them into a typed table
   on ingestion (the Eventhouse "bronze -> silver" inside the database)
2. KQL basics: where, summarize, bin() time buckets, top
3. A checkout funnel per platform with dcount()
4. Latest status per order with arg_max(), and a MATERIALIZED VIEW that keeps it up to date
5. Anomaly detection on a time series (make-series + series_decompose_anomalies)
Counts are checked against Python.
"""
from __future__ import annotations

import json
import random
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import kusto  # noqa: E402

DB = "NetDefaultDB"
STEPS = ["app_open", "view_menu", "add_to_cart", "checkout", "order_placed"]


def make_events(seed: int = 7) -> list[dict]:
    rnd = random.Random(seed)
    base = datetime(2026, 12, 1, 6, 30, tzinfo=timezone.utc)        # 12:00 IST
    events, oid = [], 7000
    for s in range(12000):
        platform = rnd.choices(["android", "ios", "web"], [55, 30, 15])[0]
        t = base + timedelta(minutes=rnd.randint(0, 11 * 60))
        depth = rnd.choices([1, 2, 3, 4, 5], [30, 25, 15, 10, 20])[0]
        if 4 * 60 <= (t - base).total_seconds() / 60 < 4 * 60 + 30:
            depth = min(depth, 2)          # a 30-minute outage (10:30-11:00 UTC): nobody can add to cart or check out
        for k in range(depth):
            e = {"ts": (t + timedelta(seconds=40 * k)).isoformat(), "session": f"s{s}", "platform": platform,
                 "event": STEPS[k], "user": rnd.randint(1, 900)}
            if STEPS[k] == "order_placed":
                oid += 1
                e["order_id"] = oid
            events.append(e)
    return events


def cmd(k, text):
    return k.execute_mgmt(DB, text)


def query(k, text):
    return [list(r) for r in k.execute(DB, text).primary_results[0]]


def main() -> dict:
    k = kusto()
    for t in ("RawEvents", "AppEvents", "OrderStatus"):
        cmd(k, f".drop table {t} ifexists")
    cmd(k, ".drop materialized-view OrderLatest ifexists")
    cmd(k, ".create table RawEvents (Raw: dynamic)")
    cmd(k, ".create table AppEvents (Timestamp: datetime, SessionId: string, Platform: string, EventName: string, "
           "UserId: long, OrderId: long)")
    cmd(k, """.create-or-alter function ParseRaw() {
                RawEvents
                | project Timestamp = todatetime(Raw.ts), SessionId = tostring(Raw.session), Platform = tostring(Raw.platform),
                          EventName = tostring(Raw.event), UserId = tolong(Raw.user), OrderId = tolong(Raw.order_id)
                | where isnotempty(EventName)
              }""")
    cmd(k, """.alter table AppEvents policy update
              @'[{"IsEnabled": true, "Source": "RawEvents", "Query": "ParseRaw()", "IsTransactional": true}]'""")

    events = make_events()
    bad = ['{"oops": 1}', '{"ts": "2026-12-01T07:00:00+00:00", "session": "x"}']
    lines = [json.dumps(e) for e in events] + bad
    for i in range(0, len(lines), 2000):
        chunk = "\n".join(lines[i:i + 2000])
        cmd(k, f".ingest inline into table RawEvents with (format='multijson', "
               f"ingestionMapping='[{{\"column\":\"Raw\",\"Properties\":{{\"Path\":\"$\"}}}}]') <|\n{chunk}")
    time.sleep(1)
    raw_n = query(k, "RawEvents | count")[0][0]
    typed_n = query(k, "AppEvents | count")[0][0]
    print(f"1) ingested {raw_n} raw JSON records; update policy parsed {typed_n} into AppEvents "
          f"({raw_n - typed_n} without an event name were left behind in RawEvents)")
    res = {"raw": raw_n, "typed": typed_n, "expected_typed": len(events)}

    rows = query(k, "AppEvents | summarize n = count() by EventName | order by n desc")
    py = Counter(e["event"] for e in events)
    print("2) events by name: " + ", ".join(f"{r[0]} {r[1]}" for r in rows))
    res["by_name_ok"] = {r[0]: r[1] for r in rows} == dict(py)
    rows = query(k, """AppEvents | where EventName == 'order_placed'
                       | summarize orders = count() by bin(Timestamp, 1h) | order by Timestamp asc | take 4""")
    print("   orders per hour (first 4): " + ", ".join(f"{r[0]:%H:%M}Z {r[1]}" for r in rows))

    rows = query(k, """AppEvents
        | summarize Sessions = count_distinct(SessionId),
                    Menu = count_distinctif(SessionId, EventName == 'view_menu'),
                    Cart = count_distinctif(SessionId, EventName == 'add_to_cart'),
                    Checkout = count_distinctif(SessionId, EventName == 'checkout'),
                    Ordered = count_distinctif(SessionId, EventName == 'order_placed'),
                    SessionsApprox = dcount(SessionId) by Platform
        | extend Conversion = round(100.0 * Ordered / Sessions, 1)
        | order by Platform asc""")
    print("3) funnel by platform (sessions -> menu -> cart -> checkout -> ordered, conversion %; dcount estimate):")
    for r in rows:
        print(f"     {r[0]:8s} {r[1]:5d} -> {r[2]:5d} -> {r[3]:5d} -> {r[4]:5d} -> {r[5]:5d}   {r[7]}%   dcount {r[6]}")
    sess = defaultdict(set)
    for e in events:
        sess[e["platform"]].add(e["session"])
    res["funnel_ok"] = all(r[1] == len(sess[r[0]]) for r in rows)
    res["dcount_err"] = max(abs(r[6] - r[1]) / r[1] for r in rows)
    print(f"   count_distinct matches Python exactly: {res['funnel_ok']}; dcount (HyperLogLog) is off by up to "
          f"{res['dcount_err']:.1%}, fine for dashboards, not for billing")

    cmd(k, ".create table OrderStatus (OrderId: long, Status: string, ChangedAt: datetime)")
    orders = [e["order_id"] for e in events if e["event"] == "order_placed"]
    changes = [(o, "placed", "2026-12-01T10:00:00Z") for o in orders] + \
              [(o, "delivered", "2026-12-01T11:00:00Z") for o in orders] + \
              [(o, "refunded", "2026-12-02T09:00:00Z") for o in orders[:7]]
    body = "\n".join(f"{o},{s},{t}" for o, s, t in changes)
    cmd(k, f".ingest inline into table OrderStatus <|\n{body}")
    # backfill=true materializes existing rows now; new rows are added in the background
    cmd(k, ".create materialized-view with (backfill=true) OrderLatest on table OrderStatus "
           "{ OrderStatus | summarize arg_max(ChangedAt, *) by OrderId }")
    rows = query(k, "OrderStatus | summarize arg_max(ChangedAt, Status) by OrderId | summarize count() by Status | order by Status asc")
    for _ in range(30):            # the view materializes in the background, usually within seconds
        mv = query(k, "materialized_view('OrderLatest') | summarize count() by Status | order by Status asc")
        if sum(n for _, n in mv) == len(orders):
            break
        time.sleep(1)
    print(f"4) latest status with arg_max: {dict(rows)}; materialized view OrderLatest: {dict(mv)}")
    res["latest"] = dict(rows)
    res["mv"] = dict(mv)

    rows = query(k, """AppEvents | where EventName == 'checkout'
        | make-series n = count() default = 0 on Timestamp from datetime(2026-12-01 06:30) to datetime(2026-12-01 17:30) step 10m
        | extend anomalies = series_decompose_anomalies(n, 2.5)
        | mv-expand Timestamp to typeof(datetime), n to typeof(long), anomalies to typeof(int)
        | where anomalies != 0 | project Timestamp, n, anomalies""")
    print("5) anomalies in checkouts per 10 minutes (the planted payment outage was 10:30-11:00 UTC):")
    for r in rows:
        print(f"     {r[0]:%H:%M}Z  checkouts {r[1]}  flag {r[2]:+d}")
    res["anomalies"] = [f"{r[0]:%H:%M}" for r in rows]
    return res


if __name__ == "__main__":
    main()
