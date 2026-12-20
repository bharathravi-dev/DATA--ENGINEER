# 09: Time Travel, Cloning and Data Sharing

> Because micro-partitions are immutable, Snowflake can show a table as it was, copy a whole database in seconds without copying data, and share live data with another account without moving it.

**Real SQL:** [project/snowflake_sql/09_time_travel_clone_sharing.sql](project/snowflake_sql/09_time_travel_clone_sharing.sql) (time travel can't be emulated locally; the lab's MERGE and CLONE run on fakesnow)

---

## 1. Time travel
```sql
SELECT * FROM core.orders AT(TIMESTAMP => '2026-12-08 09:00'::TIMESTAMP_LTZ);
SELECT * FROM core.orders AT(OFFSET => -3600);                  -- an hour ago
SELECT * FROM core.orders BEFORE(STATEMENT => '<query id>');    -- just before a bad UPDATE
UNDROP TABLE core.order_items;
CREATE TABLE core.orders_restored CLONE core.orders AT(TIMESTAMP => ...);
```
| Setting | Default | Max |
|---|---|---|
| `DATA_RETENTION_TIME_IN_DAYS` | 1 | 90 (Enterprise) for permanent tables; 0–1 for transient/temporary |
| Fail-safe | 7 days after retention, permanent tables only | Recovery only through Snowflake Support |
Storage for changed partitions is kept for the whole window: a big table rewritten daily with 90-day retention costs 90 copies.

## 2. Zero-copy cloning
`CREATE DATABASE foodrun_dev CLONE foodrun;` creates new metadata pointing at the same micro-partitions. Seconds, no extra storage until either side changes. Uses: dev/test copies of prod, backups before risky changes, **write-audit-publish** (clone, change, check, then `ALTER TABLE ... SWAP WITH`). Note: clones don't copy load history (COPY may reload files) and privileges on child objects need care.

## 3. Secure data sharing
A share grants another account read access to your objects. They query live data with their own warehouse; nothing is copied or exported.
| Option | For |
|---|---|
| Direct share | Another Snowflake account in the same region |
| Listings (private / Marketplace) | Many consumers, other regions/clouds (auto-fulfilment replicates) |
| Reader accounts | Consumers without Snowflake (you pay their compute) |
| Data clean rooms | Joint analysis without revealing row-level data |
Restaurant partners seeing their own sales is a classic case: a **secure view** filtered by the consumer account (`CURRENT_ACCOUNT()`) plus a share.

## 4. Replication and failover
Database and account replication to another region or cloud; failover groups (Business Critical) for DR with a stated RPO/RTO (Ch 26).

## Check yourself
1. An analyst ran `DELETE FROM core.orders` without a WHERE 2 hours ago. Recover it two ways.
2. Why can a clone cost nothing on day 1 and a lot by day 30?
3. How does a share differ from a nightly export to the partner's S3 bucket?

---

**Next:** [10: Snowpark: Python (and Java/Scala) Inside Snowflake](10-snowpark.md)
