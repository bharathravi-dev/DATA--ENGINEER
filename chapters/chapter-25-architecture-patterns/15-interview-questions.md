# 15 · Interview Questions: Architecture Patterns & Trade-offs

Architect interviews reward a structure: **clarify → options → trade-offs → recommendation → what would change your mind.** Each answer below follows that shape in a few lines. Say them in your own words, using FoodRun numbers from the labs.

## Reference architectures
1. **Lambda vs kappa?** Lambda runs a batch layer and a speed layer, merged at query time. The cost is two codebases that drift: lab 01's speed layer was ₹560k off because it lacked refunds. Kappa has one streaming path and reprocesses by replaying the log; it needs long retention and fast replay. Today I'd build a lakehouse with streaming writes and one SQL definition.
2. **Why did lambda exist at all?** In 2011 streaming engines lacked exactly-once and event-time handling, and Hadoop was slow. Each layer covered the other's weakness.
3. **What is a lakehouse in one sentence?** Open table formats on object storage give warehouse-style ACID and SQL over data that ML, streaming and BI all share, without copies.
4. **How do you run medallion across 20 teams?** Give each layer a promise, an owner and an SLA, worked backwards from consumer deadlines. Reconcile each layer with the one below. Keep a lineage-aware registry so the first breach pages the right owner.
5. **What does Silver promise?** Each row is valid and appears once, and every rejected row is in quarantine with a reason. Bronze = duplicates + rejects + Silver.
6. **Explain data mesh.** Four principles: domain ownership, data as a product, a self-serve platform, and federated computational governance. It solves an organisational bottleneck, not a technical one.
7. **When would you NOT do data mesh?** Few domains, domains without data skills, no platform team, or when it's just a rebrand. Hub-and-spoke is usually the right middle step.
8. **What is "federated computational governance" concretely?** A small set of global rules agreed by the domains and enforced by code at publish time: owner, semver, open format, catalog registration, PII masking, SLOs, no dependency cycles (lab 03).
9. **Data mesh vs data fabric?** Mesh is an organisational model. Fabric is a technology approach: active metadata, automated integration, virtualisation. A fabric-style catalog can serve as mesh's self-serve platform.
10. **Central, hub-and-spoke or federated team?** Central for startups. Hub-and-spoke for most mid-size companies. Federated for large companies with mature domains. Decide by queue length, domain skills and the number of domains.
11. **Event sourcing in one minute?** Store every change as an immutable event and fold them to get state. You gain audit, time travel and rebuildable views. It costs event schema evolution, snapshots and harder debugging.
12. **CQRS?** Separate write and read models. Read models are projections that can be rebuilt from events, and eventual consistency is the price.
13. **How does event sourcing help a data team?** The event store is a perfect, ordered CDC feed with business meaning. There's no need to reverse-engineer intent from row updates.
14. **How do you fix a wrong read model?** Delete it, reset its checkpoint and replay. The events are the truth (lab 04: 3.45M → 3.30M, which equals the events).

## Choosing technology
15. **Warehouse or lakehouse?** It depends on workload mix (SQL BI vs ML and streaming), skills, the number of engines and lock-in tolerance. "Both" is fine with a clear boundary and one set of metric definitions.
16. **Delta vs Iceberg vs Hudi?** All three are Parquet plus metadata. Delta has the deepest Spark/Databricks integration. Iceberg has the broadest engine support and a catalog-centric design. Hudi is strong for record-level upserts. Decide by main engine, number of engines, catalog and team, and mention UniForm and XTable as interop hedges.
17. **Do open formats remove lock-in?** Only at the data-file level. The catalog and governance, engine-specific features and people's skills still lock you in. Name the lock-in you accept in the ADR.
18. **Do we need streaming?** Turn "real time" into a number and a reason. The cost step is on-demand → 24×7 clusters. Choose the cheapest pattern that meets the number.
19. **Spark Structured Streaming or Flink?** Spark when seconds are enough and the team knows Spark (one engine for batch and streaming). Flink for millisecond, per-event logic or very large keyed state, if you can staff it.
20. **Why can't the partner app query the lakehouse directly?** Concurrency, tail latency and cost. Serve it from a real-time OLAP store or a key-value store with an API in front.
21. **How do Druid and Pinot answer in milliseconds?** Ingestion-time rollups, columnar segments partitioned by time, indexes such as star-tree and inverted indexes, and sketches for distinct counts (lab 06: 579× fewer rows, 13 ms → 1.7 ms).
22. **What do you lose with rollups?** Drill-down below the rollup grain, and exact distinct counts unless you store sketches.
23. **Build or buy?** Compare 3-year TCO: buying is mostly a per-unit price, building is mostly a fixed people cost, and each has a crossover. Add time to value, differentiation, residency and exit cost, and consider splitting the decision by segment.
24. **Managed or self-hosted Kafka?** Managed unless you have platform engineers, steady high volume where the markup hurts, or needs the vendor can't meet. Record the trigger that would make you switch.
25. **Polyglot persistence: how many databases?** As few as the access patterns allow. Each one costs skills, backups, on-call and security. "Postgres does it well enough" is often right up to an estimated scale.
26. **How do you make a technology decision defensible?** Agree criteria and weights first, apply hard minimums, score, run a robustness check, and record it in an ADR with negatives and a review trigger.
27. **The matrix result is not robust. Now what?** You've found the criterion you disagree about. Measure it with a load test or a proof of concept, and keep the ADR Proposed until then (ADR 0004).
28. **What makes a good ADR?** Numbers in the context, at least two real options, the deciding reasons, negative consequences, a review trigger, and one decision per ADR. It is immutable and superseded rather than edited.
29. **What happens to an ADR when the decision changes?** Write a new ADR, mark the old one "Superseded by ADR-NNNN" and link both ways. The history is the value.

## Serving and sharing
30. **Two dashboards show different revenue. Fix it.** The cause is different definitions in different tools. Introduce a semantic layer with one owned definition per metric name, compiled for every consumer and tested in CI. Different metrics such as GMV get their own names.
31. **How do you store average order value in Gold?** Don't store it. Store sum and count, and let the semantic layer divide, so every rollup stays correct.
32. **What is a data contract?** A versioned producer–consumer agreement covering schema, semantics, quality rules, SLOs and an owner, kept in Git and enforced in CI and at ingestion.
33. **Which schema changes are breaking?** Removing or renaming a column, narrowing a type, required → nullable, new enum values, widened ranges. Adding an optional column and widening a type are safe.
34. **How do you ship a breaking change?** Expand → migrate → contract. Publish v2 next to v1, move consumers using lineage, and retire v1 on an announced date.
35. **Upstream keeps breaking us, but they won't adopt contracts.** Start by enforcing at our ingestion: quarantine plus alerts that name the producer. Show the incident cost, then contract the five money-critical tables first, with the producer's manager in the room.
36. **How would you share data with a partner company?** Use a sharing protocol (Delta Sharing, Snowflake sharing) over a dedicated, filtered share. Version it, audit it and make it revocable. Never use files on SFTP for anything that matters.
37. **What is reverse ETL and what makes it reliable?** Pushing modelled data into operational tools. It's reliable when it's diff-based, upserts by external ID, retries with backoff, and marks rows synced only after success.
38. **Your model was great offline and poor online. Why?** Most likely training leakage: features joined from after the prediction time. Use point-in-time (ASOF) joins on publication time, and use a feature store so offline and online use the same definitions.
39. **Offline vs online feature store?** Offline holds the history for training with point-in-time joins. Online holds the latest values in a low-latency store for inference. Both come from one feature definition.
40. **Design FoodRun's platform in 5 minutes.** Lakehouse (Delta, ADR 0001) with medallion and domain owners. Spark streaming for ops and Flink only for fraud (ADRs 0002, 0005). Hybrid ingestion (ADR 0003). A semantic layer for metrics. Contracts on money tables. Real-time OLAP for partners (ADR 0004 pending a load test). Reverse ETL to the CRM. Then say what you'd revisit at 10× growth (Ch 26).

---

**Next:** [16 · Practice Plan and Checklist](16-practice-plan-and-checklist.md)
