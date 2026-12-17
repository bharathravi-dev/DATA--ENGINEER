"""Lab 07 (lesson 07): build vs buy as numbers, then as a decision matrix.

A. 3-year total cost of ownership (TCO) for ingestion: build in-house, managed SaaS, self-hosted open source,
   across data volumes. ⚠️ VERIFY: every price below is an ILLUSTRATIVE ASSUMPTION, not a vendor quote.
   Replace them with real quotes and your own salary numbers before using this in a decision.
B. The same decision as a weighted matrix (decide.py) with a robustness check.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import decide
from common import title

A = dict(                       # ⚠️ illustrative assumptions (USD)
    connectors=25,
    fte_year=60_000,            # loaded cost of one data engineer for a year
    build_fte_per_connector=0.06,          # initial build effort
    build_maint_fte_per_connector=0.03,    # per year: API changes, schema drift, on-call
    build_infra_per_m_rows=0.40,           # compute + storage per million rows moved
    saas_price_per_m_rows=[(10, 300.0), (100, 120.0), (10**9, 60.0)],   # tiered, per million rows per month
    saas_platform_fee_month=500,
    oss_setup_fte=0.4,
    oss_ops_fte_year=0.35,                 # upgrades, scaling, connector bugs
    oss_infra_per_m_rows=0.90,             # less efficient than hand-built, more than SaaS markup
)


def saas_month(m_rows):
    cost, left, prev = 0.0, m_rows, 0
    for upto, price in A["saas_price_per_m_rows"]:
        band = min(left, upto - prev)
        cost += band * price
        left -= band
        prev = upto
        if left <= 0:
            break
    return cost + A["saas_platform_fee_month"]


def tco_3yr(m_rows_month):
    n, fte = A["connectors"], A["fte_year"]
    build = (n * A["build_fte_per_connector"] * fte
             + 3 * n * A["build_maint_fte_per_connector"] * fte
             + 36 * m_rows_month * A["build_infra_per_m_rows"])
    saas = 36 * saas_month(m_rows_month)
    oss = (A["oss_setup_fte"] * fte + 3 * A["oss_ops_fte_year"] * fte
           + 36 * m_rows_month * A["oss_infra_per_m_rows"])
    return dict(build=build, saas=saas, oss=oss)


title("A. 3-year TCO by monthly volume (millions of rows moved per month)")
print(f"  {'M rows/mo':>10} {'build':>12} {'managed SaaS':>14} {'self-hosted OSS':>16}  cheapest")
crossover = None
prev_cheapest = None
prev_vol = None
last_saas_vol = None
for vol in [2, 5, 10, 20, 50, 100, 200, 500, 1000]:
    t = tco_3yr(vol)
    cheapest = min(t, key=t.get)
    if prev_cheapest == "saas" and cheapest != "saas" and crossover is None:
        crossover, last_saas_vol = vol, prev_vol
    prev_cheapest, prev_vol = cheapest, vol
    print(f"  {vol:>10,} {t['build']:>12,.0f} {t['saas']:>14,.0f} {t['oss']:>16,.0f}  {cheapest}")
print(f"  Managed SaaS is cheapest at low volume (almost no people cost). Between {last_saas_vol}M and "
      f"{crossover}M rows/month its per-row price")
print("  overtakes the people cost of running open-source connectors yourself.")
print("  Build is never cheapest here because 25 connectors x maintenance is a lot of engineer time.")
print("  Sensitivity: halve fte_year (cheaper team) and build/OSS move earlier; that's why the answer")
print("  differs between a Bengaluru startup and a San Francisco one.")
cheap = dict(A)
A["fte_year"] = 30_000
t_half = tco_3yr(50)
A.update(cheap)
print(f"  at 50M rows/mo with fte_year=30,000: build {t_half['build']:,.0f}, saas {t_half['saas']:,.0f}, "
      f"oss {t_half['oss']:,.0f}")

title("B. The decision matrix (cost is one criterion of five)")
d = decide.load(ROOT / "decisions" / "ingestion.yaml")
decide.report(d)
print("  Common outcome in practice: buy for the 20 standard SaaS sources, build (or OSS) for the 5 odd ones.")
print("  A matrix per source group beats one all-or-nothing decision.")
