# 11: Exercises

> 17 exercises on the nested FoodRun events (`spark.read.json(events_path())` from [project/common.py](project/common.py)). Runnable answers: [project/solutions/solutions.py](project/solutions/solutions.py); real output: [project/results/solutions.txt](project/results/solutions.txt). Run lab 03 before exercise 17.

🟢 warm-up · 🟡 needs thought · 🔴 interview-level

## Reading (lessons 01–03)
1. 🟢 Orders per city, using dot notation in `groupBy`.
2. 🟢 Save one event pretty-printed (a single object, not an array). Read it with and without `multiLine`.
17. 🟡 From the XML menu (lab 03), list items cheaper than ₹100 using `rowTag="item"`.

## Complex types (lesson 04)
3. 🟢 How many orders have more than 2 items?
4. 🟢 How many orders contain "Filter Coffee", without exploding?
5. 🟢 Lowercase `payment.method` inside the struct with `withField`.

## Explode (lesson 05)
6. 🟢 Count each addon across all items.
7. 🟡 Count items with no addons two ways: `size() == 0`, and `explode_outer` + NULL.
8. 🟡 The most common first item (line 1) per restaurant.

## Higher-order functions (lesson 08)
9. 🟡 Average basket value per platform (`tags.platform`) using `aggregate`.
10. 🟢 Orders where every item costs under ₹100.
11. 🔴 Apply a 10% discount to every item price, keeping the array-of-structs shape.

## JSON functions and VARIANT (lesson 07)
12. 🟡 What type does `items[0].qty` have via `get_json_object` vs `from_json`?
13. 🟡 Count events with an experiment tag using `parse_json` + `variant_get`.

## Collect (lesson 09)
14. 🟢 Each customer's distinct SKUs, sorted, and how many. Who has the most?
15. 🟡 Rebuild nested orders (`order_id`, `items[{sku, qty}]`) from flat item rows, as JSON strings.

## Maps
16. 🟡 Remove the `app_version` key from `tags`, and uppercase all tag values, with map HOFs.

## Bonus (no solution given)
- B1. Write `flatten(df, max_depth)` and a test for it.
- B2. A sessionisation sketch: per customer, collect order timestamps sorted, then use `aggregate` to count gaps over 24 hours.
- B3. Read the events with `primitivesAsString=True`. What changes, and when would you want this?

---

**Next:** [12: Solutions](12-solutions.md)
