# 12: Interview Questions

## Design prompts (practise each in 45 minutes with the framework)
1. Batch pipeline for 1B events/day (lesson 03)
2. Real-time clickstream analytics (lesson 04)
3. CDC from an OLTP database into a lakehouse (lesson 05)
4. Data warehouse for an e-commerce company (lesson 06)
5. Real-time fraud detection pipeline (lesson 07)
6. Migration from on-prem Hadoop to the cloud (lesson 08)
7. Ride-hailing surge pricing data (exercise 21)
8. A metrics platform for 500 microservices' logs
9. An IoT pipeline for 1M delivery-bag temperature sensors
10. A RAG knowledge platform for customer support (Ch 21)

## Questions inside the round (short answers)
11. **How do you handle late data in batch?** Partition by event date, process by ingest date, rewrite touched partitions; a lateness policy and restatement.
12. **...and in streaming?** Event-time windows + watermark; late events to a DLQ; batch correction from the raw log.
13. **How do you make a pipeline idempotent?** Deterministic keys, MERGE/upsert, partition overwrite, transactional sinks, high-water marks; reruns give identical output.
14. **Exactly-once end to end?** Checkpointed source offsets + idempotent or transactional sink; at-least-once + idempotent writes is effectively once.
15. **How do you size Kafka partitions?** Peak MB/s ÷ per-partition throughput, then headroom for growth and consumer parallelism.
16. **Why keep raw data?** Replay, backfill, audit, fixing bugs in transformations.
17. **Event date vs ingest date?** Analytics filter by event date; processing and completeness tracking use ingest date.
18. **How do you serve a sub-second dashboard?** Pre-aggregate; real-time OLAP store (Pinot/Druid/ClickHouse) or a cache; never scan raw.
19. **Log-based CDC vs updated_at polling?** CDC captures deletes and every change in order with low DB load; polling misses deletes and loads the DB.
20. **How do you order CDC events?** By the source log position (LSN/SCN/binlog position), not arrival time; tombstones for deletes.
21. **SCD1 vs SCD2 in a warehouse design?** SCD2 answers "as it was" (revenue by tier at order time); SCD1 is current only; usually keep both views.
22. **Online vs offline features in fraud?** Stream jobs precompute features into an online store; the decision path only reads; same definitions offline for training.
23. **How do you prove a migration is correct?** Reconcile per partition: counts, sums/nulls, row hashes; daily during parallel run.
24. **What breaks first at 10×?** Usually single-node components, small files, Kafka partitions/consumers, state size, and cost.
25. **How do you estimate cost?** Storage (TB × price × tier) + compute (cluster hours) + egress + people; compute usually dominates.

## Rapid-fire
- 1B events/day ≈ ? *12k/s average.*
- 1 KB × 1B = ? *1 TB.*
- Good lake file size? *128 MB–1 GB.*
- Watermark too short? *Drops more late data; less state.*
- Watermark too long? *Later results, more state.*
- Three reconciliation levels? *Counts, sums/nulls, row hashes.*
- Delete in CDC without tombstone risk? *A late older update resurrects the row.*
- First question in any design? *Who uses it, and how fresh must it be?*

---

**Next:** [13: Practice Plan and Checklist](13-practice-plan-and-checklist.md)
