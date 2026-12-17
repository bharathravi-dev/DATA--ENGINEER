"""Lab 04: check the orchestration definitions in ../orchestration/ without any cloud account.

We can't run Databricks Workflows, ADF, Step Functions or Composer locally, but we can do what a CI
pipeline would: parse every file, check the task graph has no cycles and no missing dependencies, and
print the run order. ⚠️ NOT RUN on the real services.
"""
import ast
import json
from graphlib import TopologicalSorter
from pathlib import Path

ORCH = Path(__file__).resolve().parent.parent / "orchestration"

print("== 1. Databricks Workflows job (Jobs API 2.1 JSON) ==")
job = json.loads((ORCH / "databricks_job.json").read_text())
graph = {t["task_key"]: {d["task_key"] for d in t.get("depends_on", [])} for t in job["tasks"]}
missing = {d for deps in graph.values() for d in deps} - graph.keys()
order = list(TopologicalSorter(graph).static_order())
print(f"    schedule: {job['schedule']['quartz_cron_expression']} ({job['schedule']['timezone_id']}), max_concurrent_runs={job['max_concurrent_runs']}")
print(f"    tasks: {len(graph)}, missing dependencies: {sorted(missing) or 'none'}")
print(f"    run order: {' -> '.join(order)}")
roots = [k for k, v in graph.items() if not v]
print(f"    run in parallel at the start: {roots}")
cl = job["job_clusters"][0]["new_cluster"]
print(f"    job cluster: autoscale {cl['autoscale']}, engine {cl['runtime_engine']}, {cl['aws_attributes']['availability']}")

print("\n== 2. Azure Data Factory pipeline ==")
adf = json.loads((ORCH / "adf_pipeline.json").read_text())
for a in adf["properties"]["activities"]:
    deps = ", ".join(f"{d['activity']} [{'/'.join(d['dependencyConditions'])}]" for d in a.get("dependsOn", [])) or "start"
    print(f"    {a['type']:18s} {a['name']:32s} after: {deps}")

print("\n== 3. AWS Step Functions state machine (ASL) ==")
asl = json.loads((ORCH / "step_functions.asl.json").read_text())
states = asl["States"]
reach, todo = set(), [asl["StartAt"]]
while todo:
    s = todo.pop()
    if s in reach:
        continue
    reach.add(s)
    st = states[s]
    todo += [st[k] for k in ("Next",) if k in st] + [c["Next"] for c in st.get("Catch", [])]
print(f"    states: {list(states)}")
print(f"    unreachable states: {sorted(set(states) - reach) or 'none'}")
for name, st in states.items():
    if st["Type"] == "Task":
        print(f"    {name:16s} {st['Resource'].split(':::')[1]:32s} retries={st.get('Retry', [{}])[0].get('MaxAttempts', 0)} on error -> {st.get('Catch', [{}])[0].get('Next', '-')}")

print("\n== 4. Python files (Composer DAG, Glue job): syntax check only ==")
for f in ["composer_dag.py", "glue_job.py"]:
    ast.parse((ORCH / f).read_text())
    print(f"    {f:20s} parses OK (imports need airflow / awsglue, so not executed)")
