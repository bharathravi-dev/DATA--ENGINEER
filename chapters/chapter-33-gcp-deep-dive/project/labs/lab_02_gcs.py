"""Lab 02: Cloud Storage as the landing zone (runs on gcp-storage-emulator).

1. Create a raw bucket and land each day's orders as JSON lines under Hive-style
   prefixes: orders/dt=2026-12-01/part-000.jsonl
2. Rerun the landing: object names are deterministic, so a rerun overwrites the
   same objects instead of adding duplicates.
3. List by prefix (what a loader does) and total bytes per day.
4. Lifecycle rules: Standard -> Nearline (30 d) -> Coldline (90 d) -> Archive (365 d),
   and what that saves for one year of raw data.
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import PROJECT, make_data  # noqa: E402
from google.cloud import storage  # noqa: E402

BUCKET = "foodrun-raw"
# us-central1 list prices per GB-month (check the pricing page; they change):
PRICE = {"STANDARD": 0.020, "NEARLINE": 0.010, "COLDLINE": 0.004, "ARCHIVE": 0.0012}


def land(client: storage.Client, orders: list[dict]) -> dict[str, int]:
    bucket = client.bucket(BUCKET)
    by_day = defaultdict(list)
    for o in orders:
        by_day[o["placed_at"][:10]].append(o)          # UTC date for the path (say which in your docs!)
    for day, rows in sorted(by_day.items()):
        blob = bucket.blob(f"orders/dt={day}/part-000.jsonl")
        blob.upload_from_string("".join(json.dumps(r) + "\n" for r in rows), content_type="application/x-ndjson")
    return {d: len(r) for d, r in by_day.items()}


def listing(client: storage.Client) -> dict[str, tuple[int, int]]:
    out = {}
    for b in client.list_blobs(BUCKET, prefix="orders/"):
        day = b.name.split("dt=")[1].split("/")[0]
        n = len(b.download_as_text().splitlines())
        out[day] = (n, b.size)
    return out


def yearly_cost(gb_per_day: float, tiered: bool) -> float:
    """Cost of keeping 365 days of raw files for one month, at steady state."""
    total = 0.0
    for age in range(365):
        cls = "STANDARD"
        if tiered:
            cls = "ARCHIVE" if age >= 365 else "COLDLINE" if age >= 90 else "NEARLINE" if age >= 30 else "STANDARD"
        total += gb_per_day * PRICE[cls]
    return total


def main() -> dict:
    client = storage.Client(project=PROJECT)
    if not client.lookup_bucket(BUCKET):
        client.create_bucket(BUCKET, location="asia-south1")
    orders = make_data()
    sent = land(client, orders)
    first = listing(client)
    land(client, orders)                                   # rerun the same landing
    second = listing(client)
    print("objects under gs://foodrun-raw/orders/ (rows, bytes):")
    for day, (n, size) in sorted(second.items()):
        print(f"  dt={day}  {n:4d} rows  {size:7,d} bytes")
    print(f"rows landed {sum(sent.values())}; after rerun {sum(n for n, _ in second.values())} "
          f"(objects {len(first)} -> {len(second)}): deterministic names make reruns safe")

    bucket = client.bucket(BUCKET)
    bucket.lifecycle_rules = [
        {"action": {"type": "SetStorageClass", "storageClass": "NEARLINE"}, "condition": {"age": 30}},
        {"action": {"type": "SetStorageClass", "storageClass": "COLDLINE"}, "condition": {"age": 90}},
        {"action": {"type": "Delete"}, "condition": {"age": 365 * 7}},
    ]
    bucket.patch()
    bucket.reload()
    print("\nlifecycle rules on the bucket:")
    for r in bucket.lifecycle_rules:
        print(f"  after {r['condition']['age']:5d} days -> {r['action'].get('storageClass', r['action']['type'])}")

    flat, tiered = yearly_cost(50, False), yearly_cost(50, True)
    print(f"\n50 GB/day of raw files, 1 year kept: all Standard ${flat:,.0f}/month, "
          f"with lifecycle ${tiered:,.0f}/month ({1 - tiered / flat:.0%} less)")
    print("(minimum storage durations apply: Nearline 30 d, Coldline 90 d, Archive 365 d, plus retrieval fees)")
    return {"rows": sum(n for n, _ in second.values()), "objects": len(second), "flat": flat, "tiered": tiered}


if __name__ == "__main__":
    main()
