# 03: Clusters and compute ⭐

> Your code has to run on real machines somewhere. In Databricks those machines are called **compute**. Picking the right kind, size and settings is the single biggest lever on **cost**, and a big part of an architect's job. This lesson explains every choice from zero.

## What you'll learn
- What a **cluster** is: a driver plus workers
- **All-purpose** vs **job** compute vs **serverless**
- **Autoscaling**, **auto-termination**, **spot** machines
- **Databricks Runtime** (DBR), **LTS** versions and **Photon**
- **Access modes**: Standard and Dedicated
- **Policies** and **pools**: how a platform team keeps costs under control
- A decision table you can reuse

---

## 1. A cluster = one driver + some workers

Think of a restaurant kitchen at dinner time.

- The **head chef** reads the orders, splits the work and puts the plates together. That's the **driver**.
- The **line cooks** each do a part of the work in parallel. Those are the **workers** (also called executors).

```
                ┌────────────────────┐
  your code ──► │ DRIVER             │  plans the work, collects results
                └─────────┬──────────┘
          ┌───────────────┼───────────────┐
          ▼               ▼               ▼
   ┌────────────┐  ┌────────────┐  ┌────────────┐
   │ WORKER 1   │  │ WORKER 2   │  │ WORKER 3   │   each processes a slice
   └────────────┘  └────────────┘  └────────────┘   of the data in parallel
```

A **cluster** is a group of cloud virtual machines (one driver, zero or more workers) with Spark already installed. You met the same driver/executor idea with Hadoop and YARN in Chapter 5; Chapter 8 goes deep into how Spark splits work into stages and tasks.

A **single node** cluster has only a driver, which does all the work. It's fine for learning and small data.

---

## 2. Three ways to get compute

| Type | Who starts and stops it | Typical use | Cost feel |
|---|---|---|---|
| **All-purpose (interactive) cluster** | You, by hand. It runs until you stop it or it times out | Notebooks, exploring, developing | Most expensive per hour; easy to leave running by mistake |
| **Job compute** | Created when a job starts, deleted when the job ends | Scheduled production pipelines (lesson 14) | Cheaper rate per DBU than all-purpose (⚠️ VERIFY current prices) |
| **Serverless compute** | Databricks. Starts in seconds, you never see the machines | Notebooks, jobs, pipelines, SQL warehouses | Pay only while it runs; no idle cluster to forget |

The architect's rule of thumb: **people use all-purpose or serverless; production jobs use job compute or serverless, never someone's all-purpose cluster.** A job running on a shared interactive cluster fails when someone restarts the cluster, and it bills at the higher rate.

On **Free Edition** you only get serverless. You won't see the cluster creation page at all. Everything below is still worth knowing, because every paid workspace at work has it.

(Checked on docs.databricks.com, Free Edition page, 2026-12-13.)

---

## 3. Sizing: autoscaling and auto-termination

**Autoscaling** means you give a minimum and maximum number of workers, and Databricks adds or removes workers depending on how busy the cluster is.

```
min_workers = 2, max_workers = 8
quiet morning  ─►  2 workers
big join runs  ─►  8 workers
join finished  ─►  back down to 2 after a while
```

**Auto-termination** stops an all-purpose cluster after N minutes with nothing running. Set it on every interactive cluster (30–60 minutes is common). A forgotten cluster running over a weekend is the classic surprise bill.

| Setting | Good default for learning/dev | Why |
|---|---|---|
| Autoscaling | On, small range (1–4) | Pay for big only when needed |
| Auto-termination | 30 minutes | Don't pay for idle |
| Single node | Yes, for small data | One machine is cheapest |

Autoscaling is not free magic: adding a worker takes minutes on classic compute, so very spiky short jobs may not benefit. Streaming jobs have their own autoscaling rules (⚠️ VERIFY "enhanced autoscaling" in Lakeflow pipelines, lesson 15).

---

## 4. Spot machines

Cloud providers sell their unused machines cheaply as **spot** (AWS, Azure) or **preemptible/spot** (GCP) instances. The catch: the cloud can take them back with little warning.

| | On-demand | Spot |
|---|---|---|
| Price | Full price | Often a big discount (varies a lot) |
| Can be taken away | No | Yes |
| Good for | The driver; jobs with tight deadlines | Workers of jobs that can retry |

A common safe setup is **driver on-demand, workers on spot, with fallback to on-demand** if no spot machines are available. If Spark loses a worker it re-runs those tasks on the others; if it loses the driver, the whole job fails. That's why the driver stays on-demand.

---

## 5. Databricks Runtime, LTS and Photon

**Databricks Runtime (DBR)** is the software image on the machines: a specific Spark version plus Delta, Python, libraries and Databricks extras. You pick it when you create a cluster, for example "16.4 LTS" (⚠️ VERIFY the current LTS number).

- **LTS** = Long Term Support. It gets security fixes for years. Use LTS for production jobs so they don't change under you.
- **ML runtime** adds machine-learning libraries.
- On serverless you don't pick a DBR; Databricks keeps it updated for you (there is an "environment version" setting instead, ⚠️ VERIFY).

**Photon** is Databricks' own query engine, written in C++, that runs Spark SQL and DataFrame work faster. Your code doesn't change; you just tick a box (on SQL warehouses and serverless it's always on). Photon makes the DBU rate higher, so it pays off on heavy SQL-style work (joins, aggregations, writes), less on Python UDFs, which it can't speed up.

---

## 6. Access modes: who can share a cluster

Unity Catalog (lesson 10) must know **which user** is running each query, to apply permissions. The **access mode** says how a cluster isolates users.

| Access mode | Old name | Who can use it | Notes |
|---|---|---|---|
| **Standard** | Shared | Many users at once, each isolated | Recommended for most work; required for Lakeflow pipelines with Unity Catalog |
| **Dedicated** | Single user | One user (or one group) | Needed for some things Standard doesn't support, e.g. certain low-level RDD/ML features |
| Auto | — | Databricks picks | The default when you create compute |

The older modes **No isolation shared** and **credential passthrough** are legacy. If you see them in an old workspace, they're a migration task, not something to copy.

(Checked on docs.databricks.com "Compute configuration reference", 2026-12-13.)

---

## 7. Policies and pools: controls for the platform team

When 200 people can create clusters, someone must stop a 100-node GPU cluster from running all weekend.

**Cluster policies** are rules that limit what users may choose. A policy is a JSON document, for example:

```json
{
  "autotermination_minutes": { "type": "range", "maxValue": 60, "defaultValue": 30 },
  "num_workers":             { "type": "range", "maxValue": 8 },
  "node_type_id":            { "type": "allowlist", "values": ["m6i.xlarge", "m6i.2xlarge"] },
  "custom_tags.team":        { "type": "fixed", "value": "foodrun-data" }
}
```

(Policy JSON shape from memory, ⚠️ VERIFY the attribute names against the policy docs.)

Notice `custom_tags.team`: **tags** flow through to the cloud bill and to `system.billing.usage`, so finance can see which team spent what. That idea, called **chargeback**, comes back in Chapter 27.

**Pools** keep a few idle machines warm so clusters start faster. You pay the cloud for the idle machines but not DBUs (⚠️ VERIFY). Serverless compute has largely replaced pools for fast start-up.

---

## 8. Decision table

| Situation | Choose |
|---|---|
| Learning on Free Edition | Serverless (the only option) |
| Analyst running SQL and dashboards | **SQL warehouse**, serverless if available (lesson 16) |
| Engineer developing a notebook | Serverless notebook, or a small all-purpose cluster with auto-termination |
| Nightly batch job | Job compute (LTS runtime, spot workers with fallback) or serverless jobs |
| Streaming job running 24/7 | Job compute sized for steady load; check if serverless suits it (⚠️ VERIFY) |
| Needs a special library, GPU, or init script | Classic compute (serverless limits customisation) |
| Strict network rules (no internet, private links) | Classic compute in your own VPC/VNet, or serverless with network policies (⚠️ VERIFY) |

### Try it (Free Edition)
1. Open **Compute**. Notice what you **can't** change. On Free Edition most options are hidden because everything is serverless.
2. Run a notebook cell, then check the attached compute shown at the top right of the notebook.
3. Run `spark.conf.get("spark.sql.shuffle.partitions")` and write down the value. Compare it with `4`, the value set in this chapter's `local/common.py`.
4. **On paper:** design compute for the FoodRun nightly job: three files of ~500 KB a day. Which type? How many workers? Spot or on-demand? (Answer in [19-solutions.md](19-solutions.md), group B.)

---

## Summary

- Cluster = **driver** (plans) + **workers** (do the work in parallel).
- **All-purpose** for people, **job compute** for scheduled pipelines, **serverless** for both with no machines to manage.
- Always set **auto-termination**; use **autoscaling** with a sensible range.
- **Spot workers + on-demand driver** = cheaper and still safe.
- **LTS** runtimes for production; **Photon** speeds up SQL-style work at a higher DBU rate.
- **Standard** access mode is the recommended default; old modes are legacy.
- **Policies** + **tags** let a platform team control and track cost.

**Next:** [04: DBFS, dbutils and volumes](04-dbfs-dbutils-and-volumes.md)
