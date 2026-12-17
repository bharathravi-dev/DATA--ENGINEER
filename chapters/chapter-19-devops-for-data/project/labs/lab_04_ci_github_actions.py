"""Lab 04: CI with GitHub Actions. Read the workflow (triggers, jobs, needs graph, permissions), run its
run-steps locally with ci_runner.py (Postgres service container included), then break the code the way a
pull request might and watch CI stop it."""
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import APP, HERE, sh  # noqa: E402

wf = yaml.safe_load((HERE / "ci/github-workflows/ci.yml").read_text())
print("== 1. the workflow ==")
print("    triggers:", list(wf[True]), "| default token permissions:", wf["permissions"])
for jid, job in wf["jobs"].items():
    uses = [s["uses"].split("@")[0] for s in job["steps"] if "uses" in s]
    print(f"    job {jid:16s} needs {str(job.get('needs', '-')):12s} steps {len(job['steps'])}  actions {uses}")
print("    graph: lint-test -> integration -> build-image ; terraform-check runs in parallel")

print("\n== 2. run lint-test and integration locally ==")
sh([sys.executable, str(HERE / "ci_runner.py"), str(HERE / "ci/github-workflows/ci.yml"), "lint-test", "integration"])

print("\n== 3. a pull request adds an unused import and a badly formatted line ==")
f = APP / "src/foodrun_etl/transform.py"
orig = f.read_text()
try:
    f.write_text(orig.replace("import csv\n", "import csv\nimport os\n").replace(
        "VALID_STATUSES = {", "VALID_STATUSES   =   {"))
    sh([sys.executable, str(HERE / "ci_runner.py"), str(HERE / "ci/github-workflows/ci.yml"), "lint-test", "integration"], check=False)
finally:
    f.write_text(orig)
print("""
With branch protection requiring the 'lint-test' and 'integration' checks, this PR can't be merged until fixed.
Run the same checks before pushing with pre-commit (see .pre-commit-config.yaml): fast feedback, green CI.""")
