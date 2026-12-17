# 08: Higher-Order Functions: transform, filter, exists, aggregate

> Higher-order functions (HOFs) take a lambda and apply it to each element of an array **inside the row**: no explode, no groupBy, no shuffle, no Python UDF. They're how you compute a basket total, keep only premium items, or test "does any item have an addon" in one expression.

## What you'll learn
- `transform`, `filter`, `exists`, `forall`, `aggregate` (`reduce`), `zip_with`
- Python lambdas vs SQL lambda syntax
- Speed: HOF vs explode + groupBy vs Python UDF, measured
- Useful set-style array functions

**Lab:** [project/labs/lab_08_higher_order_functions.py](project/labs/lab_08_higher_order_functions.py) · output in [results/labs/lab_08_higher_order_functions.txt](project/results/labs/lab_08_higher_order_functions.txt)

---

## 1. The five you'll use
```python
items = F.col("order.items")
ev.select("order.order_id",
    F.transform(items, lambda x: x["qty"] * x["price"]).alias("line_totals"),
    F.filter(items, lambda x: x["price"] >= 250)["sku"].alias("premium_skus"),
    F.exists(items, lambda x: F.size(x["addons"]) > 0).alias("any_addon"),
    F.forall(items, lambda x: x["qty"] == 1).alias("all_single"),
    F.aggregate(items, F.lit(0.0), lambda acc, x: acc + x["qty"] * x["price"]).alias("basket_total"))
```
```
|order_id|line_totals          |premium_skus|any_addon|all_single|basket_total|
|1       |[140.0]              |[]          |true     |false     |140.0       |
|5       |[160.0, 150.0, 340.0]|[PD-BUTTER] |true     |false     |650.0       |
```

| Function | Returns | Like |
|---|---|---|
| `transform(arr, x -> f(x))` (also `(x, i)`) | Array of the same length | `map` |
| `filter(arr, x -> cond)` | Shorter array | `filter` |
| `exists(arr, x -> cond)` / `forall` | Boolean | `any` / `all` |
| `aggregate(arr, zero, (acc, x) -> ..., [finish])` | One value | `reduce` / `fold` |
| `zip_with(a, b, (x, y) -> ...)` | Element-wise combine | `zip` + `map` |
| `array_sort(arr, (l, r) -> -1/0/1)` | Sorted with a comparator | `sorted(key=...)` |

The Python lambda here is **not** run in Python: Spark translates it into a JVM expression. You can only use Column operations inside it (`x["qty"] * x["price"]`, `F.when`, `F.size`), not arbitrary Python.

> **Type gotcha:** the zero value of `aggregate` decides the accumulator type. `F.lit(0)` (int) with double prices fails with `DATATYPE_MISMATCH.UNEXPECTED_INPUT_TYPE` (checked); use `F.lit(0.0)` (or `0D` in SQL).

## 2. SQL syntax
```sql
SELECT `order`.order_id,
       aggregate(`order`.items, 0D, (acc, x) -> acc + x.qty * x.price) AS basket_total,
       transform(`order`.items, x -> upper(x.name)) AS names
FROM ev
```
```
|1|140.0|[PONGAL]|
```

## 3. Measured: basket total three ways
160,000 orders (the 5,000 events doubled 5 times), best of 3:
```
aggregate() HOF    0.29 s
explode + groupBy  0.35 s
Python UDF         0.96 s
```
Locally the HOF and explode+groupBy are close, because the shuffle is small and on one machine. On a cluster, explode + groupBy multiplies rows and shuffles them across the network; the HOF stays inside each row and adds no stage. The Python UDF pays serialization of every array to Python (3.3× here; Ch 9 lesson 13).

## 4. More array functions
```sql
array_distinct(array(1,2,2,3))      -> [1, 2, 3]
array_union / array_intersect / array_except
flatten(array(array(1), array(2,3))) -> [1, 2, 3]
slice(array(1,2,3,4), 2, 2)         -> [2, 3]
array_join(array('a','b'), '|')     -> a|b
sequence(1, 5)                      -> [1, 2, 3, 4, 5]   (also dates: sequence(d1, d2, interval 1 day))
```
Maps have their own HOFs: `map_filter`, `transform_keys`, `transform_values`, `map_zip_with`.

## Try it
1. Average basket value per platform (`tags.platform`) using `aggregate`.
2. Orders where every item costs under ₹100 (`forall`).
3. Apply a 10% discount to every item price, keeping the struct (`transform` + `withField`).

## Key takeaways
- HOFs process arrays inside the row: no explode, no shuffle, no UDF.
- Lambdas become JVM expressions: Column operations only.
- Match `aggregate`'s zero type to the data (`0.0` for doubles).
- Prefer HOFs for per-row array maths; explode when you need rows per element.

Next: [09: collect_list and collect_set](09-collect-list-and-set.md)
