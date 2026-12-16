"""Make FoodRun product-analytics data: users, app events, orders, experiment.

Deterministic (seeded), small enough to run in seconds, big enough to look real.
Writes CSV files to data/out/. Used by every problem in analytics/problems.py.
"""
from __future__ import annotations

import csv
import random
from datetime import date, datetime, timedelta
from pathlib import Path

OUT = Path(__file__).parent / "out"
START = date(2026, 9, 1)
DAYS = 75
CITIES = ["Bengaluru", "Pune", "Hyderabad", "Chennai"]
PLATFORMS = ["android", "ios", "web"]
CHANNELS = ["organic", "paid_search", "referral", "push"]
FUNNEL = ["app_open", "search", "view_restaurant", "add_to_cart", "checkout", "order_placed"]
# probability of moving on to the next step, by platform
STEP_P = {"android": [0.80, 0.70, 0.45, 0.75, 0.85],
          "ios":     [0.85, 0.75, 0.50, 0.80, 0.90],
          "web":     [0.70, 0.60, 0.35, 0.65, 0.80]}


def build(seed: int = 7, n_users: int = 1500) -> dict[str, list[dict]]:
    rnd = random.Random(seed)
    users, events, orders, assignments = [], [], [], []
    restaurants = [{"restaurant_id": r, "city": CITIES[r % 4]} for r in range(1, 41)]
    order_id = 0
    for uid in range(1, n_users + 1):
        signup = START + timedelta(days=rnd.randrange(DAYS))
        platform = rnd.choices(PLATFORMS, [5, 3, 2])[0]
        city = rnd.choice(CITIES)
        users.append({"user_id": uid, "signup_date": signup.isoformat(), "city": city,
                      "platform": platform})
        variant = "B" if rnd.random() < 0.5 else "A"
        assignments.append({"user_id": uid, "experiment": "one_tap_checkout", "variant": variant})
        # activity decays after signup: a "loyal" user keeps coming back
        loyalty = rnd.random()
        day = signup
        session_no = 0
        while day < START + timedelta(days=DAYS):
            age = (day - signup).days
            p_active = 0.9 if age == 0 else max(0.03, loyalty * 0.6 * (0.97 ** age))
            if rnd.random() < p_active:
                n_sessions = rnd.choice([1, 1, 1, 2])
                # distinct hours, so two sessions of one user never start at the same time
                for hour in sorted(rnd.sample([8, 12, 13, 19, 20, 21], n_sessions)):
                    session_no += 1
                    t = datetime.combine(day, datetime.min.time()) + timedelta(
                        hours=hour, minutes=rnd.randrange(60))
                    channel = rnd.choices(CHANNELS, [6, 2, 1, 2])[0]
                    p = list(STEP_P[platform])
                    if variant == "B":
                        p[4] = min(0.97, p[4] + 0.06)  # one-tap checkout lifts checkout -> order
                    sid = f"{uid}-{session_no}"
                    for i, step in enumerate(FUNNEL):
                        events.append({"user_id": uid, "session_id": sid,
                                       "event_time": t.isoformat(sep=" "), "event": step,
                                       "platform": platform, "channel": channel})
                        if i == len(FUNNEL) - 1:
                            order_id += 1
                            r = rnd.choice([x for x in restaurants if x["city"] == city])
                            orders.append({"order_id": order_id, "user_id": uid,
                                           "restaurant_id": r["restaurant_id"], "city": city,
                                           "order_time": t.isoformat(sep=" "),
                                           "amount": round(rnd.uniform(120, 900), 2),
                                           "delivery_minutes": rnd.randint(18, 70)})
                            break
                        if rnd.random() > p[i]:
                            break
                        t += timedelta(seconds=rnd.randint(10, 240))
            day += timedelta(days=1)
    return {"users": users, "events": events, "orders": orders,
            "assignments": assignments, "restaurants": restaurants}


def write(tables: dict[str, list[dict]], out: Path = OUT) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for name, rows in tables.items():
        with open(out / f"{name}.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)


if __name__ == "__main__":
    t = build()
    write(t)
    for k, v in t.items():
        print(f"{k:12} {len(v):>7} rows")
