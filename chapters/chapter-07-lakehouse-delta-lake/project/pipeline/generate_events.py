"""Drop one day of FoodRun order EVENTS into data/landing/ as a JSON-lines file.

    python pipeline/generate_events.py --day 1     # 2026-03-01
    python pipeline/generate_events.py --day 2     # 2026-03-02 (also late events for day 1)

Every order sends events as it moves along: PLACED, then DELIVERED, CANCELLED or
OUT_FOR_DELIVERY. Real feeds are messy, so this one is too:
  * late events: orders still OUT_FOR_DELIVERY at the end of a day get their
    DELIVERED event in the NEXT day's file;
  * refunds: about 2% of yesterday's delivered orders get a REFUNDED event today;
  * duplicates: about 1% of events are sent twice (same event_id).
Same day number -> same file, every time.
"""
import argparse
import datetime as dt
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import LANDING, START, make_orders  # noqa: E402

PER_DAY = 1000


def orders_for(day_no):
    day = START + dt.timedelta(days=day_no - 1)
    return day, make_orders(PER_DAY, day, first_id=1 + (day_no - 1) * PER_DAY, seed=7 + day_no)


def event(order, status, ts):
    return {
        "event_id": "%d-%s" % (order["order_id"], status),
        "order_id": order["order_id"],
        "status": status,
        "event_ts": ts.isoformat(),
        "order_ts": order["order_ts"].isoformat(),
        "order_date": order["order_date"].isoformat(),
        "city": order["city"],
        "restaurant_id": order["restaurant_id"],
        "customer_id": order["customer_id"],
        "total_amount": order["total_amount"],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--day", type=int, required=True, help="1 = 2026-03-01, 2 = 2026-03-02, ...")
    day_no = ap.parse_args().day
    rng = random.Random(100 + day_no)
    day, orders = orders_for(day_no)
    midnight = dt.datetime.combine(day, dt.time(0, 0))

    events = []
    # 1. Today's orders: PLACED, then where they got to by the end of the day.
    later = {"DELIVERED": 35, "CANCELLED": 5, "OUT_FOR_DELIVERY": 20}
    for o in orders:
        events.append(event(o, "PLACED", o["order_ts"]))
        events.append(event(o, o["status"], o["order_ts"] + dt.timedelta(minutes=later[o["status"]])))

    late = refunds = 0
    if day_no > 1:
        _, yesterday = orders_for(day_no - 1)
        for o in yesterday:
            # 2. Late events: yesterday's OUT_FOR_DELIVERY orders arrive after midnight.
            if o["status"] == "OUT_FOR_DELIVERY":
                events.append(event(o, "DELIVERED", midnight + dt.timedelta(minutes=rng.randint(5, 50))))
                late += 1
            # 3. Refunds for about 2% of yesterday's delivered orders.
            elif o["status"] == "DELIVERED" and rng.random() < 0.02:
                events.append(event(o, "REFUNDED", midnight + dt.timedelta(hours=10, minutes=rng.randint(0, 600))))
                refunds += 1

    # 4. Duplicates: the same event sent twice.
    dupes = rng.sample(events, len(events) // 100)
    events += dupes
    rng.shuffle(events)

    os.makedirs(LANDING, exist_ok=True)
    path = os.path.join(LANDING, "events_%s.json" % day.isoformat())
    with open(path, "w") as f:
        for e in events:
            f.write(json.dumps(e) + "\n")
    print("    landed %s: %d events (%d new orders, %d late DELIVERED for yesterday, %d refunds, %d duplicates)"
          % (os.path.basename(path), len(events), len(orders), late, refunds, len(dupes)))


if __name__ == "__main__":
    main()
