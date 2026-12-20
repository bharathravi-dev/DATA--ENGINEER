# Chapter 10: Semi-Structured & Complex Data

> Part of the [Data Engineering Roadmap](../../DATA_ENGINEERING_ROADMAP.md#chapter-10-semi-structured--complex-data) (Phase 2, covered in the course 🎓).
> Previous: [Chapter 9: Spark DataFrames & Spark SQL](../chapter-09-spark-dataframes-sql/README.md) · Next: [Chapter 11: Spark Performance Tuning](../chapter-11-spark-performance-tuning/README.md)
>
> **Before you start:** Finish Ch 9. Needs Python, PySpark and Java 17 or 21.

## Why this chapter matters
- **Most new data is nested.** App events, APIs, Kafka messages, NoSQL exports and SaaS webhooks arrive as JSON (and enterprise feeds as XML). Bronze-to-silver work is largely turning nested data into tables.
- **It's a favourite live-coding topic.** "Flatten this JSON", "explode vs explode_outer", "total an array without exploding", "from_json vs get_json_object" come up constantly.
- **Spark 4.0 changed it.** Native XML and the `VARIANT` type are new; the labs use both.

## How this chapter is organised
Labs ran with PySpark 4.0.5 in `local[4]` on 2026-12-15; outputs in [project/results/](project/results/). Lab numbers match lessons. The data is 5,000 nested FoodRun order events from [project/common.py](project/common.py).

| File | What you'll learn | Lab | Time |
|---|---|---|---|
| [01-reading-nested-and-multiline-json.md](01-reading-nested-and-multiline-json.md) | JSON Lines vs multi-line, dot notation | lab 01 | 45 min |
| [02-schema-inference-vs-explicit.md](02-schema-inference-vs-explicit.md) ⭐ | Nested DDL, struct vs map, schema drift | lab 01 | 1 hr |
| [03-reading-xml.md](03-reading-xml.md) | Spark 4.0's built-in XML source, `rowTag`, attributes | lab 03 | 45 min |
| [04-struct-array-map.md](04-struct-array-map.md) ⭐ | Toolkit for each complex type; `withField`; ANSI indexing | lab 04 | 1 hr |
| [05-explode-family.md](05-explode-family.md) ⭐⭐ | `explode`/`explode_outer`/`posexplode`/`inline`; lost and multiplied rows | lab 05 | 1 hr |
| [06-flattening-nested-json.md](06-flattening-nested-json.md) ⭐⭐ | A generic `flatten()`; why silver tables are modelled by grain | lab 06 | 1 hr |
| [07-json-functions-and-variant.md](07-json-functions-and-variant.md) ⭐ | `get_json_object`, `from_json`, `to_json`, `VARIANT` | lab 07 | 1 hr |
| [08-higher-order-functions.md](08-higher-order-functions.md) ⭐ | `transform`, `filter`, `exists`, `aggregate`; measured vs UDF | lab 08 | 1 hr |
| [09-collect-list-and-set.md](09-collect-list-and-set.md) | Rows back to arrays, ordering, the memory trap | lab 09 | 45 min |
| [10-mini-project-foodrun-events.md](10-mini-project-foodrun-events.md) ⭐⭐ | **Mini project:** nested events → silver orders + items, drift report, quarantine, 7 tests | project | 2 hrs |
| [11-exercises.md](11-exercises.md) | 17 exercises | | |
| [12-solutions.md](12-solutions.md) | Solutions (all run) and "Try it" answers | | |
| [13-interview-questions.md](13-interview-questions.md) | 30 interview questions | | |
| [14-practice-plan-and-checklist.md](14-practice-plan-and-checklist.md) | 5-day plan and roadmap checklist | | |

## How to use this chapter
1. `cd project && python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt` (Java 17 or 21).
2. `./run_labs.sh` (or `./run_labs.sh 05`), `./run_local.sh` for the mini project and tests, `python solutions/solutions.py`.
3. On Databricks: the labs run in a notebook with the built-in `spark`. XML is built in from DBR 14.3 and VARIANT from DBR 15.3 ⚠️ VERIFY for your runtime.

## Where this connects
| Earlier | Later |
|---|---|
| Ch 2: Python dicts and JSON | Ch 12: Auto Loader schema evolution and `_rescued_data` |
| Ch 7: Delta schema evolution (`mergeSchema`) | Ch 13–14: JSON/Avro messages in Kafka, `from_json` in streams |
| Ch 9: joins, windows, bad records, UDF cost | Ch 15: documents for Cassandra/MongoDB (`collect_list(struct)`) |

## Key references
| Resource | Why |
|---|---|
| [JSON data source](https://spark.apache.org/docs/latest/sql-data-sources-json.html) | Options |
| [XML data source](https://spark.apache.org/docs/latest/sql-data-sources-xml.html) | Lesson 03 |
| [Built-in functions: array, map, JSON, variant](https://spark.apache.org/docs/latest/api/sql/index.html) | Lessons 04–08 |
| [Databricks: query semi-structured data / VARIANT](https://docs.databricks.com/en/semi-structured/index.html) | Platform view ⚠️ VERIFY URL |
