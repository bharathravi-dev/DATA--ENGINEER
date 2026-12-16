# More Designs 05: Logging and Observability Platform

> "120 services write logs, metrics and traces. Engineers can't find anything and the search bill doubles every year. Design the platform." This is a data platform where the data is about your systems: huge volume, mostly never read, and urgently needed during incidents.

**Lab:** [../project/labs/more_05_logging_platform.py](../project/labs/more_05_logging_platform.py) · output [../project/results/more/more_05_logging_platform.txt](../project/results/more/more_05_logging_platform.txt)

---

## 1. Clarify
- Signals: logs, metrics, traces (OpenTelemetry). Volume: 48,000 log lines/s average, ×3 at peak.
- Queries: incident search over the last hours (seconds), weekly analysis (minutes OK), audits over a year (hours OK).
- Retention: 7 days searchable, 30 days queryable, 1 year for security/audit.
- Compliance: no PII or secrets in logs; access logging.

## 2. Estimate (lab)
```
avg JSON line 180 B; gzip ratio 6.2x; Parquet+zstd ratio 10.2x
raw: 745 GB/day; DEBUG is 60% of lines
sample DEBUG at 10%: 343 GB/day
hot: 7 days searchable                     $      937
warm: days 8-30 Parquet, query on demand   $       18
cold: 1 year Parquet, archive tier         $       52
total                                      $    1,006   vs keeping 1 year of raw logs hot: $106,102
```
Prices are illustrative assumptions; the shape is what matters: **search clusters are ~10× the price of object storage per GB**, and columnar compression gives another 10×. Tiering plus sampling cuts cost by two orders of magnitude.

## 3. Design
```
services (OpenTelemetry SDK) ─► collectors/agents (batch, redact, sample, add metadata)
        ─► Kafka (buffer, replay, fan-out)
              ├─► hot: search engine (OpenSearch/Elasticsearch/Loki) 7 days
              ├─► metrics: Prometheus-compatible TSDB (aggregated, long retention)
              ├─► traces: trace store with tail-based sampling (keep errors and slow traces)
              └─► lake: Parquet/Iceberg by service/day ─► warm 30 days (Trino/Athena/DuckDB) ─► cold archive 1 year
```

## 4. Deep dives
- **Reduce at the source:** drop DEBUG in production or sample it; structured JSON with a fixed schema; metrics instead of logs for counts; keep 100% of errors.
- **Schema:** standard fields (`ts, service, level, trace_id, span_id, env, region, msg`) so queries work across services; free-form attributes in a map column.
- **Cardinality:** labels like `user_id` explode metric series; keep high-cardinality ids in logs/traces, not metric labels.
- **Redaction** in the collector (design 06, Ch 36 lesson 07): emails, phone numbers, tokens. Logs are a top source of PII leaks.
- **Backpressure:** Kafka absorbs bursts during incidents (when logs spike exactly when you need them).

## 5. Failure, security, monitoring
- The logging pipeline must not take services down: non-blocking agents with local buffers and drop policies.
- Access control by team and environment; audit who searched what.
- Monitor the monitor: ingestion lag, dropped events, index health, cost per service (chargeback creates incentives).

## 6. Pivots
- *"Security wants all logs for 7 years."* Cold, immutable object storage (object lock), compressed Parquet, query on demand; no search cluster.
- *"Correlate logs with business events (orders failing)."* Shared `trace_id`/`order_id` fields and the lake copy joined with order tables.
- *"Cut the bill by 50% next quarter."* Find the top services by volume, sample/drop DEBUG, shorten hot retention, move dashboards to metrics.

## Check yourself
1. Why are tiers cheaper by orders of magnitude?
2. Why keep high-cardinality ids out of metric labels?
3. What happens to logging volume during an incident, and how does the design cope?
