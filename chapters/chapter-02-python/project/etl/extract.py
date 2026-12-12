"""Extract: read raw records from files. No cleaning happens here; raw values stay as strings."""

from __future__ import annotations

import csv
import json
import logging
from pathlib import Path
from typing import Iterator

logger = logging.getLogger(__name__)


def read_csv_rows(path: Path) -> Iterator[tuple[int, dict]]:
    """Yield (line_number, row_dict) for each data row. Line 1 is the header.

    A generator, so even huge files are processed with constant memory.
    """
    with open(path, newline="", encoding="utf-8-sig") as f:      # utf-8-sig strips an Excel BOM if present
        reader = csv.DictReader(f)
        if reader.fieldnames is None:
            raise ValueError(f"{path} is empty")
        for line_no, row in enumerate(reader, start=2):
            yield line_no, row


def read_customers(path: Path) -> list[dict]:
    """Read customers.json and flatten the nested address and tags into flat records."""
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    customers = []
    for c in data:
        address = c.get("address") or {}
        customers.append({
            "customer_id": int(c["customer_id"]),
            "name": c["name"].strip(),
            "city": address.get("city"),
            "pincode": address.get("pincode"),
            "signup_date": c.get("signup_date"),
            "tags": "|".join(c.get("tags") or []),
        })
    logger.info("read %d customers from %s", len(customers), path.name)
    return customers
