# 02: Reading Physical Plans (`explain()`)

> The Spark UI tells you *what happened*; `explain()` tells you *what Spark plans to do* before you spend any money. Reading a physical plan quickly is the most useful tuning skill after the UI. This lesson walks through a real plan from the bottom up.

## What you'll learn
- `explain()` modes: simple, extended, formatted, cost, codegen
- Reading bottom-up; what each common operator means
- Checklist: pushdown, pruning, join type, number of `Exchange`s
- Plans with AQE (`AdaptiveSparkPlan isFinalPlan=false/true`)

**Lab:** [project/labs/lab_01_spark_ui_and_plans.py](project/labs/lab_01_spark_ui_and_plans.py) (sections 2–3)

---

## 1. Modes
```python
df.explain()                  # physical plan only ("simple")
df.explain(True)              # parsed, analyzed, optimized logical + physical ("extended")
df.explain("formatted")       # plan outline + numbered operator details (easiest to read for big plans)
df.explain("cost")            # logical plan with size/row estimates (what the optimizer believes)
df.explain("codegen")         # generated Java code for whole-stage codegen
```
SQL: `EXPLAIN FORMATTED SELECT ...`.

## 2. A real plan, bottom-up
```
*(4) HashAggregate(keys=[city], functions=[sum(total_amount), count(distinct customer_id)])
+- Exchange hashpartitioning(city, 200)                                    <- shuffle #2
   +- *(3) HashAggregate(keys=[city], functions=[merge_sum, partial_count(distinct customer_id)])
      +- *(3) HashAggregate(keys=[city, customer_id], functions=[merge_sum(total_amount)])
         +- Exchange hashpartitioning(city, customer_id, 200)              <- shuffle #1
            +- *(2) HashAggregate(keys=[city, customer_id], functions=[partial_sum(total_amount)])
               +- *(2) Project [customer_id, total_amount, city]
                  +- *(2) BroadcastHashJoin [restaurant_id], [restaurant_id], Inner, BuildRight
                     :- *(2) Filter ((isnotnull(status) AND (status = DELIVERED)) AND isnotnull(restaurant_id))
                     :  +- *(2) ColumnarToRow
                     :     +- FileScan parquet [restaurant_id,customer_id,status,total_amount]
                     :          PushedFilters: [IsNotNull(status), EqualTo(status,DELIVERED), IsNotNull(restaurant_id)],
                     :          ReadSchema: struct<restaurant_id:int,customer_id:int,status:string,total_amount:double>
                     +- BroadcastExchange HashedRelationBroadcastMode(...)
                        +- *(1) Filter isnotnull(restaurant_id)
                           +- FileScan parquet [restaurant_id,city] ...
```
Reading upward:
1. **FileScan** reads only 4 of 6 order columns (`ReadSchema` = column pruning) and hands the `status = DELIVERED` filter to the Parquet reader (`PushedFilters` = predicate pushdown).
2. **Filter** re-applies it row by row (pushdown to Parquet skips row groups; it doesn't guarantee every row matches).
3. **BroadcastHashJoin … BuildRight**: restaurants (right) was broadcast (`BroadcastExchange`); no shuffle for orders.
4. **HashAggregate partial → Exchange → HashAggregate merge**: the two-phase aggregate. `count(distinct)` adds a second level and a second `Exchange`.
5. `*(n)` = **whole-stage codegen** group n: operators fused into one generated Java function.

## 3. The checklist
```
PushedFilters      yes   filter pushed into the Parquet reader
BroadcastHashJoin  yes   no shuffle for the big side
SortMergeJoin      no    both sides shuffled and sorted
Exchange           yes   a shuffle boundary (new stage)
HashAggregate      yes   aggregation (partial before shuffle, final after)
ReadSchema         yes   columns actually read
```
| Look for | Good sign | Bad sign |
|---|---|---|
| `PushedFilters` / `PartitionFilters` | Your filters appear | `[]` when you filtered (a UDF or function on the column blocks it, Ch 9 exercise 23) |
| `ReadSchema` | Only the columns you use | Every column (a `select *` that survived, or a UDF taking a whole struct) |
| Join operator | `BroadcastHashJoin` for small dims | `SortMergeJoin` with a tiny side; `BroadcastNestedLoopJoin`/`CartesianProduct` (non-equi) |
| `Exchange` count | As many as the logic needs | Extra ones from `repartition` calls, mismatched join keys, `orderBy` you don't need |
| `Sort` | Before SMJ, window, final `orderBy` | A global sort on a big table just to `show()` |
| `BatchEvalPython` / `ArrowEvalPython` | – | Python UDFs in the hot path (lesson 11) |

## 4. AQE plans
With AQE on, `explain()` before running shows `AdaptiveSparkPlan isFinalPlan=false`: the plan *may change*. After an action, the DataFrame's executed plan becomes `isFinalPlan=true` and can show different joins (lab 07: SortMergeJoin before, **BroadcastHashJoin** after) and `AQEShuffleRead coalesced` / `skewed` nodes. Always read the **final** plan (SQL tab, or `explain` after an action) when AQE is on.

## Try it
1. `explain("formatted")` the lab query. Which operator number is the broadcast?
2. Add `F.upper("status") == "DELIVERED"` instead of `status = 'DELIVERED'`. What happens to `PushedFilters`?
3. Add `.repartition(50)` before the join. How many `Exchange`s now?

## Key takeaways
- Read physical plans bottom-up: scan → filter → join → aggregate.
- Check pushdown, pruning, join type and number of `Exchange`s before running big jobs.
- With AQE, the final plan can differ from the initial one; read it after execution.

Next: [03: Partitioning](03-partitioning.md)
