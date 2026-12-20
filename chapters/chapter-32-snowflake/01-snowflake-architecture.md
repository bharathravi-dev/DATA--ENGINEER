# 01: Snowflake Architecture

> Snowflake is a cloud data platform with three layers that scale independently: cheap shared **storage**, any number of separate **compute** clusters (virtual warehouses), and a **cloud services** layer that does metadata, optimisation, security and transactions. Most interview answers about Snowflake come back to that separation.

---

## 1. The three layers
```
                ┌──────────────── Cloud services ────────────────┐
                │ auth · metadata · optimizer · transactions ·   │
                │ result cache · access control · query routing  │
                └────────────────────────────────────────────────┘
   ┌──────────┐   ┌──────────┐   ┌──────────┐      virtual warehouses (compute)
   │ WH_LOAD  │   │WH_TRANSF.│   │  WH_BI   │      each a separate cluster; local SSD cache
   │   XS     │   │    S     │   │ XS ×1–2  │      start/stop/resize in seconds, billed per second
   └────┬─────┘   └────┬─────┘   └────┬─────┘
        └──────────────┼──────────────┘
   ┌──────────────────────── Storage ─────────────────────────┐
   │ tables as immutable, compressed, columnar micro-partitions│
   │ (50–500 MB uncompressed) in S3 / ADLS / GCS              │
   └──────────────────────────────────────────────────────────┘
```
| Layer | You pay for | Key facts |
|---|---|---|
| Storage | TB per month (compressed) | Micro-partitions are immutable: updates write new ones; old ones feed time travel |
| Compute | Credits per second while a warehouse runs (60 s minimum per resume) | Workloads don't compete when they use different warehouses |
| Cloud services | Free up to 10% of daily compute, then credits | Metadata-only queries (`COUNT(*)`, `MIN/MAX`) often need no warehouse |

## 2. Objects you'll use
`ACCOUNT → DATABASE → SCHEMA → TABLE / VIEW / STAGE / FILE FORMAT / PIPE / STREAM / TASK / DYNAMIC TABLE / FUNCTION / PROCEDURE`, plus account-level `WAREHOUSE`, `ROLE`, `USER`, `RESOURCE MONITOR`, `INTEGRATION`, `SHARE`.

| Table type | Use |
|---|---|
| Permanent | Default. Time travel (1–90 days) + 7 days fail-safe |
| Transient | Staging/ETL tables: no fail-safe, up to 1 day time travel, cheaper |
| Temporary | Session-only |
| Iceberg | Data in your bucket in open Iceberg format; other engines can read it |
| Dynamic | Defined by a query, kept fresh automatically (lesson 05) |
| Hybrid | Row store for low-latency point reads/writes (Unistore) |

## 3. Editions (what features cost more)
| Edition | Adds |
|---|---|
| Standard | Core platform, 1-day time travel |
| Enterprise | Multi-cluster warehouses, up to 90-day time travel, masking and row access policies, search optimization, materialized views |
| Business Critical | Tri-Secret Secure, PrivateLink, HIPAA/PCI support, failover |
| Virtual Private Snowflake | Dedicated environment |

## 4. How a query runs
1. Cloud services parses, checks privileges, and **prunes**: it reads micro-partition min/max metadata and drops partitions that can't match.
2. If the same query ran in the last 24 hours on unchanged data, the **result cache** answers it with no warehouse.
3. Otherwise the warehouse reads the remaining partitions (from its **local disk cache** if warm, else from storage), runs the plan, and may **spill** to local then remote disk if memory runs out (a sign to size up).

## 5. Running the labs here
No Snowflake account is needed for this chapter's labs: they use **fakesnow**, which answers the real Python connector with DuckDB underneath and translates Snowflake SQL. It covers loading, VARIANT, FLATTEN, QUALIFY, MERGE, CLONE and more; it can't emulate warehouses, credits, streams, tasks, time travel or policies, so those labs simulate the rules in Python, and `project/snowflake_sql/` has the real SQL for a free trial account (not run here).

## Check yourself
1. Two teams complain that each other's queries slow them down. What's the Snowflake fix?
2. Why does an `UPDATE` of one row create storage that time travel keeps?
3. Which edition do you need for masking policies?

---

**Next:** [02: Loading Data: Stages, COPY INTO, Snowpipe, Streaming](02-loading-data.md)
