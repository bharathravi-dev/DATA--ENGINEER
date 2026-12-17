"""Lab 06: Azure Blob Storage / ADLS Gen2 concepts on Azurite (Microsoft's local storage emulator):
containers and paths, why the hierarchical namespace (HNS) matters for Spark (directory rename), SAS tokens
that Azure really enforces, access tiers, and the abfss:// paths Databricks uses."""
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from azure.core.exceptions import HttpResponseError
from azure.storage.blob import ContainerClient, ContainerSasPermissions, generate_container_sas

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import AZURITE_CONN, blob_service, orders  # noqa: E402

svc = blob_service()
for c in svc.list_containers():
    svc.delete_container(c.name)
time.sleep(1)
lake = svc.create_container("lake")
print("== account devstoreaccount1, container 'lake' (in ADLS Gen2 a container is a 'file system') ==")

print("\n== 1. write a Spark-style job output: 200 part files under a temporary directory ==")
day = date(2026, 3, 1)
rows = orders(day, 2000)
for i in range(200):
    chunk = rows[i * 10:(i + 1) * 10]
    lake.upload_blob(f"silver/orders/_temporary/job-42/part-{i:05d}.json", "\n".join(map(str, chunk)), overwrite=True)
print("    blobs under silver/orders/_temporary/:", sum(1 for _ in lake.list_blobs(name_starts_with="silver/orders/_temporary/")))

print("\n== 2. 'commit' = rename the directory to its final name ==")
t0, ops = time.time(), 0
for b in list(lake.list_blobs(name_starts_with="silver/orders/_temporary/job-42/")):
    dst = b.name.replace("_temporary/job-42/", f"order_date={day}/")
    nb = lake.get_blob_client(dst)
    nb.start_copy_from_url(lake.get_blob_client(b.name).url)
    lake.delete_blob(b.name)
    ops += 2
print(f"    flat namespace (plain Blob storage): {ops} operations (copy + delete per blob), {time.time() - t0:.2f}s, NOT atomic:")
print("    a reader in the middle sees half the files; a crash leaves a mix of both directories.")
print("    ADLS Gen2 with hierarchical namespace: one metadata operation, atomic, regardless of file count.")
print("    That is why Spark/Databricks on Azure use ADLS Gen2 (HNS enabled) and abfss:// paths:")
print("      abfss://lake@foodrunlakeprod.dfs.core.windows.net/silver/orders/order_date=2026-03-01/")
print("    (Azurite emulates the Blob API only, not the dfs endpoint; the rename above is the flat-namespace path.)")

print("\n== 3. SAS token: read+list only, expires in 1 hour; Azure enforces it ==")
sas = generate_container_sas(account_name=svc.account_name, container_name="lake", account_key=svc.credential.account_key,
                             permission=ContainerSasPermissions(read=True, list=True),
                             expiry=datetime.now(timezone.utc) + timedelta(hours=1))
ro = ContainerClient.from_container_url(f"{lake.url}?{sas}")
print("    list with SAS:", sum(1 for _ in ro.list_blobs(name_starts_with="silver/")), "blobs")
try:
    ro.upload_blob("silver/hack.txt", b"x")
    print("    upload with SAS: allowed (unexpected)")
except HttpResponseError as e:
    print("    upload with SAS: refused ->", e.status_code, e.error_code)
print("    In production prefer Entra ID (managed identities + RBAC roles like 'Storage Blob Data Reader') over")
print("    account keys and SAS; if SAS is needed, use a user delegation SAS (signed by Entra ID, not the account key).")

print("\n== 4. access tiers ==")
b = lake.upload_blob("raw/orders/2025/archive_2025.json", b"old orders" * 1000, overwrite=True)
for tier in ["Cool", "Cold", "Archive"]:
    try:
        b.set_standard_blob_tier(tier)
        print(f"    set tier {tier:8s} -> {b.get_blob_properties().blob_tier}")
    except HttpResponseError as e:
        print(f"    set tier {tier:8s} -> emulator refused ({e.error_code}); works on Azure")
print("    Hot > Cool (30 days min) > Cold (90) > Archive (180, offline: rehydrate takes hours) ⚠️ VERIFY minimums.")
print("    Lifecycle management policies move blobs between tiers by age, like S3 lifecycle rules.")
