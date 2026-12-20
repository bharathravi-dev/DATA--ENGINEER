# 12 · Cost Architecture 2: The Levers and the Guardrails ⭐⭐

> Lab: [lab_10_cost_levers_guardrails.py](project/labs/lab_10_cost_levers_guardrails.py) · output: [results](project/results/labs/lab_10_cost_levers_guardrails.txt) · ⚠️ all prices in the lab are illustrative ratios

## 1. Storage tiers and lifecycle rules

```
all hot                                  2,300 / month
lifecycle: hot/cool/archive                912 / month
over-eager: archive after 30 days        1,856 / month
Archiving the 1-6 month band, which is still read, costs 1,504/month vs 736 hot
```

- Colder tiers are cheaper to store and more expensive to read, and many have minimum storage durations.
- **Base lifecycle rules on access logs**, not on age alone. Data that is still read is cheaper hot.
- Lake-specific caveats:
  - Delta and Iceberg need their metadata and recent files readable, so don't archive the `_delta_log`.
  - `VACUUM` old versions before tiering them.
  - Prefer archiving whole old partitions or tables.

## 2. Right-sizing

```
orders-etl           16    22%    30%  -> 7 workers (saves 56%)
bi-warehouse         10    35%    80%  keep; memory-bound: use memory-optimised nodes, not more nodes
ml-feature           32    12%    18%  -> 8 workers (saves 75%)
```

- Size to the **busiest** resource (CPU or memory) at about 70% of peak.
- Match the node type to the bottleneck: memory-bound work needs memory-optimised nodes.
- Prefer **autoscaling** with sensible min and max over fixed sizes.
- Re-check after changes. A job that starts spilling to disk can cost more than the nodes you removed (Ch 11).

## 3. Spot / preemptible vs on-demand

```
interruption chance   5%: spot   2,619 vs on-demand   7,300 (+64% saved), runs over 3 h: 9
interruption chance  50%: spot   4,011 vs on-demand   7,300 (+45% saved), runs over 3 h: 136
```

- Spot saves money even with frequent interruptions, but retries make runs late, which threatens the SLO.
- Standard setup: **on-demand driver, spot workers with fallback to on-demand**, and stages that are checkpointed or idempotent so retries resume (lesson 05).
- Don't use spot for long single-task jobs that can't resume, or for latency-critical streams.

## 4. Serverless vs provisioned

```
break-even at 10.9 busy hours/day (45% utilisation)
```

Serverless charges a premium per busy hour but nothing when idle. Provisioned charges for every hour.
- **Spiky workloads** (BI, ad-hoc, dev, nightly jobs that run 1–2 hours): serverless.
- **Always-on** (24×7 streams, steady heavy SQL): provisioned or reserved capacity.
- Commitments (reserved instances, savings plans, committed-use discounts) cut provisioned cost further when usage is predictable.

## 5. Guardrails: make the expensive mistake impossible

```
orders-etl   ok
ml-explore   BLOCKED: workers 64 > 20; auto-termination 0 min; node type p4d.24xlarge not allowed; missing tags
adhoc-asha   BLOCKED: auto-termination 240 min (must be 1-60); missing tags ['env', 'pipeline', 'team']
```

| Guardrail | Tool examples |
|---|---|
| Cluster policies: max size, allowed node types, auto-termination, required tags, spot | Databricks cluster policies, Kubernetes resource quotas |
| Account-level rules: regions, services, tag enforcement | AWS SCPs and tag policies, Azure Policy, GCP org policies |
| Warehouse limits: credit quotas, auto-suspend, statement timeouts | Snowflake resource monitors, BigQuery custom quotas, Databricks SQL warehouse settings |
| Budgets with forecast alerts | Lesson 11 |
| Exceptions with an expiry | A request process: "GPU cluster for 2 weeks, approved by X" |

Guardrails beat reminders: the cheapest cluster is one that can't be created wrong. Ch 27 puts these policies in code alongside Terraform.

## Interview angle
"Cut the platform's cost by 30%." First measure (lesson 11): find the top 10 cost items and the untagged ones. Then pull levers in order of safety: kill idle and orphaned resources, auto-termination, right-sizing, storage lifecycle based on access, spot for batch workers, serverless for spiky loads, commitments for the steady base. Lock the gains in with policies and forecast alerts.

---

**Next:** [13 · Mini Project: FoodRun NFR Scorecard](13-mini-project-foodrun-nfr-scorecard.md)
