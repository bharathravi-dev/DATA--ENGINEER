"""Mini project (lesson 13): FoodRun NFR scorecard.

Reads nfr_spec.yaml (targets + evidence), checks every requirement with nfr.py and writes
results/nfr_scorecard.md: PASS / FAIL per requirement, with the numbers behind it.
It always exits 0: FAILs are review findings to fix (lesson 13 tasks); use --strict in CI to fail the build.
"""
import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import nfr

spec = yaml.safe_load((ROOT / "nfr_spec.yaml").read_text())
rows = []


def check(area, req, ok, detail):
    rows.append((area, req, "PASS" if ok else "FAIL", detail))


s = spec["scale"]
streams = {k: tuple(v) for k, v in spec["streams"].items()}
cap = spec["capacity"]
target = s["orders_per_day_target"]

raw = nfr.daily_bytes(target, streams)
lake_tb = nfr.lake_storage(raw, cap["compression_ratio"], cap["lake_years"]) / 1e12
check("capacity", f"lake storage at {target:,}/day for {cap['lake_years']} years <= {cap['lake_budget_tb']} TB",
      lake_tb <= cap["lake_budget_tb"], f"{lake_tb:.1f} TB")
eps, mbs = nfr.peak_rates(target, streams, s["peak_factor"])
need = nfr.partitions_needed(eps, mbs, cap["consumer_events_per_sec"], cap["partition_mb_per_sec"])
check("capacity", f"Kafka partitions planned ({cap['kafka_partitions_planned']}) cover target peak",
      need <= cap["kafka_partitions_planned"], f"need {need} (peak {eps:,.0f} ev/s, {mbs:.1f} MB/s)")

f = spec["freshness"]
tot = nfr.freshness_total(f["stages_sec"])
check("freshness", f"city-ops stages fit {f['city_ops_target_sec']} s with >= {f['margin_min_sec']} s margin",
      f["city_ops_target_sec"] - tot >= f["margin_min_sec"], f"stages {tot} s, margin {f['city_ops_target_sec'] - tot} s")

for name, slo in spec["reliability"]["slos"].items():
    budget = nfr.error_budget(slo["objective"], slo["window_days"])
    check("reliability", f"{name} SLO {slo['objective']:.1%} over {slo['window_days']} days",
          slo["measured"] >= slo["objective"],
          f"SLI {slo['measured']:.2%}, budget {budget:.1f} days-equivalent")

strategies = spec["reliability"]["dr_strategies"]
for tier, t in spec["reliability"]["dr_tiers"].items():
    st = strategies[t["strategy"]]
    rpo, rto = nfr.dr_worst_case(st, st["tb"])
    check("reliability", f"DR {tier} ({', '.join(t['tables'])}): RPO <= {t['rpo_min']} min, RTO <= {t['rto_min']} min",
          rpo <= t["rpo_min"] and rto <= t["rto_min"], f"{t['strategy']}: worst RPO {rpo:.0f} min, RTO {rto:.0f} min")

sec = spec["security"]
for bucket, pol in json.loads((ROOT / sec["buckets_file"]).read_text()).items():
    iss = nfr.lint_bucket_policy(pol)
    check("security", f"bucket {bucket} policy", not iss, ", ".join(iss) or "private endpoint only, TLS enforced")
check("cost", f"untagged spend <= {sec['max_untagged_spend_pct']}%",
      sec["measured_untagged_spend_pct"] <= sec["max_untagged_spend_pct"], f"{sec['measured_untagged_spend_pct']}%")
c = spec["cost"]
check("cost", f"cost per 1k orders <= {c['target_per_1k_orders']}", c["measured_per_1k_orders"] <= c["target_per_1k_orders"],
      f"{c['measured_per_1k_orders']}")

fails = [r for r in rows if r[2] == "FAIL"]
md = [f"# NFR scorecard: {spec['system']}", "", f"{len(rows) - len(fails)} of {len(rows)} requirements pass.", "",
      "| Area | Requirement | Result | Evidence |", "|---|---|---|---|"]
md += [f"| {a} | {r} | {'✅' if res == 'PASS' else '❌'} {res} | {d} |" for a, r, res, d in rows]
(ROOT / "results").mkdir(exist_ok=True)
(ROOT / "results" / "nfr_scorecard.md").write_text("\n".join(md) + "\n")
for a, r, res, d in rows:
    print(f"  {res:<4} {a:<11} {r}\n       {d}")
print(f"\n{len(rows) - len(fails)} of {len(rows)} pass; wrote results/nfr_scorecard.md")
sys.exit(1 if fails and "--strict" in sys.argv else 0)
