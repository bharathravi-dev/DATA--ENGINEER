# 11: Mini Project: Partner API + Orders Database → Delta Lakehouse, Incrementally ⭐⭐

> Everything in this chapter in one pipeline: a rate-limited, paginated partner API and an operational orders database, loaded **incrementally** into bronze/silver/gold Delta tables, safe to re-run, and checked against the sources. It's also the ingestion half of Project 2 (lesson 12).

**Code:** [project/pipeline/foodrun_integrations.py](project/pipeline/foodrun_integrations.py) · tests: [project/tests/test_integrations.py](project/tests/test_integrations.py) · output: [project/results/mini_project.txt](project/results/mini_project.txt) · run: `./run_local.sh`

---

## 1. What it builds
```
RateMyPlate API ──(cursor pages, Bearer token, 10 req/s, retries)──► bronze.ratings  (append: every pull + _ingested_at, _run_id, _source)
                                                                  └► silver.ratings  (MERGE newest per restaurant_id)
orders DB (SQLite via JDBC, 4 parallel partitions, updated_at > wm−10min) ► silver.orders (MERGE newest per order_id)
silver.orders ⋈ broadcast(silver.ratings) ─────────────────────────────► gold.restaurant_daily (delivered orders, revenue, rating band)
state.json  {ratings_watermark, orders_watermark}   saved only after all writes succeed
```

## 2. Three runs
```
== Day 1: first (full) load ==
  ratings API : from None -> fetched  2500 in 14 requests | silver inserted 2500, updated 0
  orders JDBC : 1=1 -> fetched 200000 | silver inserted 200000, updated 0 | 4 JDBC partitions
  state saved : {'ratings_watermark': '2026-03-01T06:41:40Z', 'orders_watermark': '2026-03-01 23:59:59'}

== Day 2: partner changes 300 ratings + 50 new restaurants; app adds 50k orders, refunds 2k old ones ==
  ratings API : from 2026-03-01T06:31:40Z -> fetched   880 in 5 requests | silver inserted 50, updated 300
  orders JDBC : updated_at > '2026-03-01 23:49:59' -> fetched  53311 | silver inserted 50000, updated 2000 | 4 JDBC partitions

== Day 2 again (re-run after a 'failure'): nothing new, nothing doubled ==
  ratings API : from 2026-03-02T05:55:50Z -> fetched   350 in 2 requests | silver inserted 0, updated 0
  orders JDBC : updated_at > '2026-03-02 23:49:55' -> fetched    368 | silver inserted 0, updated 0 | 4 JDBC partitions
```
How to read it:
- **Day 1** is a full load because there's no state yet. 13 pages took 14 requests: the 10 req/s limit produced a 429 that the client waited out.
- **Day 2** reads only changes plus the 10-minute overlap: 880 ratings (350 real changes + re-reads) and 53,311 orders (50,000 new + 2,000 refunds + overlap). MERGE turns that into exactly 50 inserts + 300 updates, and 50,000 inserts + 2,000 updates.
- **The re-run** re-reads only the overlap window and changes nothing. That's what makes "just re-run it" a safe answer to any failure.

## 3. Checks against the sources
```
silver.orders rows 250000 (source 250000) | duplicates by order_id: 0
refunded orders now REFUNDED in silver: 2000 of 2000
silver.ratings rows 2550 (partner has 2550) | bronze.ratings rows (all raw pulls) 3730
gold delivered orders 198178 vs source 198178 | revenue 156750682.04 vs source 156750682.04 | match: True
```
A pipeline without a reconciliation check is a pipeline you hope works. Here gold is compared with a `SELECT count(*), sum(...)` run directly on the source database: the habit that becomes data-quality checks in Ch 20.

## 4. Design decisions to talk about
| Decision | Why |
|---|---|
| Overlap window + "newest wins" MERGE | Catches late rows, makes re-runs idempotent (lesson 07) |
| In-batch dedupe before MERGE | One batch can hold two versions of an order (created then refunded): MERGE would fail on duplicate matches |
| State saved after writes, via temp file + rename | A crash re-reads a window instead of losing one |
| Bronze keeps every pull | Rebuild silver, audit, debug; cheap storage |
| JDBC bounds from the DB for the rows being read | Even partitions, no skew from stale bounds (lesson 08) |
| `updated_at` (not `created_at`) for the orders watermark | Status changes (refunds) are picked up; `created_at` would miss them |
| Cast JDBC strings | SQLite's `VARCHAR(0)` metadata broke Delta writes (lesson 08 §7) |
| Broadcast ratings in gold | Small dimension (Ch 11) |
| Gold rebuilt with overwrite | Simple and correct at this size; at scale, rebuild only affected dates with `replaceWhere` |

## 5. Tests (7, all passing)
| Test | Proves |
|---|---|
| `test_client_follows_every_cursor_page` | Pagination stops at the right place, no duplicates |
| `test_client_retries_429_and_503_but_not_401` | Retry policy |
| `test_state_file_round_trip_and_overlap_math` | State handling, watermark arithmetic across midnight |
| `test_merge_latest_is_idempotent_and_never_goes_back_in_time` | Replays and stale rows can't corrupt silver |
| `test_overlap_window_catches_a_late_update` | Overlap catches what watermark-only misses |
| `test_jdbc_incremental_picks_up_new_rows_and_status_changes` | Parallel JDBC + incremental + updates |
| `test_gold_matches_the_source_database` | End-to-end reconciliation |

## 6. Make it yours
1. Move state from `state.json` to a Delta table `etl_state` and make `run_once` read/write it.
2. Add deletes: the partner adds `GET /v1/ratings/deleted?since=` (extend the mock). Remove those restaurants from silver.
3. Rebuild gold only for dates touched by this run (`replaceWhere "order_date IN (...)"`).
4. Run `orders` ingestion against a real Postgres in Docker (`docker run -e POSTGRES_PASSWORD=pw -p 5432:5432 postgres:16`) by changing the URL, driver and package ⚠️ NOT RUN here.
5. Package it as a wheel and wire it into the Databricks job JSON from lesson 04.

Next: [12: Project 2, production grade](12-project-2-production-grade.md)
