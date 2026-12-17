"""Lab 02 (lesson 02): environment layout: dev / test / prod as layered config, checked before promotion.

1. One base config + small per-environment overlays (what differs is explicit and reviewable).
2. Promotion checks: prod must not point at dev resources, must use its own account/workspace,
   only allowed keys may differ between test and prod, no secrets in config.
3. Data in non-prod: a masked, sampled copy of prod for test, synthetic data for dev.
"""
import copy
import hashlib
import hmac
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd
from common import order_events, title

BASE = dict(
    pipeline="orders_silver", schedule="0 2 * * *", cluster=dict(workers=2, node="m6i.xlarge", spot=True),
    source=dict(jdbc_host="orders-db.{env}.internal", secret_ref="kv://{env}/orders-db-password"),
    lake=dict(account="foodrun{env}lake", catalog="{env}"), alerts=dict(channel="#data-alerts-{env}", page=False),
    data=dict(mode="synthetic"),
)
OVERLAYS = {
    "dev": dict(cluster=dict(workers=1), schedule=None),
    "test": dict(data=dict(mode="masked_sample", sample_pct=5)),
    "prod": dict(cluster=dict(workers=8, spot=False), alerts=dict(page=True), data=dict(mode="real")),
}
ALLOWED_TEST_PROD_DIFF = {"cluster.workers", "cluster.spot", "alerts.page", "alerts.channel", "data.mode",
                          "data.sample_pct", "source.jdbc_host", "source.secret_ref", "lake.account", "lake.catalog"}


def merge(base, over):
    out = copy.deepcopy(base)
    for k, v in over.items():
        out[k] = merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def render(env):
    cfg = merge(BASE, OVERLAYS[env])

    def fmt(x):
        if isinstance(x, dict):
            return {k: fmt(v) for k, v in x.items()}
        return x.format(env=env) if isinstance(x, str) else x
    return fmt(cfg)


def flat(d, prefix=""):
    out = {}
    for k, v in d.items():
        if isinstance(v, dict):
            out.update(flat(v, f"{prefix}{k}."))
        else:
            out[f"{prefix}{k}"] = v
    return out


title("1. Rendered configs")
cfgs = {e: render(e) for e in OVERLAYS}
keys = sorted(set().union(*[flat(c).keys() for c in cfgs.values()]))
print(f"  {'key':<20}" + "".join(f"{e:>34}" for e in cfgs))
for k in keys:
    vals = [str(flat(cfgs[e]).get(k)) for e in cfgs]
    if len(set(vals)) > 1:
        print(f"  {k:<20}" + "".join(f"{v:>34}" for v in vals))
print("  (only keys that differ are shown; everything else is identical by construction)")


def promotion_checks(test, prod):
    issues = []
    fp = flat(prod)
    for k, v in fp.items():
        if isinstance(v, str) and re.search(r"\b(dev|test)\b|dev\.|test\.|{dev|foodrundev|foodruntest", v):
            issues.append(f"prod {k} points at a non-prod resource: {v}")
        if isinstance(v, str) and re.search(r"password=|AKIA|dapi[0-9a-f]{8}", v):
            issues.append(f"prod {k} contains a secret value (use a secret reference)")
    diff = {k for k in set(flat(test)) | set(fp) if flat(test).get(k) != fp.get(k)}
    for k in sorted(diff - ALLOWED_TEST_PROD_DIFF):
        issues.append(f"{k} differs between test and prod ({flat(test).get(k)} vs {fp.get(k)}): prod would run untested config")
    return issues


title("2. Promotion checks: test -> prod")
print(f"  rendered prod: {promotion_checks(cfgs['test'], cfgs['prod']) or 'all checks pass'}")
bad = copy.deepcopy(cfgs["prod"])
bad["lake"]["catalog"] = "dev"                                      # a copy-paste from the dev config
bad["schedule"] = "*/5 * * * *"                                     # hand-edited in prod only
bad["source"]["secret_ref"] = "jdbc:postgresql://orders-db.prod.internal/app?user=etl&password=hunter2"
for i in promotion_checks(cfgs["test"], bad):
    print(f"  BLOCK {i}")
print("  Accounts/workspaces per environment give a hard boundary too: a dev identity has no grant in prod.")

title("3. Data in non-prod")
prod = pd.DataFrame(order_events(4_000, seed=2, days=1))[["order_id", "city", "amount", "type"]]
prod["customer_phone"] = [f"+91-98{i:08d}" for i in prod["order_id"]]
KEY = b"test-env-masking-key-from-secret-manager"
test = prod.sample(frac=0.05, random_state=1).copy()
test["customer_phone"] = [hmac.new(KEY, p.encode(), hashlib.sha256).hexdigest()[:12] for p in test["customer_phone"]]
print(f"  prod {len(prod):,} rows -> test: {len(test)} rows (5% sample), phones masked, e.g. {test['customer_phone'].iloc[0]}")
mix = pd.DataFrame({"prod": prod["type"].value_counts(normalize=True), "test": test["type"].value_counts(normalize=True)})
print("  event-type mix, prod vs test sample: " + ", ".join(f"{t} {r['prod']:.0%}/{r['test']:.0%}" for t, r in mix.iterrows()))
print("  dev gets synthetic data (common.order_events): engineers never need prod PII to write code.")
print("  Masking keys differ per environment, so test hashes can't be joined back to prod hashes.")
