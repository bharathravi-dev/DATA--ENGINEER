# 14 · Solutions

Code-checked solutions (✅) run with `python solutions/solutions.py`. Output from 2026-12-15 is in [results/solutions.txt](project/results/solutions.txt).

**1 ✅** The gap equals the QA restaurants' day-2 net revenue exactly: `gap 165,366.87 = QA revenue 165,366.87`. Once the refund rule matches, the only remaining difference between the two codebases is the QA exclusion. Each rule you forget in one codebase shows up as its own gap, which is why two codebases drift.

**2** The batch layer computed day 1 from events that arrived before midnight. Day-1 events that arrived after midnight (about 2% are late, by 10 minutes to 2 hours) went through the speed layer, which ignores refunds and QA restaurants. The gap is the drifted logic applied to those few late events only.

**3 ✅** Use `ANTI JOIN dim` for rejects with reason `unknown_restaurant`, and `SEMI JOIN dim` for Silver. `bronze 9912 = rejects 17 + silver 9895`. Make the reason explicit so the reject review knows whether to fix the dimension (a new restaurant onboarded late) or the source.

**4** Deadline 10:00, minus a 1 h buffer, gives 09:00 for gold to finish, so `sla = 9 h after day close`. The build takes 50 min, so `silver.orders` must be done by 08:10. Silver's real SLA is 01:30, which leaves almost 7 hours of slack. Add `consumers: ["rider payouts job (money!)"]` so a breach is treated as urgent.

**5 ✅** See the YAML in `solutions.py`: semver `1.0.0`, owner and contact, format `delta`, a `catalog.` location, every column flagged `pii: false`, and freshness and completeness SLOs. `mp.check_product` returns no issues.

**6** At 40 engineers, use **hub-and-spoke**: a platform team (about 8) builds ingestion templates, the catalog, CI and policies. Embed engineers in orders and payments, and let the hub serve the four less mature domains. At 150 engineers, move orders and payments to **federated** ownership: they publish products, with policies enforced as in lab 03. Grow the others' skills before handing them ownership.

**7** Add the handler in `project()` and a new `rm_rider_assignments` table. Backfilling is automatic: a new projection starts with checkpoint 0 and replays every event from position 1, so last month's assignments are included. This is the point of event sourcing. If old events didn't carry `rider_id`, you can't invent it. That is the real constraint, and the reason event design matters up front.

**8 ✅** Delta: `DeltaTable.delete("city = 'Pune'")`, then `DeltaTable(path, version=0)`. Iceberg: `table.delete(delete_filter="city == 'Pune'")`, then `scan(snapshot_id=...)`. Both give 100 → 83 rows, and time travel shows 100. Deletes write new metadata (and deletion files or rewritten data files). Old files stay until `VACUUM` or `expire_snapshots` runs, which also matters for GDPR (Ch 20 lesson 07).

**9 ✅** Make late-night minutes rare and expensive. Then the true Pune average is 491.61, sum/count from the rollup is 491.61, and the average of minute averages is 522.26 (+6%). Store `sum` and `count` in rollups and divide at query time.

**10 ✅** By binary search on `fte_year`: building beats SaaS at 50M rows/month when an engineer-year costs under about **79,000 USD** with these illustrative prices. The answer depends entirely on the assumptions, which is why ADR 0003 says to verify with real quotes.

**11** A reasonable FoodRun result:
- Criteria: analyst SQL experience, concurrency, cost, number of data copies, ML access.
- Scores: "both" wins on analyst experience but loses on copies and cost. "Lakehouse SQL" usually wins at FoodRun's size and is robust unless analyst experience is weighted very high.
- If the result isn't robust, measure analyst experience: give 5 analysts a week on each.

**12** Context: 80 analysts, 3 BI tools, Gold in Delta. Options: warehouse, lakehouse SQL, both. Decision: lakehouse SQL, plus the semantic layer (lesson 09) so all BI tools share definitions. Negative: some analysts lose warehouse-specific features; review if p95 dashboard latency exceeds 5 s.

**13 ✅** Add measure `placed_amount` and metrics `gmv: placed_amount` and `refund_rate: refunds / NULLIF(delivered_amount, 0)`. Both match Python exactly: `refund rate 2.013%`. Use `round_to=None` when comparing, because rounding hides errors.

**14 ✅**
- a) Compatible.
- b) Breaking.
- c) Breaking.
- d) Compatible (widening).
- e) Compatible for schemas, but tell consumers, because counts by type change.
- f) Breaking: consumers' assumptions and our unit-change guard rely on the range.

**15** The rows weren't recorded as synced, so their hashes differ from the stored ones and the next run sends them again. The CRM upserts by `customer_id`, so resending produces the same final state. At-least-once delivery plus idempotent writes gives an effectively-once result. The same idea appears in Ch 13 lesson 06 and Ch 23 lesson 02.

**16** Set `available_at = hour end + 15 min`. The ASOF join then gives orders in the first 15 minutes of each hour the value from **two** hours back, which is correct, because that's what production would have. A naive join on the hour uses a value that didn't exist yet for every order in that hour. Leakage gets worse, and offline metrics look even better.

**17** One defensible set of choices:
- **Wallet balance:** Postgres. Money needs ACID transactions, ideally event-sourced (lesson 04).
- **Rider location:** Redis, with TTL and geo commands.
- **Menu search:** OpenSearch, for full text, geo and ranking.
- **Order history per customer (5 years):** Cassandra, partitioned by customer and clustered by time. Or Postgres plus archiving, if you estimate the volume and it fits (Ch 26).
- **Similar restaurants:** a vector index (pgvector) on restaurant embeddings.
- **CFO monthly report:** a lakehouse Gold table plus the semantic layer.

**18**
- **What is shared:** a dedicated share table `share_bank_payouts` that the bank can't see behind: merchant ID, date and amount only, no customer data.
- **Filtering:** rows filtered to the bank's own merchants.
- **Protocol:** Delta Sharing with a recipient token that expires every 90 days.
- **Audit:** every read is logged.
- **Contract:** a contract (lesson 10) with a freshness SLO of 06:00 IST.
- **Revocation:** revoke the token, and the share stops at once.
- **Why not SFTP CSV files:** there is no revocation and the copies drift.

**19** That is the **lambda architecture**. Its biggest risk is two codebases (HiveQL and Storm) giving different numbers. Path to a lakehouse:
1. Land raw events in Bronze Delta and run the Hive logic as Spark SQL against it, reconciling the results (Ch 22 lesson 08).
2. Replace Storm with Structured Streaming that writes to the same Delta tables.
3. Define the metrics once in a semantic layer and retire both old paths after a parallel run.

**20** "Three engines in production means three systems to run, secure and staff. The decision matrix says the real disagreement is concurrency (ADR 0004), and we can measure that in a two-week load test without production risk.

I propose a load test of Pinot and ClickHouse (Druid scored lowest) with the real query mix at 500 QPS. We then accept ADR 0004 with the winner, and record in its Negative section what we give up."

---

**Next:** [15 · Interview Questions: Architecture Patterns & Trade-offs](15-interview-questions.md)
