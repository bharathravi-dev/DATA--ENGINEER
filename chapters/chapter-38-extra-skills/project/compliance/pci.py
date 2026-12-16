"""Card data (PCI DSS v4.0.1 patterns): find card numbers, mask them, tokenize them.

FoodRun takes card payments. The rule that shapes the whole data platform: primary account
numbers (PANs) must not spread. Find them, keep the real PAN in one small, locked-down vault,
and give every other system a token.

  luhn_ok(pan)           the check-digit test every real card number passes
  find_pans(text)        13-19 digits (spaces/dashes allowed) that pass Luhn
  mask(pan)              at most the first 6 and last 4 digits may be displayed
  Vault                  random tokens, a keyed HMAC index for lookups, detokenize needs a role
"""
from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import sqlite3

PAN_RE = re.compile(r"(?<!\d)(?:\d[ -]?){12,18}\d(?!\d)")


def luhn_ok(number: str) -> bool:
    digits = [int(c) for c in number if c.isdigit()]
    if not 13 <= len(digits) <= 19:
        return False
    total = 0
    for i, d in enumerate(reversed(digits)):
        if i % 2 == 1:
            d = d * 2 - 9 if d > 4 else d * 2
        total += d
    return total % 10 == 0


def find_pans(text: str) -> list[str]:
    """Card numbers in free text (support tickets, logs, CSV dumps). Luhn removes most false hits."""
    return [re.sub(r"[ -]", "", m) for m in PAN_RE.findall(text) if luhn_ok(m)]


def mask(pan: str) -> str:
    d = re.sub(r"\D", "", pan)
    return d[:6] + "*" * (len(d) - 10) + d[-4:]


def redact_text(text: str) -> tuple[str, int]:
    """Replace every PAN in free text with its masked form. Returns (text, count)."""
    n = 0

    def sub(m: re.Match) -> str:
        nonlocal n
        if luhn_ok(m.group(0)):
            n += 1
            return mask(m.group(0))
        return m.group(0)
    return PAN_RE.sub(sub, text), n


class Vault:
    """A minimal token vault. In production this is a separate service (or a provider's vault)
    in its own network segment: the 'cardholder data environment'. Everything else sees tokens.

    - Tokens are random (not derived from the PAN), keep the last 4 digits for customer service,
      and are built to FAIL the Luhn check so no tool mistakes a token for a real card.
    - A keyed HMAC of the PAN is stored as an index, so the same card always gets the same token
      (joins and fraud features still work) without storing a plain hash, which could be brute-forced.
    """

    def __init__(self, key: bytes | None = None, path: str = ":memory:"):
        self.key = key or secrets.token_bytes(32)
        self.db = sqlite3.connect(path)
        self.db.execute("CREATE TABLE IF NOT EXISTS vault (token TEXT PRIMARY KEY, pan_hmac TEXT UNIQUE, pan TEXT)")
        self.db.execute("CREATE TABLE IF NOT EXISTS access_log (who TEXT, token TEXT, allowed INTEGER)")

    def _hmac(self, pan: str) -> str:
        return hmac.new(self.key, pan.encode(), hashlib.sha256).hexdigest()

    def tokenize(self, pan: str) -> str:
        pan = re.sub(r"\D", "", pan)
        if not luhn_ok(pan):
            raise ValueError("not a valid card number")
        h = self._hmac(pan)
        row = self.db.execute("SELECT token FROM vault WHERE pan_hmac = ?", (h,)).fetchone()
        if row:
            return row[0]
        while True:
            body = "".join(secrets.choice("0123456789") for _ in range(len(pan) - 4))
            token = body + pan[-4:]
            if not luhn_ok(token) and token != pan:
                break
        self.db.execute("INSERT INTO vault VALUES (?, ?, ?)", (token, h, pan))
        return token

    def detokenize(self, token: str, who: str, roles: set[str]) -> str:
        allowed = "payments-settlement" in roles
        self.db.execute("INSERT INTO access_log VALUES (?, ?, ?)", (who, token, int(allowed)))
        if not allowed:
            raise PermissionError(f"{who} may not detokenize")
        row = self.db.execute("SELECT pan FROM vault WHERE token = ?", (token,)).fetchone()
        if not row:
            raise KeyError(token)
        return row[0]
