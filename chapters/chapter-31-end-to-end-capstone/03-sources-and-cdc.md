# 03: Sources and Change Data Capture

> Three sources, three ingestion styles: a database (CDC), an event stream (push) and a partner API (pull). Each comes with real-world mess on purpose, so the rest of the pipeline has something to handle.

**Code:** [project/source/](project/source/): `schema.sql`, `app_sim.py`, `events_producer.py`, `ratings_api.py`.

---

## 1. The simulated app
```bash
python source/app_sim.py --day 2026-12-01
```
```
seeded 40 restaurants, 600 customers
{'day': '2026-12-01', 'orders': 174, 'refunds_of_previous_day': 0, 'customers_moved': 5}
```
Each business day (Asia/Kolkata) it:
| Does | Which tests later |
|---|---|
| Inserts ~140–180 orders as `placed` | Inserts (`op: c`) |
| Updates each to `delivered` (93%) or `cancelled` (7%) | Updates: two events per order, order matters |
| Refunds ~3% of **yesterday's** delivered orders | Late-arriving changes to old days |
| Moves 5 customers to another city | SCD2 history |
| Inserts and deletes a test order | Deletes (`op: d`) |

Seeded by the date, so everyone gets the same numbers, and rerunning a day is skipped (`already written, skipping`).

## 2. What Debezium sends
One message per row change, on `foodrun.public.orders`:
```json
{"before": null,
 "after": {"order_id": 1, "customer_id": 574, "restaurant_id": 38, "amount": "561.80",
           "status": "placed", "placed_at": "2026-12-01T15:46:29.000000Z", ...},
 "source": {"connector": "postgresql", "table": "orders", "txId": 760, "lsn": 27202808, ...},
 "op": "c", "ts_ms": 1797357629169}
```
| Field | Use it for |
|---|---|
| `op` | `r` snapshot read, `c` insert, `u` update, `d` delete |
| `before` / `after` | Old and new row. Deletes have only `before`. (`before` on updates needs `REPLICA IDENTITY FULL`) |
| `source.lsn` | Position in the WAL: **the** order of changes. Use it, not arrival order |
| `ts_ms` | When Debezium processed it (not when the business event happened) |

Day 1 produces 350 order messages for 174 orders: 174 inserts + 174 status updates + the test order's insert and delete.

## 3. CDC risks you must know
| Risk | What happens | Mitigation |
|---|---|---|
| Connector down for hours | The replication slot keeps WAL; Postgres disk grows | Alert on slot lag; `max_slot_wal_keep_size`; the CDC-outage drill (lesson 12) |
| Schema change (new column) | New field appears in `after` | Silver ignores unknown fields until you add them; contract review on DDL |
| Big transaction | Thousands of events with one `txId` at once | Fine for Kafka; MERGE handles the batch |
| Re-snapshot | All rows arrive again as `op: r` | Idempotent MERGE: same result |
| Primary key update | Delete + insert pair | Handled by delete + insert logic |

## 4. Clickstream (push)
```bash
python source/events_producer.py --day 2026-12-01
2026-12-01: sent 2480 messages to app.events
```
Sessions follow `app_open → view_menu → add_to_cart → checkout → order_placed`. `order_placed` carries the real `order_id`, so clicks join to orders. On purpose: ~1% duplicates (client retries), ~1% events without `user_id` (a broken app build), and three garbage messages. The producer uses `enable.idempotence=True` and `acks=all` (Ch 13): Kafka won't duplicate on *its* retries, but the client's duplicates still arrive, so silver dedupes by `event_id`.

## 5. Partner API (pull)
`ratings_api.py` behaves like real partner APIs: bearer token, pages of 100, **429 with `Retry-After`** on the first request for page 2, a few invalid records (`stars: 0`), and ratings that appear 2 hours after delivery. Lesson 05 ingests it.

## Check yourself
1. Why is `lsn` a better ordering key than `ts_ms` or the Kafka offset?
2. Why do deletes need the `before` image?
3. What would a nightly `SELECT * WHERE updated_at > yesterday` miss?

---

**Next:** [04: Bronze: Streaming Kafka into Delta](04-bronze-streaming-ingestion.md)
