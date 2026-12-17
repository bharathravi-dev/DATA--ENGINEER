"""Lab 07: Azure Data Factory concepts by running a real ADF pipeline definition (adf/pl_copy_city_orders.json)
through a small interpreter (adf_runner.py) against Azure Blob storage on Azurite:
linked service -> dataset -> activity, pipeline parameters, dynamic content expressions, Lookup + ForEach + Copy,
and a schedule trigger that passes yesterday's date."""
import csv
import io
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from adf_runner import Ctx, evaluate, run_pipeline  # noqa: E402
from common import CITIES, HERE, blob_service, orders  # noqa: E402
from datetime import date  # noqa: E402

svc = blob_service()
for c in svc.list_containers():
    svc.delete_container(c.name)
import time; time.sleep(1)  # noqa: E401,E702
for c in ["control", "landing", "lake"]:
    svc.create_container(c)

print("== setup: a control list of cities, and one CSV per city in the landing container (as a partner SFTP drop would) ==")
svc.get_blob_client("control", "cities.json").upload_blob(json.dumps([{"city": c} for c in CITIES]))
rows = orders(date(2026, 3, 1), 1000)
for city in CITIES:
    buf = io.StringIO(); w = csv.DictWriter(buf, fieldnames=list(rows[0].keys())); w.writeheader()
    w.writerows(r for r in rows if r["city"] == city)
    svc.get_blob_client("landing", f"{city}/orders_20260301.csv").upload_blob(buf.getvalue())
print("    landing:", [b.name for b in svc.get_container_client("landing").list_blobs()])

print("\n== the trigger computes runDate = yesterday of the scheduled time ==")
trig = json.loads((HERE / "adf" / "tr_daily_0200.json").read_text())
expr = trig["properties"]["pipelines"][0]["parameters"]["runDate"]
sched = "2026-03-02T02:00:00"
run_date = evaluate(expr.replace("trigger().scheduledTime", f"'{sched}'"), Ctx({}))
print(f"    {expr}\n    scheduledTime {sched} -> runDate {run_date}")

print("\n== dynamic content in the Copy activity, evaluated for item {city: 'Pune'} ==")
ctx = Ctx({"runDate": run_date, "sinkContainer": "lake"}, item={"city": "Pune"})
for e in ["@concat(item().city, '/orders_', formatDateTime(pipeline().parameters.runDate, 'yyyyMMdd'), '.csv')",
          "@concat('raw/orders/ingest_date=', pipeline().parameters.runDate, '/city=', toLower(item().city), '/orders.csv')"]:
    print(f"    {e}\n      -> {evaluate(e, ctx)}")

print("\n== run the pipeline ==")
pipeline = json.loads((HERE / "adf" / "pl_copy_city_orders.json").read_text())
copied = run_pipeline(pipeline, {"runDate": run_date}, svc)
landed = sum(len(svc.get_blob_client("lake", d["path"]).download_blob().readall().decode().splitlines()) - 1 for _, d, _ in copied)
print(f"\n    rows in lake/raw/orders/ingest_date={run_date}/: {landed} (source {len(rows)}) -> match: {landed == len(rows)}")
print("""
On Azure the same JSON is authored in ADF Studio (or deployed from git via ARM/Bicep/Terraform). The pieces:
  linked service = connection (storage account, SQL DB, via managed identity + Key Vault secrets)
  dataset        = a parameterized pointer to data in a linked service (container + path + format)
  activity       = Copy / Lookup / ForEach / If / Databricks notebook or job / stored procedure / web ...
  integration runtime = where it runs: Azure IR (managed), self-hosted IR (reach on-prem), Azure-SSIS IR
  trigger        = schedule, tumbling window (backfill-friendly, one run per window), storage event, custom event
⚠️ NOT RUN on Azure: adf_runner.py implements only what this pipeline uses.""")
