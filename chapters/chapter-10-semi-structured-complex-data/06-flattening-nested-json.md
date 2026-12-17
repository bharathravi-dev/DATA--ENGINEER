# 06: Flattening Deeply Nested JSON (a Generic flatten Function)

> Warehouses, BI tools and CSV exports want flat tables. Writing `select("order.customer.address.geo.lat")` for 50 fields is tedious and breaks when the schema changes. A classic interview task is to write a **generic flatten function** that walks the schema. This lesson writes one, runs it, and then explains why a blind flatten is not what you want in silver.

## What you'll learn
- Walking a schema recursively (`StructType`, `ArrayType`)
- A `flatten()` that handles structs and (optionally) arrays of structs
- Naming flattened columns, and backticks for odd names
- When to flatten, and when to model tables instead

**Lab:** [project/labs/lab_06_flatten.py](project/labs/lab_06_flatten.py) · output in [results/labs/lab_06_flatten.txt](project/results/labs/lab_06_flatten.txt)

---

## 1. The function

```python
from pyspark.sql.types import ArrayType, StructType

def flatten(df, sep="__", explode_arrays=False):
    """Flatten every struct into top-level columns named parent__child.
    Arrays of structs are exploded (explode_outer) when explode_arrays=True, otherwise kept.
    Repeats until no struct (or array of struct) is left."""
    while True:
        fields = df.schema.fields
        struct_cols = [f.name for f in fields if isinstance(f.dataType, StructType)]
        array_cols = [f.name for f in fields if explode_arrays and isinstance(f.dataType, ArrayType)
                      and isinstance(f.dataType.elementType, StructType)]
        if not struct_cols and not array_cols:
            return df
        if array_cols:                      # ONE array per pass, or we'd create a cross product
            c = array_cols[0]
            df = df.withColumn(c, F.explode_outer(c))
            continue
        cols = []
        for f in fields:
            if f.name in struct_cols:
                cols += [F.col(f"`{f.name}`.`{s.name}`").alias(f"{f.name}{sep}{s.name}") for s in f.dataType.fields]
            else:
                cols.append(F.col(f"`{f.name}`"))
        df = df.select(cols)
```

Design choices:
- **Iterative, one level per pass**: each `select` expands one level of structs; the loop stops when none remain. No Python recursion depth issues, one `select` per level.
- **`__` separator**: `order__customer__city` can't be confused with a real column containing `_`. Dots in names would need backticks forever.
- **Backticks** around every name so fields like `order` (keyword) or `first-name` work.
- **`explode_outer`** so empty arrays don't delete rows (lesson 05), and **one array at a time** to avoid cross products.

## 2. Results

Structs only:
```
columns: 17
  event_id                             string
  order__customer__address__geo__lat   double
  order__customer__address__pin        string
  order__customer__city                string
  order__items                         array<struct<addons:array<string>,name:string,price:double,q...
  order__order_id                      bigint
  ...
  tags__app_version                    string
  tags__experiment                     string
rows: 5000
```
With arrays exploded:
```
columns: 21 | rows: 10148 (one per item)
|order__order_id|order__items__sku|order__items__qty|order__customer__address__geo__lat|
|              1|        CT-PONGAL|                2|                             13.08|
```

## 3. Why a blind flatten is risky
```
struct 'tags' became ['tags__app_version', 'tags__experiment', 'tags__platform'] -> a new tag key tomorrow = a new column
grain changed: order-level columns are repeated on every item row -> 10148 rows vs 5000 orders
```
1. **Schema follows the data.** Every new nested field becomes a new column; every new tag key too. Downstream tables churn.
2. **Grain mixing.** Exploding items puts order-level and item-level facts in one table. `sum(basket_total)` over it double-counts multi-item orders.
3. **Multiple arrays.** Exploding `items` then `addons` gives one row per addon per item: a third grain.

**In silver, model tables by grain instead:** `orders` (one per order, structs flattened, `tags` kept as a map), `order_items` (one per item, from `posexplode`), maybe `item_addons`. That's what the mini project does. Keep `flatten()` for exports, exploration and wide denormalised gold tables where you've decided the grain.

## Try it
1. Change `flatten` to take a `max_depth` and stop early.
2. Make it convert maps to JSON strings (`to_json`) so a CSV export works.
3. Flatten with `explode_arrays=True` on the events and check how many rows an order with 3 items and 2 addons on each item produces. Why?

## Key takeaways
- A generic flatten walks `df.schema`, expanding structs level by level, exploding at most one array per pass with `explode_outer`.
- Name with a clear separator; backtick every name.
- Blind flattening mixes grains and follows schema drift. Model silver tables by grain.

Next: [07: from_json, to_json, get_json_object and VARIANT](07-json-functions-and-variant.md)
