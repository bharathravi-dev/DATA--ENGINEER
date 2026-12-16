"""FoodRun orders at any size, as Parquet, for the engine benchmarks and the Scala/Java primer.

    python common/data.py --rows 5000000        # writes data/orders_5000000.parquet

Columns: order_id, restaurant_id, city, rider_id, status, amount, placed_ts, delivery_min.
Generated with numpy in column batches, so 20M rows takes seconds and little memory.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parent.parent
CITIES = np.array(["Bengaluru", "Chennai", "Hyderabad", "Mumbai", "Pune"])
STATUS = np.array(["delivered", "cancelled", "in_flight"])


def batch(n: int, start: int, rng: np.random.Generator) -> pa.Table:
    rest = rng.integers(1, 501, n)
    city = CITIES[(rest - 1) % 5]
    status = STATUS[rng.choice(3, n, p=[0.91, 0.08, 0.01])]
    base = np.datetime64("2026-12-01T00:00:00")
    placed = base + rng.integers(0, 30 * 86400, n).astype("timedelta64[s]")
    delivery = np.where(status == "delivered", rng.normal(38, 9, n).clip(12, 120) + (city == "Bengaluru") * 6, np.nan)
    return pa.table({
        "order_id": pa.array(np.arange(start, start + n, dtype=np.int64)),
        "restaurant_id": pa.array(rest.astype(np.int32)),
        "city": pa.array(city),
        "rider_id": pa.array(rng.integers(1, 2001, n).astype(np.int32)),
        "status": pa.array(status),
        "amount": pa.array(rng.uniform(120, 1400, n).round(2)),
        "placed_ts": pa.array(placed.astype("datetime64[us]")),
        "delivery_min": pa.array(delivery, mask=np.isnan(delivery)),
    })


def write(rows: int, out: Path | None = None, seed: int = 38) -> Path:
    out = out or ROOT / "data" / f"orders_{rows}.parquet"
    if out.exists():
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)
    step = 2_000_000
    first = batch(min(step, rows), 0, rng)
    with pq.ParquetWriter(out, first.schema, compression="zstd") as w:
        w.write_table(first, row_group_size=1_000_000)
        done = first.num_rows
        while done < rows:
            t = batch(min(step, rows - done), done, rng)
            w.write_table(t, row_group_size=1_000_000)
            done += t.num_rows
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--rows", type=int, default=1_000_000)
    a = ap.parse_args()
    p = write(a.rows)
    print(f"{p} {p.stat().st_size / 1e6:.1f} MB")
