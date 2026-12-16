"""Parse a human-formatted Excel report into clean rows, and PROVE nothing was lost.

Steps that work on most partner spreadsheets:
  1. pick the sheet by name, not position (people add sheets)
  2. find the header row by looking for expected words, not by row number (people add title rows)
  3. flatten a two-row merged header ("Amount (INR)" over "Gross" -> amount_inr_gross)
  4. drop blank, subtotal, total and footnote rows
  5. parse dates that are sometimes Excel dates and sometimes day-first text
  6. parse amounts that are sometimes numbers and sometimes "1,234.50"
  7. reconcile: the parsed rows must add up to the report's own Grand Total
"""
from __future__ import annotations

import re
from datetime import date, datetime
from pathlib import Path

from openpyxl import load_workbook

EXPECTED = {"id", "date", "city"}


def slug(s) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(s or "").strip().lower()).strip("_")


def find_header(rows: list[tuple]) -> int:
    for i, r in enumerate(rows):
        words = {slug(c) for c in r if c is not None}
        if EXPECTED <= words:
            return i
    raise ValueError("header row not found")


def flatten_header(ws, top: list, sub: list) -> list[str]:
    """Merged cells: openpyxl only stores the value in the first cell of a merged range, so carry it right."""
    names, group = [], ""
    for t, s in zip(top, sub):
        group = slug(t) if t is not None else group
        names.append(f"{group}_{slug(s)}" if group else slug(s))
    return names


def parse_date(v) -> date:
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    return datetime.strptime(str(v).strip(), "%d/%m/%Y").date()  # India: day first. Never guess per row.


def parse_amount(v) -> float:
    if isinstance(v, (int, float)):
        return float(v)
    return float(str(v).replace(",", "").replace("₹", "").strip())


def parse(path: Path, sheet: str = "Orders", total_pattern: str = r"grand total") -> dict:
    """total_pattern: regex for the report's own total row. Partners word it differently, so make it a setting."""
    wb = load_workbook(path, data_only=True)  # data_only: formula results, not formulas
    ws = wb[sheet]
    rows = list(ws.iter_rows(values_only=True))
    h = find_header(rows)
    names = flatten_header(ws, list(rows[h - 1]), list(rows[h]))
    out, skipped, grand = [], {"blank": 0, "subtotal": 0, "footnote": 0}, None
    for r in rows[h + 1:]:
        first = str(r[0]).strip() if r[0] is not None else ""
        if not any(c is not None for c in r):
            skipped["blank"] += 1
        elif first.lower().startswith("subtotal"):
            skipped["subtotal"] += 1
        elif re.match(total_pattern, first, re.IGNORECASE):
            grand = parse_amount(r[names.index("amount_inr_gross")])
        elif first.startswith("*"):
            skipped["footnote"] += 1
        else:
            rec = dict(zip(names, r))
            out.append({
                "order_id": rec["order_id"], "order_date": parse_date(rec["order_date"]), "city": rec["outlet_city"],
                "outlet": rec["outlet_outlet_code"], "gross": parse_amount(rec["amount_inr_gross"]),
                "discount": parse_amount(rec["amount_inr_discount"]),
            })
    parsed_total = round(sum(x["gross"] for x in out), 2)
    return {"columns": names, "rows": out, "skipped": skipped, "grand_total": grand,
            "parsed_total": parsed_total, "reconciled": grand is not None and abs(parsed_total - grand) < 0.01}
