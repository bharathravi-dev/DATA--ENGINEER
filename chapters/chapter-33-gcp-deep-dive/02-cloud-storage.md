# 02: Cloud Storage: the Landing Zone

> Every GCP data platform starts with files in a bucket. Get the layout, naming, storage classes and access right, and loads, replays and costs stay simple.

**Code:** [project/labs/lab_02_gcs.py](project/labs/lab_02_gcs.py) · **Output:** [results/lab_02_gcs.txt](project/results/lab_02_gcs.txt)

---

## 1. The lab
```
objects under gs://foodrun-raw/orders/ (rows, bytes):
  dt=2026-12-01   166 rows   46,922 bytes
  ...
  dt=2026-12-07   143 rows   39,277 bytes
rows landed 1028; after rerun 1028 (objects 7 -> 7): deterministic names make reruns safe

lifecycle rules on the bucket:
  after    30 days -> NEARLINE
  after    90 days -> COLDLINE
  after  2555 days -> Delete

50 GB/day of raw files, 1 year kept: all Standard $365/month, with lifecycle $115/month (68% less)
```

## 2. Layout and naming
| Rule | Why |
|---|---|
| `gs://<bucket>/<source>/<table>/dt=YYYY-MM-DD/part-000.jsonl` | Hive-style prefixes: BigQuery external tables, Spark and Beam read partitions from the path |
| **Deterministic object names** (date + batch number, never `uuid()` or "now") | A rerun overwrites the same objects instead of adding duplicates |
| Say which date is in the path (UTC or IST) | FoodRun lands by UTC date; reports use IST. Mixing them moves late-evening orders to the wrong day |
| Separate buckets for raw, curated, temp | Different lifecycle, access and retention |
| Files of roughly 100 MB to 1 GB | Thousands of tiny files slow every reader and cost per operation |

Real GCS also has **preconditions**: `upload_from_string(..., if_generation_match=0)` only writes if the object doesn't exist yet, and returns HTTP 412 otherwise. That turns "create once" into a safe operation. The emulator ignores preconditions, so the lab relies on deterministic names.

## 3. Storage classes
| Class | Min. duration | Use |
|---|---|---|
| Standard | none | Hot data, anything read often |
| Nearline | 30 days | Read about once a month (last month's raw files) |
| Coldline | 90 days | Read about once a quarter (replays, audits) |
| Archive | 365 days | Legal retention you hope never to read |
Colder classes cost less to store, more to read (retrieval fees), and charge for the minimum duration if you delete early. **Autoclass** moves objects between classes automatically based on access, if you don't want to write rules.

## 4. Security and reliability
- **Uniform bucket-level access** (IAM only, no per-object ACLs) and **public access prevention** on every data bucket.
- Grant `roles/storage.objectCreator` to writers (can add, not read or delete) and `objectViewer` to readers.
- **Object versioning** or **soft delete** (default 7 days) to recover from mistakes; **retention policies** / **bucket lock** for compliance (write once, read many).
- **CMEK** (your Cloud KMS key) when policy requires you to control the encryption key.
- Event notifications (Pub/Sub or Eventarc) trigger loads when a file lands.
- Location: regional (cheapest, same region as compute), dual-region or multi-region (higher availability, replication).

## Check yourself
1. Why does a rerun of lab 02 not create duplicates, and what would break that?
2. Raw files are read daily for 7 days, then almost never. Which lifecycle rules would you set?
3. What does `if_generation_match=0` protect you from?

---

**Next:** [03: BigQuery Architecture](03-bigquery-architecture.md)
