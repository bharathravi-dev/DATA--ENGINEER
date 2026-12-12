"""Transform: validate and clean raw order rows.

All functions here are PURE (no files, no database, no clock), so they are easy to unit test.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Iterable


@dataclass
class TransformResult:
    clean: list[dict] = field(default_factory=list)
    rejects: list[dict] = field(default_factory=list)
    rows_read: int = 0
    duplicates_removed: int = 0

    @property
    def reject_rate(self) -> float:
        return len(self.rejects) / self.rows_read if self.rows_read else 0.0


def parse_int(raw: str | None, field_name: str, errors: list[str], *, minimum: int | None = None) -> int | None:
    """Parse an integer, appending a readable error message instead of raising."""
    value = (raw or "").strip()
    if not value:
        errors.append(f"{field_name} is empty")
        return None
    try:
        number = int(value)
    except ValueError:
        errors.append(f"{field_name} is not an integer: {value!r}")
        return None
    if minimum is not None and number < minimum:
        errors.append(f"{field_name} must be >= {minimum}: {number}")
        return None
    return number


def parse_date(raw: str | None, formats: Iterable[str], errors: list[str]) -> date | None:
    """Parse a date using the first matching format; records an error if none match."""
    value = (raw or "").strip()
    for fmt in formats:
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    errors.append(f"order_date has an unexpected format: {value!r}")
    return None


def clean_order(row: dict, *, valid_statuses: Iterable[str], date_formats: Iterable[str],
                known_customers: set[int] | None = None) -> tuple[dict | None, list[str]]:
    """Validate one raw row. Returns (clean_record, []) or (None, [error messages])."""
    errors: list[str] = []
    order_id = parse_int(row.get("order_id"), "order_id", errors, minimum=1)
    customer_id = parse_int(row.get("customer_id"), "customer_id", errors, minimum=1)
    order_date = parse_date(row.get("order_date"), date_formats, errors)
    amount = parse_int(row.get("amount"), "amount", errors, minimum=0)

    status = (row.get("status") or "").strip().upper()
    if status not in set(valid_statuses):
        errors.append(f"status is not allowed: {status!r}")

    if customer_id is not None and known_customers is not None and customer_id not in known_customers:
        errors.append(f"customer_id {customer_id} does not exist")

    if errors:
        return None, errors
    return {
        "order_id": order_id,
        "customer_id": customer_id,
        "order_date": order_date.isoformat(),
        "amount": amount,
        "status": status,
    }, []


def transform_orders(rows: Iterable[tuple[int, dict]], *, valid_statuses: Iterable[str],
                     date_formats: Iterable[str], known_customers: set[int] | None = None) -> TransformResult:
    """Clean every row, quarantine the bad ones, and dedupe on order_id (the last occurrence wins)."""
    result = TransformResult()
    by_id: dict[int, dict] = {}
    valid_statuses = tuple(valid_statuses)
    date_formats = tuple(date_formats)

    for line_no, row in rows:
        result.rows_read += 1
        record, errors = clean_order(row, valid_statuses=valid_statuses, date_formats=date_formats,
                                     known_customers=known_customers)
        if errors:
            result.rejects.append({"line": line_no, **{k: row.get(k) for k in row}, "errors": "; ".join(errors)})
            continue
        if record["order_id"] in by_id:
            result.duplicates_removed += 1
        by_id[record["order_id"]] = record          # dict keeps first-insertion order; the value is replaced

    result.clean = list(by_id.values())
    return result
