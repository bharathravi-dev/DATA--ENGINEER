"""Shared pytest fixtures."""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))          # make `import etl` work when running pytest from anywhere

VALID_STATUSES = ("DELIVERED", "SHIPPED", "CANCELLED", "PENDING")


@pytest.fixture
def make_workspace(tmp_path):
    """Build a temporary folder with orders.csv, customers.json and config.json, then return the config path."""

    def _make(order_rows: list[dict], customers: list[dict] | None = None, **config_overrides) -> Path:
        orders_path = tmp_path / "orders.csv"
        with open(orders_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=["order_id", "customer_id", "order_date", "amount", "status"])
            writer.writeheader()
            writer.writerows(order_rows)

        customers = customers if customers is not None else [
            {"customer_id": 1, "name": "Anil", "address": {"city": "Bangalore"}, "tags": ["premium"]},
            {"customer_id": 2, "name": "Bhavna", "address": {"city": "Mumbai"}},
        ]
        (tmp_path / "customers.json").write_text(json.dumps(customers), encoding="utf-8")

        config = {
            "orders_path": "orders.csv",
            "customers_path": "customers.json",
            "db_path": "out/warehouse.db",
            "rejects_path": "out/rejects.csv",
            "summary_path": "out/summary.json",
            "reject_threshold": 0.5,
            "valid_statuses": list(VALID_STATUSES),
            "date_formats": ["%Y-%m-%d"],
            **config_overrides,
        }
        config_path = tmp_path / "config.json"
        config_path.write_text(json.dumps(config), encoding="utf-8")
        return config_path

    return _make


@pytest.fixture
def good_rows():
    return [
        {"order_id": "1", "customer_id": "1", "order_date": "2026-01-05", "amount": "60800", "status": "DELIVERED"},
        {"order_id": "2", "customer_id": "2", "order_date": "2026-01-12", "amount": "800", "status": " delivered"},
        {"order_id": "3", "customer_id": "1", "order_date": "2026-02-03", "amount": "12000", "status": "SHIPPED"},
    ]
