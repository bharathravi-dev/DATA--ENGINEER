# 05: explode, explode_outer, posexplode, inline

> Arrays don't fit in a table of one value per cell. `explode` turns one row with an array of N elements into N rows. It's how you go from "orders with items" to "order lines", and it's the source of two classic bugs: rows that disappear and rows that multiply.

## What you'll learn
- `explode` vs `explode_outer` (the disappearing-rows bug)
- `posexplode` for positions, `inline` for arrays of structs
- Exploding two arrays at once (the cross-product bug)
- Aggregating exploded data back up

**Lab:** [project/labs/lab_05_explode.py](project/labs/lab_05_explode.py) · output in [results/labs/lab_05_explode.txt](project/results/labs/lab_05_explode.txt)

---

## 1. explode
```python
items = ev.select("order.order_id", F.explode("order.items").alias("item"))
# orders: 5000 | item rows: 10148
items.select("order_id", "item.sku", "item.qty", "item.price")
```
```
|order_id|      sku|qty|price|
|       1|CT-PONGAL|  2| 70.0|
|       2| BR-RAITA|  2| 60.0|
```
Other columns are repeated on each new row. The grain changes from *order* to *order line*: an order-level column (like a delivery fee) summed after the explode is counted once per item. Aggregate order-level values **before** exploding, or keep them in a separate table.

## 2. The disappearing rows
```
item rows                     : 10148
item rows with no addons      : 6132
explode(addons)       -> rows : 6053
explode_outer(addons) -> rows : 12185     = 6053 + 6132
```
`explode` **drops** rows whose array is empty or NULL. The 6,132 items without addons vanished. `explode_outer` keeps them with a NULL element. If you're counting items or computing revenue after exploding an optional array, use `explode_outer` or you'll under-count. (The mini project has 25 orders with empty baskets; they stay in `silver_orders` and simply have no rows in `silver_order_items`.)

## 3. posexplode: keep the line number
```python
ev.select("order.order_id", F.posexplode("order.items").alias("line_no", "it"))
```
```
|order_id|line_no|      sku|
|       1|      0|CT-PONGAL|
```
Positions are 0-based. Useful for "first item in the basket", for ordered event lists, and as part of a primary key (`order_id, line_no`). `posexplode_outer` exists too.

## 4. inline: array of structs → columns in one step
```python
ev.select("order.order_id", F.inline("order.items"))
```
```
|order_id|              addons|  name|price|qty|      sku|
|       1|[extra_cheese, le...|Pongal| 70.0|  2|CT-PONGAL|
```
Same as `explode` followed by `select("item.*")`.

## 5. Two explodes = cross product
```
rows after exploding items AND tag keys: 22362 (items x tags per order)
```
An order with 3 items and 2 tags becomes 6 rows. Unless you really want every combination, explode **one** array per output table: `silver_order_items` from `items`, a separate `order_tags` table from `tags`. If two arrays are parallel (same length, same position meaning), zip them first: `F.explode(F.arrays_zip("a", "b"))`.

## 6. Aggregating after explode
```python
items.groupBy("item.sku", "item.name").agg(
    F.sum("item.qty").alias("qty"),
    F.round(F.sum(F.col("item.qty") * F.col("item.price"))).alias("revenue"))
```
```
|  PZ-FARM|      Farmhouse|1139|454461.0|
|PD-BUTTER| Butter Chicken|1243|422620.0|
```
If you only need a per-order number (basket total, item count), don't explode at all: use `size()` or a higher-order function (lesson 08). Explode + groupBy by order is a shuffle you don't need.

### Cost
`explode` is a narrow transformation (no shuffle), but it multiplies rows: memory, shuffle size and output size of everything after it grow by the average array length. An array of 10,000 events per user exploded early can blow up a job.

## Try it
1. Count each addon across all items.
2. Count items with no addons two ways (`size == 0` and `explode_outer` + NULL).
3. The most common first item per restaurant.

## Key takeaways
- `explode` drops empty/NULL arrays; `explode_outer` keeps them.
- `posexplode` adds the position; `inline` explodes structs straight into columns.
- Explode one array per table; two explodes multiply rows.
- Exploding changes the grain: sum order-level values before exploding.

Next: [06: Flattening deeply nested JSON](06-flattening-nested-json.md)
