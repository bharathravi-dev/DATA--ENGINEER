# More Designs 08: Handling Pivots During a Design Round

> Senior rounds rarely end with your first design. Around minute 25 the interviewer changes something: 10× the volume, real time instead of daily, a new regulation, half the budget. They are testing whether you can adapt calmly and say what changes and what stays.

---

## 1. The 4-step pivot response
1. **Restate** the change and its size: "So events go from 1M to 100M a day, about 1,200 a second average."
2. **Find what breaks:** walk the diagram left to right and name each component that no longer fits.
3. **Change the minimum:** keep what still works; replace only what breaks. Say why.
4. **Name the new trade-off and risk:** "This adds a streaming job we must operate; cost goes up roughly 3×."

## 2. Common pivots and what usually changes
| Pivot | What usually breaks | Typical change |
|---|---|---|
| 10×–100× volume | Single-node jobs, small partitions, one-file-per-event writes, warehouse cost | Partitioning, distributed engine, compaction, pre-aggregation |
| Daily → real time (minutes/seconds) | Batch scheduler, full reloads | CDC/Kafka, streaming job, incremental MERGE, serving store |
| New regulation (residency, deletion, PII) | Global storage, broad access | Regional cells, tagging, masking, deletion pipeline (designs 06, 07) |
| Budget cut 50% | Always-on clusters, hot storage | Autoscaling/serverless, tiering, fewer refreshes, materialised aggregates |
| Source changes from DB to API with rate limits | Bulk extracts | Incremental cursors, pacing, caching (Ch 23 more scenarios 08) |
| "Must never lose an event" | At-most-once steps | Durable buffer (Kafka), idempotent sinks, reconciliation |
| Add ML / AI on top | No history, no point-in-time data | Feature store, timestamps on features (design 04), Ch 36 |
| Multi-tenant customers | Shared access | Tenant id everywhere, RLS, quotas (design 03) |

## 3. Practice drills
Take any design from Ch 22 or this folder and apply three pivots, five minutes each, out loud:
| Base design | Pivot 1 | Pivot 2 | Pivot 3 |
|---|---|---|---|
| Batch pipeline 1B events (Ch 22 L03) | Results needed in 5 minutes | Budget halved | EU users' data must stay in the EU |
| E-commerce warehouse (Ch 22 L06) | 10 new countries | Finance needs restatements | Agents will query it (Ch 36) |
| Ad attribution (01) | Data-driven attribution | Bot attack: 20× clicks | Advertiser self-serve SQL |
| IoT (02) | 50k devices at 1 Hz | Predict failures | Audit-proof storage |
| Feature platform (04) | Online p99 2 ms | 100 teams | Embeddings as features |

## 4. Phrases that help
- "Most of the design still holds; the part that breaks is the nightly full reload."
- "I'd keep the lakehouse and add a streaming path in front of it rather than rebuild."
- "That's a trade-off: lower latency for higher operating cost. If the business can accept 15 minutes, a micro-batch is much simpler."
- "Before changing anything, can I confirm whether this applies to all data or only customer data?"

## Check yourself
1. What are the four steps of a pivot response?
2. Your batch design must now be real time. Name the three components you change first.
3. Practise one drill row aloud with a timer.
