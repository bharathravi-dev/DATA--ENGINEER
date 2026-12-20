# 07: GDPR, DPDP and the Right to Be Forgotten in a Lakehouse

> Privacy laws give people the right to have their personal data erased. In a lakehouse, data is copied into layers, versioned by time travel, and backed up, so "DELETE FROM customers" isn't enough. This lesson runs an erasure request on Delta tables, shows where the data survives, and uses VACUUM and crypto-shredding to finish the job.

## What you'll learn
- GDPR and India's DPDP Act basics a data engineer needs
- Why deletes don't erase in Delta/Iceberg, and how VACUUM and deletion vectors change that
- Crypto-shredding
- An erasure workflow

**Lab:** [project/labs/lab_07_gdpr_erasure.py](project/labs/lab_07_gdpr_erasure.py) · output [results/labs/lab_07_gdpr_erasure.txt](project/results/labs/lab_07_gdpr_erasure.txt)

This is engineering guidance, not legal advice. Your company's privacy/legal team decides retention periods, lawful bases and exemptions. ⚠️ VERIFY specifics (deadlines, DPDP rules) with them; the DPDP Rules were being phased in during 2025–2027.

---

## 1. The laws in one table
| | GDPR (EU/EEA, 2018) | DPDP Act (India, 2023) |
|---|---|---|
| Applies to | Personal data of people in the EU, wherever processed | Digital personal data processed in India, or offering goods/services to people in India |
| Roles | Controller, processor | Data fiduciary, data processor; "significant data fiduciaries" have extra duties |
| Lawful basis | Six bases (consent, contract, legal obligation, legitimate interest...) | Mainly consent, plus listed "legitimate uses" |
| Rights | Access, rectification, **erasure**, portability, objection, restriction | Access, correction, **erasure**, grievance redressal, nominate |
| Key duties | Purpose limitation, minimisation, storage limitation, security, breach notice (72 h), DPIAs | Purpose limitation, security safeguards, breach notice to the Board and affected people, erase when purpose is served |
| Erasure deadline | Without undue delay, generally within one month | As set by the Rules ⚠️ VERIFY |
| Fines | Up to 4% of global turnover or EUR 20 M | Up to INR 250 crore per breach |
Engineering takeaways shared by both: know where personal data is (catalog + lineage), keep it only as long as needed (retention), protect it (lesson 06), and be able to **find and erase one person's data across every copy** within a deadline.

## 2. Where a person's data lives
For customer 42: `raw` landing files, bronze/silver/gold tables, quarantine tables, Kafka topics (retention or compacted), feature stores, ML training sets, exports to partners, BI extracts, logs, backups and old table versions. Lab 05's lineage gives the column-level list:
```
catalog-tagged PII columns to cover in the erasure job: ['mart_customer_value.email', 'raw_customers.email',
 'raw_customers.name', 'raw_customers.phone', 'stg_customers.email', 'stg_customers.name', 'stg_customers.phone']
```

## 3. DELETE isn't erasure
```
customers: version 1, rows for 42 now: 0
silver_orders: version 3, rows for 42 now: 0
customers VERSION AS OF 0 -> 1 row, email diya.singh42@example.com
parquet files in the table folder: 2; files still containing customer 42: ['part-00000-7dcccc9']
```
Delta (and Iceberg, Hudi) never modify files: a DELETE writes new files without the row and marks the old ones removed in the log. The old files stay for time travel and concurrent readers until **VACUUM** (Iceberg: `expire_snapshots` + `remove_orphan_files`) deletes them:
```
vacuum customers: removed 1 files
VERSION AS OF 0 now fails: FileNotFoundError
files still containing customer 42: 0
```
In production:
- Keep the default retention (7 days in Delta) so running queries and streaming readers don't break; the lab uses 0 only to show the effect.
- Schedule erasure + VACUUM so data is gone within your documented window (say, delete daily, vacuum weekly with 7-day retention = gone within ~14 days).
- **Deletion vectors** (Databricks/Delta 3.x default on many tables) make DELETE fast by marking rows as deleted *without rewriting files*. The row is still physically in the old file. Run `REORG TABLE t APPLY (PURGE)` to rewrite the files, then VACUUM.
- **Partitioning and clustering by customer** isn't practical, so a delete rewrites every file that holds one of the person's rows. Batch erasure requests (daily or weekly) instead of running one DELETE per request.
- **Change data feed / CDC tables** keep deleted rows in change files too; they're cleaned by VACUUM as well.

## 4. Crypto-shredding
Some copies you can't rewrite: backups, immutable archives, Kafka topics with long retention, partners' copies of encrypted exports. **Crypto-shredding** encrypts each person's PII with a per-person key; erasure = deleting that key:
```
encrypted email for 42 (in tables, Kafka, backups...): f0Wr2VYER+HLu96JARvLVSMMgo1m...
customer 42: key deleted -> ciphertext is unrecoverable in every copy, including backups
customer 43: aarav.reddy43@example.com
```
Costs: a key store with one key per person (or per person per system), decryption on every read (cache keys), and you can't join or filter on the encrypted column, so keep a keyed hash next to it (lesson 06). Many teams combine: crypto-shred for streams and backups, DELETE + VACUUM for lake tables.

## 5. What you may keep
Erasure has exemptions: tax and accounting law may require keeping invoices for years; fraud prevention and legal claims are others. The usual engineering pattern: **keep the fact, drop the person**: retain `order_id, amount, order_date, city`, null or pseudonymise `customer_id`, `email`, `name`. Aggregates (city revenue) have no personal data and need no change. Your legal team defines which fields go.

## 6. An erasure workflow
1. **Request intake** (a ticket or privacy tool such as OneTrust): verified identity, subject id(s), deadline.
2. **Discovery:** the catalog and lineage list every table/column tagged as personal data and keyed by the subject id. Include quarantine tables and feature stores.
3. **Suppression list:** add the subject id to a table that ingestion checks, so the person doesn't reappear from a late file or a replay.
4. **Batch execution** (daily/weekly job): `DELETE` / anonymising `UPDATE` per table, `REORG ... PURGE` where deletion vectors are on, then VACUUM on schedule; delete keys for crypto-shredded data; propagate to downstream systems and processors.
5. **Verification:** query every table for the subject id after vacuum (the lab checks the parquet files directly), log evidence.
6. **Audit record:** what was deleted where and when, without storing the personal data itself.

The mini project (lesson 11) runs steps 4–5 for customer 42 across silver, quarantine and gold.

## 7. Encryption, retention and consent in the platform
- **Retention policies** per table, enforced by jobs (delete partitions older than N days) and lifecycle rules (Ch 18).
- **Purpose limitation:** consent/purpose flags carried with the data, filtered in marts (no marketing use without marketing consent). Row filters (lesson 06) can enforce it.
- **Data residency:** some data must stay in-region; choose regions and replication accordingly (Ch 26).

## 8. Interview answer
> "In a lakehouse a DELETE only removes rows from the current version; time travel and old files still hold them until VACUUM, and with deletion vectors the files aren't even rewritten until REORG PURGE. So erasure is a pipeline: discover every copy through the catalog and lineage, add the subject to a suppression list, run batched deletes or anonymising updates, purge and vacuum on a schedule that meets the deadline, crypto-shred what can't be rewritten like backups and Kafka, then verify and record evidence. We keep facts we're obliged to keep, like invoice amounts, without the personal fields."

---

**Next:** [08: Encryption at Rest and in Transit](08-encryption-at-rest-in-transit.md)
