# Amazon DynamoDB Commands

> **What it is:** AWS's fully managed, serverless **key-value and document** database. It gives single-digit-millisecond latency at any scale, with no servers to manage. It's used for app backends, shopping carts, user profiles, IoT and gaming.
> **As a data engineer (AWS track):** you'll export DynamoDB to S3 for analytics (Export to S3 → Glue/Athena/Spark), consume **DynamoDB Streams** (CDC) with Lambda or Kinesis, and sometimes write serving data into it.
> **Practice:** DynamoDB Local (`docker run -p 8000:8000 amazon/dynamodb-local`) plus the AWS CLI with `--endpoint-url http://localhost:8000`, or the AWS free tier.

---

## 1. Concepts
| SQL | DynamoDB |
|---|---|
| Table | Table |
| Row | **Item** (max 400 KB) |
| Column | **Attribute** (schemaless, except for the key) |
| Primary key | **Partition key** (HASH) alone, or partition key + **sort key** (RANGE) |
| Index | **GSI** (Global Secondary Index: a different partition/sort key) / **LSI** (Local: same partition key, different sort key; defined at creation) |
| SQL | The API (`GetItem`, `Query`, `Scan`, `PutItem`…) or **PartiQL** (SQL-like) |

**Like Cassandra: design for your access patterns first.** Efficient reads need the partition key.
- `GetItem`: one item by its full primary key (fastest)
- `Query`: items with one partition key (optionally a sort-key condition) ✅
- `Scan`: reads the **entire table** ❌ (slow and expensive; avoid it in apps)

**Capacity modes:** On-demand (pay per request) or Provisioned (RCU/WCU with auto scaling).
**Consistency:** reads are eventually consistent by default; `ConsistentRead=true` costs 2× the read capacity.

---

## 2. Create a table (AWS CLI)
```bash
aws dynamodb create-table \
  --table-name Orders \
  --attribute-definitions AttributeName=customer_id,AttributeType=N AttributeName=order_date,AttributeType=S \
  --key-schema AttributeName=customer_id,KeyType=HASH AttributeName=order_date,KeyType=RANGE \
  --billing-mode PAY_PER_REQUEST

aws dynamodb list-tables
aws dynamodb describe-table --table-name Orders
aws dynamodb delete-table --table-name Orders
```
> Only **key attributes** are declared up front. Every other attribute is free-form per item.
> Types in the low-level API: `S` (string), `N` (number, always sent as a string), `BOOL`, `NULL`, `M` (map), `L` (list), `SS`/`NS` (sets), `B` (binary).

---

## 3. Write items
```bash
aws dynamodb put-item --table-name Orders --item '{
  "customer_id": {"N": "1"}, "order_date": {"S": "2026-01-05#1"},
  "order_id": {"N": "1"}, "amount": {"N": "60800"}, "status": {"S": "DELIVERED"},
  "items": {"L": [{"S": "Laptop"}, {"S": "Mouse"}]}
}'
# put-item REPLACES the whole item if the key exists (an upsert)

# Insert only if new (a conditional write)
aws dynamodb put-item --table-name Orders --item '{"customer_id":{"N":"1"},"order_date":{"S":"2026-01-05#1"}}' \
  --condition-expression "attribute_not_exists(customer_id)"

# Update specific attributes
aws dynamodb update-item --table-name Orders \
  --key '{"customer_id":{"N":"1"},"order_date":{"S":"2026-03-10#7"}}' \
  --update-expression "SET #s = :new, amount = amount + :inc" \
  --expression-attribute-names '{"#s":"status"}' \
  --expression-attribute-values '{":new":{"S":"DELIVERED"}, ":inc":{"N":"100"}}'
# "status" is a reserved word → aliased with #s

aws dynamodb delete-item --table-name Orders --key '{"customer_id":{"N":"1"},"order_date":{"S":"2026-01-05#1"}}'
```
**Sort-key design trick:** `order_date#order_id` (e.g. `2026-03-10#7`) keeps the items sorted by date and unique.

---

## 4. Read items
```bash
# GetItem: by the full primary key
aws dynamodb get-item --table-name Orders --key '{"customer_id":{"N":"1"},"order_date":{"S":"2026-03-10#7"}}'

# Query: all orders of customer 1 in February 2026, newest first
aws dynamodb query --table-name Orders \
  --key-condition-expression "customer_id = :c AND begins_with(order_date, :m)" \
  --expression-attribute-values '{":c":{"N":"1"}, ":m":{"S":"2026-02"}}' \
  --no-scan-index-forward              # descending sort-key order

# Filter (applied AFTER reading; you still pay for every item read)
aws dynamodb query --table-name Orders \
  --key-condition-expression "customer_id = :c" \
  --filter-expression "#s <> :x" \
  --expression-attribute-names '{"#s":"status"}' \
  --expression-attribute-values '{":c":{"N":"1"}, ":x":{"S":"CANCELLED"}}'

# Scan: the whole table (avoid in production)
aws dynamodb scan --table-name Orders --max-items 10
```
Sort-key conditions: `=`, `<`, `<=`, `>`, `>=`, `BETWEEN :a AND :b`, `begins_with()`.

---

## 5. PartiQL (SQL-like syntax)
```bash
aws dynamodb execute-statement --statement "SELECT * FROM Orders WHERE customer_id = 1"
aws dynamodb execute-statement --statement "SELECT order_id, amount FROM Orders WHERE customer_id = 1 AND begins_with(order_date, '2026-02')"
aws dynamodb execute-statement --statement "INSERT INTO Orders VALUE {'customer_id': 5, 'order_date': '2026-03-25#9', 'amount': 800}"
aws dynamodb execute-statement --statement "UPDATE Orders SET status = 'DELIVERED' WHERE customer_id = 1 AND order_date = '2026-03-10#7'"
aws dynamodb execute-statement --statement "DELETE FROM Orders WHERE customer_id = 5 AND order_date = '2026-03-25#9'"
```
⚠️ A PartiQL `SELECT` **without the partition key in WHERE becomes a full Scan**. It looks like SQL, but there are no joins and no GROUP BY.

---

## 6. Secondary indexes
```bash
# GSI: query orders by status (a different partition key)
aws dynamodb update-table --table-name Orders \
  --attribute-definitions AttributeName=status,AttributeType=S AttributeName=order_date,AttributeType=S \
  --global-secondary-index-updates '[{"Create":{"IndexName":"status-date-index",
      "KeySchema":[{"AttributeName":"status","KeyType":"HASH"},{"AttributeName":"order_date","KeyType":"RANGE"}],
      "Projection":{"ProjectionType":"ALL"}}}]'

aws dynamodb query --table-name Orders --index-name status-date-index \
  --key-condition-expression "#s = :s" --expression-attribute-names '{"#s":"status"}' \
  --expression-attribute-values '{":s":{"S":"SHIPPED"}}'
```
| | GSI | LSI |
|---|---|---|
| Partition key | Different from the table's | Same as the table's |
| When created | Any time | Only at table creation |
| Consistency | Eventual only | Strong possible |
| Limit | 20 per table (default) | 5 per table |

---

## 7. Other features
| Feature | What it does |
|---|---|
| **TTL** | `aws dynamodb update-time-to-live --table-name Sessions --time-to-live-specification "Enabled=true, AttributeName=expires_at"` (an epoch-seconds attribute; items are deleted automatically) |
| **DynamoDB Streams** | An ordered change log (CDC) of item-level changes for 24 h → Lambda / Kinesis → S3 / Delta |
| **Transactions** | `transact-write-items` / `transact-get-items` (ACID across up to 100 items) |
| **Batch ops** | `batch-write-item` (25 items), `batch-get-item` (100 items) |
| **Export to S3** | `aws dynamodb export-table-to-point-in-time --table-arn … --s3-bucket …` (DynamoDB JSON or Ion; no read capacity consumed) → query with Athena/Glue/Spark |
| **PITR** | Point-in-time recovery (35 days) |
| **Global tables** | Multi-region, active-active replication |
| **DAX** | An in-memory cache in front of DynamoDB |

---

## 8. Single-table design (advanced, often asked)
Store several entity types in **one table** using generic keys, so related items are fetched together in one Query:
| PK | SK | Attributes |
|---|---|---|
| `CUST#1` | `PROFILE` | name=Anil, city=Bangalore |
| `CUST#1` | `ORDER#2026-01-05#1` | amount=60800, status=DELIVERED |
| `CUST#1` | `ORDER#2026-02-03#3` | amount=12000 |
| `CUST#2` | `PROFILE` | name=Bhavna |

`Query PK = 'CUST#1'` returns the profile plus every order in one request. `begins_with(SK, 'ORDER#2026-02')` returns February's orders.

---

## Interview questions
1. Query vs Scan?
2. Partition key vs sort key? What makes a good partition key?
3. GSI vs LSI?
4. How do you get DynamoDB data into a data lake? *(Export to S3 / Streams → Kinesis Firehose / Glue connector.)*
5. What is a hot partition, and how do you avoid it? *(Pick a high-cardinality key; add a random or calculated suffix, "write sharding".)*
6. DynamoDB vs Cassandra? *(Similar data model; DynamoDB is fully managed and AWS-only; Cassandra is open source and self-managed or offered by several vendors.)*

## Gotchas
- Filter expressions don't reduce the read cost (the items are read, then filtered)
- 400 KB item limit
- Many attribute names are reserved words (`status`, `name`, `date`), so use `#alias`
- Numbers are sent as strings in the low-level API (`{"N": "60800"}`)
- Scans on big tables are slow and expensive
- Hot partitions throttle requests
