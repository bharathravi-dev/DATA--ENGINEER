"""Lab 03: run a real job with spark-submit and see each parameter take effect.

spark-submit ships with pip-installed PySpark (pyspark/bin/spark-submit). The job itself is
labs/submit_job.py: it prints the configuration it actually received, so you can see the effect of every flag.
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pyspark

HERE = Path(__file__).resolve().parent
submit = shutil.which("spark-submit") or str(Path(pyspark.__file__).parent / "bin" / "spark-submit")
env = dict(os.environ, PYSPARK_PYTHON=sys.executable)

cmd = [
    submit,
    "--master", "local[2]",                       # cluster manager URL: yarn, k8s://..., spark://host:7077, local[N]
    "--name", "foodrun-daily-revenue",            # app name in the UI / history server
    "--driver-memory", "1g",                      # in client mode must be set here, not in code
    "--conf", "spark.sql.shuffle.partitions=8",
    "--conf", "spark.sql.adaptive.enabled=true",
    "--conf", "spark.executor.memory=2g",         # ignored in local mode (the driver is the executor) but shown in conf
    "--py-files", str(HERE / "submit_helpers.py"),  # extra Python modules shipped to executors
    str(HERE / "submit_job.py"),                  # the application
    "--run-date", "2026-03-01", "--rows", "200000"  # application arguments, after the script
]
print("== 1. The command ==")
short = [c if not c.startswith("/") else ".../" + Path(c).name for c in cmd]
lines, i = [short[0]], 1
while i < len(short):
    if short[i].startswith("--") and i + 1 < len(short) and not short[i + 1].startswith("--"):
        lines.append(f"{short[i]} {short[i + 1]}"); i += 2
    else:
        lines.append(short[i]); i += 1
print("    " + " \\\n      ".join(lines))
print("\n== 2. The job's own output ==")
out = subprocess.run(cmd, env=env, capture_output=True, text=True)
for line in out.stdout.splitlines():
    print("    " + line)
if out.returncode != 0:
    print(out.stderr[-3000:])
    sys.exit(out.returncode)
print(f"\n    exit code {out.returncode} (schedulers like Airflow/Workflows decide success from this)")

print("\n== 3. A failing job returns a non-zero exit code ==")
bad = subprocess.run(cmd[:-5] + [str(HERE / "submit_job.py"), "--run-date", "not-a-date"], env=env, capture_output=True, text=True)
print(f"    exit code {bad.returncode}; the job said: {[l for l in (bad.stdout + bad.stderr).splitlines() if 'bad --run-date' in l][0]}")
