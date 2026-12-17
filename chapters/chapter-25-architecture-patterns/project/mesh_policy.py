"""Federated governance as code (lesson 03): the platform checks every data product descriptor.

The domains own their products; the policies below are the small set ALL domains agreed on.
Usage: python mesh_policy.py products/        (exit code 1 if any product has an ERROR)
"""
import re
import sys
from pathlib import Path

import yaml

ALLOWED_FORMATS = {"delta", "iceberg"}              # open table formats only (lesson 05)
CLASSIFICATIONS = ["public", "internal", "confidential", "restricted"]
SEMVER = re.compile(r"^\d+\.\d+\.\d+$")
REQUIRED = ["name", "domain", "version", "owner", "contact", "description", "classification", "output_port", "slo"]


def load(folder):
    out = {}
    for p in sorted(Path(folder).glob("*.yaml")):
        d = yaml.safe_load(p.read_text())
        out[f"{d.get('domain')}.{d.get('name')}"] = d
    return out


def check_product(d):
    issues = []

    def err(m):
        issues.append(("ERROR", m))

    def warn(m):
        issues.append(("WARN", m))

    for k in REQUIRED:
        if not d.get(k):
            err(f"missing required field '{k}'")
    v = str(d.get("version", ""))
    if v and not SEMVER.match(v):
        err(f"version '{v}' is not semantic (MAJOR.MINOR.PATCH)")
    elif v.startswith("0."):
        warn("version 0.x: consumers should expect breaking changes")
    if d.get("classification") and d["classification"] not in CLASSIFICATIONS:
        err(f"unknown classification '{d['classification']}'")
    port = d.get("output_port") or {}
    if port.get("format") and port["format"] not in ALLOWED_FORMATS:
        err(f"output format '{port['format']}' not allowed (use {sorted(ALLOWED_FORMATS)})")
    if port.get("location") and not str(port["location"]).startswith("catalog."):
        err("output must be registered in the catalog, not a raw path (discoverable + governed)")
    cols = port.get("columns") or []
    if not cols:
        err("output port has no schema")
    for c in cols:
        if "pii" not in c:
            err(f"column '{c.get('name')}' has no pii flag")
        elif c["pii"] and not c.get("masking"):
            err(f"PII column '{c['name']}' has no masking policy")
    pii = any(c.get("pii") for c in cols)
    if pii and d.get("classification") in ("public", "internal"):
        err("contains PII but is classified below 'confidential'")
    slo = d.get("slo") or {}
    if "freshness_minutes" not in slo:
        err("no freshness SLO")
    if "completeness_pct" not in slo:
        warn("no completeness SLO")
    return issues


def check_graph(products):
    issues = []
    for key, d in products.items():
        for i in d.get("inputs") or []:
            if i not in products:
                issues.append(("ERROR", key, f"input '{i}' is not a registered product"))
    # cycle detection (DFS, three colours)
    colour = {k: 0 for k in products}
    stack = []

    def dfs(k):
        colour[k] = 1
        stack.append(k)
        for i in products[k].get("inputs") or []:
            if i not in products:
                continue
            if colour[i] == 1:
                cyc = stack[stack.index(i):] + [i]
                issues.append(("ERROR", k, "dependency cycle: " + " -> ".join(cyc)))
            elif colour[i] == 0:
                dfs(i)
        stack.pop()
        colour[k] = 2

    for k in products:
        if colour[k] == 0:
            dfs(k)
    return issues


def report(folder):
    products = load(folder)
    errors = 0
    print(f"{'product':<28} {'owner':<20} {'errors':>6} {'warns':>6}")
    per = {}
    for key, d in products.items():
        per[key] = check_product(d)
    for sev, key, msg in check_graph(products):
        per[key].append((sev, msg))
    for key, issues in per.items():
        e = sum(1 for s, _ in issues if s == "ERROR")
        w = len(issues) - e
        errors += e
        print(f"{key:<28} {str(products[key].get('owner') or '-'):<20} {e:>6} {w:>6}")
    for key, issues in per.items():
        for sev, msg in issues:
            print(f"  [{sev}] {key}: {msg}")
    return errors, per


if __name__ == "__main__":
    n, _ = report(sys.argv[1] if len(sys.argv) > 1 else "products")
    sys.exit(1 if n else 0)
