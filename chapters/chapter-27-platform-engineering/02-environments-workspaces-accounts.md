# 02 · Environment Layout: dev / test / prod, Workspaces and Cloud Accounts ⭐⭐

> Lab: [lab_02_environments.py](project/labs/lab_02_environments.py) · output: [results](project/results/labs/lab_02_environments.txt)

## 1. Why separate environments

| Environment | Data | Who can write | Purpose |
|---|---|---|---|
| **dev** | Synthetic | Engineers | Write and break code |
| **test** (or staging) | Masked sample of prod | CI only | Prove a release works on realistic data |
| **prod** | Real | Deploy pipeline only (no humans) | Serve consumers |

The boundary has to be **hard**: a separate cloud account / subscription / project per environment, a separate workspace, and a separate catalog. A dev identity simply has no grant in prod. Folder naming conventions are not a boundary.

## 2. Common layouts

| Layout | Fits |
|---|---|
| One account per environment (dev, test, prod) | Most companies, up to a few dozen teams |
| One account per environment **per domain** (orders-prod, riders-prod) | Data mesh, strict cost and blast-radius separation |
| Shared "platform" account (CI runners, catalog, logging) + workload accounts | Almost always, alongside one of the above |

On Databricks this maps to one workspace per environment sharing one Unity Catalog metastore, with catalogs `dev`, `test`, `prod` bound to their workspaces. On Azure, one subscription per environment under a management group. On AWS, accounts under AWS Organizations with service control policies. ⚠️ VERIFY current product names and limits in each cloud's landing-zone guide.

## 3. One config, layered per environment

The lab renders the same product config for three environments from `defaults + env overrides`:

```
key                     dev                         test                         prod
cluster.workers         1                           2                            8
data.mode               synthetic                   masked_sample                real
lake.catalog            dev                         test                         prod
source.secret_ref       kv://dev/orders-db-password kv://test/orders-db-password kv://prod/orders-db-password
```

Only these keys differ; everything else is identical **by construction**. The code never contains `if env == "prod"`.

## 4. Promotion checks

Before test → prod, automated checks block:

```
BLOCK prod source.secret_ref contains a secret value (use a secret reference)
BLOCK prod lake.catalog points at a non-prod resource: dev
BLOCK schedule differs between test and prod: prod would run untested config
```

The same build artifact moves from test to prod. Only configuration changes, and configuration is checked.

## 5. Data in non-prod

- dev: synthetic data from a generator. Engineers never need prod PII to write code.
- test: a 5% sample with PII hashed (the lab keeps the event-type mix within 1–2 points of prod).
- Use different masking keys per environment so test hashes can't be joined back to prod.
- Never copy prod to dev "just this once". If you must debug with prod data, do it in prod, read-only, audited.

## Interview angle
"How do you set up environments for a data platform?" Separate accounts/workspaces/catalogs per environment, one config with per-environment overrides, CI-only deploys to prod, promotion checks, synthetic and masked data in lower environments.

---

**Next:** [03 · Infrastructure as Code at Scale: Modules and Policy as Code](03-iac-at-scale-policy-as-code.md)
