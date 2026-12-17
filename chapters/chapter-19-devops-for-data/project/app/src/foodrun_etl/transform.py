"""Pure transformation logic: no I/O, so it is easy to unit test."""

import csv
import io
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

VALID_STATUSES = {"delivered", "cancelled", "refunded"}


@dataclass(frozen=True)
class Order:
    order_id: int
    city: str
    amount: Decimal
    status: str
    order_date: str


def parse_orders(text: str) -> tuple[list[Order], list[dict]]:
    """Parse CSV text. Returns (valid orders, rejected rows with a reason). Duplicate order_ids keep the first row."""
    good, bad, seen = [], [], set()
    for row in csv.DictReader(io.StringIO(text)):
        try:
            o = Order(
                int(row["order_id"]),
                row["city"].strip().title(),
                Decimal(row["amount"]),
                row["status"].strip().lower(),
                row["ordered_at"][:10],
            )
        except (KeyError, ValueError, InvalidOperation) as e:
            bad.append({**row, "reason": f"parse error: {e.__class__.__name__}"})
            continue
        if o.amount <= 0:
            bad.append({**row, "reason": "non-positive amount"})
        elif o.status not in VALID_STATUSES:
            bad.append({**row, "reason": f"unknown status {o.status}"})
        elif o.order_id in seen:
            bad.append({**row, "reason": "duplicate order_id"})
        else:
            seen.add(o.order_id)
            good.append(o)
    return good, bad


def daily_city_revenue(orders: list[Order]) -> dict[tuple[str, str], tuple[int, Decimal]]:
    """(order_date, city) -> (delivered order count, delivered revenue)."""
    out: dict[tuple[str, str], list] = defaultdict(lambda: [0, Decimal("0")])
    for o in orders:
        if o.status == "delivered":
            out[(o.order_date, o.city)][0] += 1
            out[(o.order_date, o.city)][1] += o.amount
    return {k: (n, rev.quantize(Decimal("0.01"))) for k, (n, rev) in out.items()}
