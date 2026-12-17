# 10: Mini Project: FoodRun Order Events → Silver Tables ⭐⭐

> Turn a week of nested JSON order events into clean silver tables by grain, with a schema contract, a drift check that catches new fields, quarantine for broken lines, a reconciliation check, and unit tests. Everything here ran; numbers are real.

## What you'll build
```
landing/events/day=2026-03-0X/events.jsonl    5,003 lines: 3 broken, 25 empty baskets,
        │                                      new fields from 5 March (delivery_fee, items[].spice_level)
        ├─► drift_report(): infer today's schema, diff against the contract     (lesson 02)
        ▼
read_events(): explicit CONTRACT, PERMISSIVE, _corrupt_record                    (lessons 01-02)
        ├─► quarantine/  (raw broken lines)
        ▼
silver_orders       1 row per order: structs flattened, tags kept as MAP,
                    basket_total via aggregate()                                 (lessons 04, 06, 08)
silver_order_items  1 row per item: posexplode -> line_no, addons kept as ARRAY  (lesson 05)
gold_sku_daily      qty, revenue, orders per day and SKU
_run_stats.json     counts + "basket totals == sum of line totals" + drift
tests/              7 unit tests
```
**Code:** [project/pipeline/](project/pipeline/) · [project/tests/test_events_etl.py](project/tests/test_events_etl.py) · output in [project/results/mini_project.txt](project/results/mini_project.txt)

## 1. Run it
```bash
cd chapters/chapter-10-semi-structured-complex-data/project
./run_local.sh
```

## 2. Results
```json
{
  "lines": 5003,
  "quarantined": 3,
  "orders": 5000,
  "orders_with_no_items": 25,
  "item_rows": 10103,
  "basket_total_matches_items": true,
  "drift": {
    "new_fields": ["order.delivery_fee", "order.items[].spice_level"],
    "missing_fields": []
  }
}
```
| Check | Result | Why it matters |
|---|---|---|
| 5,003 lines → 3 quarantined + 5,000 orders | ✔ | Every line is accounted for |
| 25 orders with empty baskets | kept in `silver_orders` (`n_items = 0`), no rows in items | `explode` would have silently lost them if orders were derived from items |
| 10,103 item rows | 10,148 in lab 05 minus the items of the 25 emptied baskets | Grain check |
| `basket_total_matches_items` | true | The HOF total per order equals the sum of exploded line totals: two independent computations agree |
| Drift | 2 new fields found | The explicit contract dropped them silently; the report tells you to update the contract |

The quarantine caught all three planted lines, including `"order": "oops"`: valid JSON, but a string where the contract expects a struct, so it's a corrupt record for this schema.

```
silver_orders:
|order_id|event_id|event_ts           |customer_id|city   |pin   |restaurant_id|restaurant     |payment_method|coupon|n_items|basket_total|tags                                   |order_date|
|1       |e-000001|2026-03-03 06:40:12|18         |Chennai|600001|5            |Chennai Tiffins|CASH          |NULL  |1      |140.0       |{app_version -> 5.2.1, platform -> ios}|2026-03-03|

silver_order_items:
|order_id|line_no|sku      |name  |qty|price|line_total|addons                  |order_date|
|1       |1      |CT-PONGAL|Pongal|2  |70.0 |140.0     |[extra_cheese, less_oil]|2026-03-03|

gold_sku_daily, top on 2026-03-05:
|2026-03-05|  PZ-FARM|      Farmhouse|160|63840.0|    77|
|2026-03-05|PD-BUTTER| Butter Chicken|181|61540.0|    92|
```

```
### 3. unit tests
7 passed in 11.11s
```

## 3. Design decisions
1. **Contract + drift report, not inference.** Types are stable (`event_ts` is a real timestamp), and new fields are reported instead of silently changing the table.
2. **Tables by grain** (lesson 06): orders and order items, not one flattened table. `addons` stays an array in items because it's an attribute of the line; `tags` stays a map because its keys vary.
3. **`basket_total` with `aggregate()`**, not explode + groupBy: no shuffle, and it gives an independent check against the items table.
4. **`posexplode` + 1** gives a 1-based `line_no`, so `(order_id, line_no)` is the item table's key.
5. **Drift check ignores** `tags.*` (a map by design) and the `day=` partition folder column (lesson 02, found while building this: the first run reported `day` as a new field and `tags` as missing).
6. **Sampling** the drift inference (`samplingRatio=0.2`) keeps it cheap; the unit test uses 1.0 because a 1-row file sampled at 20% can be empty (another real failure while building this).

## 4. Production version
| Here | Production |
|---|---|
| Re-read all days, `overwrite` | Auto Loader / Structured Streaming on new files, Delta `MERGE` on `order_id` (Ch 7, 12, 14) |
| Drift report printed | Fail or alert when `new_fields` is non-empty; update the contract in a reviewed PR |
| Quarantine as text | Delta table with reason, file, load time; dashboard + threshold alert (Ch 20) |
| Payload fields chosen up front | Also keep the raw payload as `VARIANT` in bronze, so new fields can be backfilled (lesson 07) |

## Extend it
1. Add `delivery_fee` and `spice_level` to the contract and the silver tables. Re-run: the drift report should be empty.
2. Add an `item_addons` table (one row per addon) with `explode`. How many rows?
3. Store the raw payload as a `VARIANT` column in a bronze table and read `delivery_fee` from it for 5 March onward.
4. Add a test that an order with an empty basket has `basket_total = 0.0`.

Next: [11: Exercises](11-exercises.md)
