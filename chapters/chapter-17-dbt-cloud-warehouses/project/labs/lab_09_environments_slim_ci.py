"""Lab 09: dev / ci / prod targets and "slim CI": a pull request builds and tests ONLY the models it changed
(plus everything downstream), deferring unchanged parents to production. This is how teams with hundreds of
dbt models keep CI fast and cheap on Snowflake / BigQuery / Databricks.

Steps:
  1. "prod" build, then keep its manifest.json (the production state)
  2. a pull request edits mart_city_daily_revenue (copy of the project, so the real one stays untouched)
  3. dbt ls --select state:modified+ --state prod_state       -> what changed
  4. clone prod into a CI database (file copy here; Snowflake: CREATE DATABASE ci CLONE prod, zero-copy)
  5. dbt build --select state:modified+ --defer --state prod_state --target ci
"""
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import DB, DBT_DIR, ENV, HERE, dbt, q, reset  # noqa: E402

WORK = HERE / "work"
STATE, PR, CI_DB = WORK / "prod_state", WORK / "pr_project", WORK / "ci.duckdb"
DBT = str(Path(sys.executable).parent / "dbt")


def pr_dbt(*args):
    env = dict(ENV, FOODRUN_CI_DUCKDB=str(CI_DB))
    r = subprocess.run([DBT, *args, "--project-dir", str(PR), "--profiles-dir", str(DBT_DIR)], cwd=PR, env=env,
                       capture_output=True, text=True)
    if r.returncode:
        print(r.stdout[-3000:])
        raise SystemExit("dbt failed")
    return r.stdout.splitlines()


print("== 1. production build, save its state ==")
reset()
dbt("build")
shutil.rmtree(STATE, ignore_errors=True)
STATE.mkdir(parents=True)
shutil.copy(DBT_DIR / "target" / "manifest.json", STATE / "manifest.json")
print("    saved", (STATE / "manifest.json").relative_to(HERE))

print("\n== 2. the pull request: add avg_order_value to mart_city_daily_revenue ==")
shutil.rmtree(PR, ignore_errors=True)
shutil.copytree(DBT_DIR, PR, ignore=shutil.ignore_patterns("target", "logs"))
f = PR / "models" / "marts" / "mart_city_daily_revenue.sql"
f.write_text(f.read_text().replace("round(sum(amount_rupees), 2)               as revenue",
                                   "round(sum(amount_rupees), 2)               as revenue,\n    round(avg(amount_rupees), 2)               as avg_order_value"))

print("\n== 3. what does the PR change? ==")
for l in pr_dbt("ls", "--select", "state:modified+", "--state", str(STATE), "--quiet"):
    print("    " + l)
print("    (every other model is unchanged, so CI does not need to build it)")

print("\n== 4. clone prod into the CI database ==")
shutil.copy(DB, CI_DB)
print("    copied", DB.name, "->", CI_DB.name, "(on Snowflake: zero-copy CLONE, on BigQuery: table clones / snapshots)")

print("\n== 5. slim CI build ==")
for l in pr_dbt("build", "--select", "state:modified+", "--defer", "--state", str(STATE), "--target", "ci"):
    if " OK " in l or " PASS " in l or "Done." in l:
        print("    " + l.split(" ", 1)[1].strip() if l[:2].isdigit() else "    " + l.strip())

import duckdb  # noqa: E402
cols = lambda path: [r[0] for r in duckdb.connect(str(path), read_only=True).execute(
    "select column_name from information_schema.columns where table_schema='marts' and table_name='mart_city_daily_revenue'").fetchall()]
print("\n    prod mart has avg_order_value?", "avg_order_value" in cols(DB))
print("    ci   mart has avg_order_value?", "avg_order_value" in cols(CI_DB))
print("""
In a real setup the orchestrator (GitHub Actions, dbt Cloud CI job) runs step 5 on every pull request, downloads
prod's manifest.json from the last deploy, and drops the CI schema when the PR closes. After merge, the deploy job
builds the same selection in prod. ⚠️ NOT RUN against a cloud warehouse here: only the DuckDB targets are real.""")
