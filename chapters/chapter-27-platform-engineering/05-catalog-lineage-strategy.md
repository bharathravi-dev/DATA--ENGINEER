# 05 · Metadata, Catalog and Lineage Strategy ⭐⭐

> Lab: [lab_05_catalog_lineage_strategy.py](project/labs/lab_05_catalog_lineage_strategy.py) · output: [results](project/results/labs/lab_05_catalog_lineage_strategy.txt)

Ch 20 built a catalog entry and emitted OpenLineage events for one pipeline. The platform question is different: how do 40, then 4,000, tables stay findable, owned and safe to change?

## 1. Pick the catalog by where the data lives

| Catalog | Fits | Notes |
|---|---|---|
| **Unity Catalog** (Databricks; open-source version exists) | Lakehouse on Databricks | Governance (grants, row filters, masks) and lineage in one place |
| **Microsoft Purview** | Azure / Fabric estates, many source types | Scans sources, classifies, business glossary |
| **AWS Glue Data Catalog + Lake Formation**, **Google Dataplex** | Single-cloud estates | Native permissions for the cloud's engines |
| **DataHub, OpenMetadata, Amundsen** | Many tools and clouds, open source | You run it; strong lineage and search |

Most companies end with two layers: a **technical catalog** that enforces access (Unity, Glue, Lake Formation) and a **discovery catalog** for people (often the same product, sometimes DataHub or Purview on top). ⚠️ VERIFY features against current docs: these products change every quarter.

## 2. Lineage must be collected, not drawn

The lab builds lineage from 25 OpenLineage-shaped run events (28 edges). Every job emits `inputs` and `outputs` when it runs, so lineage is always current and covers 100% of jobs. Hand-drawn lineage diagrams are out of date the week they are drawn.

On the golden path, lineage is free: the engine emits events (Spark has an OpenLineage listener; Airflow and dbt have integrations; Unity Catalog captures lineage automatically for Databricks jobs).

## 3. Catalog health KPIs

```
owner set           21/30    70%
description         20/30    67%
classification      22/30    73%
lineage captured    30/30   100%
gold certified      10/20    50%
```

Lineage is 100% because machines produce it. The rest depends on people, so make those fields **mandatory in the golden path** (the readiness review in lesson 01 fails without an owner, description and classification) and report the KPIs monthly with targets in the platform OKRs.

## 4. Using lineage: blast radius and deprecation

- **Blast radius:** a breaking change to `silver.orders` reaches 7 downstream tables, 3 of them critical (payouts, CEO dashboard, ETA features). One downstream table has no owner, so nobody can approve the change. Fix ownership first.
- **Deprecation:** 9 tables (4,872 GB) have had no human or BI reads for 90+ days. But `silver.orders` looks stale to people and feeds 7 tables, so **job reads count**. The safe process: mark deprecated → notify owners and downstream → revoke reads for 30 days (the scream test) → archive → delete.

## 5. A catalog strategy in one page
1. One technical catalog per estate that enforces access. Don't let two systems both grant permissions.
2. Lineage from run events, for every job on the golden path.
3. Required metadata: owner, description, classification, SLO. Enforced at publish time.
4. Certification for Gold tables ("trusted for decisions"), with an owner who answers questions.
5. KPIs and a monthly cleanup (stale tables, unowned tables).

## Interview angle
"How would you roll out a data catalog?" Choose a catalog that enforces access where the data lives, collect lineage automatically from jobs, make metadata mandatory in the publishing path, certify Gold, and measure coverage. Use lineage for impact analysis and safe deprecation.

---

**Next:** [06 · Multi-cloud and Hybrid: When It's Worth It](06-multi-cloud-hybrid.md)
