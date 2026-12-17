# ADR 0004: Serve the restaurant-partner dashboard from a real-time OLAP store

- Status: Proposed
- Date: 2026-12-15
- Deciders: data platform team, partner-app team

## Context
50,000 restaurants will see their own orders, ratings and payouts for the last 90 days, refreshed within a
minute, at up to 500 queries per second with sub-second p95. The lakehouse SQL warehouse fails the concurrency
minimum in `decisions/realtime_store.yaml`. Pinot scores 4.17 and ClickHouse 4.11, and the result is NOT robust:
lowering the concurrency weight by 30% makes ClickHouse win.

## Options considered
- **Apache Pinot**: built for high-concurrency, user-facing analytics with upserts and star-tree indexes; more moving parts to operate.
- **ClickHouse**: very fast scans, simpler to run, strong SQL; concurrency needs care at 500 QPS.
- **Apache Druid**: strong streaming ingestion and rollups; similar operational weight to Pinot.
- **Lakehouse SQL warehouse**: no new system; fails the concurrency requirement.

## Decision
We will run a two-week load test of **Apache Pinot** and **ClickHouse** with the real query mix at 500 QPS before
accepting this ADR. The winner of the load test is chosen; until then the status stays Proposed.

## Consequences
### Positive
- The decision rests on measured concurrency, the one criterion the scoring showed we disagree about.

### Negative
- Two weeks of two engineers before the partner dashboard work can start.
- Whichever store wins is a new system to operate, with its own on-call.
