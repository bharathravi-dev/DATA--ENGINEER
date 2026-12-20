# 03: Semi-Structured Data: VARIANT and FLATTEN

> Snowflake stores JSON, Avro, Parquet and XML in a VARIANT column, columnarised underneath, so you can land raw events without a schema and query them with paths. FLATTEN turns arrays into rows.

**Code:** [project/labs/lab_03_semi_structured.py](project/labs/lab_03_semi_structured.py)

---

## 1. Paths and casts
```sql
SELECT v:order_id::INT          AS order_id,      -- ':' then '.' for nested keys
       v:status::STRING         AS status,
       v:customer.id::INT       AS customer_id,
       v:restaurant.city::STRING AS city,
       ARRAY_SIZE(v:items)      AS n_items
FROM raw.order_events;
```
```
ORDER_ID  STATUS     CUSTOMER_ID  CITY       N_ITEMS
1         placed     24           Bengaluru  3
1         delivered  24           Bengaluru  3
```
| Rule | Why |
|---|---|
| Always cast (`::INT`, `::STRING`) | Without a cast you get a VARIANT: it displays as JSON (`"Pune"` with quotes), and joins, GROUP BY and sorting work on VARIANT semantics instead of the type you meant |
| Keys are case-sensitive | `v:Status` ≠ `v:status` |
| Missing keys return NULL | Schema drift doesn't break queries; test for unexpected NULLs |
| `TYPEOF(v:x)` | Returns INTEGER, VARCHAR, ARRAY, OBJECT, NULL_VALUE... (fakesnow doesn't emulate this one) |
| `TRY_CAST`, `TRY_TO_DATE` | Bad values become NULL instead of failing the query |

## 2. FLATTEN: one row per array element
```sql
SELECT e.v:order_id::INT AS order_id, i.index AS line_no,
       i.value:sku::STRING AS sku, i.value:qty::INT AS qty, i.value:price::NUMBER(10,2) AS price
FROM raw.order_events e, LATERAL FLATTEN(input => e.v:items) i
WHERE e.v:status::STRING = 'placed'
QUALIFY ROW_NUMBER() OVER (PARTITION BY e.v:order_id, i.index ORDER BY e.v:event_ts) = 1;
```
```
ORDERS  LINES  UNITS  GROSS_VALUE
726     1785   3546   865803.46
python check: gross value 865,803.46  matches: True
```
FLATTEN returns `SEQ, KEY, PATH, INDEX, VALUE, THIS`. Options: `OUTER => TRUE` keeps rows with empty arrays (like a LEFT JOIN), `RECURSIVE => TRUE` walks every level.

The reverse, nested JSON from rows: `ARRAY_AGG(OBJECT_CONSTRUCT('sku', sku, 'qty', qty)) WITHIN GROUP (ORDER BY line_no)` (exercise 4).

## 3. Landing pattern
1. **Raw:** `v VARIANT` + file name + load time. Never fails on new fields.
2. **Typed core tables:** cast the fields you need; FLATTEN arrays into child tables.
3. **Schema drift checks:** compare keys seen today with the expected list (`OBJECT_KEYS(v)`), alert on new or missing ones.
For Parquet/Avro with known schemas, `INFER_SCHEMA` + `MATCH_BY_COLUMN_NAME` load straight into typed columns, and schema evolution (`ENABLE_SCHEMA_EVOLUTION = TRUE`) can add columns automatically.

## Check yourself
1. Why does `SELECT v:status` show `"placed"` with quotes, and why cast before joining or grouping?
2. What does `OUTER => TRUE` change?
3. Keep JSON in VARIANT forever, or type it? When each?

---

**Next:** [04: Transformations: QUALIFY, MERGE and SCD2](04-transformations-merge-qualify-scd2.md)
