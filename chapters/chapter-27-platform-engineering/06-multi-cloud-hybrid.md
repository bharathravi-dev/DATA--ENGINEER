# 06 · Multi-cloud and Hybrid: When It's Worth It ⭐⭐

> Lab: [lab_06_multicloud_tradeoffs.py](project/labs/lab_06_multicloud_tradeoffs.py) · output: [results](project/results/labs/lab_06_multicloud_tradeoffs.txt)

"We should be multi-cloud to avoid lock-in" is one of the most expensive sentences in architecture. This lesson gives you numbers and a rule to answer it.

## 1. Terms
- **Multi-cloud:** workloads on two or more public clouds.
- **Hybrid:** public cloud plus on-premises (or a private cloud), connected.
- **Portable:** the same workload *could* move. Not the same as running everywhere.

## 2. Data gravity: egress dominates

Moving data between clouds costs egress per GB (illustrative $0.09/GB in the lab; ⚠️ VERIFY current prices):

```
pattern                                               GB moved/month  egress/month
dashboards scan 200 GB of Gold, 30x a day                    180,000        16,200
ML training reads 5 TB of features weekly                     20,000         1,800
replicate Gold once (300 GB) + daily delta (10 GB)               600            54
replicate whole lake (30 TB) + daily delta (1 TB)             60,000         5,400
```

Querying across clouds repeatedly costs far more than replicating the small, hot subset once. **Compute goes to the data.** Zero-copy sharing (Delta Sharing, Snowflake sharing, Iceberg REST catalogs) avoids copying files, but cross-cloud reads still pay egress.

## 3. The hidden cost: two of everything

```
item                                          1 cloud  2 clouds
platform engineers to keep 2 stacks equal           3       6.0
IaC modules per cloud                               1       2.0
security baselines + audits                         1       2.0
on-call rotations                                   1       2.0
```

And staying portable usually means the lowest common denominator: you skip each cloud's best managed services, which is where the productivity was.

## 4. The decision rule

| Reason | Verdict |
|---|---|
| Regulation or a customer contract requires it (data residency, sovereign cloud) | Yes |
| An acquisition brought a second cloud | Yes (and plan whether to consolidate) |
| One service is far better elsewhere (an AI service, a specific warehouse) | For that workload only |
| On-prem data must stay on-prem (latency, law, sunk cost) | Yes, hybrid |
| "Avoid lock-in" in general | No |
| Negotiating leverage | Rarely worth a second platform |

**Default:** one primary cloud; open table formats (Delta, Iceberg) and IaC as the exit plan; a second cloud only for a named reason, scoped to the workloads that need it, recorded in an ADR (Ch 25 lesson 08).

## 5. Making hybrid and multi-cloud work when you must
- One identity provider (Entra ID, Okta) federated into every cloud.
- One catalog view across estates, or at least one discovery catalog.
- Private connectivity (Direct Connect, ExpressRoute, Interconnect) sized from measured volumes.
- Replicate curated subsets on a schedule; don't query across the link interactively.
- Tag cross-cloud egress so it shows up in showback (Ch 26 lesson 11).

## Interview angle
"Should we go multi-cloud?" Ask for the reason. Residency, acquisitions and a uniquely better service are good reasons; generic lock-in fear isn't. Quantify egress and the doubled platform cost, keep compute next to data, use open formats as the exit plan.

---

**Next:** [07 · Migrations: Strangler Pattern, Parallel Runs and Reconciliation](07-migrations-strangler-parallel-run.md)
