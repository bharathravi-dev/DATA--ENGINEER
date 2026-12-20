# 10 · Data Contracts ⭐⭐

> Lab: [lab_10_data_contracts.py](project/labs/lab_10_data_contracts.py) · tool: [contract.py](project/contract.py) · contracts: [project/contracts/](project/contracts/)

Ch 20 lesson 05 introduced data contracts in one line. This lesson builds them.

## 1. Why contracts

The most common pipeline failure is not a bug in the pipeline. It's an **upstream change nobody announced**: a renamed column, rupees switched to paise, a new status value. The producer team didn't know anyone depended on that column. A data contract makes the dependency explicit and checkable.

**A data contract is a versioned agreement between a producer and its consumers**, kept in Git and enforced by code. It covers:

| Part | Example from `orders_v1.yaml` |
|---|---|
| Identity and ownership | `id: orders.order_events`, `owner: orders-domain-team`, `consumers: [...]` |
| Schema | names, types, required, unique |
| Semantics | `amount: Order value in rupees including taxes, excluding tip` |
| Quality rules | `enum`, `min`/`max` ranges |
| Service levels | `freshness_minutes: 30` |
| Version | semantic: MAJOR.MINOR.PATCH |

## 2. Enforcement point 1: at the door of the pipeline

Lab 10's app release (rename, paise, new event type, null cities, retries) is stopped before loading:

```
- missing columns ['amount']
- undeclared columns ['amount_inr'] (add them to the contract first)
- event_id: 5 duplicate values
- type: values not in contract ['partially_refunded']
- city: 12 nulls in a required column
- stale: newest event is 60 min old, contract says 30
Had they kept the column name, the unit change is still caught by the range rule:
- amount: 7050 values above 50000 (unit change?)
```

The batch is quarantined, so dashboards keep yesterday's correct numbers instead of showing revenue 100× too high, and the **producer** is paged because they own the contract.

## 3. Enforcement point 2: in the producer's CI (shift left)

Better still, catch it **before the release ships**. `contract.gate(old, new)` classifies each change:

```
v1.0.0 -> v1.1.0:
  BREAKING  'city' may now be null
  BREAKING  'type' new values ['partially_refunded'] (consumers' CASE/IF logic must handle them)
  BREAKING  column 'amount' removed (or renamed)
  compatible column 'amount_inr' added (required)
  compatible column 'tip' added (optional)
  FAIL: breaking changes need a major version bump (1.0.0 -> 2.0.0)
```

**Change rules from the consumer's point of view:**

| Change | Breaking? | Why |
|---|---|---|
| Add an optional column | No | Consumers ignore unknown columns (if they select by name) |
| Remove or rename a column | **Yes** | Their queries fail |
| Widen a type (int → bigint) | No | Old values still fit |
| Narrow or change a type (float → string) | **Yes** | Casts and maths break |
| Required → nullable | **Yes** | Their joins and sums meet nulls |
| Add an enum value | **Yes** | Their `CASE` silently misses it |
| Stop sending an enum value | Usually no (but counts change: tell them) | |
| Widen an allowed range | **Yes** | Their assumptions (and our unit-change guard) break |

## 4. Shipping a breaking change: expand → migrate → contract

1. **Expand:** publish `orders_v2` alongside `orders_v1`. Both are valid against their own contracts (lab 10 part 4).
2. **Migrate:** consumers move one by one. Lineage in the catalog shows who still reads v1 (Ch 20 lesson 05).
3. **Contract:** retire v1 when lineage shows no readers, after a date announced in advance.

This is the same pattern as database schema migrations (Ch 19 lesson 08). It costs a few weeks of running two versions, which is cheaper than a broken finance close.

## 5. Making it real in a company

- **Standard format:** the Open Data Contract Standard (ODCS) YAML, or your own, kept close to the producer's code.
- **Tools that check contracts:** dbt model contracts (Ch 17), Great Expectations and Soda (Ch 20), schema registry compatibility modes for Kafka topics (Ch 13 lesson 08: BACKWARD, FORWARD, FULL).
- **Start small:** contract the five tables that feed money (payouts, revenue). Don't try to contract everything at once.
- **The social part:** contracts work when the producer team agrees they own them. Lab 03's mesh descriptor and this contract are two views of the same product.

## Interview angle
"An upstream team keeps breaking your pipeline." The answer is data contracts: schema, semantics, quality rules, SLOs and an owner, versioned in Git. Enforce them twice: in the producer's CI (block breaking changes without a major version) and at pipeline ingestion (quarantine violating batches). Ship breaking changes with expand → migrate → contract, using lineage to know when the old version can go.

---

**Next:** [11 · Sharing Data, Reverse ETL, APIs and Feature Serving](11-sharing-reverse-etl-feature-serving.md)
