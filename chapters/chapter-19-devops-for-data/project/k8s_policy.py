"""Policy checks for Kubernetes manifests, the kind of rules teams enforce with Kyverno, OPA Gatekeeper or
conftest in CI. Checks every container in Pods, Jobs, CronJobs and Deployments."""
import re
import sys

import yaml

SECRETISH = re.compile(r"(password|passwd|secret|token|://[^:/\s]+:[^@\s]+@)", re.I)


def pod_specs(doc):
    kind, spec = doc.get("kind"), doc.get("spec", {})
    if kind == "Pod":
        yield spec
    elif kind in ("Job", "Deployment", "StatefulSet", "DaemonSet"):
        yield spec.get("template", {}).get("spec", {})
    elif kind == "CronJob":
        yield spec.get("jobTemplate", {}).get("spec", {}).get("template", {}).get("spec", {})


def check(doc):
    problems, name = [], f"{doc.get('kind')}/{doc.get('metadata', {}).get('name')}"
    if doc.get("kind") == "CronJob" and doc["spec"].get("concurrencyPolicy", "Allow") == "Allow":
        problems.append("CronJob allows overlapping runs (set concurrencyPolicy: Forbid)")
    for ps in pod_specs(doc):
        non_root = ps.get("securityContext", {}).get("runAsNonRoot")
        for c in ps.get("containers", []):
            img = c.get("image", "")
            if img.endswith(":latest") or ":" not in img.split("/")[-1]:
                problems.append(f"container {c['name']}: image '{img}' is not pinned (use a version tag or digest)")
            if "limits" not in c.get("resources", {}) or "requests" not in c.get("resources", {}):
                problems.append(f"container {c['name']}: no resource requests/limits")
            if not (non_root or c.get("securityContext", {}).get("runAsNonRoot")):
                problems.append(f"container {c['name']}: may run as root (set runAsNonRoot)")
            for e in c.get("env", []):
                if "value" in e and SECRETISH.search(str(e["value"])):
                    problems.append(f"container {c['name']}: env {e['name']} has a literal secret (use secretKeyRef)")
    return name, problems


def main(paths):
    failed = 0
    for p in paths:
        for doc in yaml.safe_load_all(open(p)):
            if not doc:
                continue
            name, problems = check(doc)
            if problems:
                failed += 1
                print(f"FAIL {p} {name}")
                for x in problems:
                    print(f"     - {x}")
            elif any(True for _ in pod_specs(doc)) or doc.get("kind") in ("CronJob",):
                print(f"ok   {p} {name}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
