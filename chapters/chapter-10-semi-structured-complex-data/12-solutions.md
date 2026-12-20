# 12: Solutions

> Answers to [11-exercises.md](11-exercises.md). Code: [project/solutions/solutions.py](project/solutions/solutions.py). Outputs copied from [project/results/solutions.txt](project/results/solutions.txt) (PySpark 4.0.5, local, UTC). "Try it" answers at the end.

```python
ev = spark.read.json(events_path())
items = ev.select(F.col("order.order_id").alias("order_id"), F.col("order.restaurant.name").alias("restaurant"),
                  F.explode("order.items").alias("it"))
```

**1.** `ev.groupBy("order.customer.city").count()` → Bangalore 1,762, Mumbai 1,601, Chennai 821, Hyderabad 816. The grouped column is named `city`.

**2.** Default → `['_corrupt_record']`; `multiLine` → one row (`e-000001`, order 1). A single pretty-printed object needs `multiLine` just like an array.

**3.** `ev.filter(F.size("order.items") > 2).count()` → **1,733**.

**4.** `ev.filter(F.array_contains("order.items.name", "Filter Coffee")).count()` → **1,136** (Udupi Upahar and Chennai Tiffins both sell one).

**5.** `F.col("order.payment").withField("method", F.lower("order.payment.method"))` → `{NULL, cash}`, `{NULL, card}`.

**6.**
```python
items.select(F.explode("it.addons").alias("addon")).groupBy("addon").count()
```
less_oil 1,526 · extra_spicy 1,516 · no_onion 1,513 · extra_cheese 1,498.

**7.** Both give **6,132**: `items.filter(F.size("it.addons") == 0)` and `items.select(F.explode_outer("it.addons").alias("a")).filter("a IS NULL")`.

**8.** `F.col("order.items")[0]["name"]`, group by restaurant and item, `row_number` over count desc:
```
|Biryani Junction|Raita         |282|
|Punjab Dhaba    |Butter Chicken|327|
|Slice Street    |Coke          |288|
```
(The generator picks items in random order, so "first item" here is random; on real data this is the "what do people add first" question.)

**9.**
```python
tot = F.aggregate("order.items", F.lit(0.0), lambda a, x: a + x["qty"] * x["price"])
ev.groupBy("tags.platform").agg(F.round(F.avg(tot), 1))
```
android 651.4 · ios 660.6 · web 668.7.

**10.** `ev.filter(F.forall("order.items", lambda x: x["price"] < 100)).count()` → **2,129**. Note: `forall` on an **empty** array is true, so the 25 empty baskets in the mini-project data would count; here there are none.

**11.**
```python
F.transform("order.items", lambda x: x.withField("price", F.round(x["price"] * 0.9, 2)))
```
Order 1's price 70.0 → 63.0; the element type stays `struct<addons, name, price, qty, sku>`.

**12.** `get_json_object` → `string`; `from_json(..., "order STRUCT<items: ARRAY<STRUCT<qty: INT>>>")` → `int`.

**13.** **1,040**, matching lesson 04's map count. `from_json` with a schema inferred from the first event would find 0 (lesson 07).

**14.** `F.array_sort(F.collect_set("it.sku"))` per customer. Customers 94, 181 and 308 have bought **18** distinct SKUs each (of 18 on the menus: every SKU).

**15.**
```python
nested = flat.groupBy("order_id").agg(F.collect_list(F.struct("sku", "qty")).alias("items"))
nested.select(F.to_json(F.struct("order_id", "items")))
# {"order_id":1,"items":[{"sku":"CT-PONGAL","qty":2}]}
```

**16.**
```python
m.select(F.map_filter("t", lambda k, v: k != "app_version"),
         F.transform_values("t", lambda k, v: F.upper(v)))
# {platform -> ios} | {app_version -> 5.2.1, platform -> IOS}
```

**17.** `rowTag="item"`, `filter(F.col("price._VALUE") < 100)` → PZ-COKE, Coke, 60.

---

## "Try it" answers

**Lesson 01.** (3) `order.items.sku` returns `array<string>`: one array of SKUs per order.

**Lesson 02.** (1) With `samplingRatio=0.01` (50 rows) the ~20% `experiment` tag is still likely to appear, but not guaranteed; rarer fields disappear. (2) Inferred: `qty` becomes `string` for the whole column if any row has a string. Explicit `INT`: that row's `qty` is NULL and the row is marked corrupt.

**Lesson 03.** (2) `attr_id`, `attr_city`, `item.attr_sku`. (3) With an `ARRAY` in the schema, single elements are wrapped in a one-element array.

**Lesson 04.** (1) Exercises 3–4. (3) `F.try_element_at("order.items", F.lit(2))["price"]`.

**Lesson 05.** Exercises 6–8.

**Lesson 06.** (3) Still one row per **item**: `addons` is an array of *strings*, not structs, so `flatten` keeps it as an array. To explode it you'd extend the function to explode arrays of primitives too (and accept a third grain).

**Lesson 07.** (1) Exercise 12. (2) 1,040 vs 0. (3) Like exercise 15, with `collect_list("sku")`.

**Lesson 08.** Exercises 9–11.

**Lesson 09.** (1) Exercise 14. (2) Exercise 15. (3) `row_number()` over `partitionBy(customer).orderBy(desc(event_ts))`, keep ≤ 5, then `sort_array(collect_list(struct("event_ts", "order_id")), asc=False)`.

---

**Next:** [13: Interview Questions](13-interview-questions.md)
