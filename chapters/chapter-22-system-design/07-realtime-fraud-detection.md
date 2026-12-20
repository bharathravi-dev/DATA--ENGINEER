# 07: Design: A Real-Time Fraud Detection Pipeline

> "Block fraudulent payments before they complete." Unlike dashboards, the decision sits inside the payment path, so latency budgets are milliseconds, state must be looked up per card, and every false positive is a customer who couldn't pay.

**Lab:** [project/labs/lab_06_realtime_fraud.py](project/labs/lab_06_realtime_fraud.py) · output [results/labs/lab_06_realtime_fraud.txt](project/results/labs/lab_06_realtime_fraud.txt)

---

## 1. Clarify
- Decision: approve / review / block, **synchronously** during checkout. Budget ~100 ms for the fraud check (p99).
- Volume: 20M payments/day ≈ 230/s, festival peaks ×8 ≈ 1,900/s.
- Signals: card/user velocity, location, device, amount vs history, merchant risk, model score.
- Labels: chargebacks arrive 2–8 weeks later; manual review outcomes within hours.

## 2. Design: two paths
```
ONLINE (per payment, ms)                               NEAR-REAL-TIME + OFFLINE (seconds to days)
payment API -> fraud service                           Kafka (payments, decisions, outcomes)
   1. read features from online store (Redis/DynamoDB)    -> stream job: update velocity features per card/user/device
   2. rules + model score (in-process or model server)      (10-min counts, distinct cities 1h, amount stats)
   3. decision -> response; event -> Kafka                  -> write to online store (the online path reads these)
                                                       -> lakehouse: payments, decisions, chargebacks (labels)
                                                       -> point-in-time training sets -> model training (MLflow)
                                                       -> monitoring: precision/recall, drift, review queue load
```
The key idea: **the stream job computes features ahead of time** and the online path only *reads* them, so the payment API never waits on aggregation.

## 3. Deep dives
**Stateful features.** The lab keeps per-card state like Flink keyed state or an online feature store would: a one-hour deque of (time, city) and running amount stats (Welford). Features: payments in the last 10 minutes, distinct cities in the last hour, amount z-score vs the card's history.

**Latency.** Scoring in-process costs microseconds (p99 4.6 µs in the lab). In production, the budget goes to network hops, online-store lookups (1–5 ms each), and the model call. Design for p99, not average: co-locate the fraud service with the store, batch lookups, set timeouts with a safe default (e.g. approve small amounts, review large ones) when a dependency is slow.

**Rules vs models.** The lab's three rules catch 70.6% of fraud at 18.2% precision (3.5% of genuine payments flagged), and the first payments of each burst get through because velocity needs history. Real systems combine rules (explainable, instant to deploy for a new attack) with a model trained on labelled outcomes, and route uncertain cases to human review. Thresholds are a business trade-off: fraud losses vs blocked customers vs review-team cost.

**Labels are a data pipeline.** Chargebacks arrive weeks later from the payment processor; reviews arrive within hours. Join them back to the decision-time features **as of the decision** (point-in-time, Ch 21 lesson 08) or the model learns from features it couldn't have had.

**Consistency between online and offline features.** Same definitions for training and serving (feature store, or one stream job writing both the online store and a Delta table). Otherwise training/serving skew.

## 4. Failure handling, cost, security, monitoring
- **Failures:** fraud service must degrade gracefully (fallback rules); stream job lag means stale features: alert on feature freshness; replay from Kafka after outages.
- **Idempotency:** payment_id as the key everywhere; decision events deduped.
- **Cost:** the online store sized for peak QPS and key count; the stream job always on.
- **Security:** card data under PCI DSS: tokenised PANs, strict network zones, audit logs; models and rules changes reviewed.
- **Monitoring:** decision latency p99, block/review rates per hour (a sudden jump is an incident), precision/recall when labels land, feature drift (PSI).

## 5. Follow-ups
- *"New attack pattern today."* Rules engine with hot-reloadable rules; shadow mode first (log, don't block), then enforce.
- *"Explain a block to the customer support team."* Store the features and rule hits with each decision.
- *"Graph fraud rings?"* Device/account graph features computed offline, served online.

## Check yourself
1. Why must features be precomputed by a stream job rather than queried at decision time?
2. Where does the 100 ms budget actually go?
3. Why is the label pipeline hard, and what join does training need?
4. How do you roll out a new rule safely?

---

**Next:** [08: Design: Migrating from On-Prem Hadoop to the Cloud](08-hadoop-to-cloud-migration.md)
