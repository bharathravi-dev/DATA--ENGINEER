# More Designs 04: ML Feature Platform

> "Data scientists build features in notebooks; production re-implements them differently; models underperform. Design a feature platform." The core problems are point-in-time correctness, training/serving consistency and freshness.

**Lab:** [../project/labs/more_04_ml_feature_platform.py](../project/labs/more_04_ml_feature_platform.py) · output [../project/results/more/more_04_ml_feature_platform.txt](../project/results/more/more_04_ml_feature_platform.txt)

---

## 1. Clarify
- Use cases: ETA prediction, late-order risk, fraud (design 07 in the main chapter), recommendations.
- Freshness per feature: batch daily (restaurant 30-day ratings), streaming (orders in the last 10 minutes), on-request (distance to customer).
- Serving: online lookups p99 < 10 ms at 5,000 QPS; offline training sets of billions of rows.

## 2. Design
```
feature definitions (code, reviewed, versioned) ──► feature pipelines
   batch: Spark/dbt on lakehouse ─────────────┐
   streaming: Flink/Spark on Kafka ───────────┤──► offline store (Delta/Iceberg, full history with timestamps)
                                              └──► online store (Redis/DynamoDB/Cassandra: latest value per key)
training: point-in-time join (labels ⋈ features AS OF event time) ──► training sets ──► model registry
serving: model service reads online store by entity key ──► prediction ──► log features + prediction
monitoring: freshness, null rates, drift (offline vs online distributions), training/serving skew
```
Products: Databricks Feature Engineering in Unity Catalog, Vertex AI Feature Store, SageMaker Feature Store, Feast (open source), Tecton.

## 3. Deep dive: point-in-time correctness (lab)
```
leaky (same-day average)       train AUC 0.804  offline test AUC 0.860  AUC on live features 0.824
point-in-time (ASOF, 7 days)   train AUC 0.737  offline test AUC 0.824  AUC on live features 0.824
```
The leaky training set joined the restaurant's daily average on the order's own date, a value published at the end of that day and including the order itself. Offline it promises 0.860; production can only ever use yesterday's features and gets 0.824. The fix is an **as-of join**: for each label row, take the latest feature value whose `available_from` ≤ event time:
```sql
SELECT o.*, f.avg_prep_7d FROM orders o
ASOF LEFT JOIN f_7d f ON o.restaurant_id = f.restaurant_id AND o.ts >= f.available_from
```
Every feature row carries **when it became available**, not just the date it describes. Feature stores do this join for you.

## 4. Other deep dives
- **Training/serving skew:** one definition, two materialisations (offline history, online latest), written by the same pipeline. Log served feature values with predictions and compare with offline values.
- **Freshness SLAs per feature**, monitored; models fall back to defaults when a feature is stale.
- **Backfills:** a new feature needs history for training: compute it over past data with the same code.
- **Entity keys and TTLs** in the online store; size it for keys × features × bytes.

## 5. Cost, security, monitoring
- Online store is the expensive part (memory, replicas): keep only features used by live models.
- PII features: access-controlled, documented, and removable (design 06).
- Monitor: freshness, null rate, drift (PSI), online/offline value mismatches, lookup latency.

## 6. Pivots
- *"A model needs features computed at request time."* On-demand transforms in the serving path, with the same code used to build training data.
- *"Embeddings as features."* Vector features in the online store or a vector DB (Ch 21); versioned with the embedding model.
- *"100 teams, duplicated features."* Registry with owners, search and reuse metrics.

## Check yourself
1. What does "point-in-time correct" mean, and which timestamp must each feature row carry?
2. Why did the leaky model look better offline?
3. Name two ways to detect training/serving skew.
