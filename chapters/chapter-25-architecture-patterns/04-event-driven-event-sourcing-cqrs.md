# 04 · Event-Driven Architecture, Event Sourcing and CQRS ⭐

> Lab: [lab_04_event_sourcing_cqrs.py](project/labs/lab_04_event_sourcing_cqrs.py) · output: [results](project/results/labs/lab_04_event_sourcing_cqrs.txt)

These are mostly application patterns. Data engineers meet them because the events these systems emit become the data platform's best source: complete, ordered and replayable. The roadmap asks for awareness; the lab makes it concrete.

## 1. Event-driven architecture (EDA)

Services communicate by publishing **events** ("OrderPlaced", "RiderAssigned") to a broker (Kafka, Ch 13) instead of calling each other directly.

| Style | Example | Coupling |
|---|---|---|
| Request/response | Order service calls the payment service's API and waits | Tight: both must be up |
| Event notification | "OrderPlaced {order_id}" and consumers fetch details | Loose, but consumers call back |
| Event-carried state transfer | "OrderPlaced {full order}" | Loosest; the event is self-contained |

**Why data engineers care:** event-carried state transfer is a free CDC feed (Ch 14 lesson 10). You don't need Debezium if the app already publishes complete events, but you do need a schema registry (Ch 13 lesson 08) and a data contract (lesson 10).

## 2. Event sourcing

Instead of storing **current state** (an `orders` row updated in place), store **every change** as an immutable event and derive state by folding over them.

```
order-3024: placed@00:08 → delivered@00:25 → refunded@23:50
state now        = {'status': 'delivered', 'amount': 286.45, 'refunded': 100.0, 'version': 3}
state at 00:09   = {'status': 'placed',    'amount': 286.45, 'refunded': 0.0,   'version': 1}
```

**Optimistic concurrency.** Lab 04 stores `UNIQUE(stream_id, version)`. Two support agents both read version 2 and both try to write version 3. The second write fails:

```
agent B rejected: order-3024: version 3 already exists. Re-read the stream, see the refund, don't refund twice.
```

**Snapshots.** Folding 20,000 events took 27.6 ms; starting from a snapshot and applying the last 100 took 0.2 ms. Long-lived streams (a rider's wallet) need snapshots.

## 3. CQRS: Command Query Responsibility Segregation

Writes (commands) go to one model, and reads (queries) come from separate **read models** shaped for each query. With event sourcing, a read model is a **projection**: a consumer that applies events to a table and stores a checkpoint.

```
commands ──► event store ──► projection A ──► rm_order_status     (support app)
                         └─► projection B ──► rm_restaurant_day   (partner dashboard)
```

What the lab shows:
- **Eventual consistency:** a new order isn't in the read model until the projection runs (`False` → `True`).
- **Fix a view by rebuilding it:** projection B had a bug (refunds were added). Delete the read model, reset its checkpoint, replay: `3,453,490.83` → `3,300,579.47`, which equals the total from the events. The events were never wrong.
- **Checkpoint in the same transaction** as the read-model write. Otherwise a crash between them applies an event twice.

This is the same idea as lesson 01's kappa. A projection is a tiny stream processor, and rebuilding it is a replay.

## 4. When to use, when to avoid

| Use | Avoid |
|---|---|
| Audit is a requirement (payments, wallets, ledgers) | Simple CRUD apps |
| You need "state as of time T" often | The team has never run it (debugging is harder) |
| Many differently-shaped read needs | Events whose schema changes weekly (every old event must stay readable forever) |
| Natural business events exist | Strong consistency is needed on every read |

Lakehouse tables give you some of the benefit with less effort. Delta's transaction log plus time travel (Ch 7) and Change Data Feed (Ch 7 lesson 11) provide "state as of T" and a change stream without event-sourcing the application.

## Interview angle
"Explain event sourcing and CQRS." Event sourcing: events are the source of truth and state is a fold over them. It gives audit, time travel and replay; the costs are schema evolution and snapshots. CQRS: separate write and read models, where read models are rebuildable projections and eventual consistency is the price. Then the data-engineering link: an event-sourced service hands you a perfect CDC feed.

---

**Next:** [05 · Warehouse vs Lakehouse; Delta vs Iceberg vs Hudi](05-warehouse-lakehouse-table-formats.md)
