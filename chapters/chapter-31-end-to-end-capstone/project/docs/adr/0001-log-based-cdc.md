# ADR 0001: Log-based CDC with Debezium for the orders database

- **Status:** accepted
- **Context:** We need every insert, update and delete from Postgres, in order, without slowing the app. Order status changes several times, and refunds arrive a day later.
- **Options:** (a) nightly full dump, (b) query by `updated_at`, (c) triggers into an outbox table, (d) log-based CDC (Debezium reading the WAL).
- **Decision:** (d). It sees deletes and every intermediate state, adds almost no load, and gives an LSN to order changes.
- **Consequences:** A replication slot holds WAL until Debezium reads it. If the connector is down for long, Postgres disk fills. We alert on slot lag and set `max_slot_wal_keep_size`. Schema changes flow through as new JSON fields; silver ignores unknown fields until we add them.
