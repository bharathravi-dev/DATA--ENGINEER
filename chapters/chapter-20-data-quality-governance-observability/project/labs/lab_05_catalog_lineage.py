"""Lab 05: a catalog with owners and PII classification, column-level lineage from SQL, tag propagation,
impact analysis, and OpenLineage events (the open standard Airflow, Spark, dbt and Marquez/DataHub use)."""
import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from openlineage.client import OpenLineageClient  # noqa: E402
from openlineage.client.event_v2 import InputDataset, Job, OutputDataset, Run, RunEvent, RunState  # noqa: E402
from openlineage.client.facet_v2 import column_lineage_dataset as cl  # noqa: E402
from openlineage.client.facet_v2 import schema_dataset  # noqa: E402
from openlineage.client.transport.file import FileConfig, FileTransport  # noqa: E402

import catalog  # noqa: E402
from common import WORK, con, title  # noqa: E402

c = con()
samples = {"raw_customers": c.sql("SELECT * FROM customers LIMIT 200").df().to_dict("list"),
           "raw_orders": c.sql("SELECT * FROM orders LIMIT 200").df().to_dict("list")}

title("1. classification: scan names and sample values for PII")
cat = catalog.build(samples)
for t in ("raw_customers", "raw_orders"):
    print(f"  {t:14s} owner {cat[t].owner:12s} tags {dict(sorted((k, sorted(v)) for k, v in cat[t].tags.items())) or '-'}")

title("2. column-level lineage parsed from the SQL models")
for name, t in cat.items():
    if t.layer == "raw":
        continue
    print(f"  {name}")
    for col, ups in t.upstream.items():
        tag = f"   <- tags {sorted(t.tags[col])}" if col in t.tags else ""
        print(f"     {col:15s} <- {', '.join(sorted(ups)) or '(computed, no column input)'}{tag}")

title("3. tags propagate: which published columns hold PII?")
for name, t in cat.items():
    if name.startswith("mart_") and t.tags:
        print(f"  {name}: {sorted(t.tags)} -> needs masking or a restricted grant before it's shared")
print("  mart_city_revenue has no PII columns: safe to share widely.")

title("4. impact analysis: the CRM team wants to change raw_customers.city")
for x in sorted(catalog.downstream(cat, "raw_customers.city")):
    print(f"  affected: {x}  (owner {cat[x.split('.')[0]].owner})")
print("  root cause direction: mart_customer_value.lifetime_value comes from", sorted(catalog.upstream(cat, "mart_customer_value.lifetime_value")))

title("5. OpenLineage: emit START/COMPLETE events for each model run")
log = WORK / "openlineage_events.jsonl"
log.unlink(missing_ok=True)
client = OpenLineageClient(transport=FileTransport(FileConfig(log_file_path=str(log), append=True)))
NS, PRODUCER = "foodrun://lakehouse", "https://example.com/foodrun-pipeline"
for name, t in cat.items():
    if t.layer == "raw":
        continue
    run = Run(runId=str(uuid.uuid4()))
    inputs = sorted({u.split(".")[0] for ups in t.upstream.values() for u in ups})
    fields = {col: cl.Fields(inputFields=[cl.InputField(namespace=NS, name=u.split(".")[0], field=u.split(".")[1])
                                          for u in sorted(ups)]) for col, ups in t.upstream.items()}
    out = OutputDataset(namespace=NS, name=name, facets={
        "schema": schema_dataset.SchemaDatasetFacet(fields=[schema_dataset.SchemaDatasetFacetFields(name=k) for k in t.columns]),
        "columnLineage": cl.ColumnLineageDatasetFacet(fields=fields)})
    for state in (RunState.START, RunState.COMPLETE):
        client.emit(RunEvent(eventType=state, eventTime=datetime.now(timezone.utc).isoformat(), run=run,
                             job=Job(namespace="foodrun", name=f"build_{name}"),
                             inputs=[InputDataset(namespace=NS, name=i) for i in inputs],
                             outputs=[out], producer=PRODUCER))
events = [json.loads(line) for line in log.read_text().splitlines()]
print(f"  {len(events)} events written to work/openlineage_events.jsonl")
e = events[-1]
print(f"  last: {e['eventType']} job={e['job']['name']} inputs={[i['name'] for i in e['inputs']]} "
      f"outputs={[o['name'] for o in e['outputs']]}")
print("  columnLineage of email:", e["outputs"][0]["facets"]["columnLineage"]["fields"].get("email"))
print("  In production: HttpTransport to Marquez / DataHub / a cloud catalog. Airflow, Spark and dbt have")
print("  OpenLineage integrations that emit these automatically; Unity Catalog captures lineage natively.")
