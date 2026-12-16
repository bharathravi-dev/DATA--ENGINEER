# ADR 0002: Structured Streaming with trigger(availableNow) for bronze and silver

- **Status:** accepted
- **Context:** Today a daily run is enough; tomorrow the business may want 5-minute freshness.
- **Decision:** Write the ingestion as streaming queries and run them with `trigger(availableNow=True)` from the scheduler. Moving to near-real-time means changing the trigger to `processingTime`, not rewriting.
- **Consequences:** Checkpoints are part of the data: never delete one without a plan (the replay drill shows how). Silver uses `foreachBatch` + MERGE, which must be idempotent because a batch can be retried.
