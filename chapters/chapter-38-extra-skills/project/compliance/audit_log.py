"""SOX-style change evidence: a tamper-evident deployment log and a segregation-of-duties check.

For SOX, auditors test IT general controls (ITGC) around systems that feed financial reports:
who changed what, was it approved, by someone else, and can the record be altered afterwards.
A data team meets that with: changes only through CI, an approval by a second person, and a log
that cannot be quietly edited. Here the log is a hash chain: each entry includes the hash of the
previous one. Editing an entry breaks its own hash. Recomputing that hash to hide the edit breaks
the next entry's link, and so on: to hide one edit you must rewrite every later entry. So the
latest hash is also published somewhere the editor cannot write (a daily anchor).

In production use an append-only store with retention lock (S3 Object Lock in compliance mode,
Azure immutable blob storage, GCS bucket lock) rather than a file you trust.
"""
from __future__ import annotations

import hashlib
import json

GENESIS = "0" * 64


def entry_hash(prev: str, body: dict) -> str:
    return hashlib.sha256((prev + json.dumps(body, sort_keys=True)).encode()).hexdigest()


class ChangeLog:
    def __init__(self):
        self.entries: list[dict] = []

    def append(self, **body) -> dict:
        prev = self.entries[-1]["hash"] if self.entries else GENESIS
        e = {"body": body, "prev": prev, "hash": entry_hash(prev, body)}
        self.entries.append(e)
        return e

    def verify(self) -> list[int]:
        """Indexes of entries whose chain is broken (empty list = intact)."""
        bad, prev = [], GENESIS
        for i, e in enumerate(self.entries):
            if e["prev"] != prev or e["hash"] != entry_hash(prev, e["body"]):
                bad.append(i)
            prev = e["hash"]
        return bad


def sod_violations(entries: list[dict], prod_targets=("prod",)) -> list[str]:
    """Production changes must have a ticket and an approver who is not the author or deployer."""
    out = []
    for i, e in enumerate(entries):
        b = e["body"]
        if b.get("target") not in prod_targets:
            continue
        if not b.get("ticket"):
            out.append(f"#{i} {b['change']}: no change ticket")
        if not b.get("approver"):
            out.append(f"#{i} {b['change']}: not approved")
        elif b["approver"] in (b.get("author"), b.get("deployer")):
            out.append(f"#{i} {b['change']}: approved by its own author/deployer ({b['approver']})")
    return out
