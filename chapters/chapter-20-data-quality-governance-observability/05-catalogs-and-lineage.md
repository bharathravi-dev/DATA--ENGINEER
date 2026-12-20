# 05: Data Catalogs and Lineage

> A catalog answers "what data do we have, what does it mean, who owns it, who may use it?" Lineage answers "where does this column come from, and what breaks if I change it?" This lesson builds a tiny catalog with PII classification, parses column-level lineage from FoodRun's SQL, propagates tags along it, and emits OpenLineage events.

## What you'll learn
- What catalogs do: Unity Catalog, Microsoft Purview, AWS Glue Data Catalog / DataZone / Lake Formation, Dataplex, DataHub, OpenMetadata
- Classification and tags; ownership
- Table- and column-level lineage; impact and root-cause analysis
- OpenLineage

**Lab:** [project/labs/lab_05_catalog_lineage.py](project/labs/lab_05_catalog_lineage.py) · output [results/labs/lab_05_catalog_lineage.txt](project/results/labs/lab_05_catalog_lineage.txt) · code [project/catalog.py](project/catalog.py), models [project/sql/](project/sql/)

---

## 1. What a catalog holds
| Kind | Examples |
|---|---|
| Technical metadata | schemas, types, partitions, location, format, statistics |
| Business metadata | descriptions, glossary terms ("active customer"), certified/deprecated flags |
| Ownership | owner team, steward, on-call contact |
| Classification | PII.email, Confidential, GDPR, tags used by access policies |
| Lineage | which jobs read and write which tables and columns |
| Usage | who queries what, how often (helps find unused tables and important ones) |
| Quality | latest check results and freshness, shown next to the table |

## 2. The main products
| Product | Platform | Notes |
|---|---|---|
| **Unity Catalog** | Databricks (also open-sourced as Unity Catalog OSS) | 3-level namespace `catalog.schema.table`, grants, row filters and column masks, tags, automatic lineage from queries and jobs, volumes, models |
| **Microsoft Purview** | Azure / Fabric / multi-cloud | Scans sources, auto-classifies (built-in PII classifiers), glossary, lineage from ADF, Synapse, Fabric; sensitivity labels; data access policies |
| **AWS Glue Data Catalog + Lake Formation** | AWS | Glue is the Hive-compatible metastore for Athena/EMR/Redshift Spectrum; Lake Formation adds grants, LF-tags (tag-based access) and cell-level security; Amazon DataZone / SageMaker Catalog adds business catalog and lineage ⚠️ VERIFY current product names |
| **Dataplex / BigQuery** | GCP | Universal catalog, policy tags with column-level security and masking, data quality scans, lineage |
| **DataHub, OpenMetadata, Amundsen** | Open source, any stack | Ingest metadata from many systems; lineage via OpenLineage or parsers |

Architect view: the platform catalog (UC, Glue, Purview) **enforces** access; an enterprise catalog (Purview, DataHub, Collibra, Alation) **federates** discovery across platforms. Many companies have both.

## 3. Classification
The lab scans column names and sample values:
```
raw_customers  owner crm-team     tags {'email': ['PII.email'], 'name': ['PII.name'], 'phone': ['PII.phone']}
raw_orders     owner orders-team  tags -
```
Purview, Macie (S3), Unity Catalog's data classification and Dataplex do the same at scale with many built-in classifiers. Automatic classification is a starting point; stewards confirm it, because a column called `notes` can hold phone numbers and a column called `email_sent` holds booleans.

## 4. Column-level lineage from SQL
[catalog.py](project/catalog.py) parses each model in `sql/` with sqlglot's lineage module and records, for every output column, its source columns:
```
mart_customer_value
   customer_id     <- stg_customers.customer_id
   email           <- stg_customers.email   <- tags ['PII.email']
   home_city       <- stg_customers.home_city
   orders          <- stg_orders.order_id
   lifetime_value  <- stg_orders.amount
mart_city_revenue
   orders          <- (computed, no column input)        count(*)
   revenue         <- stg_orders.amount
```
Note what column lineage leaves out: `WHERE status = 'delivered'` changes `revenue`, but `status` doesn't appear as a source. Some tools record such "indirect" lineage separately (OpenLineage has transformation types for it).

**Tags propagate along lineage:**
```
mart_customer_value: ['email'] -> needs masking or a restricted grant before it's shared
mart_city_revenue has no PII columns: safe to share widely.
```
That's how you find PII that leaked into a mart three hops downstream, before an auditor does.

## 5. Impact and root cause
```
the CRM team wants to change raw_customers.city:
  affected: stg_customers.home_city, mart_customer_value.home_city  (owner analytics-team)
mart_customer_value.lifetime_value comes from ['raw_orders.amount']
```
- **Impact analysis (downstream):** before changing or dropping a column, list every consumer and its owner; notify them or update them first (expand → migrate → contract, Ch 19 lesson 08).
- **Root cause (upstream):** when a number looks wrong, walk back to the source columns and check each hop's quality results.
- dbt gives you model-level lineage in its docs graph; column-level needs dbt Cloud, a catalog, or a parser like this one.

## 6. OpenLineage
[OpenLineage](https://openlineage.io/) is an open standard for lineage events. A job run emits `START` and `COMPLETE` (or `FAIL`) events naming its inputs and outputs, with facets (schema, column lineage, row counts, data quality metrics):
```
8 events written to work/openlineage_events.jsonl
last: COMPLETE job=build_mart_customer_value inputs=['stg_customers', 'stg_orders'] outputs=['mart_customer_value']
columnLineage of email: {'inputFields': [{'field': 'email', 'name': 'stg_customers', 'namespace': 'foodrun://lakehouse', ...}]}
```
- Integrations emit these automatically: Airflow (the `apache-airflow-providers-openlineage` provider), Spark (the OpenLineage Spark listener), dbt (`dbt-ol`), Flink.
- Backends: Marquez (reference implementation), DataHub, OpenMetadata, Purview and Google Dataplex accept OpenLineage events ⚠️ VERIFY current support per product.
- Unity Catalog captures lineage natively for queries and jobs on Databricks, down to the column level.

## 7. Governance as a practice
Tools don't make governance; owners and rules do:
- Every table has an **owner** and a **description**; uncatalogued tables can't be published to consumers.
- **Certified** datasets for important metrics; deprecated ones are marked and removed on a date.
- **Classification on ingest**, access policies driven by tags (lesson 06), reviewed periodically.
- **Data contracts** between producers and consumers: schema, semantics, quality and freshness promises, versioned, checked in CI (Ch 25 goes deeper).

## 8. Interview answer
> "The catalog is where technical metadata, owners, descriptions, classifications and lineage come together, and on platforms like Unity Catalog, Lake Formation or Purview it also enforces access. I classify on ingest, propagate tags along column-level lineage so PII in a downstream mart is found automatically, and use lineage both ways: downstream for impact analysis before a change, upstream for root cause when a number is wrong. Jobs emit OpenLineage events, so lineage covers Airflow, Spark and dbt in one graph."

---

**Next:** [06: PII Handling: Masking, Hashing, Tokenisation, Encryption](06-pii-handling.md)
