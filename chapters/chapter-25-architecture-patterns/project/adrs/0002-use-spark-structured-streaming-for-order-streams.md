# ADR 0002: Use Spark Structured Streaming for order and rider streams

- Status: Accepted
- Date: 2026-12-15
- Deciders: data platform team

## Context
City operations needs a live dashboard that is less than one minute old. The fraud team wants a rule that flags
suspicious orders within five seconds. The team knows Spark well and has never run Flink. Streams land in Delta
tables (ADR 0001). The scored comparison is in `decisions/stream_engine.yaml` (Spark 4.00, Flink 3.41,
Kafka Streams 3.06; robust).

## Options considered
- **Spark Structured Streaming**: micro-batch, seconds of latency, same API and cluster as our batch jobs, first-class Delta sink.
- **Apache Flink**: true record-at-a-time with millisecond latency and rich state; a new engine to learn and operate.
- **Kafka Streams**: a library inside services, good for per-event logic; no natural lakehouse sink.

## Decision
We will use **Spark Structured Streaming** for the ops dashboard and all stream-to-lakehouse pipelines, because
it meets the one-minute target with the skills and platform we already have.

## Consequences
### Positive
- One engine, one deployment path and one set of tests for batch and streaming (a kappa-style lakehouse, lesson 01).

### Negative
- The five-second fraud rule is at the edge of what micro-batches give reliably. If p99 latency in production
  exceeds five seconds, the fraud rule moves to a dedicated record-at-a-time service (new ADR).
- Always-on streaming clusters cost more than scheduled jobs; tracked in the FinOps review (Chapter 26).
