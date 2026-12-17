"""Helpers for Chapter 18 labs: clients for the local emulators (moto for AWS, Azurite for Azure Blob) and
FoodRun sample data. Start the emulators first: ./emulators.sh start"""
import os
import random
from datetime import date, datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORK = HERE / "work"
AWS_ENDPOINT = os.environ.get("AWS_ENDPOINT", "http://127.0.0.1:5000")
REGION = "ap-south-1"
# fake credentials: moto accepts anything; never put real keys in code
os.environ.setdefault("AWS_ACCESS_KEY_ID", "testing")
os.environ.setdefault("AWS_SECRET_ACCESS_KEY", "testing")
os.environ.setdefault("AWS_DEFAULT_REGION", REGION)
# Azurite's well-known development account (public, documented by Microsoft; only works against the emulator)
AZURITE_CONN = ("DefaultEndpointsProtocol=http;AccountName=devstoreaccount1;"
                "AccountKey=Eby8vdM02xNOcqFlqUwJPLlmEtlCDXJ1OUzFT50uSRZ6IFsuFq2UVErCz4I6tq/K1SZFPTOtr/KBHBeksoGMGw==;"
                "BlobEndpoint=http://127.0.0.1:10000/devstoreaccount1;")
CITIES = ["Pune", "Chennai", "Mumbai", "Delhi", "Bengaluru"]


def aws(service):
    import boto3
    return boto3.client(service, endpoint_url=AWS_ENDPOINT, region_name=REGION)


def reset_aws():
    """Wipe all moto state (buckets, roles, catalog, streams)."""
    import urllib.request
    urllib.request.urlopen(urllib.request.Request(f"{AWS_ENDPOINT}/moto-api/reset", method="POST")).read()


def s3fs():
    from pyarrow import fs
    return fs.S3FileSystem(endpoint_override=AWS_ENDPOINT.replace("http://", ""), scheme="http", region=REGION,
                           access_key="testing", secret_key="testing")


def blob_service():
    from azure.storage.blob import BlobServiceClient
    return BlobServiceClient.from_connection_string(AZURITE_CONN)


def orders(day: date, n: int, seed: int = 0, first_id: int = 1):
    """n FoodRun orders for one day: dicts with order_id, city, restaurant_id, amount, status, ordered_at."""
    rng = random.Random(f"{day}-{seed}")
    out = []
    for i in range(n):
        t = datetime.combine(day, datetime.min.time()) + timedelta(seconds=rng.randrange(86400))
        out.append({"order_id": first_id + i, "city": rng.choice(CITIES), "restaurant_id": rng.randint(1, 40),
                    "amount": round(rng.uniform(80, 1500), 2), "status": rng.choices(["delivered", "cancelled"], [0.92, 0.08])[0],
                    "ordered_at": t.isoformat()})
    return out


def seed_curated(s3, bucket, days, n=2000, prefix="curated/orders"):
    """Write Hive-partitioned Parquet (order_date=/city=) for the given days. Returns all rows written."""
    import io
    import pyarrow as pa
    import pyarrow.compute as pc
    import pyarrow.parquet as pq
    allrows = []
    for d in days:
        rows = orders(d, n)
        allrows += rows
        tbl = pa.Table.from_pylist(rows)
        for city in sorted(set(tbl["city"].to_pylist())):
            part = tbl.filter(pc.equal(tbl["city"], city)).drop_columns(["city"])
            buf = io.BytesIO()
            pq.write_table(part, buf)
            s3.put_object(Bucket=bucket, Key=f"{prefix}/order_date={d}/city={city}/part-0.parquet", Body=buf.getvalue())
    return allrows
