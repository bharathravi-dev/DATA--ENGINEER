"""Unit tests for the pure transformation functions: fast, no files, no database."""

from __future__ import annotations

import pytest

from etl.transform import clean_order, parse_date, parse_int, transform_orders

STATUSES = ("DELIVERED", "SHIPPED", "CANCELLED", "PENDING")
FORMATS = ("%Y-%m-%d",)


@pytest.mark.parametrize("raw, expected, error_fragment", [
    ("60800", 60800, None),
    (" 800 ", 800, None),
    ("", None, "is empty"),
    (None, None, "is empty"),
    ("12a", None, "not an integer"),
    ("-5", None, "must be >= 0"),
])
def test_parse_int(raw, expected, error_fragment):
    errors: list[str] = []
    assert parse_int(raw, "amount", errors, minimum=0) == expected
    if error_fragment:
        assert len(errors) == 1 and error_fragment in errors[0]
    else:
        assert errors == []


@pytest.mark.parametrize("raw, ok", [
    ("2026-03-01", True),
    ("25/03/2026", False),     # not in the accepted formats
    ("2026-02-30", False),     # an impossible date
    ("", False),
])
def test_parse_date(raw, ok):
    errors: list[str] = []
    result = parse_date(raw, FORMATS, errors)
    assert (result is not None) == ok
    assert (errors == []) == ok


def test_clean_order_normalizes_values():
    row = {"order_id": "2", "customer_id": "2", "order_date": "2026-01-12", "amount": "800", "status": " delivered "}
    record, errors = clean_order(row, valid_statuses=STATUSES, date_formats=FORMATS)
    assert errors == []
    assert record == {"order_id": 2, "customer_id": 2, "order_date": "2026-01-12",
                      "amount": 800, "status": "DELIVERED"}


def test_clean_order_collects_all_errors():
    row = {"order_id": "11", "customer_id": "9", "order_date": "2026-03-27", "amount": "12a", "status": "LOST"}
    record, errors = clean_order(row, valid_statuses=STATUSES, date_formats=FORMATS, known_customers={1, 2})
    assert record is None
    joined = " | ".join(errors)
    assert "amount is not an integer" in joined
    assert "status is not allowed" in joined
    assert "customer_id 9 does not exist" in joined


def test_transform_orders_dedupes_and_quarantines(good_rows):
    rows = good_rows + [
        dict(good_rows[0]),                                        # an exact duplicate of order 1
        {"order_id": "9", "customer_id": "1", "order_date": "2026-03-25", "amount": "", "status": "PENDING"},
    ]
    result = transform_orders(enumerate(rows, start=2), valid_statuses=STATUSES, date_formats=FORMATS)
    assert result.rows_read == 5
    assert [r["order_id"] for r in result.clean] == [1, 2, 3]
    assert result.duplicates_removed == 1
    assert len(result.rejects) == 1
    assert result.rejects[0]["line"] == 6
    assert "amount is empty" in result.rejects[0]["errors"]
    assert result.reject_rate == pytest.approx(0.2)


def test_transform_orders_last_duplicate_wins(good_rows):
    updated = dict(good_rows[0], status="CANCELLED")
    result = transform_orders(enumerate([good_rows[0], updated], start=2),
                              valid_statuses=STATUSES, date_formats=FORMATS)
    assert len(result.clean) == 1
    assert result.clean[0]["status"] == "CANCELLED"


def test_transform_orders_empty_input():
    result = transform_orders([], valid_statuses=STATUSES, date_formats=FORMATS)
    assert result.clean == [] and result.rejects == [] and result.reject_rate == 0.0
