# 08: Power BI, Direct Lake and Semantic Models

> In Fabric the data engineer's tables feed Power BI **semantic models** directly. **Direct Lake** reads Delta files from OneLake into the Power BI engine without an import refresh. How you write the tables (V-Order, file sizes, star schema, row counts) decides whether reports are fast. Power BI itself is covered in [Ch 30 lesson 05](../chapter-30-bi-reporting-dashboards/05-power-bi-for-data-engineers.md); this lesson is the Fabric part.

---

## 1. The three storage modes
| Mode | How it works | Freshness | Speed | Cost |
|---|---|---|---|---|
| Import | Copies data into the model on refresh | As of last refresh | Fastest | Refresh compute, model memory |
| DirectQuery | Sends SQL to the source at query time | Live | Depends on the source | Source compute per visual |
| **Direct Lake** | Loads Delta column segments from OneLake into memory on demand | Near live (after **framing**) | Close to Import | No data copy |

**Framing:** a Direct Lake model points at a specific Delta version of each table. After new data lands, the model "reframes" (automatically by default, or as a pipeline step) and the next query sees it. Reframing is a metadata operation, seconds, not a full refresh.

## 2. Two flavours (2026)
- **Direct Lake on SQL endpoint**: goes through the lakehouse/warehouse SQL endpoint; can **fall back to DirectQuery** when it hits a guardrail or a SQL view. Fallback is slow and often unnoticed.
- **Direct Lake on OneLake** (GA at FabCon 2026): reads Delta tables straight from OneLake, can combine tables from several lakehouses/warehouses, no SQL fallback. If a guardrail is exceeded, the query fails instead of silently slowing down.

## 3. What the data engineer controls
| Do | Why |
|---|---|
| Star schema: one fact, conformed dimensions, integer surrogate keys | VertiPaq compresses and joins it best (Ch 30 lesson 03) |
| **V-Order** on Power BI-facing tables | Faster column loads into memory |
| Compact files (OPTIMIZE), avoid thousands of small files and many Delta versions without checkpoints | Guardrails count files and row groups per table |
| Keep only needed columns; low cardinality where possible (split datetime into date + time) | Memory is per column |
| Physical tables, not SQL views | Views force DirectQuery fallback on SQL-endpoint models |
| Know the SKU guardrails (max rows per table, model size in memory) | An F64 allows far bigger tables than an F2; check the current table on Microsoft Learn before sizing |

## 4. Refresh orchestration
```
Pipeline: copy → notebook (silver/gold) → OPTIMIZE gold → Semantic model refresh activity (reframe) → Teams message
```
If automatic reframing is on, a report can briefly show gold that is half written by a multi-step job. Turn automatic updates off for models whose tables are written in several steps, and reframe from the pipeline when everything is done (the write-audit-publish idea from Ch 31).

## 5. Monitoring semantic models (DP-700)
- Refresh history in the model settings and in the **Monitoring hub**.
- Failure alerts: pipeline failure paths, or Activator on refresh events.
- Capacity Metrics app: interactive CU from report queries; heavy DAX shows up here.
- DAX query view and Performance analyzer to find slow visuals; `DirectQuery` events in a trace mean fallback happened.

## 6. Security handoff
RLS defined in the semantic model (DAX roles) applies to report users. With **OneLake security** (lesson 09) roles defined once on the lakehouse can flow through Direct Lake on OneLake, so you don't maintain the same rules in three places.

## Check yourself
1. What is framing, and why might you turn off automatic reframing?
2. A Direct Lake report became slow after someone added a SQL view to the model. Why?
3. List three things in your gold tables that make Direct Lake faster.

---

**Next:** [09: Security and Governance in Fabric and Azure](09-security-governance-purview.md)
