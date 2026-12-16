# ADR 0004: Blocking quality gate before publishing

- **Status:** accepted
- **Context:** A dashboard that is wrong for a day costs more trust than one that is late for an hour.
- **Decision:** After dbt, run reconciliation with Postgres, freshness, volume, quarantine-rate and dbt-result checks. Errors stop the DAG and alert; warnings (volume) only alert. The dashboard task runs only after the gate.
- **Consequences:** On failure, yesterday's dashboard stays up. Marts are already rebuilt when the gate runs; a later improvement is write-audit-publish (build into a staging schema, check, then swap), exercise 3.
