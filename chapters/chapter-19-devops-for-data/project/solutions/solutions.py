"""Checks for Chapter 19 exercises 6, 11, 14 and 20. Run from project/: python solutions/solutions.py
No Docker or emulator needed."""
import copy
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "app" / "src"))

import bundle_render  # noqa: E402
import k8s_policy  # noqa: E402
from foodrun_etl.transform import daily_city_revenue, parse_orders  # noqa: E402


def ex06_reject_ratio():
    """Exercise 6: which rows are rejected, and does the job pass --max-reject-ratio 0.05?"""
    csv_text = (
        "order_id,city,amount,status,ordered_at\n"
        "1,pune,100.00,delivered,2026-03-01T10:00:00\n"
        "2,Pune,-5,delivered,2026-03-01T10:05:00\n"
        "3,delhi,70.00,DELIVERED,2026-03-01T11:00:00\n"
        "3,delhi,70.00,delivered,2026-03-01T11:00:00\n"
        "4,mumbai,abc,delivered,2026-03-01T12:00:00\n"
        "5,mumbai,40.00,lost,2026-03-01T12:30:00\n"
        "6,pune,50.00,cancelled,2026-03-01T13:00:00\n"
    )
    good, bad = parse_orders(csv_text)
    ratio = len(bad) / (len(good) + len(bad))
    print("ex06 rejected:", [(r["order_id"], r["reason"]) for r in bad])
    print(f"ex06 reject ratio {ratio:.2f} -> {'exit 2 (job fails)' if ratio > 0.05 else 'ok'}")
    print("ex06 revenue:", {f"{k[1]}": str(v[1]) for k, v in daily_city_revenue(good).items()})
    assert [r["order_id"] for r in bad] == ["2", "3", "4", "5"] and ratio > 0.05


def ex11_job_guardrails(doc):
    """Exercise 11: extra rule, a Job/CronJob must set backoffLimit and activeDeadlineSeconds."""
    _, problems = k8s_policy.check(doc)
    kind, spec = doc.get("kind"), doc.get("spec", {})
    job_spec = spec if kind == "Job" else spec.get("jobTemplate", {}).get("spec", {}) if kind == "CronJob" else None
    if job_spec is not None:
        for field in ("backoffLimit", "activeDeadlineSeconds"):
            if field not in job_spec:
                problems.append(f"{kind} has no {field}")
    return problems


def ex11():
    good = [d for d in yaml.safe_load_all(open(ROOT / "k8s/foodrun-etl.yaml")) if d and d["kind"] == "CronJob"][0]
    bad = [d for d in yaml.safe_load_all(open(ROOT / "k8s/bad-job.yaml")) if d][0]
    print("ex11 good CronJob:", ex11_job_guardrails(good) or "ok")
    print("ex11 bad Job:", ex11_job_guardrails(bad))
    assert not ex11_job_guardrails(good) and "Job has no activeDeadlineSeconds" in ex11_job_guardrails(bad)


def ex14_test_target():
    """Exercise 14: add a 'test' target (production mode, its own catalog, 4 workers) without editing files."""
    original = yaml.safe_load
    cfg_path = ROOT / "bundle/databricks.yml"

    def patched(text):
        cfg = original(text)
        if isinstance(cfg, dict) and "targets" in cfg and text == cfg_path.read_text():
            t = copy.deepcopy(cfg["targets"]["prod"])
            t["workspace"]["host"] = "https://adb-3333333333333333.33.azuredatabricks.net"
            t["variables"] = {"catalog": "foodrun_test", "warehouse_id": "test-warehouse-id"}
            t["resources"]["jobs"]["foodrun_daily"]["job_clusters"][0]["new_cluster"]["num_workers"] = 4
            cfg["targets"]["test"] = t
        return cfg

    bundle_render.yaml.safe_load = patched
    try:
        r = bundle_render.render(ROOT / "bundle", "test")
    finally:
        bundle_render.yaml.safe_load = original
    job = r["resources"]["jobs"]["foodrun_daily"]
    workers = job["job_clusters"][0]["new_cluster"]["num_workers"]
    print(f"ex14 test target: name={job['name']} workers={workers} catalog={r['variables']['catalog']}")
    assert workers == 4 and r["variables"]["catalog"] == "foodrun_test" and not job["name"].startswith("[dev")


def ex20_promotion_rule():
    """Exercise 20: promote only an artifact that passed in the lower environment, same digest."""
    history = [
        {"env": "dev", "digest": "sha256:aaa", "smoke": "passed"},
        {"env": "test", "digest": "sha256:aaa", "smoke": "passed"},
        {"env": "dev", "digest": "sha256:bbb", "smoke": "failed"},
    ]
    order = ["dev", "test", "prod"]

    def can_promote(digest, target):
        lower = order[order.index(target) - 1]
        return any(h["env"] == lower and h["digest"] == digest and h["smoke"] == "passed" for h in history)

    checks = {("sha256:aaa", "prod"): can_promote("sha256:aaa", "prod"),
              ("sha256:bbb", "test"): can_promote("sha256:bbb", "test")}
    print("ex20 promotion:", checks)
    assert checks == {("sha256:aaa", "prod"): True, ("sha256:bbb", "test"): False}


if __name__ == "__main__":
    ex06_reject_ratio()
    ex11()
    ex14_test_target()
    ex20_promotion_rule()
    print("all solution checks passed")
