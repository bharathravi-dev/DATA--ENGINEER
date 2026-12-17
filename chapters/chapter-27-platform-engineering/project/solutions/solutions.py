"""Checked solutions for Chapter 27 exercises marked ✅ (see lessons/12-solutions.md for the reasoning).
Run: python solutions/solutions.py   Every solution asserts its own answer."""
import hashlib
import json
import sys
from copy import deepcopy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "policies"))
import policies


def show(n, msg):
    print(f"  exercise {n:>2}: {msg}")


# ---- Exercise 2: a new policy rule: classification tag must be one of the allowed values -----------------------
ALLOWED = {"public", "internal", "confidential", "restricted"}


def deny_with_classification(plan):
    out = set(policies.deny(plan))
    for r in plan["resource_changes"]:
        if r["type"] == "aws_s3_bucket" and "create" in r["change"]["actions"]:
            c = ((r["change"].get("after") or {}).get("tags") or {}).get("classification")
            if c and c not in ALLOWED:
                out.add(f"{r['address']}: classification '{c}' is not one of {sorted(ALLOWED)}")
    return sorted(out)


plan = json.loads((ROOT / "infra/products/plan.json").read_text())
bad = deepcopy(plan)
for r in bad["resource_changes"]:
    if r["address"] == "module.orders_delivered.aws_s3_bucket.this":
        r["change"]["after"]["tags"]["classification"] = "secret-ish"
extra = set(deny_with_classification(bad)) - set(policies.deny(bad))
assert extra == {"module.orders_delivered.aws_s3_bucket.this: classification 'secret-ish' is not one of "
                 "['confidential', 'internal', 'public', 'restricted']"}
show(2, "classification rule adds exactly one violation for the bad tag")


# ---- Exercise 5: config layering with deep merge, and promotion checks ---------------------------------------
def deep_merge(base, override):
    out = deepcopy(base)
    for k, v in override.items():
        out[k] = deep_merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


defaults = {"spark": {"executors": 2, "memory": "4g"}, "alerts": {"pager": False}, "sample_pct": 5}
prod = {"spark": {"executors": 20}, "alerts": {"pager": True}, "sample_pct": 100}
cfg = deep_merge(defaults, prod)
assert cfg == {"spark": {"executors": 20, "memory": "4g"}, "alerts": {"pager": True}, "sample_pct": 100}
assert defaults["spark"]["executors"] == 2                       # base is not mutated
show(5, f"prod config = {cfg}")

# ---- Exercise 7: risk routing with hard stops ---------------------------------------------------------------
BASE = {"add column": 1, "new table": 2, "add PII column": 4, "partner share": 5}


def route(kind, classification, critical_consumers, checks_pass):
    s = BASE[kind] + {"internal": 0, "confidential": 1, "restricted": 2}[classification] + min(critical_consumers, 3)
    s += 0 if checks_pass else 2
    hard_stop = classification == "restricted" or BASE[kind] >= 4
    if s <= 3 and checks_pass and not hard_stop:
        return "auto"
    return "steward" if s <= 6 else "board"


assert route("add column", "internal", 0, True) == "auto"
assert route("add column", "restricted", 0, True) == "steward"      # score 3, but restricted never auto
assert route("add PII column", "internal", 0, True) == "steward"
assert route("partner share", "restricted", 2, True) == "board"
assert route("add column", "internal", 0, False) == "steward"       # failing checks never auto
show(7, "restricted data and PII never auto-approve, whatever the score")


# ---- Exercise 9: RACI validator -----------------------------------------------------------------------------
def raci_problems(matrix):
    probs = []
    for d, row in matrix.items():
        if row.count("A") != 1:
            probs.append((d, f"{row.count('A')} A"))
        if "R" not in row:
            probs.append((d, "no R"))
    return probs


assert raci_problems({"ok": "R A C I".split(), "two": "A A R I".split(), "none": "C A I I".split(),
                      "empty": "I I I I".split()}) == [("two", "2 A"), ("none", "no R"), ("empty", "0 A"),
                                                       ("empty", "no R")]
show(9, "validator finds 2 A, 0 A and missing R")


# ---- Exercise 11: plan an incremental vector refresh from content hashes --------------------------------------
def h(t):
    return hashlib.sha256(t.encode()).hexdigest()


def plan_refresh(old_hashes, docs):
    new = {d: h(t) for d, t in docs.items()}
    return dict(embed=sorted(d for d in new if old_hashes.get(d) != new[d]),
                delete=sorted(d for d in old_hashes if d not in new))


old = {"a": h("refund in 5 days"), "b": h("late coupon"), "c": h("gst invoice")}
p = plan_refresh(old, {"a": "refund in 5 days", "b": "late coupon after 45 min", "d": "wallet"})
assert p == {"embed": ["b", "d"], "delete": ["c"]}
show(11, f"refresh plan {p}")


# ---- Exercise 13: recall@k gate --------------------------------------------------------------------------
def recall_at_k(results, truth, k):
    return sum(t in r[:k] for r, t in zip(results, truth)) / len(truth)


def gate(current, candidate, max_drop=0.05):
    return candidate >= current - max_drop


truth = ["refund", "late", "gst", "tip"]
cur = [["refund", "x"], ["late", "y"], ["z", "gst"], ["tip", "q"]]
cand = [["refund", "x"], ["y", "z"], ["gst", "z"], ["q", "w"]]
r1, r2 = recall_at_k(cur, truth, 2), recall_at_k(cand, truth, 2)
assert (r1, r2) == (1.0, 0.5) and not gate(r1, r2) and gate(0.90, 0.86)
show(13, f"recall@2 current {r1:.0%}, candidate {r2:.0%} -> blocked")

# ---- Exercise 14: LLM cost with cache and routing ----------------------------------------------------------
PRICE = {"small": (0.15, 0.60), "large": (3.00, 15.00)}      # $/1M tokens, placeholders


def monthly(requests, tin, tout, hit_rate, hard_share):
    paid = requests * (1 - hit_rate)
    per = lambda m: tin / 1e6 * PRICE[m][0] + tout / 1e6 * PRICE[m][1]
    return paid * (hard_share * per("large") + (1 - hard_share) * per("small"))


naive = monthly(3_000_000, 1500, 300, 0, 1.0)
smart = monthly(3_000_000, 1500, 300, 0.30, 0.15)
assert round(naive) == 27000 and round(smart) == 3558
show(14, f"3M requests/month: ${naive:,.0f} naive vs ${smart:,.0f} with 30% cache hits and 15% on the large model")

# ---- Exercise 16: strangler cutover gate and rollback --------------------------------------------------------
routes = {"city_revenue": "legacy", "restaurant_payouts": "legacy"}


def cutover_gate(daily_diffs_pct, days_required=7, tolerance=0.01):
    recent = daily_diffs_pct[-days_required:]
    return len(recent) == days_required and all(abs(d) <= tolerance for d in recent)


assert cutover_gate([0.0] * 7) and not cutover_gate([0.0] * 6) and not cutover_gate([0, 0, 0, 0.5, 0, 0, 0])
routes["city_revenue"] = "new" if cutover_gate([0.0, 0.001, 0.0, 0.0, 0.0, 0.002, 0.0]) else "legacy"
routes["city_revenue"] = "legacy"            # regression found on day 3 after cutover: roll back = flip the route
assert routes == {"city_revenue": "legacy", "restaurant_payouts": "legacy"}
show(16, "gate needs 7 clean days; rollback is a routing change, not a redeploy")

# ---- Exercise 18: replicate vs query across clouds -------------------------------------------------------
EGRESS, STORAGE = 0.09, 0.023          # $/GB egress, $/GB-month storage (list-price style placeholders)
remote = 200 * 30 * 30 * EGRESS                     # 200 GB scanned 30x a day for 30 days
replica = (300 + 10 * 30) * EGRESS + 300 * STORAGE  # initial copy + daily deltas + storage
assert round(remote) == 16200 and round(replica) == 61
show(18, f"remote dashboards ${remote:,.0f}/month vs Gold replica ${replica:,.0f}/month")

print("all checked solutions pass")
