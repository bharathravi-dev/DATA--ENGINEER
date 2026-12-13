# 01: What is Databricks?

> In Chapter 5 you met Spark, the engine that replaced MapReduce. Running Spark yourself is hard work: you need machines, a cluster manager, storage, security, a scheduler and a place to write code. **Databricks** is a company and a cloud platform that does all of that for you, so you only write the Spark (or SQL) code. This lesson explains what Databricks is, what it is not, and how to get a free account to practise on.

## What you'll learn
- What Databricks is, in one plain sentence
- The two halves of the platform: the **control plane** and the **compute plane**
- What "lakehouse" means, in the way Databricks uses it
- Which parts of Databricks are open source and which are not
- The Databricks **Free Edition**: what you get and its limits
- How Databricks compares with doing it yourself, and with other platforms

---

## 1. One sentence

**Databricks is a cloud platform where you store data in cheap object storage (S3, ADLS, GCS) and process it with Spark and SQL, with notebooks, scheduling, security and governance built in.**

An everyday picture: running your own Spark cluster is like cooking every meal from scratch. You buy the stove, the gas, the pots and the groceries, and you wash up afterwards. Databricks is like a fully equipped rented kitchen. You still cook (write the code), but the stove, the gas and the washing up are someone else's job.

The company was started in 2013 by the people who created Apache Spark at UC Berkeley. That's why Spark is at the centre of everything in Databricks.

---

## 2. The two halves: control plane and compute plane

Databricks splits into two parts. You will see these words in every architecture diagram and in interviews.

| Part | What it does | Who runs it | Example |
|---|---|---|---|
| **Control plane** | The web app, notebooks, the job scheduler, the Unity Catalog metastore, user accounts | Databricks, in **their** cloud account | You click "Run" on a notebook |
| **Compute plane** | The machines that actually run Spark and SQL and touch your data | **Classic:** in **your** cloud account. **Serverless:** in Databricks' account | The cluster that reads `orders.json` |

```
            ┌──────────────────────────────── Databricks account ───────────────┐
 you  ───►  │  CONTROL PLANE: web UI · notebooks · jobs · Unity Catalog        │
 (browser)  └───────────────────────────────┬──────────────────────────────────┘
                                            │ "start a cluster, run this code"
                    ┌───────────────────────┴───────────────────────┐
                    ▼                                               ▼
     ┌── YOUR cloud account (classic) ──┐          ┌── Databricks account (serverless) ──┐
     │  driver + worker VMs             │          │  driver + workers, started in        │
     │  read/write your S3/ADLS/GCS     │          │  seconds, you never see the VMs      │
     └──────────────────────────────────┘          └──────────────────────────────────────┘
                    │                                               │
                    └───────────────► your data in object storage ◄─┘
```

Why the split matters:
- **Your data stays in your storage.** Databricks does not copy your tables into its own database. The files live in your bucket. This is a big reason companies trust it.
- **Classic compute** runs virtual machines in your cloud account. You pay the cloud provider for the VMs **and** Databricks for DBUs (see below).
- **Serverless compute** runs in Databricks' account. It starts in seconds and you pay Databricks only. Lesson 03 compares the two.

**DBU** means *Databricks Unit*: a unit of processing power per hour. Bigger machines burn more DBUs per hour. Your bill is roughly "DBUs used × price per DBU", and the price depends on the type of work (jobs are cheaper than interactive notebooks; ⚠️ VERIFY current prices on the Databricks pricing page before quoting numbers).

---

## 3. What "lakehouse" means

You met the word in Chapter 5, lesson 04. Quick reminder:

| | Data warehouse | Data lake | Lakehouse |
|---|---|---|---|
| Storage | Inside the warehouse product | Cheap object storage | Cheap object storage |
| Data types | Tables only | Anything: CSV, JSON, images, logs | Anything |
| Updates, deletes, transactions | Yes | No, just files | **Yes**, through a table format |
| Governance | Strong | Weak ("data swamp") | Strong, through a catalog |

A **lakehouse** = a data lake (cheap files) + a **table format** that adds transactions (Delta Lake, Chapter 7) + a **catalog** that adds permissions and discovery (Unity Catalog, lesson 10).

Databricks calls itself "the Data Intelligence Platform" in its marketing. The idea underneath is still the lakehouse.

---

## 4. Open source vs Databricks-only

This matters for your career: skills on open-source parts move with you to any company.

| Piece | Open source? | Notes |
|---|---|---|
| Apache Spark | ✅ Yes | Databricks adds the **Photon** engine (C++) on top, which is not open source |
| Delta Lake | ✅ Yes | Chapter 7. Some newer features land on Databricks first |
| MLflow | ✅ Yes | Tracking machine-learning experiments |
| Unity Catalog | ✅ An open-source version exists | The Databricks version has more features (⚠️ VERIFY the gap if it matters to you) |
| Spark Declarative Pipelines | ✅ In Apache Spark 4.1 | Lesson 15. **Expectations** (data-quality rules) are Databricks-only |
| Auto Loader (`cloudFiles`) | ❌ No | Lesson 08. You can copy the idea with plain Spark Structured Streaming |
| Notebooks UI, Jobs, SQL warehouses, AI/BI dashboards | ❌ No | The platform itself |

(Checked against docs.databricks.com on 2026-12-13.)

In this chapter, the local project (`project/local/`) uses only open-source Spark, so you can run it on your laptop. The Databricks files (`project/databricks/`) use the Databricks-only features.

---

## 5. Databricks Free Edition

You need somewhere to practise. **Community Edition**, the old free tier, was retired on **1 January 2026**. Its replacement is **Databricks Free Edition**.

What Free Edition gives you, according to the docs (checked 2026-12-13):

| ✅ You get | ❌ Limits |
|---|---|
| A real workspace with notebooks, SQL editor, Jobs, Lakeflow pipelines, dashboards | **Serverless compute only.** You can't create your own clusters or choose machine sizes, and there are no GPUs |
| Unity Catalog with catalogs, schemas, tables, volumes | A **daily fair-use quota**. Go over it and compute stops for the rest of the day |
| Python and SQL | No Scala or R |
| | Internet access from your code only to a list of trusted sites |
| | Small limits on running jobs and pipelines at once (about 5 job tasks and 1 pipeline per type; ⚠️ VERIFY) |
| | No SSO or SCIM (company login features) |

Source: [Databricks Free Edition](https://docs.databricks.com/aws/en/getting-started/free-edition).

What this means for you:
- You **can** do almost everything in this chapter on Free Edition: notebooks, volumes, Auto Loader, COPY INTO, Unity Catalog grants, Jobs, Lakeflow pipelines, bundles, dashboards.
- You **can't** practise cluster sizing, spot instances, cluster policies or instance pools (lesson 03), or connect your own S3 bucket with an IAM role (lesson 13). Learn those from the lessons and the docs; they come up in interviews.
- Free Edition is for learning. Don't put real company or customer data in it.

### Try it
1. Search for "Databricks Free Edition" and sign up with a personal email.
2. When the workspace opens, find these items in the left sidebar: **Workspace**, **Catalog**, **Jobs & Pipelines**, **SQL Editor**. (Menu names change from time to time; ⚠️ VERIFY against your screen.)
3. Don't create anything yet. Lesson 02 walks through the workspace.

---

## 6. Databricks compared with the alternatives

| Option | What it is | When teams pick it |
|---|---|---|
| **Run Spark yourself** (on VMs or Kubernetes) | Full control, no platform fee | Big teams with strong platform engineers who want to avoid platform fees |
| **AWS EMR / Google Dataproc / Azure HDInsight** | The cloud provider runs a Spark cluster for you | Already all-in on one cloud and want it simple |
| **Databricks** | Spark + Delta + catalog + notebooks + jobs on any of the 3 big clouds | Want one platform for engineering, SQL analytics and ML |
| **Snowflake** | A cloud data warehouse, SQL first | Mostly SQL analytics; Chapter 17 covers it |
| **Microsoft Fabric / Azure Synapse** | Microsoft's analytics platforms | Microsoft-heavy companies |

Interview tip: don't say "Databricks is better than Snowflake". Say what each is good at, and that many companies use both.

---

## Summary

- Databricks = managed Spark + storage in your bucket + notebooks + jobs + governance.
- **Control plane** (Databricks runs it) vs **compute plane** (classic in your account, serverless in theirs).
- **Lakehouse** = cheap files + a table format (Delta) + a catalog (Unity Catalog).
- Spark, Delta and MLflow are open source; Auto Loader, Photon and the platform UI are not.
- Practise on **Free Edition**: serverless only, Python and SQL only, with a daily quota.

**Next:** [02: The workspace and notebooks](02-workspace-and-notebooks.md)
