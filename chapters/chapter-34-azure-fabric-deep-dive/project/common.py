"""Shared helpers for the Chapter 34 labs (Azure and Microsoft Fabric patterns, run locally).

Local stand-ins (infra/docker-compose.yml, started by infra/up.sh):
  Azurite      -> Azure Blob / ADLS-style storage (OneLake is ADLS Gen2 underneath)
  Event Hubs   -> the official Event Hubs emulator (Fabric Eventstreams can read Event Hubs)
  Kusto        -> the official Kusto emulator: the KQL engine behind Fabric Eventhouse and Azure Data Explorer
  SQL Server   -> T-SQL (Fabric Warehouse / Azure SQL dialect) and the FoodRun OLTP source
  Spark+Delta  -> Fabric Lakehouse notebooks (Spark 4 + Delta Lake, local mode)

    python common.py      # writes data/out/orders.jsonl
"""
from __future__ import annotations

import json
import os
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "data" / "out"
LAKE = ROOT / "data" / "lakehouse"          # local folder playing OneLake: Tables/ and Files/

AZURITE = ("DefaultEndpointsProtocol=http;AccountName=devstoreaccount1;"
           "AccountKey=Eby8vdM02xNOcqFlqUwJPLlmEtlCDXJ1OUzFT50uSRZ6IFsuFq2UVErCz4I6tq/K1SZFPTOtr/KBHBeksoGMGw==;"
           "BlobEndpoint=http://127.0.0.1:10000/devstoreaccount1;QueueEndpoint=http://127.0.0.1:10001/devstoreaccount1;")
AZURITE_KEY = "Eby8vdM02xNOcqFlqUwJPLlmEtlCDXJ1OUzFT50uSRZ6IFsuFq2UVErCz4I6tq/K1SZFPTOtr/KBHBeksoGMGw=="
EVENTHUBS = ("Endpoint=sb://localhost;SharedAccessKeyName=RootManageSharedAccessKey;"
             "SharedAccessKey=SAS_KEY_VALUE;UseDevelopmentEmulator=true;")
KUSTO_URL = "http://localhost:8080"
SQL = {"server": "localhost", "user": "sa", "password": os.environ.get("MSSQL_SA_PASSWORD", "FoodRun!Local2026")}

CITIES = ["Bengaluru", "Chennai", "Hyderabad", "Pune"]
MENU = {"masala dosa": 90.0, "idli": 50.0, "chicken biryani": 260.0, "veg biryani": 210.0,
        "paneer tikka": 220.0, "margherita pizza": 299.0, "filter coffee": 40.0, "gulab jamun": 60.0}
IST = timezone(timedelta(hours=5, minutes=30))


def make_orders(days: int = 7, seed: int = 34, start_id: int = 5000) -> list[dict]:
    rnd = random.Random(seed)
    orders, oid = [], start_id
    for d in range(days):
        day = datetime(2026, 12, 1 + d, tzinfo=IST)
        for _ in range(rnd.randint(130, 170)):
            oid += 1
            placed = day + timedelta(hours=rnd.choice([12, 13, 19, 20, 21, 22]), minutes=rnd.randint(0, 59))
            items = [{"sku": s, "qty": rnd.randint(1, 3), "price": MENU[s]}
                     for s in rnd.sample(list(MENU), rnd.randint(1, 4))]
            orders.append({"order_id": oid, "customer_id": rnd.randint(1, 600), "city": rnd.choice(CITIES),
                           "status": rnd.choices(["delivered", "cancelled"], [93, 7])[0],
                           "placed_at": placed.astimezone(timezone.utc).isoformat(),
                           "amount": round(sum(i["qty"] * i["price"] for i in items), 2), "items": items})
    return orders


def write_orders(orders: list[dict]) -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    p = OUT / "orders.jsonl"
    p.write_text("".join(json.dumps(o) + "\n" for o in orders))
    return p


def ist_date(ts: str) -> str:
    return datetime.fromisoformat(ts).astimezone(IST).date().isoformat()


def sql_conn(database: str = "master", autocommit: bool = True):
    import pymssql
    return pymssql.connect(database=database, autocommit=autocommit, **SQL)


def kusto():
    from azure.kusto.data import KustoClient, KustoConnectionStringBuilder
    return KustoClient(KustoConnectionStringBuilder.with_no_authentication(KUSTO_URL))


def spark(app: str = "fabric-notebook"):
    """A local Spark session with Delta Lake: the closest thing to a Fabric Lakehouse notebook."""
    from delta import configure_spark_with_delta_pip
    from pyspark.sql import SparkSession
    b = (SparkSession.builder.appName(app).master("local[2]")
         .config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension")
         .config("spark.sql.catalog.spark_catalog", "org.apache.spark.sql.delta.catalog.DeltaCatalog")
         .config("spark.sql.shuffle.partitions", "4")
         .config("spark.sql.session.timeZone", "UTC")
         .config("spark.ui.enabled", "false")
         .config("spark.ui.showConsoleProgress", "false")
         .config("spark.databricks.delta.snapshotPartitions", "2")
         .config("spark.sql.warehouse.dir", str(LAKE / "Tables")))
    s = configure_spark_with_delta_pip(b).getOrCreate()
    s.sparkContext.setLogLevel("ERROR")
    return s


if __name__ == "__main__":
    orders = make_orders()
    p = write_orders(orders)
    print(f"wrote {len(orders)} orders to {p.relative_to(ROOT)}; "
          f"delivered revenue ₹{sum(o['amount'] for o in orders if o['status'] == 'delivered'):,.2f}")
