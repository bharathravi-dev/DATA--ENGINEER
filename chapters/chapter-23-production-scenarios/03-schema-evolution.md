# 03: The Source Added, Removed or Renamed a Column

> Upstream teams change schemas without telling you. The question tests whether your pipeline fails loudly, accepts safe changes automatically, and never silently loses data.

**Lab:** [project/labs/lab_02_schema_evolution.py](project/labs/lab_02_schema_evolution.py) · output [results/labs/lab_02_schema_evolution.txt](project/results/labs/lab_02_schema_evolution.txt)

---

## 1. The reproduction
Day 2's file adds `tip`, drops `coupon`, and renames `amount` to `total_amount`.
1. **Default Delta:** the append is **rejected** with a schema mismatch error. Schema enforcement is a feature: bad data stays out.
2. **With `mergeSchema`:** the append succeeds; `tip` and `total_amount` become new columns, `amount` is NULL for new rows. `sum(amount)` drops from 1,880 to 750: **silent data loss** in every revenue report. A rename looks exactly like add + drop.
3. **A contract check** before loading classifies every difference: added `{total_amount, tip}`, removed `{amount, coupon}`, possible rename `(amount → total_amount)` (same type, similar name).
4. **The fix:** map the rename explicitly, add the new column with `mergeSchema`, fill `coupon` with NULL: all four orders keep their amounts.
5. **Renaming in your own table** without rewriting data: Delta column mapping (`delta.columnMapping.mode = 'name'`) makes `RENAME COLUMN` metadata-only.

## 2. The answer
| Change | Safe? | Policy |
|---|---|---|
| New nullable column | yes | accept automatically (`mergeSchema` / schema evolution), document it |
| Column removed | no | hold the load; ask the producer; consumers may depend on it |
| Column renamed | no | hold; confirm; map explicitly; keep the old name in a view for a deprecation period |
| Type widened (int → bigint) | usually | accept with type widening where supported ⚠️ VERIFY your Delta version |
| Type changed (string → int) | no | hold; cast with validation; quarantine failures |
- **Contain:** the default rejection already contained it; if it got in via `mergeSchema`, stop downstream jobs and restore the table version with time travel (`RESTORE TABLE ... TO VERSION AS OF`).
- **Diagnose:** compare the incoming schema with the contract (lab section 3); check the producer's release notes.
- **Prevent:** a **data contract** with the producer (schema, semantics, SLAs, change process; Ch 25), a schema registry with compatibility rules for events (BACKWARD), schema checks in CI on the producer side, and alerts on rejected loads. In bronze, store raw payloads (or use `rescuedDataColumn` with Auto Loader) so nothing is lost while you decide.

## 3. Follow-ups
- *"Auto Loader?"* `cloudFiles.schemaEvolutionMode` = `addNewColumns` (fail then restart with the new column), `rescue`, `failOnNewColumns`, `none` ⚠️ VERIFY modes.
- *"Streaming source changes schema?"* The stream fails; restart picks up the new schema if allowed; with a registry, incompatible producers are rejected at write time.
- *"Nested JSON changes?"* Same rules for struct fields; keep raw JSON in bronze (Ch 10).

## Check yourself
1. Why is `mergeSchema` dangerous as a default setting?
2. How would you detect a probable rename automatically?
3. Write the policy for each kind of change in one line.

---

**Next:** [04: Data Arrived 2 Days Late](04-late-data.md)
