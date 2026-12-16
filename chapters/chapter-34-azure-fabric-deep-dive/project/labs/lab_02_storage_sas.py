"""Lab 02: ADLS-style landing on Azure Blob storage (Azurite), and SAS tokens.

OneLake (Fabric) and ADLS Gen2 are both Azure Storage underneath. This lab:
1. Lands each day's orders under a lakehouse-style layout:
   foodrun-lakehouse/Files/raw/orders/date=2026-12-01/orders.json
2. Reruns the landing: deterministic names overwrite, no duplicates
3. Issues a read-only SAS token that expires in 1 hour for one folder's blob,
   shows it can read but not write, and that an expired token is refused
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from azure.core.exceptions import ClientAuthenticationError, HttpResponseError, ResourceExistsError  # noqa: E402
from azure.storage.blob import BlobClient, BlobSasPermissions, BlobServiceClient, generate_blob_sas  # noqa: E402

from common import AZURITE, AZURITE_KEY, ist_date, make_orders  # noqa: E402

CONTAINER = "foodrun-lakehouse"


def land(svc: BlobServiceClient, orders) -> int:
    cc = svc.get_container_client(CONTAINER)
    by_day = defaultdict(list)
    for o in orders:
        by_day[ist_date(o["placed_at"])].append(o)
    for day, rows in sorted(by_day.items()):
        cc.upload_blob(f"Files/raw/orders/date={day}/orders.json",
                       "".join(json.dumps(r) + "\n" for r in rows), overwrite=True)
    return len(by_day)


def count(svc) -> tuple[int, int]:
    cc = svc.get_container_client(CONTAINER)
    blobs = list(cc.list_blobs(name_starts_with="Files/raw/orders/"))
    rows = sum(len(cc.download_blob(b.name).readall().splitlines()) for b in blobs)
    return len(blobs), rows


def main() -> dict:
    svc = BlobServiceClient.from_connection_string(AZURITE)
    try:
        svc.create_container(CONTAINER)
    except ResourceExistsError:
        pass
    orders = make_orders()
    land(svc, orders)
    first = count(svc)
    land(svc, orders)
    second = count(svc)
    print(f"1-2) landed {len(orders)} orders as {first[0]} blobs; after rerun: {second[0]} blobs, {second[1]} rows")
    for b in svc.get_container_client(CONTAINER).list_blobs(name_starts_with="Files/raw/orders/date=2026-12-0"):
        print(f"     {b.name}  {b.size:,} bytes")
        break

    name = "Files/raw/orders/date=2026-12-01/orders.json"
    account_url = svc.url.rstrip("/")
    now = datetime.now(timezone.utc)
    sas = generate_blob_sas("devstoreaccount1", CONTAINER, name, account_key=AZURITE_KEY,
                            permission=BlobSasPermissions(read=True), start=now - timedelta(minutes=5),
                            expiry=now + timedelta(hours=1))
    reader = BlobClient(account_url, CONTAINER, name, credential=sas)
    n = len(reader.download_blob().readall().splitlines())
    print(f"\n3) read-only SAS (1 hour): read {n} rows OK")
    try:
        reader.upload_blob(b"overwrite attempt", overwrite=True)
        write = "ALLOWED (wrong!)"
    except (HttpResponseError, ClientAuthenticationError) as e:
        write = f"refused ({e.status_code})"
    print(f"   write with the same token: {write}")
    expired = generate_blob_sas("devstoreaccount1", CONTAINER, name, account_key=AZURITE_KEY,
                                permission=BlobSasPermissions(read=True), start=now - timedelta(hours=2),
                                expiry=now - timedelta(hours=1))
    try:
        BlobClient(account_url, CONTAINER, name, credential=expired).download_blob().readall()
        exp = "ALLOWED (wrong!)"
    except (HttpResponseError, ClientAuthenticationError) as e:
        exp = f"refused ({e.status_code})"
    print(f"   expired token: {exp}")
    print("   In production prefer Entra ID (managed identities, RBAC) and user-delegation SAS over account keys.")
    return {"blobs": second[0], "rows": second[1], "read": n, "write": write, "expired": exp}


if __name__ == "__main__":
    main()
