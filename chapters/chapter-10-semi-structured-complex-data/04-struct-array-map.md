# 04: StructType, ArrayType, MapType

> Three complex types cover all nested data. This lesson is the toolkit for each: how to read a field, change one without rebuilding the whole struct, index arrays safely, and look up map keys.

## What you'll learn
- Structs: access, `struct.*`, `struct()`, `withField`, `dropFields`
- Arrays: `size`, `[i]`, `element_at`, `try_element_at`, `array_contains`, sorting; the "array of structs → array of field" trick
- Maps: `map_keys`, `map_values`, `[key]`, exploding a map
- Constructors: `array`, `map`, `named_struct`, `map_from_arrays`, `arrays_zip`

**Lab:** [project/labs/lab_04_complex_types.py](project/labs/lab_04_complex_types.py) · output in [results/labs/lab_04_complex_types.txt](project/results/labs/lab_04_complex_types.txt)

---

## 1. Structs

```python
ev.select("order.restaurant.*")                     # expand all fields into columns
F.struct(F.col("order.order_id").alias("id"), F.col("order.payment.method").alias("pay"))   # build one
```

Changing one field used to mean rebuilding the struct by hand. Since Spark 3.1:
```python
F.col("order.payment").withField("method", F.lower("order.payment.method")).dropFields("coupon")
# payment: struct<method: string>    {cash}, {card}
```
`withField` also works on nested paths: `F.col("order").withField("customer.city", F.upper("order.customer.city"))`.

## 2. Arrays

```python
ev.select("event_id",
    F.size("order.items").alias("n"),
    F.col("order.items")[0]["sku"].alias("first_sku"),          # 0-based
    F.element_at("order.items", -1)["sku"].alias("last_sku"),   # 1-based, negative = from the end
    F.array_contains("order.items.sku", "PZ-COKE").alias("has_coke"),
    F.sort_array("order.items.price", asc=False).alias("prices_desc"))
```
```
|e-000003|1|PZ-COKE|PZ-COKE|true|[60.0]|
```

**The trick:** `order.items.sku` on an *array of structs* returns an *array of the field*:
```
order.items.sku -> [('sku', 'array<string>')]
```
So `array_contains("order.items.sku", ...)` works without exploding.

### Out-of-range indexes (ANSI)
```
items[5] on a short array -> [INVALID_ARRAY_INDEX] The index 5 is out of bounds. The array has 1 elements. ...
try_element_at(items, 6) -> None
```
In Spark 3 an out-of-range index returned NULL. With ANSI on (Spark 4 default) `[i]` and `element_at` throw. Use `try_element_at` (1-based) when short arrays are normal, or guard with `F.when(F.size(c) > i, c[i])`.

| Function | Indexing | Out of range (ANSI on) |
|---|---|---|
| `col[i]` / `getItem(i)` | 0-based | Error |
| `element_at(col, i)` | 1-based, negatives from end | Error |
| `try_element_at(col, i)` | 1-based | NULL |

## 3. Maps

Converting the inferred `tags` struct to a real map (lesson 02) and using it:
```python
tags = F.from_json(F.to_json("tags"), "MAP<STRING,STRING>")
m.select(F.map_keys("tags"), F.col("tags")["platform"], F.col("tags").getItem("experiment"))
```
```
|e-000001|[app_version, platform]|ios    |NULL|
```
Explode a map into `key`, `value` rows:
```
|        key|count|
|app_version| 5000|
| experiment| 1040|
|   platform| 5000|
experiment counts: {'free_delivery': 534, 'new_checkout': 506, None: 3960}
```
Looking up a missing key returns NULL (no error, even with ANSI). Other map functions: `map_values`, `map_entries`, `map_contains_key`, `map_filter`, `transform_values`, `map_concat`.

## 4. Building complex values
```sql
SELECT array(1, 2, 3) AS a, map('UPI', 58, 'CARD', 25) AS m,
       named_struct('lat', 19.07, 'lon', 72.87) AS geo,
       map_from_arrays(array('a','b'), array(1, 2)) AS m2,
       arrays_zip(array('x','y'), array(10, 20)) AS z
```
```
|[1, 2, 3]|{UPI -> 58, CARD -> 25}|{19.07, 72.87}|{a -> 1, b -> 2}|[{x, 10}, {y, 20}]|
```

## 5. Storage notes
- Parquet/Delta store struct fields as separate columns: selecting `order.customer.city` reads only that leaf (nested column pruning, on by default since Spark 3).
- Maps are stored as key/value column pairs: you can't prune to one key, and file statistics don't help filters on map values. Promote frequently filtered keys to real columns in silver.
- Arrays can't have min/max stats per element: `array_contains` filters can't skip files.

## Try it
1. Count orders with more than 2 items, and orders containing "Filter Coffee".
2. Lowercase `payment.method` inside the struct with `withField`.
3. Get the second item's price safely for every order.

## Key takeaways
- Structs: `.*`, `struct()`, `withField`, `dropFields`.
- `array_of_structs.field` gives an array of that field: filter without exploding.
- ANSI makes out-of-range indexes errors; use `try_element_at`.
- Maps for variable keys; promote hot keys to columns for filtering.

Next: [05: explode and friends](05-explode-family.md)
