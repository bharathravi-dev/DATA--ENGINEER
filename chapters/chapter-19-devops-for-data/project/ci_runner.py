"""Run the `run:` steps of GitHub Actions jobs locally, for learning: services become `docker run` containers,
`uses:` steps are printed and skipped (checkout and setup-python are what this machine already is), job/step env
and working-directory are honoured. Real runners: GitHub-hosted, self-hosted, or `act` (runs workflows in Docker).

    python ci_runner.py ci/github-workflows/ci.yml lint-test integration
"""
import os
import re
import shlex
import subprocess
import sys
import time
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent


def start_service(name, svc):
    cname = f"ci-svc-{name}"
    subprocess.run(["docker", "rm", "-f", cname], capture_output=True)
    cmd = ["docker", "run", "-d", "--name", cname]
    for k, v in svc.get("env", {}).items():
        cmd += ["-e", f"{k}={v}"]
    for p in svc.get("ports", []):
        cmd += ["-p", f"127.0.0.1:{p}"]
    cmd += shlex.split(svc.get("options", "")) + [svc["image"]]
    subprocess.run(cmd, check=True, capture_output=True)
    for _ in range(60):
        st = subprocess.run(["docker", "inspect", "-f", "{{.State.Health.Status}}", cname], capture_output=True, text=True).stdout.strip()
        if st in ("healthy", ""):
            break
        time.sleep(1)
    print(f"    service {name}: {svc['image']} ({st or 'started'})")
    return cname


def run_job(wf, job_id):
    job = wf["jobs"][job_id]
    print(f"\n=== job {job_id} (needs: {job.get('needs', '-')}) ===")
    services = [start_service(n, s) for n, s in job.get("services", {}).items()]
    workdir = job.get("defaults", {}).get("run", {}).get("working-directory", ".")
    ok = True
    try:
        for i, step in enumerate(job["steps"], 1):
            label = step.get("name") or step.get("uses") or step.get("run", "").splitlines()[0]
            if "uses" in step:
                print(f"  [{i}] {label}: uses {step['uses']} (skipped locally)")
                continue
            if re.search(r"\$\{\{", step["run"]):
                print(f"  [{i}] {label}: uses GitHub expressions, skipped locally")
                continue
            env = {**os.environ, **{k: str(v) for k, v in job.get("env", {}).items()}, **step.get("env", {})}
            cwd = ROOT / step.get("working-directory", workdir)
            t0 = time.time()
            r = subprocess.run(["bash", "-eo", "pipefail", "-c", step["run"]], cwd=cwd, env=env, capture_output=True, text=True)
            status = "ok" if r.returncode == 0 else f"FAILED ({r.returncode})"
            print(f"  [{i}] {label}: {status} in {time.time() - t0:.1f}s")
            last = [l for l in (r.stdout + r.stderr).splitlines() if l.strip() and not l.startswith("[notice]")][-3:]
            for l in last:
                print(f"        {l[:150]}")
            if r.returncode:
                ok = False
                break
    finally:
        for c in services:
            subprocess.run(["docker", "rm", "-f", c], capture_output=True)
    print(f"=== job {job_id}: {'success' if ok else 'failure'} ===")
    return ok


def main(path, job_ids):
    wf = yaml.safe_load(Path(path).read_text())
    on = wf.get(True, wf.get("on"))           # YAML 1.1 reads the key `on` as boolean True
    print(f"workflow '{wf['name']}', triggers: {list(on)}, jobs: {list(wf['jobs'])}")
    for j in job_ids:
        if not run_job(wf, j):
            print("stopping: later jobs need this one")
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2:]))
