# More Designs 03: Multi-Tenant SaaS Analytics

> "FoodRun sells analytics dashboards to the restaurant chains on its platform. Each chain must only ever see its own data." Multi-tenancy is about isolation you can prove, fairness between big and small tenants, and a storage layout that doesn't explode into small files.

**Lab:** [../project/labs/more_03_multi_tenant_analytics.py](../project/labs/more_03_multi_tenant_analytics.py) · output [../project/results/more/more_03_multi_tenant_analytics.txt](../project/results/more/more_03_multi_tenant_analytics.txt)

---

## 1. Clarify
- Tenants: 50 chains now, 5,000 single restaurants later. Biggest tenant 26% of data (lab).
- Features: standard dashboards, ad-hoc filters, CSV export, maybe "bring your own BI".
- Isolation level: logical (shared tables + filters) acceptable, or do some tenants (enterprise, regulated) need dedicated storage or keys?
- SLAs: dashboard p95 < 3 s; noisy neighbours must not slow others.

## 2. Isolation models
| Model | Isolation | Cost | Ops | Fits |
|---|---|---|---|---|
| Shared tables + tenant_id filter (row-level security) | Logical | Lowest | One schema | Most tenants |
| Schema/database per tenant | Stronger | Medium | Many objects, migrations ×N | Hundreds of tenants |
| Account/cluster per tenant | Strongest | Highest | Heavy | Few large or regulated tenants |
Most platforms are **hybrid**: shared by default, dedicated for the top few.

## 3. Design
```
order/review events ─► lakehouse (shared gold tables, tenant_id on every row, clustered by tenant_id)
                         │
           tenant-aware query service: auth token → tenant_id → inject filter (or warehouse RLS policy)
                         │                        └─ quotas per tenant (credits/day, concurrency), query queue
        dashboards (embedded BI / Cube / Power BI embedded with RLS) · exports · API
```

## 4. Deep dives (lab)
**Enforce the filter in one place.**
```
tenant 7 sees (15451, 10500916.38); matches its own rows only: True
injection attempt (SELECT tenant_id, count(*) FROM orders WHERE ...) returns tenants: [7]
blocked: DELETE FROM orders             -> read-only
blocked: SELECT * FROM pg_catalog.pg_ta -> tables not allowed: {'pg_tables'}
```
The lab rewrites every table reference into a tenant-scoped subquery, so `OR 1=1` can't escape. In a warehouse, use native row access policies (Snowflake row access policies, Databricks row filters, BigQuery row-level security, Power BI RLS) keyed on the session's tenant, and **test isolation in CI** with a query per tenant that must return only that tenant's ids.

**Noisy neighbours.**
```
tenant  1: 130,958 rows   tenant 25: 3,776 rows   tenant 50: 1,714 rows
```
Tenant 1 scans 76× more than tenant 50 for the same dashboard. Controls: per-tenant query quotas and concurrency limits, pre-aggregated tables per tenant/day, result caching, a separate warehouse for the biggest tenants, workload queues.

**Layout.**
```
partition files: 1,500; with < 1,000 rows: 1,407 -> small-file problem
```
Partitioning by tenant × day creates thousands of tiny files. Partition by day; cluster or sort by `tenant_id` (Z-order, liquid clustering, BigQuery clustering) so tenant queries skip files.

## 5. Security and operations
- Tenant id comes from the auth token, never from a request parameter.
- Per-tenant encryption keys for those who require them (enables crypto-shredding on exit, see design 06).
- Tenant offboarding: delete or export data with an audit trail.
- Usage metering per tenant for billing (queries, rows scanned, storage).
- Schema changes roll out to all tenants at once (shared) or in waves (dedicated).

## 6. Pivots
- *"A bank-owned chain demands its data never shares storage."* Dedicated storage account + key for that tenant; same pipelines parameterised by tenant.
- *"Tenants want to connect their own BI tool."* Per-tenant service users with RLS, or share data with secure data sharing (Snowflake shares, Delta Sharing).
- *"5,000 small tenants."* Shared everything; aggregate tables keyed by tenant; strict quotas.

## Check yourself
1. Why must the tenant id come from the token?
2. How do you test tenant isolation automatically?
3. Why is partitioning by tenant a bad default?
