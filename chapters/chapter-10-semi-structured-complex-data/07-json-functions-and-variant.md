# 07: from_json, to_json, get_json_object, and the VARIANT Type

> Often JSON arrives not as files but as a **string column**: a Kafka message value, a database column holding a JSON payload, an API response stored in a table. Spark has four ways to work with it. Spark 4.0 adds a fifth, the `VARIANT` type, which is the biggest change to semi-structured data in years.

## What you'll learn
- `get_json_object`: one field by JSONPath, always a string
- `schema_of_json` + `from_json`: parse to typed columns (and the sampling trap)
- `from_json` modes on bad input
- `to_json`: structs back to strings
- `VARIANT`: `parse_json`, `variant_get`, `schema_of_variant`

**Lab:** [project/labs/lab_07_json_functions.py](project/labs/lab_07_json_functions.py) · output in [results/labs/lab_07_json_functions.txt](project/results/labs/lab_07_json_functions.txt)

---

## 1. JSON in a string column
```python
raw = spark.read.text(path).withColumnRenamed("value", "json")    # like a Kafka value after CAST(value AS STRING)
```

## 2. get_json_object
```python
raw.select(F.get_json_object("json", "$.order.order_id").alias("order_id"),
           F.get_json_object("json", "$.order.items[0].sku").alias("first_sku"),
           F.get_json_object("json", "$.tags.experiment").alias("experiment"))
```
```
|order_id|     city|first_sku|experiment|
|       1|  Chennai|CT-PONGAL|      NULL|
```
No schema needed, missing paths give NULL, **every result is a string**, and each call re-parses the JSON. Fine for pulling 1–2 fields; slow for 20. `json_tuple(col, "a", "b")` pulls several top-level keys in one parse.

## 3. from_json with a schema
```python
ddl = spark.range(1).select(F.schema_of_json(F.lit(sample_json))).first()[0]
parsed = raw.select(F.from_json("json", ddl).alias("e")).select("e.*")
```
Parses once into typed nested columns. But:
```
does the inferred schema contain 'experiment'? False -> the first event had no experiment tag,
so tags.experiment is LOST for all 5000 rows
```
`schema_of_json` infers from **one** sample string. If that sample lacks a field, the field doesn't exist in the schema, and `from_json` silently drops it for every row. 1,040 events had an experiment tag; with this schema none of them do. Write the schema yourself (and use `MAP` for variable keys) instead of inferring from one record.

### Bad input
```
|{"order_id": 1} |{1}   |
|{"order_id": "x"|{NULL}|           <- unparseable: NULL struct fields (PERMISSIVE)
FAILFAST -> Py4JJavaError [MALFORMED_RECORD_IN_PARSING.WITHOUT_SUGGESTION] Malformed records are detected in record parsing: [null].
```
`from_json(col, schema, {"mode": "FAILFAST"})` stops the job instead. In streaming (Ch 14) you usually keep PERMISSIVE and route rows with NULL parse results to a dead-letter table.

## 4. to_json
```python
ev.select(F.to_json(F.struct("order.order_id", "order.payment")).alias("payload"))
# {"order_id":1,"payment":{"method":"CASH"}}
```
NULL fields are omitted (coupon was NULL). Used to write Kafka messages, API payloads, or to store a variable struct as one column in a CSV export.

## 5. VARIANT (Spark 4.0)
```python
v = raw.select(F.parse_json("json").alias("v"))          # type: variant
v.select(F.variant_get("v", "$.order.order_id", "bigint"),
         F.variant_get("v", "$.order.items[0].price", "double"),
         F.variant_get("v", "$.tags.experiment", "string").alias("experiment")).filter("experiment IS NOT NULL")
```
```
|order_id|first_price|   experiment|
|       5|       80.0| new_checkout|
|       6|      250.0|free_delivery|
```
`VARIANT` stores the parsed JSON in an efficient binary form. You parse **once**, query **any** path later with a type, and new fields are never lost (all 1,040 experiment tags are there, exercise 13). `try_variant_get` returns NULL instead of failing on a type mismatch. `schema_of_variant` shows the shape (`OBJECT<event_id: STRING, ...`).

| | String + `get_json_object` | `from_json` struct | `VARIANT` |
|---|---|---|---|
| Schema needed | No | Yes | No |
| Parse cost | Every query, every field | Once | Once |
| New fields | Available | **Lost** unless schema updated | Available |
| Types | Strings | Typed | Typed on extract |
| Columnar pruning / stats | No | Yes, per field | Partial ("shredding" of common paths is the roadmap direction ⚠️ VERIFY) |

**Where it fits:** bronze/silver tables for event payloads whose shape changes often. Delta and Databricks support VARIANT columns (Delta 4.0, DBR 15.3+ ⚠️ VERIFY versions). For fields queried constantly, still promote them to typed columns.

## Try it
1. Compare the type of `items[0].qty` from `get_json_object` and from `from_json`.
2. Count events with an experiment tag via VARIANT and via `from_json` with the inferred schema.
3. Build a JSON string per order with only `order_id` and a list of SKUs.

## Key takeaways
- `get_json_object`: quick, schema-less, strings, re-parses per call.
- `from_json` with a declared schema is the typed path; `schema_of_json` from one sample silently drops fields.
- `to_json` for outgoing payloads.
- `VARIANT` (Spark 4.0): parse once, query any path, keep new fields.

Next: [08: Higher-order functions](08-higher-order-functions.md)
