# Azure Cosmos DB Commands

> **What it is:** Azure's fully managed, globally distributed **multi-model NoSQL** database. It gives single-digit-millisecond reads and writes, replication to any Azure region, and billing by throughput in **Request Units (RU/s)**. It's used for app backends, IoT, user profiles and catalogues: Azure's answer to DynamoDB.
> **As a data engineer (Azure track):** you'll read Cosmos DB into Databricks (Spark connector, **change feed** for CDC), use Fabric mirroring / Synapse Link for analytics without using the app's throughput, and write serving data back.
> **Practice:** the free tier (1000 RU/s and 25 GB free, one account per subscription) or the local **emulator** (Windows, or the Linux Docker image).
> Practice data: no Cosmos script ships with the sample data. Section 6 uses the orders from [sample-data/mongodb.js](../../../sample-data/mongodb.js) as JSON items (Data Explorer → New Item; `id` must be a string).

---

## 1. Concepts: resource model & APIs
```
Account (endpoint, regions, consistency, API)
 └── Database          (can hold shared RU/s)
      └── Container    (partition key, indexing policy, TTL, RU/s)  ≈ table / collection
           └── Item    (a JSON document, max 2 MB)               ≈ row / document
```
| API (fixed when the account is created) | Speaks | Use it when |
|---|---|---|
| **NoSQL** (the native API) | SQL-like queries over JSON | New apps; new features arrive here first |
| MongoDB (RU-based or vCore) | MongoDB wire protocol | Moving a MongoDB app |
| Apache Cassandra | CQL | Moving a Cassandra app |
| Apache Gremlin | Gremlin graph traversals | Graph data |
| Table | Azure Table Storage API | Upgrading from Table Storage |
| PostgreSQL | Distributed Postgres (Citus) | Rarely for new work: Microsoft points new projects to Azure Database for PostgreSQL |

Every item gets system properties: `id` (unique **within a logical partition**), `_ts` (last-modified epoch seconds), `_etag` (for optimistic concurrency), `_rid`, `_self`.

---

## 2. Partition key design ⭐
Every container has a **partition key** path (e.g. `/customer_id`). All items with the same value form a **logical partition** (customer 1 → orders 1, 3, 7). Cosmos spreads logical partitions over **physical partitions**, each serving up to 10,000 RU/s and 50 GB.
| Candidate key for orders | Verdict |
|---|---|
| `/customer_id` | ✅ High cardinality, even spread, and "orders of a customer" is a single-partition query |
| `/id` | ✅ Perfect spread and cheap point reads, but every other query is cross-partition |
| `/status` | ❌ 3 values → hot partitions, and one value will hit the 20 GB limit |
| `/order_date` | ❌ All of today's writes go to one partition (hot) |

Rules:
- Pick a key with **many distinct values** that spreads both **storage and requests** evenly, and appears in the `WHERE` of your most frequent queries.
- A **logical partition can hold at most 20 GB**. If one tenant/customer can outgrow that, use a **hierarchical partition key** (up to 3 levels, e.g. `/tenant_id` then `/customer_id`) or a **synthetic key** (`"customer_id-yyyymm"`).
- The partition key **can't be changed** later: you'd create a new container and copy the data.
- The cheapest operation is a **point read** (`id` + partition key value).

---

## 3. Request units & capacity modes ⭐
A **Request Unit (RU)** is a normalized cost of CPU, memory and IO. 1 RU = a point read of a 1 KB item; writing it costs about 5 RU or more (index updates included). Every response reports its cost (`x-ms-request-charge` header).

| Mode | Billing | Best for |
|---|---|---|
| **Provisioned (manual)** | A fixed RU/s per hour (minimum 400 RU/s per container) | Steady, predictable traffic |
| **Autoscale** | You set a max RU/s; it scales between 10% of max and max, billed at the highest RU/s reached each hour | Spiky or unpredictable traffic |
| **Serverless** | Per RU actually consumed + storage; no minimum | Dev/test, low or intermittent traffic (single region) |

- Throughput can be set per **container** (dedicated) or per **database** (shared by its containers).
- RU/s are divided **evenly across physical partitions**: a container with 10,000 RU/s on 5 physical partitions gives each one 2,000 RU/s. A hot partition gets throttled even when the total looks fine.
- Over the limit → HTTP **429 "Request rate too large"** with a retry-after; the SDKs retry automatically.

---

## 4. Consistency levels ⭐
Set as an account default; a client can **relax** it per request, never strengthen it.

| Level (strongest → weakest) | Guarantee | Typical use |
|---|---|---|
| **Strong** | Reads always return the latest committed write (linearizable) | Balances, inventory. Not available with multi-region writes |
| **Bounded staleness** | Reads lag writes by at most K versions or T seconds | Global apps that need a known, bounded lag |
| **Session** (default) | Within one session: read-your-own-writes, monotonic reads | Most apps: a user always sees their own changes |
| **Consistent prefix** | Never see writes out of order (may be behind) | Feeds, timelines |
| **Eventual** | No ordering guarantee; replicas converge eventually | Counts, likes, non-critical reads |

- Stronger = higher latency and lower availability across regions; **Strong** and **Bounded staleness** reads cost about **2× the RUs** of the weaker levels.
- Interview line: "five levels instead of just strong vs eventual; Session is the default and usually the right answer."

---

## 5. az CLI basics
```bash
az cosmosdb create --name shop-cosmos --resource-group rg-de \
  --default-consistency-level Session --locations regionName=centralindia failoverPriority=0 isZoneRedundant=False
#  add --capabilities EnableServerless for serverless, or --enable-free-tier true

az cosmosdb sql database create  --account-name shop-cosmos --resource-group rg-de --name shop
az cosmosdb sql container create --account-name shop-cosmos --resource-group rg-de \
  --database-name shop --name orders --partition-key-path "/customer_id" --throughput 400
#  --max-throughput 4000 instead of --throughput = autoscale (400–4000 RU/s)
az cosmosdb sql container throughput update ... --throughput 800              # same account/db/container flags
az cosmosdb keys list --name shop-cosmos --resource-group rg-de --type connection-strings
```
In production, prefer **Microsoft Entra ID** (managed identity / service principal) over account keys.

---

## 6. NoSQL API: SQL over JSON
An item (order 1 from the sample data):
```json
{ "id": "1", "customer_id": 1, "order_date": "2026-01-05", "amount": 60800, "status": "DELIVERED",
  "items": [ { "product": "Laptop", "price": 60000, "qty": 1 }, { "product": "Mouse", "price": 800, "qty": 1 } ] }
```
`c` is just an alias for the container; a query runs against **one container**.
```sql
-- Single-partition query (cheap): the partition key is in WHERE
SELECT * FROM c WHERE c.customer_id = 1                       -- orders 1, 3, 7

-- Cross-partition query (fans out to every physical partition)
SELECT c.id, c.amount FROM c WHERE c.status = 'DELIVERED' ORDER BY c.amount DESC

SELECT VALUE COUNT(1) FROM c WHERE c.status != 'CANCELLED'    -- 7  (VALUE returns a bare number, not {"$1": 7})
SELECT c.customer_id, SUM(c.amount) AS revenue
FROM c WHERE c.status != 'CANCELLED' GROUP BY c.customer_id   -- 1: 79800, 2: 19800, 3: 12800, 4: 60800

-- JOIN works only INSIDE one item: it unnests an array (like Spark's explode)
SELECT c.id, i.product, i.qty FROM c JOIN i IN c.items WHERE i.product = 'Desk'   -- orders 3, 5, 8

SELECT * FROM c WHERE ARRAY_CONTAINS(c.items, {"product": "Laptop"}, true)        -- partial match → 1, 6
SELECT * FROM c WHERE IS_DEFINED(c.note)                      -- field exists
SELECT TOP 3 * FROM c ORDER BY c.order_date DESC
SELECT * FROM c ORDER BY c.order_date OFFSET 3 LIMIT 3       -- pagination
```
❌ No joins across items or containers. `ORDER BY` can't be combined with `GROUP BY`.

```python
# Python SDK (azure-cosmos)
from azure.cosmos import CosmosClient
client = CosmosClient(account_url, credential=key)             # or DefaultAzureCredential()
orders = client.get_database_client("shop").get_container_client("orders")

orders.upsert_item({"id": "9", "customer_id": 5, "amount": 800, "status": "PLACED"})
item = orders.read_item(item="9", partition_key=5)              # point read: ~1 RU
rows = orders.query_items("SELECT * FROM c WHERE c.customer_id = @cid",
                          parameters=[{"name": "@cid", "value": 1}], partition_key=1)
```

---

## 7. Indexing policy & TTL
By default **every property is indexed**, so any query works, but every write pays to update the index. Exclude big fields you never filter on, and add **composite indexes** for `ORDER BY` on more than one property:
```json
{
  "indexingMode": "consistent",
  "includedPaths": [ { "path": "/*" } ],
  "excludedPaths": [ { "path": "/items/*" }, { "path": "/\"_etag\"/?" } ],
  "compositeIndexes": [ [ { "path": "/customer_id", "order": "ascending" },
                          { "path": "/order_date",  "order": "descending" } ] ]
}
```
```bash
az cosmosdb sql container update --account-name shop-cosmos --resource-group rg-de \
  --database-name shop --name orders --idx @policy.json
```
**TTL (auto-expiry):** set `defaultTtl` on the container (`-1` = enabled, items never expire unless they set their own `ttl`; `N` = expire N seconds after the last write). An item's own `ttl` field overrides it. Expired items are deleted in the background using spare RUs.
```bash
az cosmosdb sql container update ... --name sessions --ttl 86400     # 1 day
```

---

## 8. Change feed (CDC) ⭐
A persistent, ordered log (per partition key) of **inserts and updates** in a container. It's on by default.

| Mode | Captures | Notes |
|---|---|---|
| **Latest version** (default) | The latest version of each changed item | **No deletes**; intermediate updates between reads can be skipped |
| **All versions and deletes** | Every change, including deletes | Needs continuous backup; limited to its retention window |

Consumers: the **Azure Functions** Cosmos DB trigger, the SDK **change feed processor** (tracks progress in a lease container), and the Spark connector (`cosmos.oltp.changeFeed`) into Delta.
**Soft-delete pattern:** to see deletes in latest-version mode, set `"deleted": true` plus a short `ttl` instead of deleting; downstream gets the update, then TTL removes the item.

---

## 9. Analytics: Synapse Link, Fabric mirroring & Spark
Don't run heavy analytics on the transactional store: big scans burn RUs the app needs.
- **Azure Synapse Link:** an auto-synced column store (**analytical store**) queried from Synapse Spark (`cosmos.olap`) or serverless SQL at no RU cost. For new projects Microsoft points to Fabric mirroring.
- **Fabric mirroring:** continuously replicates the container into **OneLake as Delta tables** for Fabric SQL, Spark and Power BI.

```python
# Azure Cosmos DB Spark connector (Maven: com.azure.cosmos.spark:azure-cosmos-spark_3-5_2-12:<version>)
cfg = {"spark.cosmos.accountEndpoint": "https://shop-cosmos.documents.azure.com:443/",
       "spark.cosmos.accountKey": dbutils.secrets.get("scope", "cosmos-key"),
       "spark.cosmos.database": "shop", "spark.cosmos.container": "orders"}

df = (spark.read.format("cosmos.oltp").options(**cfg)
      .option("spark.cosmos.read.inferSchema.enabled", "true").load())

(gold_df.write.format("cosmos.oltp").options(**cfg)
   .option("spark.cosmos.write.strategy", "ItemOverwrite")    # upsert by id + partition key
   .mode("append").save())

(spark.readStream.format("cosmos.oltp.changeFeed").options(**cfg)
   .option("spark.cosmos.changeFeed.startFrom", "Beginning").load()
   .writeStream.format("delta").option("checkpointLocation", "/chk/cosmos_orders")
   .toTable("bronze.cosmos_orders"))                          # CDC into Bronze
```

---

## Interview questions
1. How do you choose a partition key? What makes a bad one?
2. What is a Request Unit? Provisioned vs autoscale vs serverless?
3. Name the five consistency levels. Which is the default, and why?
4. What's a cross-partition query, and why is it expensive?
5. What is the change feed? How do you capture deletes?
6. How would you get Cosmos DB data into a Databricks lakehouse? *(Change feed via the Spark connector → Delta, or Fabric mirroring / Synapse Link for analytics without RU impact.)*
7. Cosmos DB vs DynamoDB? *(Same idea: managed, partitioned, pay for throughput. Cosmos adds five consistency levels, several APIs and SQL-like queries.)*

## Gotchas
- **Cross-partition queries** fan out to every physical partition: cost and latency grow with the container. Put the partition key in `WHERE` for hot paths
- **20 GB per logical partition**: one large customer/tenant can block writes; plan hierarchical or synthetic keys up front
- **Hot partitions:** RU/s are split evenly across physical partitions, so one busy key gets 429s while the total RU/s looks unused
- The partition key and the API **can't be changed** after creation
- Max item size is **2 MB**; `id` is a case-sensitive **string**, unique only within its logical partition
- Latest-version change feed **doesn't include deletes** and can skip intermediate updates
- The MongoDB/Cassandra APIs are **compatible**, not identical: check feature and version support before migrating
