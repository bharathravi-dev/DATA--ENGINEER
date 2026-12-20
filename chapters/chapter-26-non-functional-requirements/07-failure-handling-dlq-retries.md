# 07 · Failure Handling: Retries, Poison Messages and Dead-Letter Queues ⭐

> Lab: [lab_06_dlq_retries.py](project/labs/lab_06_dlq_retries.py) · output: [results](project/results/labs/lab_06_dlq_retries.txt)

## 1. Two kinds of failure

| Kind | Example | Will retrying help? | Do |
|---|---|---|---|
| **Transient** | API 503, throttling (429), network timeout, lock conflict | Yes, usually | Retry with backoff |
| **Permanent / poison** | Malformed JSON, schema violation, a value that crashes the parser | Never | Send to a dead-letter queue (DLQ) and move on |

The bug pattern is treating them the same. Lab 06 processes 10,000 messages with 3% transient failures and 0.5% poison messages:

```
v1: crash on any error        -> stopped at offset 2 after 2 messages
v2: retry every error forever -> blocked at offset 237: a poison message never succeeds
v3: classify, back off, DLQ   -> processed 9,947, retries 626, DLQ 53 {'exhausted': 1, 'poison': 52}
```

v2 is the dangerous one. Nothing crashes, but one partition stops while consumer lag grows. The freshness SLO burns (lesson 04) without any error in the logs.

## 2. Retries done right

- **Exponential backoff:** wait base × 2^attempt, so a struggling service gets room to recover.
- **Jitter:** randomise the wait (full jitter: uniform between 0 and the backoff). Otherwise all clients retry at the same instant and knock the service over again.
- **Cap and limit:** a maximum wait (10 s) and a maximum number of attempts (5). After that, the message goes to the DLQ as "exhausted".
- **Retry budgets:** at a system level, retries should be a small fraction of traffic. Watch the retry rate.
- Respect `Retry-After` headers from APIs (Ch 25 lab 11).

## 3. Dead-letter queues

A DLQ is a topic or table where failed messages go **with context**:

```json
{"msg": {"offset": 2, "order_id": 2, "amount": 850.23, "city": "Pune"}, "error": "enrichment API 503",
 "kind": "exhausted", "tries": 5}
```

Rules that make a DLQ useful instead of a graveyard:
1. **Accounting:** processed + dead-lettered = input. The lab asserts it.
2. **An owner and an alert** on DLQ growth (it is an SLI).
3. **Replay tooling:** after the fix, replay the DLQ through the same code path. The lab replays 53 of 53.
4. **Idempotent sink** so a replay can't double-count (lesson 05).
5. **Retention** long enough to fix and replay, and PII handling, because DLQs often contain raw payloads.

Where this lives in tools:
- Kafka Connect: `errors.tolerance=all` with `errors.deadletterqueue.topic.name` (Ch 13 lesson 09).
- Spark and Delta pipelines: quarantine tables (Ch 20 lesson 04).
- Bad-records paths for files (Ch 9).
- Cloud queues (SQS, Service Bus, Pub/Sub) have built-in dead-letter settings.

## 4. Other failure patterns to know

- **Circuit breaker:** after repeated failures, stop calling a dependency for a while and fail fast, instead of retrying everything.
- **Bulkhead:** isolate resources so one bad source can't starve the others, for example a separate consumer group or cluster for the noisy source.
- **Timeouts everywhere:** a call without a timeout is a potential hang.
- **Idempotency keys** on writes to external APIs, so a retried POST isn't charged twice.

## Interview angle
"A malformed message keeps crashing your stream." Classify errors as transient or poison. Retry transient ones with exponential backoff, jitter and a cap. Dead-letter poison and exhausted messages with context, alert on DLQ growth, and replay after the fix into an idempotent sink. Mention that infinite retries silently block a partition.

---

**Next:** [08 · Identity, Least Privilege and Audit](08-identity-and-least-privilege.md)
