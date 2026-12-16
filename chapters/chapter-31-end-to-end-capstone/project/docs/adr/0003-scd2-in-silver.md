# ADR 0003: Customer history (SCD2) is built in silver

- **Status:** accepted
- **Context:** "Revenue by the city the customer lived in at the time" needs history. dbt snapshots, Spark MERGE and warehouse-side logic could all build it.
- **Decision:** Silver builds `customers_scd2` with a staged MERGE (close the old row, insert the new one), guarded by LSN so replays don't create versions.
- **Consequences:** Several changes to one customer in one batch collapse to the latest (acceptable for daily reporting; documented). The warehouse joins facts to the version valid at order time.
