# 18: Fabric Runtime 2.0 and Materialized Lake Views

> In 2026, Fabric Runtime 2.0 became generally available and the default for new workspaces. It moves Fabric Spark to Spark 4.1 and Delta Lake 4.2. For a data engineer, three changes matter: **ANSI mode is on** (bad data now raises an error instead of quietly becoming NULL), **VARIANT** stores semi-structured JSON, and **materialized lake views** (now GA) let you declare a medallion layer in SQL. This lesson looks at each one on FoodRun data, then turns them into an upgrade checklist.

**Code:** [project/labs/lab_18_runtime2_ansi_mlv.py](project/labs/lab_18_runtime2_ansi_mlv.py) · **Output:** [results/lab_18_runtime2_ansi_mlv.txt](project/results/lab_18_runtime2_ansi_mlv.txt) (PySpark 4.0, delta-spark 4.0)

Run it on its own from `project/`: `python3 labs/lab_18_runtime2_ansi_mlv.py` (needs Java 17+; no Docker). `./run_local.sh` runs it too.

---

## 1. What changed

| | Runtime 1.3 | Runtime 2.0 |
|---|---|---|
| Apache Spark | 3.5 | 4.1 |
| Delta Lake | 3.2 | 4.2 |
| Java / Scala / Python | 11 / 2.12 / 3.11 | 21 / 2.13 / 3.13 |
| ANSI SQL mode | off | **on** |
| VARIANT type | no | yes |
| Status | still available | GA, default for new workspaces |

Source: [Fabric Runtime 2.0 on Microsoft Learn](https://learn.microsoft.com/en-us/fabric/data-engineering/runtime-2-0), last updated October 2026. ⚠️ VERIFY: the Runtime 1.3 Java/Scala/Python versions are from the 1.3 page, and support end dates move, so check them before you plan an upgrade.

An existing workspace keeps the runtime it was set to. You choose the runtime per workspace (Workspace settings → Data Engineering/Science → Spark settings → Environment) or per **environment** item, so one notebook can be tested on 2.0 while the others stay on 1.3.

The lab runs open-source Spark 4.0 locally. That is close enough to show all three behaviours. Fabric-only features (the lake view syntax) are marked **NOT RUN**.

## 2. ANSI mode: errors instead of silent NULLs

Under ANSI mode Spark follows the SQL standard. If a cast or a calculation can't give a correct answer, the query stops with a named error. On Runtime 1.3 the same query quietly returned NULL, or even a wrong number.

```
spark.sql.ansi.enabled = true   (Spark 4.0.5)
expression            ANSI on (Runtime 2.0)           safe version              result
CAST('₹250' AS INT)   ERROR CAST_INVALID_INPUT        try_cast('₹250' AS INT)   None
120 / 0               ERROR DIVIDE_BY_ZERO            try_divide(120, 0)        None
2147483647 + 1        ERROR ARITHMETIC_OVERFLOW       try_add(2147483647, 1)    None
with spark.sql.ansi.enabled = false (how Runtime 1.3 behaved):
CAST('₹250' AS INT)   None
120 / 0               None
2147483647 + 1        -2147483648
```

Read the last line again: with ANSI off, an overflow **wraps around** to a large negative number, and no error is raised. A revenue total could go negative and nobody would know. That is why ANSI mode is on by default.

Each unsafe operation has a `try_` version that returns NULL instead of failing. Use it where NULL is the answer you really want:

| Fails under ANSI | Safe version |
|---|---|
| `CAST(x AS type)` | `try_cast(x AS type)` |
| `a / b` | `try_divide(a, b)` |
| `a + b`, `a - b`, `a * b` | `try_add`, `try_subtract`, `try_multiply` |
| `arr[5]`, `element_at(map, k)` | `try_element_at(arr, 5)` |
| `to_timestamp(s, fmt)` | `try_to_timestamp(s, fmt)` |

You *can* set `spark.sql.ansi.enabled = false` to bring the old behaviour back. Treat that as a short-term bridge for one notebook, not a fix: it hides bad data instead of dealing with it.

## 3. Before upgrading: scan, then fix

FoodRun has an old notebook that works out each restaurant's payout per order from a partner feed. Everything in the feed arrives as a string:

| restaurant_id | name | payout | orders |
|---|---|---|---|
| R101 | Udupi Upahar | `18450.00` | `123` |
| R102 | Punjab Dhaba | `₹9,800` | `61` |
| R103 | Chettinad Mess | *(empty)* | `40` |
| R104 | Biryani House | `N/A` | `0` |
| R105 | Dosa Corner | `7310.50` | `0` |
| R106 | Pizza Point | `12999.99` | `88` |

The old query worked on Runtime 1.3. Bad rows just became NULL:
```sql
SELECT restaurant_id, CAST(payout AS DECIMAL(12,2)) / CAST(orders AS INT) AS per_order FROM payout_feed
```
On Runtime 2.0 it stops with `CAST_INVALID_INPUT`.

**Step 1: scan.** Count how many rows would break *before* you upgrade, using `try_cast` so the scan itself can't fail:
```sql
SELECT SUM(CASE WHEN payout <> '' AND try_cast(payout AS DECIMAL(12,2)) IS NULL THEN 1 ELSE 0 END) AS bad_amount,
       SUM(CASE WHEN payout = '' THEN 1 ELSE 0 END)                                             AS empty_amount,
       SUM(CASE WHEN try_cast(orders AS INT) = 0 THEN 1 ELSE 0 END)                             AS zero_orders,
       COUNT(*)                                                                                 AS total
FROM payout_feed
```
```
scan: 2 bad amounts, 1 empty, 2 with 0 orders, out of 6 rows
```

**Step 2: fix what can be fixed.** `₹9,800` is a real amount in a different format, so strip the `₹` and the commas. `N/A` and the empty string are not amounts, so they become NULL. Zero orders gives a NULL per-order value instead of an error:
```sql
SELECT restaurant_id, name,
       try_cast(regexp_replace(payout, '[₹,]', '') AS DECIMAL(12,2)) AS payout,
       try_divide(try_cast(regexp_replace(payout, '[₹,]', '') AS DECIMAL(12,2)),
                  try_cast(orders AS INT))                         AS per_order
FROM payout_feed
```
```
R101  Udupi Upahar    payout  18450.00  per_order  150.00
R102  Punjab Dhaba    payout   9800.00  per_order  160.66
R103  Chettinad Mess  payout      NULL  per_order    NULL
R104  Biryani House   payout      NULL  per_order    NULL
R105  Dosa Corner     payout   7310.50  per_order    NULL
R106  Pizza Point     payout  12999.99  per_order  147.73
quarantine for a human to check: R103, R104
```

**Step 3: send the rest to quarantine.** R103 and R104 have no usable payout at all, so a person has to look at them. Write those rows to a quarantine table rather than letting NULLs flow into gold. R105 has a valid payout but 0 orders, so its NULL per-order value is correct and it stays.

## 4. VARIANT for semi-structured JSON

Order payloads from the app are JSON, and the app team keeps adding fields. Storing the JSON as a plain string means calling `from_json` with a schema every time it's read. A struct column means changing the schema every time a field is added. `VARIANT` stores the parsed JSON in a compact binary form, and you pull fields out by path:

```sql
CREATE OR REPLACE TEMP VIEW v_orders AS
SELECT order_id, parse_json(raw) AS payload FROM raw_orders;

SELECT order_id,
       variant_get(payload, '$.city', 'string')          AS city,
       variant_get(payload, '$.items[0].sku', 'string')  AS first_item,
       try_variant_get(payload, '$.coupon', 'string')    AS coupon
FROM v_orders;
```
```
column type: variant
5001  Hyderabad  first item veg biryani       coupon None
5002  Hyderabad  first item margherita pizza  coupon None
5003  Bengaluru  first item masala dosa       coupon FIRST50
5004  Chennai    first item paneer tikka      coupon None
5005  Hyderabad  first item filter coffee     coupon None
the new 'coupon' field needed no schema change; orders without it return NULL
```

The two read functions differ in one way:

| | path missing | value can't be cast to the type |
|---|---|---|
| `variant_get` | NULL | **error** (`INVALID_VARIANT_CAST`) |
| `try_variant_get` | NULL | NULL |

In a Fabric lakehouse you can also store the column in a Delta table: `CREATE TABLE bronze.app_orders (order_id BIGINT, payload VARIANT)`. ⚠️ VERIFY: SQL analytics endpoint and Power BI support for VARIANT columns. Until that's confirmed, pull the fields you report on into typed columns in silver.

## 5. Materialized lake views

A materialized lake view (MLV) is a Delta table defined by a SQL query. Fabric works out the dependencies between views, refreshes them in the right order on a schedule, and shows the lineage. Data quality rules live in the definition. It is the declarative way to build silver and gold in a Fabric lakehouse, like Delta Live Tables or Lakeflow pipelines on Databricks (chapter 6).

```sql
-- Fabric Spark SQL (NOT RUN: needs a Fabric lakehouse) ⚠️ VERIFY the exact syntax in the docs
CREATE MATERIALIZED LAKE VIEW IF NOT EXISTS silver.orders_clean
(CONSTRAINT amount_positive CHECK (amount > 0) ON MISMATCH DROP)
AS SELECT order_id, city, status, CAST(amount AS DECIMAL(12,2)) AS amount
   FROM bronze.orders;

CREATE MATERIALIZED LAKE VIEW IF NOT EXISTS gold.daily_city_sales
AS SELECT city, COUNT(*) AS orders, SUM(amount) AS revenue
   FROM silver.orders_clean WHERE status = 'delivered' GROUP BY city;
```

`gold.daily_city_sales` reads from `silver.orders_clean`, so Fabric always refreshes silver first. There is no Fabric emulator, so the lab copies what a refresh does with plain Delta: a CTAS for each view, run in dependency order:
```
bronze_orders: 165 rows (2 with amount <= 0)
refresh orders_clean: 163 rows, 2 dropped by amount_positive
refresh daily_city_sales:
  Bengaluru    36 orders  ₹ 34,764.00
  Chennai      42 orders  ₹ 31,207.00
  Hyderabad    46 orders  ₹ 33,033.00
  Pune         29 orders  ₹ 27,395.00
```

The constraint decides what happens to a bad row:

| Setting | Bad row | Use when |
|---|---|---|
| `ON MISMATCH DROP` | dropped; the refresh carries on and counts the drops | a few bad rows are expected and safe to skip |
| `ON MISMATCH FAIL` | the whole refresh fails, and nothing changes | one bad row means something upstream is broken |

The lab shows FAIL with a Delta CHECK constraint, which works the same way: the write is rejected and the table is left as it was.
```
insert of amount -10.00 stopped with: DELTA_VIOLATE_CONSTRAINT_WITH_VALUES
orders_clean still has 163 rows
```

**MLVs vs notebooks:** use an MLV when the step is a SQL `SELECT` from lakehouse tables and you want Fabric to handle ordering, refresh and lineage. Keep a notebook for Python logic, calls to outside systems, or MERGE with complicated rules. ⚠️ VERIFY whether refresh is incremental or full for your query shape (joins, aggregates, window functions); the docs list what can refresh incrementally.

## 6. Upgrade checklist: Runtime 1.3 → 2.0

1. **Inventory** notebooks and Spark job definitions per workspace. Note which ones write to gold tables that reports read.
2. **Scan the code** for `CAST(`, `/`, `int` sums, `to_timestamp` and array or map indexing. These are the places ANSI mode can now stop a run.
3. **Scan the data** with `try_cast` counts, as in section 3, on a recent day of each source.
4. **Fix with intent:** clean known formats (`₹`, commas, date formats), use `try_*` where NULL is correct, and quarantine the rest. Don't switch `spark.sql.ansi.enabled` off for the whole workspace.
5. **Check libraries:** Scala 2.13 and Java 21 need rebuilt JARs. Python 3.13 needs wheels for your pinned packages.
6. **Test on a 2.0 environment item** attached to a copy of each notebook. Run it against the same input and compare row counts and totals with the 1.3 run.
7. **Switch the workspace default**, keep 1.3 environments for a short rollback window, then remove them.
8. **Then adopt the new features** (VARIANT for raw JSON, MLVs for SQL-only silver and gold) one pipeline at a time.

---

## Check yourself
1. A notebook that ran fine for a year fails on Runtime 2.0 with `DIVIDE_BY_ZERO`. A teammate suggests setting `spark.sql.ansi.enabled = false`. What do you do instead?
2. Why is the `-2147483648` in section 2 more dangerous than an error?
3. `variant_get(payload, '$.coupon', 'string')` returns NULL for order 5001. Is that an error? When *would* `variant_get` raise an error?
4. When would you choose `ON MISMATCH FAIL` over `ON MISMATCH DROP`?

## Try it
1. Add restaurant **R107** with payout `₹1,20,000` and `500` orders to the payout feed in step 2 of the lab. What do the fixed query's payout and per_order columns show?
2. Run `variant_get(payload, '$.city', 'int')`, then `try_variant_get(payload, '$.city', 'int')`. What does each one do?
3. Add a third lake view, `gold.city_status_counts` (orders per city and status), that reads `silver.orders_clean`, and a fourth, `gold.city_dashboard`, that joins `gold.daily_city_sales` with `gold.city_status_counts` on city. In what order must a refresh run them?

Answers: [15-solutions.md → 18. Runtime 2.0 and lake views](15-solutions.md#18-runtime-20-and-lake-views)

---

**Next chapter:** [Chapter 35: Apache Flink & Managed Streaming](../chapter-35-flink-managed-streaming/README.md)
