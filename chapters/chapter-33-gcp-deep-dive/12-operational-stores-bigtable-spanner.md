# 12: Operational Stores: Bigtable, Spanner, Firestore, AlloyDB

> BigQuery answers analytical questions in seconds; apps need answers in milliseconds. Data engineers feed these stores (features, profiles, counters) and read their changes. Know which store fits which access pattern, and design Bigtable keys well.

**Code:** [project/labs/lab_08_bigtable.py](project/labs/lab_08_bigtable.py) · **Output:** [results/lab_08_bigtable.txt](project/results/lab_08_bigtable.txt) (Bigtable emulator)

---

## 1. Choosing
| Store | Model | Strength | FoodRun use |
|---|---|---|---|
| **Bigtable** | Wide-column, sorted by row key | Millions of writes/s, single-digit ms reads by key or key range | Latest app events per customer, real-time features, IoT, time series |
| **Spanner** | Relational, SQL, globally consistent (TrueTime) | Strong consistency + horizontal scale + 99.999% multi-region | Payments ledger, inventory across regions |
| **Firestore** | Document | Mobile/web apps, offline sync, serverless | Customer app settings, carts |
| **AlloyDB** | PostgreSQL-compatible, columnar engine for analytics | Fast Postgres, HTAP-ish queries | The orders service database |
| **Cloud SQL** | Managed MySQL / Postgres / SQL Server | Simple, cheap | Small services |
| **Memorystore** | Redis / Valkey | Caching | Menu cache |
| BigQuery | Columnar warehouse | Scans and aggregates | Everything analytical |
Quick rule: key lookups at huge scale → Bigtable; relational + global + strong consistency → Spanner; plain Postgres → AlloyDB or Cloud SQL; app documents → Firestore.

## 2. Bigtable row keys (lab 08)
```
1) wrote 3000 events, key = customer#<id>#<10000000000 - unix_ts>
2) latest 5 events for customer 42 (one prefix scan, already newest-first):
     customer#000042#8203863504  view_menu
     ...
   matches the newest 5 in Python: True

3) 2,000 writes in one busy minute, table split into 4 tablets (by key range):
   timestamp first   ts#customer              t0:100%  t1:  0%  t2:  0%  t3:  0%
   customer first    customer#rev_ts          t0: 26%  t1: 26%  t2: 25%  t3: 24%
   hashed prefix     h(c)%4#customer#rev_ts   t0: 24%  t1: 28%  t2: 23%  t3: 25%
```
| Rule | Why |
|---|---|
| The row key is the only index | Design it for the main read: "latest events for a customer" = prefix `customer#42#` |
| **Reverse timestamp** (`MAX - ts`) | Newest rows sort first, so "latest N" is the first N rows of the scan |
| **Never start with a timestamp or a sequential id** | All current writes hit one tablet (one node): a hotspot, as step 3 shows |
| Salt or hash a prefix when the leading id is sequential | Spreads writes; reads then fan out to each salt bucket |
| Keep rows small, columns sparse; group columns into families | Families are stored and garbage-collected together |
| Garbage-collection policy per family (max versions, max age) | Old cells disappear automatically |
| Key Visualizer | Heatmap of access by key range: find hotspots in production |

## 3. Feeding them from pipelines
- **Reverse ETL** from BigQuery: `EXPORT DATA` to Bigtable or Spanner, or continuous queries that write to Bigtable as rows arrive.
- Dataflow writes features to Bigtable with `WriteToBigTable`; Pub/Sub can now write to Bigtable through a Bigtable subscription.
- **Change streams** from Spanner and Bigtable feed Dataflow → BigQuery for analytics, the operational-store equivalent of Datastream.
- Spanner and Bigtable also have **Data Boost**: run analytical reads or exports on separate compute so they don't slow the app.

## Check yourself
1. Why does a timestamp-first row key create a hotspot, and how do you fix it?
2. Design a Bigtable key for "all orders of a restaurant in the last hour".
3. When would you choose Spanner over AlloyDB?

---

**Next:** [13: BigQuery ML, Gemini and Newer GCP Data Features (2025–2026)](13-ai-and-2026-features.md)
