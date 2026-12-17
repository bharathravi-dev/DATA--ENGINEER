"""Lab 07 (lessons 08 and 10): least privilege driven by data classification, plus audit.

1. Columns carry a classification (public < internal < confidential < restricted; PII flagged).
2. Roles get a clearance and, for PII, a purpose. Policies are generated from those, not hand-written per table.
3. DuckDB views enforce them: column masking and row filters per role.
4. An audit log of who read what finds unused grants (revoke them) and unusual reads (investigate).
"""
import hashlib
import hmac
import random
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import duckdb
import pandas as pd
from common import CITIES, title

LEVEL = {"public": 0, "internal": 1, "confidential": 2, "restricted": 3}
CATALOG = {   # table.column: (classification, pii)
    "orders.order_id": ("internal", False), "orders.city": ("public", False),
    "orders.amount": ("internal", False), "orders.customer_phone": ("confidential", True),
    "orders.customer_name": ("confidential", True), "orders.card_last4": ("restricted", True),
}
ROLES = {     # role: clearance, PII purposes, row filter
    "analyst":         dict(clearance="confidential", pii_purposes=[], row_filter=None),
    "finance_analyst": dict(clearance="restricted", pii_purposes=["refund_investigation"], row_filter=None),
    "support_pune":    dict(clearance="confidential", pii_purposes=["customer_support"], row_filter="city = 'Pune'"),
    "ml_training_sp":  dict(clearance="confidential", pii_purposes=[], row_filter=None),   # a service principal
}


def column_rule(role, col):
    cls, pii = CATALOG[f"orders.{col}"]
    r = ROLES[role]
    if LEVEL[cls] > LEVEL[r["clearance"]]:
        return "deny"
    if pii and not r["pii_purposes"]:
        return "mask"
    return "allow"


title("1-2. Policy matrix generated from classification + role")
cols = [c.split(".")[1] for c in CATALOG]
print(f"  {'role':<16}" + "".join(f"{c:>15}" for c in cols))
for role in ROLES:
    print(f"  {role:<16}" + "".join(f"{column_rule(role, c):>15}" for c in cols))
print("  Nobody wrote this matrix by hand. Classify a new column once, and every role's access follows.")

title("3. Enforce with views: masking and row filters")
rnd = random.Random(8)
orders = pd.DataFrame([{
    "order_id": i, "city": rnd.choice(CITIES), "amount": round(rnd.uniform(100, 1500), 2),
    "customer_phone": f"+91-98{rnd.randint(10_000_000, 99_999_999)}", "customer_name": f"Customer {i}",
    "card_last4": f"{rnd.randint(0, 9999):04d}"} for i in range(1, 2001)])
con = duckdb.connect()
con.register("orders_raw", orders)
MASK_KEY = b"demo-key-in-real-life-from-a-secret-manager"
# keyed hash (HMAC): a plain SHA-256 of a phone number can be reversed by hashing all 10^10 numbers
con.create_function("mask_hash", lambda s: hmac.new(MASK_KEY, s.encode(), hashlib.sha256).hexdigest()[:10], [str], str)
for role, r in ROLES.items():
    select = []
    for c in cols:
        rule = column_rule(role, c)
        if rule == "allow":
            select.append(c)
        elif rule == "mask":
            select.append(f"mask_hash({c}) AS {c}")       # joinable but not readable
    where = f" WHERE {r['row_filter']}" if r["row_filter"] else ""
    con.execute(f"CREATE VIEW orders_{role} AS SELECT {', '.join(select)} FROM orders_raw{where}")
for role in ROLES:
    df = con.execute(f"SELECT * FROM orders_{role} LIMIT 1").df()
    n = con.execute(f"SELECT COUNT(*) FROM orders_{role}").fetchone()[0]
    print(f"  {role:<16} rows {n:>5}  {df.iloc[0].to_dict()}")
assert "card_last4" not in con.execute("SELECT * FROM orders_support_pune LIMIT 1").df().columns
print("  In Unity Catalog / Snowflake / BigQuery the same thing is a column mask + row filter policy on the")
print("  table itself, so no one can bypass it by querying the raw table (they have no grant on it).")

title("4. Audit: who read what, and what that tells us")
GRANTS = {"analyst": ["orders", "riders", "payouts"], "finance_analyst": ["orders", "payouts", "refunds"],
          "support_pune": ["orders", "tickets"], "ml_training_sp": ["orders", "riders", "features"]}
people = {"analyst": ["asha", "ravi", "meena"], "finance_analyst": ["kiran"], "support_pune": ["sam", "lee"],
          "ml_training_sp": ["svc-train"]}
audit = []
for day in range(90):
    for role, users in people.items():
        for u in users:
            for _ in range(rnd.randint(2, 6)):
                table = rnd.choice([t for t in GRANTS[role] if t not in ("payouts",) or role != "analyst"])
                audit.append(dict(day=day, user=u, role=role, table=table, rows=rnd.randint(10, 500)))
# day 87: one support agent exports 40x the normal amount of customer data
audit += [dict(day=87, user="lee", role="support_pune", table="orders", rows=5000) for _ in range(8)]
# a human runs queries with the training service principal's credentials
audit += [dict(day=60, user="ravi", role="ml_training_sp", table="orders", rows=300)]
log = pd.DataFrame(audit)

used = log.groupby("role")["table"].apply(set).to_dict()
for role, tables in GRANTS.items():
    unused = sorted(set(tables) - used.get(role, set()))
    if unused:
        print(f"  unused grants: {role} -> {unused} (no reads in 90 days): revoke")
daily = log.groupby(["user", "day"])["rows"].sum().reset_index()
base = daily[daily["day"] < 80].groupby("user")["rows"].median()
recent = daily[daily["day"] >= 80].groupby("user")["rows"].max()
for u in recent.index:
    if recent[u] > 10 * base[u]:
        print(f"  unusual read volume: {u} read {recent[u]:,} rows in a day vs median {base[u]:,.0f}: investigate")
for _, r in log[(log["role"] == "ml_training_sp") & (log["user"] != "svc-train")].iterrows():
    print(f"  service principal misuse: human '{r['user']}' used ml_training_sp on day {r['day']}")
print("  Audit logs answer 'who read customer phone numbers last month?'. Keep them in a separate, append-only")
print("  account that data engineers can't edit (Ch 20 lesson 06).")
