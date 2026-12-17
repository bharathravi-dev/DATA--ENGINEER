"""Write FoodRun landing files for the mini project.

landing/orders/orders_<date>.csv  - one CSV per day, header row, with planted problems:
    * 40 exact duplicate rows (the app retried an upload)
    * 30 "late updates": same order_id again with a newer updated_at and status CANCELLED
    * 6 malformed rows (text in a number column, missing columns)
landing/restaurants.csv           - small dimension table
Run:  python pipeline/make_landing.py [--out landing]
"""
import argparse
import csv
import datetime as dt
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import RESTAURANTS, make_orders  # noqa: E402

HEADER = ["order_id", "order_ts", "restaurant_id", "customer_id", "status",
          "payment_method", "items", "total_amount", "coupon", "updated_at"]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "landing"))
    args = ap.parse_args(argv)
    rng = random.Random(99)
    rows = []
    for r in make_orders():
        ts = r[1]
        rows.append(list(r) + [ts + dt.timedelta(minutes=40)])
    dupes = rng.sample(rows, 40)
    late = []
    for r in rng.sample([r for r in rows if r[4] == "DELIVERED"], 30):
        u = list(r)
        u[4] = "CANCELLED"
        u[9] = r[9] + dt.timedelta(hours=2)
        late.append(u)
    all_rows = rows + dupes + late
    by_day = {}
    for r in all_rows:
        by_day.setdefault(r[1].date(), []).append(r)
    os.makedirs(os.path.join(args.out, "orders"), exist_ok=True)
    bad = [
        "90001,2026-03-03 12:00:00,2,17,DELIVERED,UPI,two,250.0,,2026-03-03 12:40:00",
        "90002,2026-03-03 13:00:00,4,18,DELIVERED,CARD,3,abc,,2026-03-03 13:40:00",
        "90003,2026-03-03 14:00:00,1",
        "90004,not-a-time,1,20,DELIVERED,UPI,2,300.0,,2026-03-03 14:40:00",
        "90005,2026-03-05 09:00:00,3,21,DELIVERED,UPI,2,300.0,,2026-03-05 09:40:00,EXTRA",
        "garbage line with no commas",
    ]
    fmt = lambda v: "" if v is None else (v.strftime("%Y-%m-%d %H:%M:%S") if isinstance(v, dt.datetime) else str(v))  # noqa: E731
    for day, day_rows in sorted(by_day.items()):
        rng.shuffle(day_rows)
        path = os.path.join(args.out, "orders", "orders_%s.csv" % day)
        with open(path, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(HEADER)
            for r in day_rows:
                w.writerow([fmt(v) for v in r])
            if day == dt.date(2026, 3, 3):
                for line in bad[:5]:
                    f.write(line + "\n")
            if day == dt.date(2026, 3, 5):
                f.write(bad[5] + "\n")
    with open(os.path.join(args.out, "restaurants.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["restaurant_id", "name", "city", "cuisine"])
        w.writerows(RESTAURANTS)
    print("wrote %d order rows (+6 malformed) into %d daily files under %s"
          % (len(all_rows), len(by_day), os.path.join(args.out, "orders")))


if __name__ == "__main__":
    main()
