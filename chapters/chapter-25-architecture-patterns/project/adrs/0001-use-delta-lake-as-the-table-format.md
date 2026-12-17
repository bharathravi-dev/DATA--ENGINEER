# ADR 0001: Use Delta Lake as the table format

- Status: Accepted
- Date: 2026-12-15
- Deciders: data platform team, analytics engineering lead

## Context
FoodRun's lakehouse runs on Databricks (Chapter 6). Every Bronze, Silver and Gold table needs ACID writes,
MERGE for CDC (Chapter 14), time travel for audits, and schema evolution. Finance also wants to read a few Gold
tables from the company's Snowflake account without copying them. The data team is six people who already know Delta.
The scored comparison is in `decisions/table_format.yaml` (Delta 4.60, Iceberg 3.87, Hudi 3.13; robust to
+/-30% on any weight).

## Options considered
- **Delta Lake**: best support in our main engine (liquid clustering, DLT, Unity Catalog); readable by other engines through Delta readers and UniForm.
- **Apache Iceberg**: the broadest multi-engine support and a vendor-neutral spec; weaker fit with our Databricks-first tooling today and new to the team.
- **Apache Hudi**: strong for record-level upserts and incremental pulls; smallest community of the three and no team experience.

## Decision
We will use **Delta Lake** for all lakehouse tables, because our main engine supports it best and the team
can run it on day one. For tables Snowflake must read, we will enable Iceberg-compatible metadata (UniForm)
instead of copying data. ⚠️ VERIFY UniForm support for our Databricks and Snowflake versions before relying on it.

## Consequences
### Positive
- One format everywhere; all Chapter 6 to 14 patterns apply as written.
- Time travel and the transaction log give us audit history for free.

### Negative
- Engines other than Spark and Databricks get second-class access; if the company moves its main engine,
  we will need a format migration or rely on UniForm.
- We depend on Databricks features (liquid clustering, predictive optimisation) that are not in every Delta reader.
- Review this decision if more than 30% of queries come from non-Databricks engines.
