"""Render a Databricks Asset Bundle for one target, roughly like `databricks bundle validate -t <target>`:
includes merged, target overrides deep-merged (lists of job clusters/tasks merged by their key), ${var.*} and
${bundle.*} substituted, and development-mode behaviour applied (name prefix, paused schedules).
For learning only; the real CLI validates far more (and against the workspace)."""
import copy
import glob
import re
import sys
from pathlib import Path

import yaml

KEYED = {"job_clusters": "job_cluster_key", "tasks": "task_key"}


def merge(a, b, key=None):
    if isinstance(a, dict) and isinstance(b, dict):
        out = copy.deepcopy(a)
        for k, v in b.items():
            out[k] = merge(out.get(k), v, k) if k in out else copy.deepcopy(v)
        return out
    if isinstance(a, list) and isinstance(b, list) and key in KEYED:
        kk, out = KEYED[key], copy.deepcopy(a)
        for item in b:
            match = next((i for i, x in enumerate(out) if x.get(kk) == item.get(kk)), None)
            if match is None:
                out.append(copy.deepcopy(item))
            else:
                out[match] = merge(out[match], item)
        return out
    return copy.deepcopy(b)


def render(bundle_dir, target, user="bharath@example.com"):
    root = Path(bundle_dir)
    cfg = yaml.safe_load((root / "databricks.yml").read_text())
    for pattern in cfg.get("include", []):
        for f in sorted(glob.glob(str(root / pattern))):
            cfg = merge(cfg, yaml.safe_load(Path(f).read_text()))
    t = cfg["targets"][target]
    variables = {k: v.get("default") for k, v in cfg.get("variables", {}).items()}
    variables.update(t.get("variables", {}))
    missing = [k for k, v in variables.items() if v is None]
    if missing:
        raise SystemExit(f"error: no value for variables {missing} in target {target}")
    res = merge(cfg.get("resources", {}), t.get("resources", {}))
    ctx = {"bundle.name": cfg["bundle"]["name"], "bundle.target": target, "workspace.current_user.userName": user,
           **{f"var.{k}": v for k, v in variables.items()}}

    def sub(x):
        if isinstance(x, str):
            return re.sub(r"\$\{([^}]+)\}", lambda m: str(ctx.get(m.group(1), m.group(0))), x)
        if isinstance(x, list):
            return [sub(i) for i in x]
        if isinstance(x, dict):
            return {k: sub(v) for k, v in x.items()}
        return x

    res = sub(res)
    if t.get("mode") == "development":
        for job in res.get("jobs", {}).values():
            job["name"] = f"[dev {user.split('@')[0]}] {job['name']}"
            if "schedule" in job:
                job["schedule"]["pause_status"] = "PAUSED"
    return {"target": target, "mode": t.get("mode"), "host": t["workspace"]["host"], "run_as": t.get("run_as", {"user": user}),
            "variables": variables, "resources": res}


if __name__ == "__main__":
    print(yaml.safe_dump(render(sys.argv[1], sys.argv[2]), sort_keys=False))
