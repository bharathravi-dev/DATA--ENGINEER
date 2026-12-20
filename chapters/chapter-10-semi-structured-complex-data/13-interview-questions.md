# 13: Interview Questions

> 30 questions on semi-structured and complex data, with answers. ⭐ = very common. Numbers come from this chapter's labs.

**1. ⭐ How do you read nested JSON in Spark?**
`spark.read.json(path)` (JSON Lines by default) or with an explicit nested schema. Objects become structs, arrays become arrays; navigate with dot notation (`order.customer.city`).

**2. ⭐ What is `multiLine` for, and what's its cost?**
For pretty-printed JSON or a top-level array spread over lines. Without it every line is a corrupt record. Multi-line files can't be split, so each file is one task.

**3. ⭐ Inferred vs explicit schema for JSON in production?**
Explicit: one pass instead of two, correct types (timestamps, maps), stable output. Inference also turned `tags` into a struct with one column per key. Add a drift check because explicit schemas silently drop new fields.

**4. How do you handle schema evolution / drift in JSON sources?**
Explicit contract + drift report comparing inferred vs contract paths; Auto Loader `schemaEvolutionMode` (`addNewColumns`, `rescue` → `_rescued_data`); Delta `mergeSchema` on write; schema registry for Kafka. Keep raw payloads in bronze (string or VARIANT) to backfill new fields.

**5. Struct vs map: when to use each?**
Struct for fixed, known fields of different types (prunable per field). Map for variable keys with one value type (tags, attributes). Promote frequently filtered map keys to columns.

**6. How do you read XML in Spark?**
Spark 4.0: built-in `format("xml").option("rowTag", "restaurant")`; earlier: `spark-xml`. Attributes become `_attr` columns, repeated elements arrays, text-with-attributes `_VALUE`. `from_xml` parses XML in a column.

**7. ⭐ `explode` vs `explode_outer`?**
`explode` drops rows whose array is empty or NULL; `explode_outer` keeps them with NULL. Lab: 6,053 vs 12,185 rows when exploding optional addons.

**8. `posexplode` and `inline`?**
`posexplode` adds the 0-based position (line numbers, keys). `inline` explodes an array of structs directly into columns.

**9. ⭐ What happens if you explode two arrays in the same select chain?**
A cross product per row (items × tags: 10,148 → 22,362 rows). Explode one array per table, or `arrays_zip` parallel arrays first.

**10. ⭐ Write a generic function to flatten nested JSON.**
Loop over `df.schema`; for each `StructType` column select its fields as `parent__child` (backticked); optionally `explode_outer` one array-of-structs column per pass; repeat until no structs remain. (Lesson 06 has the code.)

**11. Why not flatten everything into one table?**
It mixes grains (order-level values repeated per item → double counting) and makes the table schema follow the data. Model silver tables by grain: orders, order_items.

**12. ⭐ `get_json_object` vs `from_json`?**
`get_json_object`: JSONPath, no schema, returns strings, re-parses per call. `from_json`: parse once with a schema into typed nested columns.

**13. What's the risk of `schema_of_json` on a sample?**
It infers from one string; fields missing from that sample are dropped for all rows. Lab: 1,040 experiment tags lost.

**14. ⭐ What is the VARIANT type?**
Spark 4.0 type for semi-structured data: `parse_json` once into an efficient binary form; query any path with `variant_get(v, '$.a.b', 'type')`; new fields aren't lost; no schema up front.

**15. How do you turn a struct into a JSON string and why?**
`to_json(struct(...))`, for Kafka messages, API payloads, or storing variable structs in flat formats.

**16. ⭐ What are higher-order functions? Give examples.**
Functions taking a lambda over array elements inside a row: `transform`, `filter`, `exists`, `forall`, `aggregate`, `zip_with`, and map versions. No explode, no shuffle, no UDF.

**17. Compute an order's total from an array of items without exploding.**
`aggregate(items, 0D, (acc, x) -> acc + x.qty * x.price)`. The zero must match the type (`0.0`); `lit(0)` fails with a datatype mismatch.

**18. HOF vs Python UDF on arrays?**
HOFs compile to JVM expressions; UDFs serialize each array to Python. Lab: 0.29 s vs 0.96 s on 160,000 orders.

**19. ⭐ `collect_list` vs `collect_set`?**
List keeps duplicates, set dedups; both skip NULLs; neither guarantees order.

**20. How do you get an ordered list from `collect_list`?**
Collect structs with the sort key first and `sort_array`, or `array_sort` with a comparator. Sorting before `groupBy` isn't reliable.

**21. Why can `collect_list` cause OOM?**
All values of a key go into one array in one task (no partial reduction). Skewed keys kill a task. Filter/rank before collecting.

**22. Change one field inside a nested struct.**
`col("order.payment").withField("method", lower(...))`; `dropFields` to remove. For each element of an array of structs: `transform(arr, x -> x.withField(...))`.

**23. What happens with `arr[10]` on a 3-element array in Spark 4?**
ANSI mode raises `INVALID_ARRAY_INDEX`. Use `try_element_at` (1-based) or check `size`.

**24. `order.items.sku` on an array of structs?**
Returns `array<string>` of each element's sku: lets you use `array_contains` without exploding.

**25. How are nested types stored in Parquet, and does it matter?**
Struct leaves are separate columns: reading `order.customer.city` reads only that leaf (nested pruning). Maps and arrays have no per-key/per-element stats, so filters on them can't skip files.

**26. How do you parse a JSON column in a Kafka stream?**
`CAST(value AS STRING)`, `from_json(value, schema)` with an explicit schema (PERMISSIVE), route NULL results to a dead-letter table (Ch 14).

**27. How would you detect that the source added a field?**
Infer a sample's schema, compute leaf paths, diff against the contract (excluding maps and partition columns). Alert on new/missing paths. The mini project found `order.delivery_fee` and `order.items[].spice_level`.

**28. JSON Lines vs JSON array files for a data lake?**
JSON Lines: splittable, appendable, one bad line doesn't break the file. Arrays need `multiLine`, one task per file.

**29. A table has a `STRING` column with JSON. Queries are slow. Options?**
Parse once into typed columns or VARIANT in silver; promote hot fields; avoid repeated `get_json_object` calls.

**30. When would you keep nested data instead of flattening?**
When consumers want documents (APIs, NoSQL), when arrays are naturally part of the row (addons on a line), when the schema varies (VARIANT/map), or to avoid exploding huge arrays. Parquet/Delta handle nested types efficiently.

---

**Next:** [14: Practice Plan and Checklist](14-practice-plan-and-checklist.md)
