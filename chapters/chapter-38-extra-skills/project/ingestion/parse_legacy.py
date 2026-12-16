"""Legacy CSV and fixed-width mainframe files.

CSV from old Windows systems: not UTF-8, ';' delimiters, decimal commas. Decode explicitly:
reading cp1252 bytes as UTF-8 either crashes or, worse, silently produces mojibake ("CafÃ©").

Fixed-width files: no delimiters at all; a layout (a COBOL "copybook") says which character
positions hold which field. Header and trailer records carry control totals: always check them.
"""
from __future__ import annotations

import csv
import io
from pathlib import Path

from ingestion.make_messy_files import LAYOUT


def decode(raw: bytes) -> tuple[str, str]:
    for enc in ("utf-8-sig", "cp1252"):
        try:
            return raw.decode(enc), enc
        except UnicodeDecodeError:
            continue
    raise ValueError("unknown encoding")


def parse_csv(path: Path) -> dict:
    text, enc = decode(path.read_bytes())
    dialect = csv.Sniffer().sniff(text.splitlines()[0] + "\n" + text.splitlines()[1])
    rows = list(csv.DictReader(io.StringIO(text), dialect=dialect))
    for r in rows:
        r["amount"] = float(r["amount"].replace(".", "").replace(",", "."))  # 1.234,50 -> 1234.50
    return {"encoding": enc, "delimiter": dialect.delimiter, "rows": rows}


def parse_fixed(path: Path) -> dict:
    lines = path.read_text(encoding="ascii").splitlines()
    header, details, trailer = lines[0], lines[1:-1], lines[-1]
    if header[0] != "H" or trailer[0] != "T":
        raise ValueError("missing header or trailer record: file may be truncated")
    recs = []
    for ln in details:
        rec = {name: ln[start - 1:start - 1 + length] for name, start, length in LAYOUT}
        paise = int(rec["amount_paise"]) * (-1 if rec["sign"] == "-" else 1)
        recs.append({"txn_id": rec["txn_id"], "merchant_id": rec["merchant_id"], "txn_date": rec["txn_date"],
                     "amount": paise / 100, "currency": rec["currency"]})
    want_n = int(trailer[1:10])
    want_total = int(trailer[10:25]) * (-1 if trailer[25] == "-" else 1)
    got_total = sum(round(r["amount"] * 100) for r in recs)
    return {"business_date": header[14:22], "records": recs, "count_ok": want_n == len(recs),
            "total_ok": want_total == got_total, "total_inr": got_total / 100}
