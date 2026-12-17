"""Shared helpers: deterministic FoodRun event generators for the Chapter 22 labs."""
import random
from datetime import datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORK = HERE / "work"
CITIES = ["Bengaluru", "Mumbai", "Delhi", "Pune", "Hyderabad", "Chennai"]
EVENT_TYPES = ["app_open", "search", "view_menu", "add_to_cart", "checkout", "payment_ok"]
EVENT_WEIGHTS = [30, 25, 20, 12, 8, 5]


def title(s):
    print(f"\n== {s} ==")


def click_events(n, start, seed=1, late_fraction=0.0, dup_fraction=0.0):
    """Clickstream events: (event_id, user_id, city, event_type, event_time, ingest_time)."""
    rnd = random.Random(seed)
    out = []
    for i in range(n):
        et = start + timedelta(seconds=rnd.uniform(0, 3600))
        delay = rnd.expovariate(1 / 2.0)                                   # seconds of normal network delay
        if rnd.random() < late_fraction:
            delay += rnd.uniform(120, 1800)                                 # phone offline, reconnects later
        ev = (f"e{seed}-{i}", rnd.randint(1, 5000), rnd.choice(CITIES),
              rnd.choices(EVENT_TYPES, EVENT_WEIGHTS)[0], et, et + timedelta(seconds=delay))
        out.append(ev)
        if rnd.random() < dup_fraction:
            out.append(ev[:5] + (ev[5] + timedelta(seconds=rnd.uniform(1, 30)),))   # client retry: same event_id
    out.sort(key=lambda e: e[5])                                            # arrival order = ingest time
    return out


def day(d):
    return datetime(2026, 3, d)


def click_frame(n, d, seed=1, late_fraction=0.0, dup_fraction=0.0):
    """Vectorised version for big volumes: a pandas DataFrame of one day's clickstream.
    Late events arrive 1-30 hours after they happened (phones offline); duplicates are client retries."""
    import numpy as np
    import pandas as pd
    rng = np.random.default_rng(seed)
    start = pd.Timestamp(day(d))
    et = start + pd.to_timedelta(rng.uniform(0, 86_400, n), unit="s")
    delay = rng.exponential(2.0, n)
    late = rng.random(n) < late_fraction
    delay[late] += rng.uniform(3_600, 30 * 3_600, late.sum())
    df = pd.DataFrame({"event_id": [f"e{seed}-{i}" for i in range(n)], "user_id": rng.integers(1, 200_000, n),
                       "city": rng.choice(CITIES, n),
                       "event_type": rng.choice(EVENT_TYPES, n, p=np.array(EVENT_WEIGHTS) / sum(EVENT_WEIGHTS)),
                       "event_time": et, "ingest_time": et + pd.to_timedelta(delay, unit="s")})
    dup = df[rng.random(n) < dup_fraction].copy()
    dup["ingest_time"] += pd.to_timedelta(rng.uniform(1, 30, len(dup)), unit="s")
    return pd.concat([df, dup], ignore_index=True).sort_values("ingest_time", ignore_index=True)
