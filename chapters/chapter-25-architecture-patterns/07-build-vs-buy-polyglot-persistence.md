# 07 · Build vs Buy, Managed vs Self-hosted, Polyglot Persistence ⭐⭐

> Lab: [lab_07_build_vs_buy_tco.py](project/labs/lab_07_build_vs_buy_tco.py) · output: [results](project/results/labs/lab_07_build_vs_buy_tco.txt) · decision: [ingestion.yaml](project/decisions/ingestion.yaml) · ADR: [0003](project/adrs/0003-buy-standard-connectors-build-the-rest.md)

## 1. Build vs buy is a cost curve, not an opinion

The sticker price is the smallest part. Total cost of ownership (TCO) over 3 years includes:
- **Build:** engineer time to build, engineer time to maintain (APIs change, schemas drift, on-call), infrastructure, and the opportunity cost of what those engineers didn't build.
- **Buy (managed SaaS):** subscription (often per row or per credit), a platform fee, egress, the vendor's limits, and the exit cost.
- **Self-hosted open source:** infrastructure plus the people to run upgrades, scaling and bug fixes.

Lab 07 models ingestion of 25 sources (⚠️ VERIFY: every price is an illustrative assumption):

```
 M rows/mo        build   managed SaaS  self-hosted OSS  cheapest
         2      225,029         39,600           87,065  saas
         5      225,072         72,000           87,162  saas
        10      225,144        126,000           87,324  oss
       100      226,440        514,800           90,240  oss
     1,000      239,400      2,458,800          119,400  oss
```

What to learn from the shape, not the numbers:
- **SaaS** has almost no fixed cost and a steep per-row slope. It's cheapest at low volume and very expensive at high volume.
- **Build and self-hosted** have a big fixed cost (people) and a gentle slope.
- **Salary moves the crossover.** At an engineer-year cost of 30,000 instead of 60,000, building gets cheaper too (113,220 vs SaaS 298,800 at 50M rows). The same decision differs between Bengaluru and San Francisco.
- **Time to value** isn't in the cost table. SaaS connects a source in hours; building takes weeks. If the business needs data next month, that may decide it.

## 2. Managed vs self-hosted (Kafka, Airflow, Spark, Postgres...)

| Choose managed when | Choose self-hosted when |
|---|---|
| The team is small, or has no on-call for that system | You have platform engineers and scale where the markup hurts |
| The system is not your differentiator | You need versions, plugins or tuning the vendor doesn't allow |
| You need compliance certifications fast | Data residency or air-gapped environments require it |
| Spiky usage (serverless pricing) | Steady high usage (reserved hardware is cheaper) |

A common evolution: start managed, measure the bill, and self-host only the one or two systems whose bill or limits hurt, with an ADR that records the trigger.

## 3. Turning it into a decision

Cost is one criterion. `decide.py` scores five, with weights agreed **before** scoring (otherwise people pick weights that make their favourite win):

```
option                               time_to_va   cost_3yr control_cu ops_burden data_resid   score
(weight)                                      4          4          2          3          3
Build in-house (Python + Spark)               1          3          5          1          5    2.75
Managed SaaS connector tool                   5          2          2          5          3    3.50
Self-hosted open-source connectors            4          4          4          2          5    3.81
robust: no single weight change of +/-30% changes the winner
```

ADR 0003 doesn't pick one tool for everything. It splits by a rule: "more than 5 million rows a month or customer PII → self-hosted; otherwise SaaS". **Splitting a decision by segment** is often better than one all-or-nothing choice.

## 4. Polyglot persistence: the right database for each job

The roadmap's tip: use the [Ch 1 database handbook](../chapter-01-sql/database-commands/README.md) (SQL, NoSQL, vector and warehouse engines, with commands) as your reference for each engine.

| FoodRun workload | Access pattern | Store | Why |
|---|---|---|---|
| Orders, payments (the app) | Transactions, strong consistency, joins | **PostgreSQL** (OLTP) | ACID, mature, CDC via Debezium (Ch 14) |
| Rider live location | 1M writes/min, latest value by key, TTL | **Redis** (key-value) | In-memory, TTL, geo commands |
| Menu catalogue | Flexible nested documents, read-heavy | **MongoDB** or Postgres JSONB | Schema flexibility (or avoid one more system) |
| Order event history per customer | Time-ordered writes at huge scale, by partition key | **Cassandra** (Ch 15) | Write-optimised, linear scale |
| Restaurant search ("biryani near me") | Full-text plus geo plus ranking | **Elasticsearch / OpenSearch** | Inverted index |
| Support-assistant retrieval | Similarity search on embeddings | **pgvector** or a vector DB (Ch 21) | Approximate nearest neighbour |
| Analytics | Big scans and aggregations | **Lakehouse / warehouse** | Columnar, separated compute |
| Partner dashboard | Sub-second, high QPS | **Real-time OLAP** (lesson 06) | Rollups, indexes |

**The cost of polyglot:** every engine needs skills, backups, monitoring, security patches and an on-call rota. A good architect adds a database only when the access pattern really needs it. "Postgres can do that well enough" is a valid answer (JSONB, pgvector, PostGIS, full-text search) up to a scale you should estimate (Ch 26).

## Interview angle
"Would you build or buy X?" Draw the cost curve: fixed people cost vs per-unit price, with the crossover and what moves it (salary, volume growth). Then name the factors that aren't cost: time to value, differentiation, residency and exit cost. Suggest splitting the decision by segment. For "which database?", start from the access pattern, and count the operational cost of each extra engine.

---

**Next:** [08 · Architecture Decision Records (ADRs)](08-architecture-decision-records.md)
