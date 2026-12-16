# More Designs 06: GDPR / DPDP Deletion at Scale

> "A customer asks FoodRun to delete their data. We have it in 40 tables, two warehouses, backups and ML training sets." India's DPDP Act and Europe's GDPR give people the right to erasure. In a lakehouse, deleting one person means rewriting files, so the design is about batching, finding every copy and proving it was done.

**Lab:** [../project/labs/more_06_gdpr_deletion.py](../project/labs/more_06_gdpr_deletion.py) · output [../project/results/more/more_06_gdpr_deletion.txt](../project/results/more/more_06_gdpr_deletion.txt)

---

## 1. Clarify
- Deadline (e.g. 30 days), scope (delete vs anonymise; what must be kept for tax or fraud law), proof required.
- Where personal data lives: lakehouse tables, warehouse, logs, backups, ML features, exports to partners.
- Volume: 2,000 requests a month.

## 2. Design
```
request portal ─► deletion_requests (id, customer_id, received_at, status)
      weekly job:
        1. resolve identity → all keys (customer_id, phone hash, device ids) via an identity graph
        2. for each table tagged pii=true in the catalog: DELETE/UPDATE in one batch per table
        3. VACUUM after the retention window; expire snapshots (Iceberg) ─► files physically gone
        4. downstream: re-run aggregates that are not anonymous; notify partners; ML: drop rows from training sets
        5. evidence: per table, rows affected, commit version, timestamp ─► deletion_audit
      backups: short retention, or crypto-shredding so restores stay unreadable
```

## 3. Deep dives (lab)
```
one at a time : 100 commits, 1384 files rewritten,   7.8s, rows left for those customers: 0
weekly batch  :   1 commits,   90 files rewritten,   0.2s, rows left for those customers: 0
```
- **Batch the requests.** One customer appears in many daily partitions; each delete rewrites every file containing them. 100 separate deletes rewrote 1,384 files; one batched delete rewrote 90 (each partition once). Weekly batches are well within a 30-day deadline.
- **Deletion vectors** (Delta, Iceberg v3 position deletes) mark rows deleted without rewriting files immediately; files are rewritten later by OPTIMIZE. Faster deletes, same need to purge eventually.
- **Deleted is not gone until VACUUM:** time travel keeps old files for the retention period. The SLA must include VACUUM/snapshot expiry, replicas and backups.
- **Crypto-shredding:**
```
customer 46275's key deleted; decrypted phones: ['<unreadable>', '9000021981', ...]
```
Encrypt PII columns with a per-customer key held in a KMS; deleting the key makes every copy unreadable, including backups and exports. Aggregates and non-PII history stay intact.

## 4. Making it possible
- Catalog tags: `pii=true`, data subject key per table (Ch 20). No tag, no table in production.
- Keep PII in few tables (a customer dimension); facts reference a surrogate key. Then deletion touches few big tables.
- Pseudonymise early: analytics uses hashed ids; the mapping table is the only place to delete.

## 5. Monitoring and proof
Requests by status and age; tables processed; rows affected; VACUUM done; failures retried; quarterly audit sample (search for deleted ids everywhere).

## 6. Pivots
- *"Legal needs order totals for 8 years."* Anonymise instead of delete: keep the order, null the customer reference and PII.
- *"Streaming tables."* Apply deletes to the sink tables; upstream Kafka topics have short retention or compacted keys with tombstones.
- *"A data scientist copied data to a notebook."* Governed workspaces, no local exports of PII, lineage to find copies.

## Check yourself
1. Why do batched deletes rewrite far fewer files?
2. Why is a successful DELETE not enough to meet the law?
3. How does crypto-shredding handle backups?
