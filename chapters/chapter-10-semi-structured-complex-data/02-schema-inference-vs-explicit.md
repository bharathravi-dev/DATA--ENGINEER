# 02: Schema Inference vs Explicit Schema (and Schema Drift)

> Inference is great for exploring JSON. In a pipeline it's a liability: it costs an extra pass, it makes wrong type choices (strings for timestamps, structs for maps), and its output changes whenever the data changes. This lesson measures the difference and shows what happens when a new field appears.

## What you'll learn
- Writing a nested DDL schema (structs, arrays, maps)
- Inferred vs explicit: speed, types, and the struct-vs-map decision
- Schema drift: what each approach does with a new field
- Options: `samplingRatio`, `primitivesAsString`, `prefersDecimal`, schema hints

**Lab:** [project/labs/lab_01_read_json.py](project/labs/lab_01_read_json.py) (sections 4–5)

---

## 1. A nested DDL schema

```python
DDL = """event_id STRING, event_type STRING, event_ts TIMESTAMP,
  `order` STRUCT<order_id: BIGINT,
                 customer: STRUCT<id: INT, city: STRING, address: STRUCT<pin: STRING, geo: STRUCT<lat: DOUBLE, lon: DOUBLE>>>,
                 restaurant: STRUCT<id: INT, name: STRING>,
                 items: ARRAY<STRUCT<sku: STRING, name: STRING, qty: INT, price: DOUBLE, addons: ARRAY<STRING>>>,
                 payment: STRUCT<method: STRING, coupon: STRING>>,
  tags MAP<STRING, STRING>"""
df = spark.read.schema(DDL).json(path)
```
Tip: get a starting point with `print(spark.read.json(sample).schema.simpleString())` and then edit the types.

## 2. Measured

```
inferred : 0.35s  event_ts type = string,    tags type = struct<app_version:string,experiment:str...
explicit : 0.22s  event_ts type = timestamp, tags type = map<string,string>
inference made 'tags' a STRUCT with a field per key seen: ['app_version', 'experiment', 'platform']
```

Three differences:
1. **Speed:** inference is a separate job that reads the data first. On 5,000 events it's 0.13 s; on 2 TB of daily JSON it's a full extra scan.
2. **Types:** the explicit schema parses `event_ts` as a `TIMESTAMP` directly (ISO-8601 with `Z` works by default). Inferred, it's a string you must cast.
3. **Struct vs map:** inference can't know that `tags` is a bag of arbitrary keys, so it makes a struct with one field per key it saw. A new tag key tomorrow = a new column, and a key seen once in a billion rows = a column that's NULL everywhere. Declaring `MAP<STRING, STRING>` says "any keys, all strings".

### Struct or map?
| Use a **struct** when | Use a **map** when |
|---|---|
| Fields are known and fixed (`address.pin`, `geo.lat`) | Keys vary per record (tags, attributes, feature flags, HTTP headers) |
| Fields have different types | All values share a type |
| You want columnar pruning per field in Parquet | Number of distinct keys is large or unbounded |

## 3. Schema drift

From 5 March the app adds `order.delivery_fee`:
```
inferred : delivery_fee in schema? True
explicit : delivery_fee in schema? False (silently ignored)
```

| | Inferred | Explicit |
|---|---|---|
| New field | Appears automatically (and downstream code may break on the new column) | **Silently dropped** |
| Removed field | Disappears; code referencing it fails | Column stays, all NULL |
| Type change (`qty: 2` → `qty: "2"`) | Type changes (long → string) | NULL or corrupt record |

Neither is "safe". Production pipelines use an explicit contract **plus** a drift check that compares today's inferred schema with the contract and alerts on new or missing fields. The mini project's `drift_report()` does exactly that and found `order.delivery_fee` and `order.items[].spice_level` (lesson 10).

Platform tools that automate this:
- **Databricks Auto Loader:** `cloudFiles.schemaEvolutionMode` = `addNewColumns` (fail, then restart with the new column), `rescue` (unknown fields go to `_rescued_data` as JSON), `failOnNewColumns`, `none`. Schema hints let you fix some types and infer the rest (Ch 12).
- **Delta `mergeSchema`:** allow new columns on write (Ch 7 lesson 09).
- **Schema registries** (Avro/Protobuf with Kafka) enforce compatibility at the producer (Ch 13).

## 4. Reader options
| Option | Effect |
|---|---|
| `samplingRatio` | Infer from a fraction of rows (faster, may miss rare fields) |
| `primitivesAsString` | Infer every primitive as string (no lost precision; cast later) |
| `prefersDecimal` | Infer decimals instead of doubles |
| `dropFieldIfAllNull` | Drop columns that are NULL in every sampled row |
| `timestampFormat` | Parse a non-ISO timestamp format with an explicit schema |
| `mode`, `columnNameOfCorruptRecord` | Bad records (Ch 9 lesson 12) |

## Try it
1. Read the events with `samplingRatio=0.01`. Is `tags.experiment` still in the inferred schema? Re-run with different seeds of data.
2. Add a JSON line where `qty` is `"2"` (a string). What does each approach produce?
3. Write a function that prints the paths in an inferred schema that aren't in your DDL.

## Key takeaways
- Declare schemas for pipelines: one pass, right types, maps where keys vary.
- Inference turns key-value bags into wide structs.
- Explicit schemas drop new fields silently; add a drift check (or Auto Loader's rescue column).

Next: [03: Reading XML](03-reading-xml.md)
