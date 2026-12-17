# 09: Spark Connectors: Snowflake, Kafka, Cassandra, MongoDB (and Friends)

> Beyond files and JDBC, Spark talks to most systems through **connectors**: a jar that adds a `format(...)` with its own options, usually with pushdown and parallelism built in. You won't memorise every option; you should know the shape of each, what's pushed down, and the traps.

## What you'll learn
- The common shape: `--packages` + `format` + connection options + secrets
- Snowflake, Kafka (batch), Cassandra and MongoDB reads/writes
- BigQuery, Redshift, Synapse in one table
- What to check when picking a connector

⚠️ NOT RUN: these need running services. Package versions change with Spark versions; ⚠️ VERIFY the coordinates on Maven Central for your Spark/Scala version (Spark 4.0 uses Scala **2.13**, so look for `_2.13` artifacts). On Databricks, Snowflake, Kafka, MongoDB and others are pre-installed or one click away.

---

## 1. The common shape
```python
df = (spark.read.format("<connector>")
      .option("<connection option>", "...")        # host / URL / account
      .option("<auth option>", secret("..."))      # from a secret store
      .option("<what to read>", "...")             # table / collection / topic / query
      .load())
```
Plus the jar: `--packages group:artifact_2.13:version`, a cluster library, or the platform's built-in connector.

## 2. Snowflake
```python
sf = {"sfURL": "<account>.snowflakecomputing.com", "sfUser": "etl_user", "sfPassword": secret("sf-pass"),
      "sfDatabase": "FOODRUN", "sfSchema": "GOLD", "sfWarehouse": "ETL_WH", "sfRole": "ETL_ROLE"}
orders = spark.read.format("snowflake").options(**sf).option("query", "SELECT * FROM ORDERS WHERE ORDER_DATE = '2026-03-01'").load()
(gold.write.format("snowflake").options(**sf).option("dbtable", "RESTAURANT_DAILY").mode("append").save())
```
- Format name is `snowflake` on Databricks, `net.snowflake.spark.snowflake` elsewhere (package `net.snowflake:spark-snowflake_2.13`).
- **Query pushdown**: filters, projections, aggregations and joins on Snowflake tables are translated to SQL and run in Snowflake.
- Writes and big reads go through a **stage** (internal or S3/Azure) and `COPY`, not row-by-row: exactly lesson 10's pattern. Use key-pair or OAuth auth instead of passwords in production.
- Costs are on both sides: Spark cluster time and Snowflake warehouse credits.

## 3. Kafka (batch read and write; streaming is Ch 13–14)
```python
raw = (spark.read.format("kafka")                         # readStream for streaming
       .option("kafka.bootstrap.servers", "broker1:9092,broker2:9092")
       .option("subscribe", "foodrun.orders")
       .option("startingOffsets", "earliest").option("endingOffsets", "latest")
       .load())                                            # columns: key, value (binary), topic, partition, offset, timestamp
orders = raw.select(F.from_json(F.col("value").cast("string"), ORDER_SCHEMA).alias("o")).select("o.*")
(events.select(F.col("order_id").cast("string").alias("key"), F.to_json(F.struct("*")).alias("value"))
       .write.format("kafka").option("kafka.bootstrap.servers", "...").option("topic", "foodrun.gold-events").save())
```
- Package `org.apache.spark:spark-sql-kafka-0-10_2.13:<your Spark version>`; security via `kafka.security.protocol`, `kafka.sasl.*` options.
- Spark tasks map to **Kafka partitions** (`minPartitions` can split them further).
- The writer needs `key` and `value` columns; the key decides the Kafka partition (ordering per key, Ch 13).
- Batch reads with explicit offsets are useful for backfills and replays.

## 4. Cassandra
```python
spark.conf.set("spark.cassandra.connection.host", "cass1,cass2")
orders = (spark.read.format("org.apache.spark.sql.cassandra")
          .options(keyspace="foodrun", table="orders_by_restaurant").load()
          .filter("restaurant_id = 42 AND order_date = '2026-03-01'"))   # partition key filter is pushed down
(df.write.format("org.apache.spark.sql.cassandra").options(keyspace="foodrun", table="orders_by_customer").mode("append").save())
```
- Package `com.datastax.spark:spark-cassandra-connector_2.13`.
- Spark partitions follow **Cassandra token ranges**; filters on the partition key (and clustering keys, in order) are pushed down. Other filters mean a full table scan.
- Writes are upserts by primary key; tune `spark.cassandra.output.concurrent.writes` and batch sizes, and watch the cluster's latency. Data modelling for Cassandra is Ch 15.

## 5. MongoDB
```python
orders = (spark.read.format("mongodb")
          .option("connection.uri", secret("mongo-uri")).option("database", "foodrun").option("collection", "orders")
          .load())                                                     # schema inferred by sampling documents
orders.filter("status = 'DELIVERED'")                                  # pushed down as a $match stage
(df.write.format("mongodb").option("connection.uri", "...").option("database", "foodrun")
   .option("collection", "restaurant_daily").option("operationType", "replace").option("idFieldList", "restaurant_id,order_date")
   .mode("append").save())
```
- Package `org.mongodb.spark:mongo-spark-connector_2.13` (version 10.x+ uses format `mongodb`).
- Schema is **inferred from a sample**: give an explicit schema for production (nested documents → structs/arrays, Ch 10).
- Filters and projections become an **aggregation pipeline** (`aggregation.pipeline` option for custom stages).
- `operationType` replace/update with `idFieldList` makes writes idempotent upserts.

## 6. Cloud warehouses in one table
| Target | Connector / path | How big writes work |
|---|---|---|
| **BigQuery** | `spark-bigquery-connector`, `format("bigquery")` | Direct write via Storage Write API, or indirect via GCS staging |
| **Redshift** | Redshift connector (built into Databricks and EMR) | UNLOAD/COPY via S3 staging; needs an IAM role |
| **Synapse dedicated pool** | `format("com.databricks.spark.sqldw")` / Synapse connector | PolyBase/COPY via ADLS staging |
| **Snowflake** | `format("snowflake")` | Stage + COPY |
| **Postgres/MySQL as targets** | JDBC (lesson 08) | Staging table + MERGE |

## 7. Choosing and checking a connector
1. Is it **maintained** for your Spark/Scala version? (Spark 4.0 needs `_2.13` builds.)
2. What is **pushed down** (filters, projections, aggregates, joins)? Check with `explain()`.
3. How does it **parallelise** reads (partitions = Kafka partitions / token ranges / splits)?
4. Are writes **idempotent** (upsert keys) or append-only? What happens on task retry?
5. **Auth** options that work with your secret store and identity model.
6. Back-pressure on the target: concurrency limits so Spark doesn't overload the database.

## Try it
1. Find the current Maven coordinates for the Kafka, MongoDB and Snowflake connectors for Spark 4.0 ⚠️ look them up and note the date.
2. Rewrite the lab 08 JDBC upsert idea for MongoDB using `operationType=replace`.
3. Name two filters on `orders_by_restaurant (PRIMARY KEY ((restaurant_id), order_date, order_id))` that Cassandra can push down and one that it can't.

## Key takeaways
- Connectors follow one shape: package, `format`, connection + auth + target options.
- Know what each pushes down and how it parallelises; verify with `explain()`.
- Big writes to warehouses go through staging + bulk load; make writes idempotent with upsert keys.

Next: [10: Writing to cloud storage and warehouses](10-writing-to-cloud-storage-and-warehouses.md)
