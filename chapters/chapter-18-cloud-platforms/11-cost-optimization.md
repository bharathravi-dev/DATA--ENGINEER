# 11: Cost Optimization

> Cloud bills grow quietly: an interactive cluster left running, raw data in hot storage forever, a NAT gateway carrying terabytes. The levers are the same on every cloud; this lesson puts numbers on them.

## What you'll learn
- Spot/preemptible capacity and how to use it safely
- Autoscaling, auto-termination, serverless, reservations
- Storage tiers and lifecycle, and their traps
- Network costs and FinOps habits

**Lab:** [project/labs/lab_11_cost_optimization.py](project/labs/lab_11_cost_optimization.py) · output [results/labs/lab_11_cost_optimization.txt](project/results/labs/lab_11_cost_optimization.txt)

⚠️ VERIFY: all prices in the lab are illustrative assumptions.

---

## 1. Compute
```
== nightly ETL: 20 workers x 3 h ==
    all on-demand                                              USD    1,440/month  ( 100%)
    driver + 2 workers on-demand, 18 workers spot              USD      873/month  (  61%)
    spot + right-sized to 12 workers (job was I/O bound)       USD      622/month  (  43%)
== interactive cluster used by analysts 09:00-18:00 on workdays ==
    8 nodes, never terminated                                          USD    4,608/month
    8 nodes, auto-terminate after 30 min idle (workday hours only)     USD    1,267/month
    autoscale 2-8 nodes + auto-terminate                               USD      634/month
```
- **Spot** (AWS Spot, Azure Spot VMs, GCP Spot/preemptible): 60–90% cheaper, can be reclaimed (AWS: 2-minute notice; Azure/GCP: ~30 s). Use for stateless Spark workers; keep the driver on-demand; allow fallback to on-demand; diversify instance types; not for latency-critical streaming. The platform fee (Databricks DBUs, EMR fee) is not discounted, so savings are smaller than the VM discount.
- **Right-size** from metrics: CPU idle and no spill → fewer/smaller nodes; spill to disk → more memory (Chapter 11).
- **Autoscaling** for variable load; **auto-termination** for every interactive cluster; **job clusters** instead of all-purpose clusters for scheduled work.
- **Serverless** (Glue, EMR Serverless, Databricks serverless, BigQuery, Athena) for spiky or small workloads: no idle cost.
- **Commitments** (Savings Plans/Reserved Instances, Azure reservations, GCP committed use, Databricks commit) for the steady baseline only.

## 2. Storage
```
everything in hot storage                                   USD    4,600/month
lifecycle: 30 d hot -> IA, 90 d -> archive-instant, 1 y -> deep USD      559/month
```
Traps: minimum storage durations (early deletion fees), retrieval fees, per-object transition fees (millions of tiny files: compact first), archive restores that take hours, and versioning that silently keeps every old version. Delete what you don't need: temp data, failed-run outputs, old checkpoints, `VACUUM` old Delta files.

## 3. Network
- Data transfer **into** the cloud is free; **out** to the internet and **between regions** costs per GB; between AZs often too.
- NAT gateways charge per GB processed: route S3/GCS traffic through gateway endpoints / Private Google Access.
- Keep compute in the same region as its data; replicate deliberately, not by accident.

## 4. FinOps habits
- **Tag/label everything** (team, project, environment, cost-center) and enforce with policy; Databricks cluster tags flow to the cloud bill.
- **Budgets and alerts** per account/subscription/project; anomaly detection (AWS Cost Anomaly Detection, Azure Cost Management alerts).
- **Showback**: a monthly cost review per team, top 10 resources, cost per pipeline run or per TB processed (unit economics).
- Make the cheap path the default: cluster policies (max size, auto-termination required, Spot workers), storage lifecycle in the bucket template, query limits (BigQuery `maximum_bytes_billed`, Athena workgroup limits).

## 5. Interview answer
> "I attack compute first: job clusters with Spot workers and an on-demand driver, right-sizing from Spark metrics, autoscaling and auto-termination, serverless for spiky work, and commitments only for the steady baseline. For storage, lifecycle tiers for raw data, compaction before tiering, and cleanup of temp data and old versions. For network, same-region compute and gateway endpoints instead of NAT. And FinOps basics: tags, budgets, anomaly alerts and a monthly per-team review."

---

**Next:** [12: Mini Project: FoodRun Landing-to-Curated on AWS, with an Azure Copy](12-mini-project-foodrun-landing.md)
