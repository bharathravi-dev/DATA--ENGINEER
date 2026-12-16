"""Write small messy sample files: duplicates across files, bad rows, an unknown restaurant."""
import csv
import json
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "sample_data"

FILES = {
    "orders_2026-12-01.csv": [
        # order_id, restaurant_id, amount, order_ts (UTC), updated_at
        (1, 10, "250.00", "2026-12-01T05:00:00Z", "2026-12-01T05:00:00Z"),
        (2, 11, "400.00", "2026-12-01T19:00:00Z", "2026-12-01T19:00:00Z"),   # 00:30 IST on Dec 2
        (3, 10, "-5", "2026-12-01T06:00:00Z", "2026-12-01T06:00:00Z"),      # bad amount
    ],
    "orders_2026-12-02.csv": [
        (1, 10, "275.00", "2026-12-01T05:00:00Z", "2026-12-02T08:00:00Z"),  # update of order 1
        (4, 12, "300.00", "2026-12-02T07:00:00Z", "2026-12-02T07:00:00Z"),
        (5, 99, "150.00", "2026-12-02T08:00:00Z", "2026-12-02T08:00:00Z"),  # unknown restaurant
    ],
    "orders_2026-12-02_late.csv": [
        (4, 12, "300.00", "2026-12-02T07:00:00Z", "2026-12-02T07:00:00Z"),  # exact duplicate
        (6, 11, "", "2026-12-02T09:00:00Z", "2026-12-02T09:00:00Z"),        # missing amount
        (7, 11, "120.00", "not-a-time", "2026-12-02T10:00:00Z"),            # bad timestamp
    ],
}
RESTAURANTS = [{"restaurant_id": 10, "city": "Pune"}, {"restaurant_id": 11, "city": "Pune"},
               {"restaurant_id": 12, "city": "Goa"}]


def main() -> None:
    OUT.mkdir(exist_ok=True)
    for name, rows in FILES.items():
        with open(OUT / name, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["order_id", "restaurant_id", "amount", "order_ts", "updated_at"])
            w.writerows(rows)
    (OUT / "restaurants.json").write_text(json.dumps(RESTAURANTS, indent=1))
    print(f"wrote {len(FILES)} order files and restaurants.json to {OUT}")


if __name__ == "__main__":
    main()
