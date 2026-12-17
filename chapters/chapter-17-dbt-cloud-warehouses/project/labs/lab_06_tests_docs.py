"""Lab 06: data tests (generic, custom generic, singular), unit tests, store_failures, source freshness, docs."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import DBT_DIR, dbt, ingest, q, reset  # noqa: E402

reset()
print("== clean data: dbt build ==")
dbt("build", show=["Done."])

print("\n== the ingestion tool lands 3 bad rows (negative amount, unknown status, unknown customer) ==")
ingest("bad")
out, code = dbt("test", "--select", "stg_orders", check=False)
for l in out:
    if ("FAIL" in l and "START" not in l) or l.startswith("Done."):
        print("    " + l.strip())
print(f"    exit code {code}: a CI job or Airflow task would fail here")

print("\n== store_failures: the failing rows are saved in schema test_failures ==")
for (t,) in q("select table_name from information_schema.tables where table_schema='test_failures' order by 1"):
    n = q(f'select count(*) from test_failures."{t}"')[0][0]
    if n:
        print(f"    test_failures.{t}: {n} row(s) -> {q(f'select * from test_failures.{chr(34)}{t}{chr(34)} limit 1')[0]}")

print("\n== unit test (fixed input rows -> expected output, no warehouse data needed) ==")
dbt("test", "--select", "test_type:unit", show=["PASS", "FAIL"])

print("\n== source freshness (_loaded_at vs now) ==")
out, _ = dbt("source", "freshness", check=False)
for l in out:
    if "freshness of" in l and ("WARN" in l or "ERROR" in l or "PASS" in l):
        print("    " + l.strip()[:110])
print("    (the sample data was 'loaded' in March 2026, so every source is stale today)")

reset()
dbt("build")
print("\n== docs: dbt docs generate writes manifest.json + catalog.json (dbt docs serve shows the site and lineage graph) ==")
dbt("docs", "generate", show=["Catalog written"])
cat = json.loads((DBT_DIR / "target/catalog.json").read_text())
man = json.loads((DBT_DIR / "target/manifest.json").read_text())
node = man["nodes"]["model.foodrun.fct_orders"]
print(f"    catalog: {len(cat['nodes'])} relations documented; manifest: {len(man['nodes'])} nodes, {len(man['exposures'])} exposure")
print(f"    fct_orders description (from a docs block): {node['description'].splitlines()[0]!r}")
print(f"    fct_orders depends on: {node['depends_on']['nodes']}")
