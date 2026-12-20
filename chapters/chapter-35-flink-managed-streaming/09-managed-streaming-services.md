# 09: Managed Streaming Services

> Running Kafka and Flink yourself is real work: brokers, ZooKeeper-free KRaft quorums, upgrades, checkpoints, autoscaling. Most companies buy at least one of them as a service. Know what each provider offers, how it bills, and what it limits.

---

## 1. Managed Flink
| Service | Model | Notes (December 2026) |
|---|---|---|
| **Amazon Managed Service for Apache Flink** | Application = your jar/zip; billed per **KPU-hour** (1 vCPU + 4 GB) plus 1 orchestration KPU per app | Flink 2.2 runtime since March 2026 (Java 17, Python 3.12). Not supported on 2.2: materialized tables, ForSt, Java 21. Snapshots = savepoints; autoscaling. `real_cloud/aws_msf/` |
| **Confluent Cloud for Apache Flink** | Serverless **Flink SQL** (plus Table API) on Kafka topics; billed per **CFU-minute** used, capped by a compute pool's MAX_CFU | Every topic is already a table; schemas from Schema Registry; `$rowtime`; autopilot scaling. `real_cloud/confluent_cloud.sql` |
| **Ververica Cloud / Platform** | From Flink's original creators; managed or self-hosted | VERA engine, Flink CDC tooling |
| **Alibaba Cloud Realtime Compute for Flink** | Largest Flink user; managed | Common in APAC |
| Google Cloud | Managed Service for Apache Kafka + Dataflow (Beam) | No first-party managed Flink; run Flink on GKE with the operator |
| Azure | HDInsight on AKS (Flink) was retired; use Confluent on Azure, the Flink operator on AKS, or Fabric Eventstreams | Ch 34 |
| Self-managed | **Flink Kubernetes Operator** on EKS/GKE/AKS | Full control; `real_cloud/k8s/` |

## 2. Managed Kafka and Kafka-compatible logs
| Service | Notes |
|---|---|
| **Amazon MSK** (provisioned, serverless, Express brokers) | IAM auth, tiered storage; MSK Connect for connectors |
| **Confluent Cloud** | Kafka + Schema Registry + connectors + Flink + **Tableflow** (topics materialised as Iceberg/Delta tables) |
| **Google Managed Service for Apache Kafka** | GCP-native Kafka (Ch 33) |
| **Azure Event Hubs** | Kafka protocol on Event Hubs (Ch 34) |
| **Redpanda** | Kafka API in C++, no JVM; BYOC and serverless |
| **WarpStream** (Confluent), **AutoMQ**, Bufstream | Kafka API on object storage: brokers are stateless, cheaper cross-AZ, higher latency (hundreds of ms) |
| Kinesis Data Streams, Pub/Sub | Not Kafka; native cloud logs (Ch 18, Ch 33) |

## 3. Cost thinking
- Streaming jobs run 24×7: a 4-KPU MSF app ≈ 5 KPU × 730 h a month. Price it, then compare with a micro-batch every 5 minutes on serverless Spark or SQL. Many "real-time" requirements are really "every 5 minutes".
- Kafka cost is often dominated by **cross-AZ replication traffic** and retention; diskless Kafka (WarpStream-style) and tiered storage attack that.
- Exactly-once with short checkpoint intervals costs throughput; choose the interval from the latency the business needs.

## 4. Choosing between managed and self-run
| Managed when | Self-run (operator on Kubernetes) when |
|---|---|
| Small platform team | Strong platform team already running Kubernetes |
| Standard connectors and SQL | Custom connectors, special state backends (ForSt), latest Flink features |
| Predictable workloads | Very large steady workloads where reserved compute is much cheaper |
| Compliance satisfied by the provider | Strict data residency or air-gapped |

## Check yourself
1. What is a KPU and a CFU, and how does each bill?
2. A team wants Flink 2.2 materialized tables on AWS. What's the problem and what are the options?
3. Why might a Kafka bill be mostly network, and what reduces it?

---

**Next:** [10: Choosing a Stream Processor (and Flink for AI)](10-choosing-a-stream-processor.md)
