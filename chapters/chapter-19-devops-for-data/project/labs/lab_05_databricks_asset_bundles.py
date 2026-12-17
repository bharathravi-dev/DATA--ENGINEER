"""Lab 05: Databricks Asset Bundles (DABs): jobs, clusters and code defined in YAML next to the code, deployed
per target (dev, prod) by the Databricks CLI from a laptop or CI. Without a workspace we render what each target
would deploy with bundle_render.py, a small stand-in for `databricks bundle validate`. ⚠️ deploy NOT RUN."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from bundle_render import render  # noqa: E402
from common import HERE  # noqa: E402

B = HERE / "bundle"
print("== 1. files ==")
for f in sorted(B.rglob("*")):
    if f.is_file():
        print("    bundle/" + str(f.relative_to(B)))

for target in ["dev", "prod"]:
    r = render(B, target)
    job = r["resources"]["jobs"]["foodrun_daily"]
    cl = job["job_clusters"][0]["new_cluster"]
    print(f"\n== 2. target {target} (mode: {r['mode']}) ==")
    print(f"    workspace      {r['host']}")
    print(f"    runs as        {r['run_as']}")
    print(f"    job name       {job['name']}")
    print(f"    schedule       {job['schedule']['quartz_cron_expression']} {job['schedule'].get('pause_status', 'UNPAUSED')}")
    print(f"    cluster        {cl['node_type_id']} x {cl['num_workers']} workers, {cl['azure_attributes']['availability']}")
    print(f"    catalog param  {job['tasks'][0]['notebook_task']['base_parameters']['catalog']}")
    print(f"    tasks          {' -> '.join(t['task_key'] for t in job['tasks'])}")
    print(f"    dbt command    {job['tasks'][2]['dbt_task']['commands'][1]}")

print("\n== 3. a target without a required variable fails validation ==")
import yaml  # noqa: E402
cfg = yaml.safe_load((B / "databricks.yml").read_text())
del cfg["targets"]["dev"]["variables"]
tmp = HERE / "work" / "bundle_missing_var"
tmp.mkdir(parents=True, exist_ok=True)
(tmp / "resources").mkdir(exist_ok=True)
(tmp / "databricks.yml").write_text(yaml.safe_dump(cfg))
(tmp / "resources" / "foodrun_daily.job.yml").write_text((B / "resources/foodrun_daily.job.yml").read_text())
try:
    render(tmp, "dev")
except SystemExit as e:
    print("   ", e)
print("""
In CI (lesson 04 / mini project): `databricks bundle validate -t prod` on every PR, `databricks bundle deploy -t prod`
after merge, authenticated as a service principal with OAuth (workload identity federation from GitHub Actions
avoids storing a secret). Bundles replace hand-clicked jobs: reviewable, versioned, the same in every workspace.""")
