# Elasticsearch / OpenSearch Commands

> **What it is:** a distributed **search engine and document store** built on Apache Lucene. It builds an **inverted index** over JSON documents, so full-text search, filters and aggregations come back in milliseconds. It's used for log analytics (the ELK stack: Elasticsearch, Logstash, Kibana) and product search.
> **OpenSearch** is the open-source fork of Elasticsearch 7.10 started by AWS (governed by the Linux Foundation since 2024). Most of this works on both, except ES|QL (Elasticsearch only) and a few differently named APIs: SQL, ILM (noted below) and PIT (OpenSearch: `POST orders/_search/point_in_time`).
> **As a data engineer** you'll push curated data from Spark/Delta into an index for search, and pull logs out of it into the lakehouse.
> **Managed:** Elastic Cloud (on AWS, Azure and GCP), Amazon OpenSearch Service (AWS track).
> Practice data: no script ships for Elasticsearch. Section 4 loads the 8 orders from [sample-data/mongodb.js](../../../sample-data/mongodb.js) with one `_bulk` request.

---

## 1. Concepts: SQL → Elasticsearch
| SQL | Elasticsearch |
|---|---|
| Table | **Index** (or a **data stream** for logs) |
| Row | **Document** (JSON), identified by `_id` |
| Column | **Field** |
| Schema | **Mapping** (field types; can be dynamic) |
| Partition | **Shard** (each primary shard is a Lucene index) |
| Replica | **Replica shard** (a copy on another node; also serves reads) |
| SQL | **Query DSL** (JSON), plus ES\|QL and a SQL API |
| JOIN | ❌ (denormalize) |

- The number of **primary shards** is fixed at index creation. Replicas can be changed any time.
- **Near real time:** a new document is searchable after the next **refresh** (default 1 second).
- It's **not** a primary database (no transactions, no joins): keep the source of truth elsewhere.

---

## 2. How search works: the inverted index ⭐
A `text` field goes through an **analyzer** (tokenizer + filters such as lowercase), and every **term** points to the documents that contain it:
```
doc 1: "Gift wrap the laptop please"        term      → documents
doc 4: "Found a cheaper chair"              "laptop"  → [1]
doc 7: "Deliver after 6 pm"                 "chair"   → [4]
                                            "deliver" → [7]
```
A search for `Laptop` is analyzed the same way (→ `laptop`) and looked up directly, instead of scanning every row like `LIKE '%laptop%'`. Hits are ranked by relevance (**BM25** score). `POST _analyze` shows the tokens an analyzer produces.
- `text` = analyzed, for full-text search (`match`).
- `keyword` = one exact value, for filters, sorting and aggregations (`term`, `terms` agg).

---

## 3. Running it & the REST API (curl)
```bash
# Single-node Elasticsearch on a laptop (security off: practice only!)
docker run -d --name es -p 9200:9200 -e "discovery.type=single-node" \
  -e "xpack.security.enabled=false" -e "ES_JAVA_OPTS=-Xms1g -Xmx1g" \
  docker.elastic.co/elasticsearch/elasticsearch:8.15.0

curl "localhost:9200/_cluster/health?pretty"     # green / yellow / red
curl "localhost:9200/_cat/indices?v"             # indices with doc counts and sizes
curl -X GET "localhost:9200/orders/_search?pretty" -H 'Content-Type: application/json' \
     -d '{"query": {"match_all": {}}}'
```
Health: **green** = all shards assigned; **yellow** = some replicas unassigned (normal on one node); **red** = a primary is missing.
From here on, examples use the short **Kibana Dev Tools / OpenSearch Dashboards** form (`VERB path` + JSON body). With curl it's the same call, as above.

---

## 4. Index, mapping & documents
```json
PUT orders
{
  "settings": { "number_of_shards": 1, "number_of_replicas": 0 },
  "mappings": { "properties": {
    "customer_name": { "type": "text", "fields": { "keyword": { "type": "keyword" } } },
    "order_date":    { "type": "date" },
    "amount":        { "type": "integer" },
    "status":        { "type": "keyword" },
    "products":      { "type": "keyword" },
    "note":          { "type": "text" }
  } }
}
```
`customer_name` is a **multi-field**: `customer_name` (text, for search) plus `customer_name.keyword` (exact, for aggregations). Dynamic mapping creates this pair for every new string field.

### Load data with `_bulk` (NDJSON: an action line, then a document line)
```bash
cat > orders.ndjson <<'EOF'
{"index":{"_id":"1"}}
{"customer_name":"Anil","order_date":"2026-01-05","amount":60800,"status":"DELIVERED","products":["Laptop","Mouse"],"note":"Gift wrap the laptop please"}
{"index":{"_id":"2"}}
{"customer_name":"Bhavna","order_date":"2026-01-12","amount":800,"status":"DELIVERED","products":["Mouse"]}
{"index":{"_id":"3"}}
{"customer_name":"Anil","order_date":"2026-02-03","amount":12000,"status":"DELIVERED","products":["Desk"]}
{"index":{"_id":"4"}}
{"customer_name":"Chetan","order_date":"2026-02-15","amount":7000,"status":"CANCELLED","products":["Chair"],"note":"Found a cheaper chair"}
{"index":{"_id":"5"}}
{"customer_name":"Bhavna","order_date":"2026-02-20","amount":19000,"status":"DELIVERED","products":["Desk","Chair"]}
{"index":{"_id":"6"}}
{"customer_name":"Deepa","order_date":"2026-03-01","amount":60800,"status":"DELIVERED","products":["Laptop","Mouse"]}
{"index":{"_id":"7"}}
{"customer_name":"Anil","order_date":"2026-03-10","amount":7000,"status":"SHIPPED","products":["Chair"],"note":"Deliver after 6 pm"}
{"index":{"_id":"8"}}
{"customer_name":"Chetan","order_date":"2026-03-22","amount":12800,"status":"DELIVERED","products":["Desk","Mouse"]}
EOF
# --data-binary keeps the newlines; the file MUST end with a newline
curl -X POST "localhost:9200/orders/_bulk?refresh=true" -H 'Content-Type: application/x-ndjson' --data-binary @orders.ndjson
```
Bulk actions: `index` (create or replace), `create` (fail if the `_id` exists), `update`, `delete`. A bulk call returns HTTP 200 even if some documents fail, so check `"errors": false`.

### Single-document CRUD
```json
PUT orders/_doc/9                 // create or REPLACE (POST orders/_doc = auto-generated _id)
{ "customer_name": "Farhan", "amount": 800, "status": "PLACED" }

POST orders/_update/9             // partial update
{ "doc": { "status": "SHIPPED" } }

GET orders/_doc/9
DELETE orders/_doc/9
```
`_delete_by_query` and `_update_by_query` take a `query` like `_search`.

---

## 5. Query DSL ⭐
```json
// Full text (scored): WHERE note matches 'laptop'
GET orders/_search
{ "query": { "match": { "note": "LAPTOP" } } }              // → order 1 (analyzed, so case doesn't matter)

// Exact value on a keyword field: WHERE status = 'SHIPPED'
GET orders/_search
{ "query": { "term": { "status": "SHIPPED" } } }           // → order 7
// "shipped" → 0 hits (keyword is case-sensitive)

// More bodies for GET orders/_search
{ "query": { "terms": { "products": ["Laptop", "Desk"] } } }                              // IN → 1, 3, 5, 6, 8
{ "query": { "range": { "order_date": { "gte": "2026-02-01", "lt": "2026-03-01" } } } }  // → 3, 4, 5
```

### `bool`: combine conditions
`must` = AND (scored) · `filter` = AND, yes/no only (not scored, cached, faster) · `should` = OR / "nice to have" (boosts the score) · `must_not` = NOT
```json
// Delivered orders >= 10000 without a laptop, biggest first
GET orders/_search
{
  "query": { "bool": {
    "filter":   [ { "term": { "status": "DELIVERED" } }, { "range": { "amount": { "gte": 10000 } } } ],
    "must_not": [ { "term": { "products": "Laptop" } } ]
  } },
  "sort": [ { "amount": "desc" } ],
  "_source": ["customer_name", "amount", "products"]
}
// → order 5 (19000), order 8 (12800), order 3 (12000)
```
**Rule:** exact conditions (status, dates, ids) go in `filter`; use `must`/`should` only for text relevance.

---

## 6. Aggregations (GROUP BY)
```json
// Revenue per customer (non-cancelled), plus orders per month
GET orders/_search
{
  "size": 0,                                       // no hits, only aggregation results
  "query": { "bool": { "must_not": { "term": { "status": "CANCELLED" } } } },
  "aggs": {
    "by_customer": {
      "terms": { "field": "customer_name.keyword", "order": { "revenue": "desc" } },
      "aggs":  { "revenue": { "sum": { "field": "amount" } } }
    },
    "per_month": { "date_histogram": { "field": "order_date", "calendar_interval": "month" } }
  }
}
// by_customer: Anil 79800, Deepa 60800, Bhavna 19800, Chetan 12800
// per_month:   2026-01 → 2, 2026-02 → 2, 2026-03 → 3
```
Others: `avg`, `min`, `max`, `stats`, `cardinality` (≈ `COUNT(DISTINCT)`, approximate), `range`, `bucket_selector` (≈ `HAVING`).
⚠️ `terms` returns only the top 10 buckets by default; use the `composite` aggregation to page through **all** buckets.

---

## 7. Pagination: `from/size` vs `search_after` ⭐
`from + size` can't exceed **10,000** (`index.max_result_window`), and deep pages get slower because every shard sorts `from + size` hits. Use a **point in time (PIT) + `search_after`** instead:
```json
POST orders/_pit?keep_alive=1m                    // → { "id": "46ToAwMD..." }

GET _search                                        // no index in the path when using a PIT
{
  "size": 3,
  "pit": { "id": "46ToAwMD...", "keep_alive": "1m" },
  "sort": [ { "order_date": "asc" } ],             // a tiebreaker (_shard_doc) is added automatically
  "search_after": [ 1770076800000, 2 ]             // copy the "sort" array of the previous page's last hit
}
```
Close it with `DELETE _pit` (body `{ "id": "…" }`). `scroll` is no longer recommended for this.

---

## 8. ES|QL and the SQL API
```json
// ES|QL (Elasticsearch 8.14+): a piped query language
POST _query?format=txt
{ "query": "FROM orders | WHERE status != \"CANCELLED\" | STATS revenue = SUM(amount) BY status | SORT revenue DESC" }

// SQL API (read-only SELECTs, translated to Query DSL)
POST _sql?format=txt
{ "query": "SELECT status, COUNT(*) AS orders, SUM(amount) AS revenue FROM orders GROUP BY status" }
// CANCELLED 1 7000 · DELIVERED 6 166200 · SHIPPED 1 7000
```
OpenSearch has a SQL and PPL plugin instead: `POST _plugins/_sql`, `POST _plugins/_ppl`.

---

## 9. Index templates, data streams & ILM (logs)
Logs go into time-based backing indices that roll over and age out automatically.
```json
// 1. ILM policy: roll over daily or at 50 GB per shard; delete after 30 days
PUT _ilm/policy/app_logs_policy
{ "policy": { "phases": {
    "hot":    { "actions": { "rollover": { "max_age": "1d", "max_primary_shard_size": "50gb" } } },
    "delete": { "min_age": "30d", "actions": { "delete": {} } }
} } }

// 2. Template: every new data stream named app-logs-* gets these settings and mappings
PUT _index_template/app_logs_template
{
  "index_patterns": ["app-logs-*"],
  "data_stream": {},
  "priority": 200,
  "template": {
    "settings": { "index.lifecycle.name": "app_logs_policy" },
    "mappings": { "properties": { "@timestamp": { "type": "date" }, "message": { "type": "text" } } }
  }
}

// 3. The first write creates the data stream: POST app-logs-web/_doc { "@timestamp": "…", … }
```
OpenSearch's equivalent of ILM is **ISM** (`_plugins/_ism`).

---

## 10. Spark connector (elasticsearch-hadoop)
```python
# Maven: org.elasticsearch:elasticsearch-spark-30_2.12:<your ES version>
es_opts = {"es.nodes": "my-es-host", "es.port": "9200", "es.nodes.wan.only": "true",
           "es.net.http.auth.user": "elastic",
           "es.net.http.auth.pass": dbutils.secrets.get("scope", "es-password")}

(gold_orders_df.write.format("org.elasticsearch.spark.sql").options(**es_opts)
   .option("es.resource", "orders")
   .option("es.mapping.id", "order_id")           # order_id becomes _id → reruns overwrite, no duplicates
   .mode("append").save())

df = spark.read.format("org.elasticsearch.spark.sql").options(**es_opts).load("orders")   # read back
```
OpenSearch has its own fork, **opensearch-hadoop**.

---

## Interview questions
1. What is an inverted index, and why is it faster than `LIKE '%x%'`?
2. `text` vs `keyword`? Why does a `term` query on a text field often return nothing?
3. `match` vs `term`? `must` vs `filter`?
4. Shards vs replicas? Can you change the primary shard count later?
5. How do you page through 1 million hits? *(PIT + `search_after`, not `from/size`.)*
6. How do you reload a Delta table into an index without duplicates? *(`es.mapping.id`, or a new index + alias swap.)*

## Gotchas
- **Mapping explosion:** dynamic mapping on unpredictable keys (ids as field names) creates thousands of fields (default limit 1,000, `index.mapping.total_fields.limit`). Use `"dynamic": "strict"` or the `flattened` type
- **Dynamic mapping guesses types** from the first document (`"amount": "100"` becomes text + keyword). Define mappings up front
- You **can't change a field's type** in place: create a new index, `_reindex`, then switch an **alias** to it
- `term` on a `text` field compares against lowercased tokens, so `"DELIVERED"` won't match. Use the `.keyword` sub-field
- Arrays of objects are **flattened** (`items.product` and `items.qty` lose their pairing); use the `nested` type if you query them together
- `from + size` is capped at 10,000, and `hits.total` shows "10000+" unless `track_total_hits: true`
- Writes appear only after a refresh (1 s); in tests use `?refresh=wait_for`