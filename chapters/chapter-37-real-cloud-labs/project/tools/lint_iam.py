"""Lint IAM policy JSON for the mistakes that turn a lab account into an incident.

Rules (each finding names the statement Sid):
  STAR_ACTION     "Action": "*" or "service:*"            -> list the actions you need
  STAR_RESOURCE   "Resource": "*" on a non-read action     -> allowed only with a Condition
  ADMIN           the AdministratorAccess shape (Action * on Resource *)
  PASSROLE_STAR   iam:PassRole on Resource "*"             -> privilege escalation path
  NOTACTION       Allow with NotAction                     -> allows everything not listed

    python tools/lint_iam.py aws/iam/*.json fixtures/bad_policy.json
Exit code 1 if any file has findings.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

READ_PREFIXES = ("Get", "List", "Describe")


def as_list(x) -> list:
    return x if isinstance(x, list) else [x]


def lint(policy: dict) -> list[str]:
    out = []
    for i, st in enumerate(as_list(policy.get("Statement", []))):
        sid = st.get("Sid", f"#{i}")
        if st.get("Effect") != "Allow":
            continue
        if "NotAction" in st:
            out.append(f"{sid}: NOTACTION allows every action not listed")
        actions = as_list(st.get("Action", []))
        resources = as_list(st.get("Resource", []))
        if "*" in actions and "*" in resources:
            out.append(f"{sid}: ADMIN Action * on Resource *")
            continue
        for a in actions:
            if a == "*" or a.endswith(":*"):
                out.append(f"{sid}: STAR_ACTION {a}")
        if "*" in resources and "Condition" not in st:
            writes = [a for a in actions if not a.split(":")[-1].startswith(READ_PREFIXES)]
            if writes:
                out.append(f"{sid}: STAR_RESOURCE on {', '.join(writes)} without a Condition")
        if "iam:PassRole" in actions and "*" in resources:
            out.append(f"{sid}: PASSROLE_STAR iam:PassRole on *")
    return out


def main(paths: list[str]) -> int:
    bad = 0
    for p in paths:
        findings = lint(json.loads(Path(p).read_text()))
        print(f"{p}: {'OK' if not findings else str(len(findings)) + ' findings'}")
        for f in findings:
            print("   ", f)
        bad += bool(findings)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
