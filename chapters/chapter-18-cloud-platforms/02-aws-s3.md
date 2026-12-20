# 02: AWS S3 for Data Lakes

> S3 is the foundation of every AWS data platform. Learn how keys and prefixes work, how to lay data out so engines can prune it, how storage classes and lifecycle rules cut cost, and the security defaults every lake bucket needs.

## What you'll learn
- Buckets, keys, prefixes; consistency
- Partitioned (Hive-style) layout and partition pruning
- The small-files problem
- Storage classes and lifecycle rules
- Versioning, encryption, public access block

**Lab:** [project/labs/lab_02_s3_layout_lifecycle.py](project/labs/lab_02_s3_layout_lifecycle.py) · output [results/labs/lab_02_s3_layout_lifecycle.txt](project/results/labs/lab_02_s3_layout_lifecycle.txt)

---

## 1. Basics that matter for data work
- A **bucket** holds **objects** addressed by a **key**: `raw/orders/ingest_date=2026-03-01/orders.json`. There are no folders; `/` is just a character. Listing with `Prefix=` and `Delimiter="/"` makes it look like folders (lab: `CommonPrefixes`).
- Objects are immutable: you replace them, you can't append. That's why table formats (Delta, Iceberg) write new files plus a log (Chapter 7).
- S3 has **strong read-after-write consistency** (since 2020): a LIST right after a PUT sees the object. Old advice about "S3 eventual consistency" (EMRFS consistent view, S3Guard) is obsolete.
- Throughput scales per prefix (thousands of requests/second per prefix ⚠️ VERIFY); spread hot data over many prefixes. Use multipart upload for files over ~100 MB.
- Paths in Spark: `s3a://bucket/key` (open-source Hadoop), `s3://` on EMR (EMRFS) and Databricks.

## 2. Layout: raw as it lands, curated partitioned
```
s3://foodrun-lake-prod/
  raw/orders/ingest_date=2026-03-01/orders_2026-03-01.json        # untouched, partitioned by arrival date
  curated/orders/order_date=2026-03-01/city=Pune/part-0.parquet  # typed, partitioned by query columns
  quarantine/  tmp/  checkpoints/
```
Engines (Athena, Spark, Redshift Spectrum, pyarrow) read partition values from the path and skip non-matching folders. Lab:
```
WHERE order_date='2026-03-05' AND city='Pune': 1 of 50 files opened, 407 rows, revenue 327,255.10
```
- Partition by columns queries filter on (usually date), with low-to-medium cardinality. Never partition by `order_id` or `customer_id` (millions of tiny folders).
- Aim for files of 128 MB–1 GB. **Small files** cost a request each to write and read and slow down listing and planning (lab: 300 orders as 300 objects = 300 PUTs and 300 GETs). Batch with Firehose buffering, Spark `coalesce`/`repartition`, or Delta `OPTIMIZE`.
- With Delta/Iceberg, partitioning is optional for small tables and liquid clustering / hidden partitioning replace most manual layouts (Chapter 7).

## 3. Storage classes and lifecycle
| Class | Use | Notes ⚠️ VERIFY |
|---|---|---|
| S3 Standard | hot data, curated tables | default |
| S3 Intelligent-Tiering | unknown access patterns | small monitoring fee per object; moves objects automatically |
| Standard-IA / One Zone-IA | read rarely, need it fast | retrieval fee, 30-day minimum |
| Glacier Instant Retrieval | archives read a few times a year, milliseconds | 90-day minimum |
| Glacier Flexible / Deep Archive | compliance archives | restores take minutes to 12+ hours; 90/180-day minimum |
| S3 Express One Zone | very low latency, single AZ | for hot scratch data |
```python
s3.put_bucket_lifecycle_configuration(Bucket=B, LifecycleConfiguration={"Rules": [
    {"ID": "raw-to-cold", "Filter": {"Prefix": "raw/"}, "Status": "Enabled",
     "Transitions": [{"Days": 30, "StorageClass": "STANDARD_IA"}, {"Days": 90, "StorageClass": "GLACIER_IR"},
                     {"Days": 365, "StorageClass": "DEEP_ARCHIVE"}], "Expiration": {"Days": 2555}},
    {"ID": "tmp-cleanup", "Filter": {"Prefix": "tmp/"}, "Status": "Enabled", "Expiration": {"Days": 1}},
    {"ID": "abort-multipart", "Filter": {"Prefix": ""}, "Status": "Enabled", "AbortIncompleteMultipartUpload": {"DaysAfterInitiation": 7}}]})
```
Lab 11 shows the effect: 200 TB of raw files from USD 4,600 to about USD 560 a month with tiering. Don't tier Delta table files that queries still read.

## 4. Security defaults for a lake bucket
- **Block Public Access** on (account level too).
- **Default encryption** SSE-S3 or SSE-KMS (KMS gives key policies and audit; enable S3 Bucket Keys to cut KMS request cost).
- **Bucket policy** denying non-TLS requests (lab 03) and, ideally, access from outside your VPC endpoints.
- **Versioning** to recover overwrites and deletes (lab: restored `Pune,West` after an overwrite and a delete), with `NoncurrentVersionExpiration` so old versions don't pile up. Delta's own time travel complements it.
- **Object Lock** (WORM) for regulatory retention; **replication** (CRR/SRR) for DR; **access points** to give each team a scoped entry point; **S3 access logs / CloudTrail data events** for audit.

## 5. Interview answer
> "S3 is a key-value object store with strong consistency, so I design keys: raw data partitioned by ingest date, curated Parquet or Delta partitioned by the columns queries filter on, files of a few hundred MB, never millions of tiny objects. Lifecycle rules move raw data to IA, Glacier and Deep Archive and expire temp data. Every lake bucket blocks public access, encrypts with KMS, denies non-TLS, has versioning with noncurrent-version expiry, and is accessed through IAM roles."

---

**Next:** [03: AWS IAM and EC2 Basics](03-aws-iam-ec2.md)
