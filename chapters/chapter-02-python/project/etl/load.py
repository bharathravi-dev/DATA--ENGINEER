"""Load: write clean data to SQLite (idempotent upserts), rejects to CSV, and the run summary to JSON."""

from __future__ import annotations

import csv
import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

SCHEMA = """
CREATE TABLE IF NOT EXISTS customers (
    customer_id  INTEGER PRIMARY KEY,
    name         TEXT NOT NULL,
    city         TEXT,
    pincode      TEXT,
    signup_date  TEXT,
    tags         TEXT
);
CREATE TABLE IF NOT EXISTS orders (
    order_id     INTEGER PRIMARY KEY,
    customer_id  INTEGER NOT NULL,
    order_date   TEXT NOT NULL,
    amount       INTEGER NOT NULL CHECK (amount >= 0),
    status       TEXT NOT NULL,
    loaded_at    TEXT NOT NULL
);
"""

UPSERT_CUSTOMER = """
INSERT INTO customers (customer_id, name, city, pincode, signup_date, tags)
VALUES (:customer_id, :name, :city, :pincode, :signup_date, :tags)
ON CONFLICT(customer_id) DO UPDATE SET
    name = excluded.name, city = excluded.city, pincode = excluded.pincode,
    signup_date = excluded.signup_date, tags = excluded.tags
"""

UPSERT_ORDER = """
INSERT INTO orders (order_id, customer_id, order_date, amount, status, loaded_at)
VALUES (:order_id, :customer_id, :order_date, :amount, :status, :loaded_at)
ON CONFLICT(order_id) DO UPDATE SET
    customer_id = excluded.customer_id, order_date = excluded.order_date,
    amount = excluded.amount, status = excluded.status, loaded_at = excluded.loaded_at
"""


@contextmanager
def connect(db_path: Path) -> Iterator[sqlite3.Connection]:
    """Open the database inside a transaction: commit on success, roll back on any error."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    try:
        conn.executescript(SCHEMA)
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def upsert_customers(conn: sqlite3.Connection, customers: list[dict]) -> int:
    conn.executemany(UPSERT_CUSTOMER, customers)
    return len(customers)


def upsert_orders(conn: sqlite3.Connection, orders: list[dict], loaded_at: str) -> int:
    conn.executemany(UPSERT_ORDER, [{**o, "loaded_at": loaded_at} for o in orders])
    return len(orders)


def quality_checks(conn: sqlite3.Connection) -> list[str]:
    """Data tests run against the loaded tables. Returns a list of problems (empty = all good)."""
    problems = []
    (orphans,) = conn.execute(
        "SELECT COUNT(*) FROM orders o LEFT JOIN customers c ON c.customer_id = o.customer_id "
        "WHERE c.customer_id IS NULL").fetchone()
    if orphans:
        problems.append(f"{orphans} orders reference unknown customers")
    (negative,) = conn.execute("SELECT COUNT(*) FROM orders WHERE amount < 0").fetchone()
    if negative:
        problems.append(f"{negative} orders have negative amounts")
    (total,) = conn.execute("SELECT COUNT(*) FROM orders").fetchone()
    if total == 0:
        problems.append("orders table is empty")
    return problems


def write_rejects(path: Path, rejects: list[dict]) -> None:
    """Write the quarantined rows (with their error reasons) for someone to investigate."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = ["line", "order_id", "customer_id", "order_date", "amount", "status", "errors"]
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rejects)


def write_json_atomic(path: Path, obj: dict) -> None:
    """Write to a temp file, then rename, so readers never see a half-written file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=2, default=str), encoding="utf-8")
    os.replace(tmp, path)
