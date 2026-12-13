#!/usr/bin/env python3
"""Drop one batch of made-up FoodRun order events into the landing folder.

This plays the part of the FoodRun app: every time you run it, a new batch of
order files "arrives" in cloud storage, the way files land in an S3 bucket or
an ADLS container in real life.

    python3 generate_orders.py --batch 1    # orders for 2026-03-01
    python3 generate_orders.py --batch 2    # orders for 2026-03-02
    python3 generate_orders.py --batch 3    # 2026-03-03, and the app now sends a NEW field: tip_amount

Each batch writes two JSON-lines files (one JSON object per line):

    data/landing/orders/orders_2026-03-01_part1.json
    data/landing/orders/orders_2026-03-01_part2.json

Every batch has 1,000 good orders plus some planted problems, so the cleaning
step has real work to do:

    5  duplicates          the same order sent twice (apps retry!)
    3  bad amounts         total_amount of 0 or less
    2  missing order_id    order_id is null
    2  unknown restaurant  restaurant_id 99 does not exist
    1  malformed line      half a JSON object (a network cut-off)

The same batch number always produces the same files (fixed random seed).
"""
import argparse
import datetime as dt
import json
import os
import random

HERE = os.path.dirname(os.path.abspath(__file__))
LANDING = os.path.join(HERE, "data", "landing", "orders")

RESTAURANT_IDS = [1, 2, 3, 4, 5, 6]
RESTAURANT_WEIGHTS = [20, 25, 15, 18, 12, 10]
# Typical basket size per restaurant, in rupees.
PRICE_RANGE = {1: (250, 900), 2: (90, 400), 3: (200, 800), 4: (300, 1100), 5: (80, 350), 6: (220, 600)}
STATUSES = ["DELIVERED", "CANCELLED", "OUT_FOR_DELIVERY"]
STATUS_WEIGHTS = [88, 8, 4]
PAYMENTS = ["UPI", "CARD", "CASH"]
PAYMENT_WEIGHTS = [60, 25, 15]
GOOD_ORDERS = 1000
START = dt.date(2026, 3, 1)


def make_order(rng, order_id, day, with_tip):
    rid = rng.choices(RESTAURANT_IDS, RESTAURANT_WEIGHTS)[0]
    lo, hi = PRICE_RANGE[rid]
    ts = dt.datetime.combine(day, dt.time(8, 0)) + dt.timedelta(seconds=rng.randint(0, 15 * 3600))
    order = {
        "order_id": order_id,
        "order_ts": ts.isoformat(),
        "restaurant_id": rid,
        "customer_id": rng.randint(1, 400),
        "status": rng.choices(STATUSES, STATUS_WEIGHTS)[0],
        "payment_method": rng.choices(PAYMENTS, PAYMENT_WEIGHTS)[0],
        "total_amount": rng.randint(lo, hi),
    }
    if with_tip:
        order["tip_amount"] = rng.choice([0, 0, 10, 20, 30, 50])
    return order


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--batch", type=int, required=True, help="batch number: 1, 2, 3, ...")
    args = parser.parse_args()

    rng = random.Random(1000 + args.batch)
    day = START + dt.timedelta(days=args.batch - 1)
    with_tip = args.batch >= 3  # from batch 3 the app sends tip_amount
    first_id = 100000 + (args.batch - 1) * 10000

    orders = [make_order(rng, first_id + i, day, with_tip) for i in range(GOOD_ORDERS)]
    lines = [json.dumps(o) for o in orders]

    # Planted problems.
    lines += [json.dumps(o) for o in rng.sample(orders, 5)]                 # duplicates
    for o in (make_order(rng, first_id + 9000 + i, day, with_tip) for i in range(3)):
        o["total_amount"] = rng.choice([0, -50, -120])                       # bad amounts
        lines.append(json.dumps(o))
    for _ in range(2):
        o = make_order(rng, None, day, with_tip)                             # missing order_id
        lines.append(json.dumps(o))
    for i in range(2):
        o = make_order(rng, first_id + 9100 + i, day, with_tip)
        o["restaurant_id"] = 99                                              # unknown restaurant
        lines.append(json.dumps(o))
    lines.append(json.dumps(make_order(rng, first_id + 9200, day, with_tip))[:40])  # malformed

    rng.shuffle(lines)
    os.makedirs(LANDING, exist_ok=True)
    half = len(lines) // 2
    for part, chunk in ((1, lines[:half]), (2, lines[half:])):
        path = os.path.join(LANDING, f"orders_{day.isoformat()}_part{part}.json")
        with open(path, "w") as f:
            f.write("\n".join(chunk) + "\n")
        print(f"wrote {len(chunk):5d} lines -> {os.path.relpath(path, HERE)}")


if __name__ == "__main__":
    main()
