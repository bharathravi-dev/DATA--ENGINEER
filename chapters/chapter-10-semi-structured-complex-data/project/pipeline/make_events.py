"""Write FoodRun order-event files for the mini project.

landing/events/day=2026-03-0X/events.jsonl  (7 folders)
Planted problems: 3 broken JSON lines; from 5 March the app (v5.3.0) adds order.delivery_fee and a new
item field 'spice_level'; 25 orders have an empty items array.
Run: python pipeline/make_events.py
"""
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import PROJECT, make_events  # noqa: E402


def main(out=os.path.join(PROJECT, "landing", "events")):
    rng = random.Random(5)
    events = make_events()
    for e in rng.sample(events, 25):
        e["order"]["items"] = []
    by_day = {}
    for e in events:
        day = e["event_ts"][:10]
        if day >= "2026-03-05":
            e["order"]["delivery_fee"] = rng.choice([0.0, 25.0, 40.0])
            for it in e["order"]["items"]:
                it["spice_level"] = rng.choice(["mild", "medium", "hot"])
        by_day.setdefault(day, []).append(json.dumps(e))
    by_day["2026-03-02"].append('{"event_id": "e-bad-1", "order": {"order_id": ')
    by_day["2026-03-04"].append("not json at all")
    by_day["2026-03-06"].append('{"event_id": "e-bad-3", "event_ts": "2026-03-06T10:00:00Z", "order": "oops"}')
    for day, lines in sorted(by_day.items()):
        d = os.path.join(out, "day=" + day)
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "events.jsonl"), "w") as f:
            f.write("\n".join(lines) + "\n")
    print("wrote %d lines into %d day folders under %s" % (sum(map(len, by_day.values())), len(by_day), out))


if __name__ == "__main__":
    main()
