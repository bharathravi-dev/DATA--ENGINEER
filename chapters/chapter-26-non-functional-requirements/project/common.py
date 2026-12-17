"""Shared helpers for the Chapter 26 labs: a deterministic FoodRun order-event log."""
import random
import time
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORK = HERE / "work"
CITIES = ["Bengaluru", "Mumbai", "Delhi", "Pune", "Hyderabad", "Chennai"]
CUISINES = ["South Indian", "North Indian", "Chinese", "Pizza", "Biryani", "Desserts"]
TEST_RESTAURANTS = {1, 2}          # internal QA restaurants: real events, not real revenue


def title(s):
    print(f"\n== {s} ==")


@contextmanager
def timed(label, out=None):
    t = time.perf_counter()
    yield
    secs = time.perf_counter() - t
    if out is not None:
        out[label] = secs
    print(f"  {label}: {secs:.3f}s")


def restaurants(n=200, seed=7):
    """(restaurant_id, name, city, cuisine). Ids 1 and 2 are QA test restaurants."""
    rnd = random.Random(seed)
    return [(r, f"R{r:03d}", rnd.choice(CITIES), rnd.choice(CUISINES)) for r in range(1, n + 1)]


def order_events(n_orders, start=datetime(2026, 3, 1), days=2, seed=1, late_fraction=0.02):
    """An order lifecycle event log, sorted by arrival (ingest) time.

    Each event: dict(event_id, order_id, type, restaurant_id, city, amount, event_time, ingest_time)
    types: placed -> delivered (85%) or cancelled (10%) or still open (5%); 4% of delivered get a refund.
    A small fraction arrive late (rider phone offline), which is what breaks naive streaming.
    """
    rnd = random.Random(seed)
    rest = restaurants()
    events = []
    eid = 0

    def add(order_id, typ, r, amount, et):
        nonlocal eid
        delay = rnd.expovariate(1 / 3.0)
        if rnd.random() < late_fraction:
            delay += rnd.uniform(600, 7200)
        eid += 1
        events.append(dict(event_id=eid, order_id=order_id, type=typ, restaurant_id=r[0], city=r[2],
                           amount=amount, event_time=et, ingest_time=et + timedelta(seconds=delay)))

    for o in range(1, n_orders + 1):
        r = rest[rnd.randrange(len(rest))]
        placed = start + timedelta(seconds=rnd.uniform(0, days * 86400))
        amount = round(rnd.uniform(120, 1500), 2)
        add(o, "placed", r, amount, placed)
        u = rnd.random()
        if u < 0.85:
            done = placed + timedelta(minutes=rnd.uniform(15, 60))
            add(o, "delivered", r, amount, done)
            if rnd.random() < 0.04:
                add(o, "refunded", r, round(amount * rnd.choice([0.25, 0.5, 1.0]), 2),
                    done + timedelta(minutes=rnd.uniform(5, 300)))
        elif u < 0.95:
            add(o, "cancelled", r, amount, placed + timedelta(minutes=rnd.uniform(1, 10)))
    events.sort(key=lambda e: (e["ingest_time"], e["event_id"]))
    return events


def events_frame(events):
    import pandas as pd
    return pd.DataFrame(events)


def true_net_revenue(events, day, exclude_test=True):
    """The agreed definition (lesson 09): delivered amount minus refunds, by event-time day,
    excluding QA test restaurants. Returns {city: revenue}."""
    out = {}
    for e in events:
        if e["event_time"].date() != day:
            continue
        if exclude_test and e["restaurant_id"] in TEST_RESTAURANTS:
            continue
        if e["type"] == "delivered":
            out[e["city"]] = out.get(e["city"], 0.0) + e["amount"]
        elif e["type"] == "refunded":
            out[e["city"]] = out.get(e["city"], 0.0) - e["amount"]
    return {k: round(v, 2) for k, v in sorted(out.items())}


SECONDS_PER_DAY = 86_400


def human_bytes(n):
    for unit in ["B", "KB", "MB", "GB", "TB", "PB"]:
        if abs(n) < 1000:
            return f"{n:,.1f} {unit}"
        n /= 1000
    return f"{n:,.1f} EB"
