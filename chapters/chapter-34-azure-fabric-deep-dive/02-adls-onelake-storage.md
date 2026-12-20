# 02: ADLS Gen2 and OneLake Storage

> Everything in Azure analytics lands in a storage account with a **hierarchical namespace** (ADLS Gen2), and in Fabric that account is **OneLake**. Get the layout, access and lifecycle right once and every engine benefits.

**Code:** [project/labs/lab_02_storage_sas.py](project/labs/lab_02_storage_sas.py) · **Output:** [results/lab_02_storage_sas.txt](project/results/lab_02_storage_sas.txt) (Azurite)

---

## 1. The lab
```
1-2) landed 1051 orders as 7 blobs; after rerun: 7 blobs, 1051 rows
     Files/raw/orders/date=2026-12-01/orders.json  46,037 bytes
3) read-only SAS (1 hour): read 163 rows OK
   write with the same token: refused (403)
   expired token: refused (403)
```
- Paths are **deterministic** (`date=YYYY-MM-DD/orders.json`) and uploads use `overwrite=True`, so a rerun replaces files instead of adding copies: still 7 blobs and 1,051 rows.
- The SAS token was scoped to one blob, read-only, one hour. Writing with it and using an expired token both got 403.

## 2. ADLS Gen2 vs plain Blob storage
| | Blob (flat) | ADLS Gen2 (hierarchical namespace on) |
|---|---|---|
| Folders | Prefixes only | Real directories |
| Rename / delete a folder | Copy + delete every blob | One atomic metadata operation |
| ACLs | Container level | POSIX ACLs per folder and file |
| Spark / Delta | Works, slower commits | What Delta and Spark expect (`abfss://`) |

Turn the hierarchical namespace on for any analytics account; you can't easily change it later.

## 3. OneLake specifics
- **One lake per tenant**, automatically. A lakehouse has `Tables/` (managed Delta tables, discovered automatically) and `Files/` (anything: raw JSON, CSV, images).
- **Shortcuts** point at data elsewhere (ADLS, S3, GCS, Dataverse, another workspace, on-prem through a gateway) without copying. Readers see one namespace; security of the target still applies.
- **Shortcut transformations** (GA 2026) turn files behind a shortcut (CSV, Parquet, JSON, Excel preview) into Delta tables automatically and keep them in sync.
- OneLake data is Delta Parquet. Fabric writes it with **V-Order**, a Parquet layout tuned for Power BI and SQL reads (lesson 04).

## 4. Access, from best to worst
| Method | Use for | Risk |
|---|---|---|
| **Managed identity + RBAC** (`Storage Blob Data Contributor`) | Services, pipelines, Fabric workspace identity | None to leak |
| **Entra user + RBAC/ACLs** | People and notebooks | Tied to a person |
| **User-delegation SAS** | Short-lived link for an outsider, signed with Entra credentials | Revocable, bounded |
| Service SAS / account SAS signed with the key | Legacy tools | Can't be revoked except by rotating the key |
| **Account key** | Never in app code | Full control of the account |

Turn off shared-key access (`allowSharedKeyAccess=false`) on production accounts and the last two options stop working, which is the point.

## 5. Tiers and lifecycle
| Tier | Use | Minimum days |
|---|---|---|
| Hot | Data read daily | none |
| Cool | Read monthly | 30 |
| Cold | Read rarely | 90 |
| Archive | Compliance copies; offline, hours to rehydrate | 180 |

A lifecycle rule in `azure_real/00_setup.sh` moves `raw/` to Cool after 30 days and deletes it after 365. Delta table folders stay Hot: Delta deletes old files itself through VACUUM, and tiering active Parquet files slows every query.

## 6. Network and protection
- **Private endpoints** put the account on your VNet; disable public access in production.
- **Soft delete** and **versioning** for blobs, plus **immutability** policies for regulated data.
- Encryption at rest is always on; **customer-managed keys** in Key Vault when compliance asks.

## Check yourself
1. Why does the lab's rerun not create duplicates, and how would a timestamp in the file name break that?
2. Why is a user-delegation SAS safer than a key-signed SAS?
3. Why not put Delta tables in the Cool tier?

---

**Next:** [03: Event Hubs and Streaming Ingestion](03-event-hubs-and-streaming-ingestion.md)
