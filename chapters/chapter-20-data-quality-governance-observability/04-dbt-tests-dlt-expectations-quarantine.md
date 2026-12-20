# 04: dbt Tests, DLT Expectations and the Quarantine Pattern

> Checks are only useful if the pipeline acts on them. This lesson covers the three actions (warn, drop, fail) that Databricks DLT/Lakeflow pipelines made popular, the quarantine table that keeps rejected rows for triage and reprocessing, and how dbt tests fit in.

## What you'll learn
- warn / drop / fail: when to use each
- The quarantine pattern: rows with reasons, batch ids, reprocessing
- Circuit breakers at the batch level
- dbt tests and DLT expectations syntax

**Lab:** [project/labs/lab_04_quarantine_expectations.py](project/labs/lab_04_quarantine_expectations.py) · output [results/labs/lab_04_quarantine_expectations.txt](project/results/labs/lab_04_quarantine_expectations.txt) · engine [project/quality.py](project/quality.py)

---

## 1. Three actions
| Action | Meaning | DLT / Lakeflow | Use for |
|---|---|---|---|
| **warn** | keep the row, count the violation | `@dlt.expect("name", "cond")` | suspicious but usable (clock skew) |
| **drop** | remove the row (to quarantine) | `@dlt.expect_or_drop(...)` | this row is wrong (negative amount) |
| **fail** | stop the whole batch | `@dlt.expect_or_fail(...)` | the batch is wrong (key missing, schema broken) |

[quality.py](project/quality.py) implements the same model with SQL conditions in DuckDB:
```python
ORDER_RULES = [
    Rule("order_id_present", "order_id IS NOT NULL", "fail"),
    Rule("amount_positive", "amount > 0", "drop"),
    Rule("status_valid", "status IN ('delivered','cancelled','refunded')", "drop"),
    Rule("city_present", "city IS NOT NULL", "drop"),
    Rule("delivery_after_order", "delivered_at IS NULL OR delivered_at >= ordered_at", "warn"),
]   # plus: duplicate order_id beyond the first -> drop
```
Each row gets one boolean column per rule; valid rows go to silver, dropped rows go to quarantine with the **list of reasons**.

## 2. Results
```
2026-03-02: in  1193  valid  1189  quarantined    4  violations {'city_present': 4, 'delivery_after_order': 1}
2026-03-03: in  1170  valid  1052  quarantined  118  violations {'amount_positive': 111, 'city_present': 8, 'delivery_after_order': 4}
2026-03-04: in  1327  valid  1174  quarantined  153  violations {'city_present': 3, 'delivery_after_order': 2, 'duplicate_key': 150}
```
The quarantine is a normal table you can query:
```
         batch_id                         reasons  rows
orders_2026-03-03               [amount_positive]   110
orders_2026-03-03                  [city_present]     7
orders_2026-03-03 [amount_positive, city_present]     1
orders_2026-03-04                 [duplicate_key]   150
```
Design rules for a quarantine table:
- **Same columns as the source plus** `reasons` (all of them, not just the first), `batch_id`, `quarantined_at`, and later `reprocessed_at`.
- **Keep the raw value.** Don't coerce before quarantining; you need what actually arrived.
- **Alert on the rate**, not on its existence: 4 rows a day is noise, 10% is an incident.
- **Owners look at it.** A quarantine nobody reads is a silent data loss. Put its size on a dashboard and give it an owner.
- **Retention and PII:** quarantine holds personal data too, so it's in scope for access control and erasure (lesson 07).

## 3. Fail stops everything
```
BatchFailed: rule 'row_count_sane' failed on 1193 of 1193 rows: batch orders_2026-03-02 stopped, nothing written
```
Fail-level rules protect against loading a batch that's wrong as a whole. Combine with a **circuit breaker** before publishing gold: if more than 5% of rows were quarantined, don't publish that day (the mini project does this). Consumers keep yesterday's numbers plus a "data delayed" banner, which is far better than wrong numbers in a board meeting.

## 4. Reprocessing
The upstream team fixes the sign bug. The lab takes the quarantined `amount_positive` rows for 2026-03-03, applies the fix, runs them through the **same rules** and merges them into silver:
```
reprocessed 111 rows: 110 now valid, 1 still quarantined      (that one also has no city)
silver 2026-03-03 now 1162 rows, revenue 888,760.42, duplicate order_ids 0
```
The merge is **by key** (`QUALIFY row_number() OVER (PARTITION BY order_id ...) = 1`), not a blind append, so running the reprocess twice can't create duplicates. Usually it's simpler still to reload the whole day from bronze after the fix (partition overwrite), which is why keeping raw data matters.

## 5. dbt tests
In dbt (Ch 17) the same rules are tests in YAML:
```yaml
models:
  - name: stg_orders
    columns:
      - name: order_id
        data_tests: [unique, not_null]
      - name: status
        data_tests:
          - accepted_values: {values: [delivered, cancelled, refunded]}
      - name: customer_id
        data_tests:
          - relationships: {to: ref('stg_customers'), field: customer_id, config: {severity: warn}}
      - name: amount
        data_tests:
          - dbt_utils.expression_is_true: {expression: "> 0"}
            # or dbt_expectations.expect_column_values_to_be_between
```
- `severity: warn | error`, plus `warn_if` / `error_if` thresholds (`">10"`), are dbt's warn/fail.
- `store_failures: true` writes failing rows to a table: a quarantine for inspection (but dbt doesn't remove them from the model; filter them in the model or use a separate "rejected" model).
- `dbt build` runs tests right after each model and skips downstream models when a test errors: a built-in circuit breaker.
- Unit tests (`unit_tests:`, dbt 1.8+) test model logic on fixed inputs, like pytest for SQL.

## 6. DLT / Lakeflow expectations ⚠️ NOT RUN
```python
import dlt

@dlt.table(comment="Orders that passed all rules")
@dlt.expect("delivery_after_order", "delivered_at IS NULL OR delivered_at >= ordered_at")   # warn
@dlt.expect_or_drop("amount_positive", "amount > 0")
@dlt.expect_or_fail("order_id_present", "order_id IS NOT NULL")
def silver_orders():
    return dlt.read_stream("bronze_orders")

rules = {"amount_positive": "amount > 0", "city_present": "city IS NOT NULL"}
quarantine_cond = "NOT({})".format(" AND ".join(rules.values()))

@dlt.table
def quarantine_orders():                       # DLT drops rows; quarantine is a second table with the inverse condition
    return dlt.read_stream("bronze_orders").where(quarantine_cond)
```
Expectation results go to the pipeline's event log, which you can query for pass/fail counts per rule. In SQL: `CONSTRAINT amount_positive EXPECT (amount > 0) ON VIOLATION DROP ROW`. (Databricks renamed DLT to Lakeflow Declarative Pipelines; the `dlt` module and decorators still work ⚠️ VERIFY current names.)

## 7. Interview answer
> "Every rule gets an action: warn keeps the row and counts it, drop sends it to a quarantine table with all its failure reasons, fail stops the batch. Quarantine has the raw row, reasons, batch id and timestamps, an owner and an alert on its rate. Before publishing I add a circuit breaker on the quarantine rate so a bad day doesn't reach dashboards. After an upstream fix I reprocess through the same rules and merge by key, or reload the partition from bronze. In dbt that's tests with severities and store_failures; in Databricks it's expect, expect_or_drop and expect_or_fail."

---

**Next:** [05: Data Catalogs and Lineage](05-catalogs-and-lineage.md)
