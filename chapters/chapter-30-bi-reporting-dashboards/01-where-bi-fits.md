# 01: Where BI Fits, and the Tool Landscape

> Pipelines exist so that someone can make a decision. For most people in a company, "the data platform" *is* a dashboard or a weekly Excel file. When a number there is wrong, slow or late, nobody cares how good the pipeline is. A data engineer who can model for BI, define metrics, make dashboards fast and test their numbers is worth far more than one who stops at Gold tables.

---

## 1. The serving layer
```
Sources → Ingest → Bronze → Silver → Gold (star schema, rollups)
                                        │
                              Semantic layer (metric definitions, joins, security)
                                        │
            ┌──────────────┬────────────┼─────────────┬──────────────────┐
        Dashboards     Self-service    Scheduled     Embedded          AI / agents
     (Power BI, Tableau, (explore,      reports      analytics         (Genie, Cortex
      Looker, Superset)  pivot)       (PDF, Excel,   (in your app)     Analyst, Copilot)
                                       email, Slack)
```

| Who does what | Data engineer | Analytics engineer | BI developer / analyst |
|---|---|---|---|
| Gold tables, SLAs, freshness | ✅ owns | helps | consumes |
| Star schema and rollups for BI | ✅ owns or shares | ✅ | requests |
| Metric definitions (semantic layer) | shares | ✅ owns | requests |
| Dashboard performance at the database level | ✅ | ✅ | reports it |
| Dashboard layout and visuals | advises | sometimes | ✅ owns |
| Testing that numbers are right | ✅ (data) | ✅ (logic) | ✅ (visuals) |

In smaller companies, and in many services projects, the data engineer does all of it. Interviewers for "data engineer (BI)" or "Power BI + Azure" roles expect you to.

## 2. The tool landscape (2026)
| Tool | Type | Strength | Typical home |
|---|---|---|---|
| **Power BI** (part of Microsoft Fabric) | Desktop authoring + cloud service | DAX semantic models, Excel users, Microsoft licensing | Enterprises on Azure/Microsoft 365, most Indian MNC and GCC projects |
| **Tableau** (Salesforce) | Desktop + Server/Cloud | Visual exploration, polished charts | Analytics teams, Salesforce shops |
| **Looker** (Google Cloud) | Browser, code-first (LookML) | Governed semantic layer in Git | Product and SaaS companies, GCP |
| **Looker Studio** | Free, browser | Quick reports on Google data | Marketing, small teams |
| **Amazon QuickSight** | AWS-native, serverless | Pay-per-reader pricing, embedding | AWS shops |
| **Databricks AI/BI** (dashboards + Genie) | Inside the lakehouse | No extract, Unity Catalog security, natural-language Q&A | Databricks customers |
| **Snowflake** (Streamlit in Snowflake, Snowsight dashboards, Cortex Analyst) | Inside the warehouse | Python apps next to the data | Snowflake customers |
| **Apache Superset**, **Metabase** | Open source | Free, SQL-first, self-hosted | Startups, internal tools |
| **Streamlit**, Dash, Evidence | Code-first apps and reports | Full control, version-controlled | Data apps, ML demos |

**What matters for a data engineer isn't the tool.** It's the model, the metric definitions, performance, security and tests underneath. Those transfer between tools. This chapter teaches them with code you can run, and maps each one to Power BI, Tableau, Looker and the platform tools.

## 3. Three ways a BI tool gets data
| Mode | How | Fresh | Fast | Cost driver |
|---|---|---|---|---|
| **Import / extract** | Copies data into the tool's own engine (Power BI VertiPaq, Tableau Hyper) on a schedule | As of last refresh | Very | Refresh time, model size limits |
| **Live / DirectQuery** | Sends SQL to the warehouse on every click | Live | As fast as the warehouse | Warehouse compute per click |
| **Direct Lake** (Fabric) and lakehouse-native BI | Reads Delta/Parquet files from the lake directly into memory | Near-live | Fast | Capacity |

Choosing among these is the most common BI design question in interviews (lesson 05 and 09).

## 4. What you'll build in this chapter
The FoodRun app data from Ch 29, modeled into a **star schema** (lesson 03), a **semantic layer** in YAML that compiles metrics to SQL (lesson 04), an **interactive HTML dashboard** with a city filter, KPI tiles, charts, tooltips, table views and dark mode (lesson 08), a **Streamlit app** with row-level security (lesson 12), a **10M-row performance lab** (lesson 09), **dashboard tests** that catch broken numbers (lesson 10), and **Excel + PDF reports delivered by email and Slack** (lesson 11). Every number on every surface comes from one definition.

## Check yourself
1. Name the layers between Gold tables and a dashboard user.
2. Import vs DirectQuery: which is fresher, and which is usually faster?
3. Why does the BI tool matter less than the model and metric definitions?

---

**Next:** [02: KPI and Metric Design](02-kpi-and-metric-design.md)
