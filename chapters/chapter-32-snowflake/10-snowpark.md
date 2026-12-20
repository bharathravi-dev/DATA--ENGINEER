# 10: Snowpark: Python (and Java/Scala) Inside Snowflake

> Snowpark gives you a Spark-like DataFrame API whose operations compile to SQL and run on a Snowflake warehouse. Data stays in Snowflake; your laptop only sends the plan. Add UDFs and stored procedures for logic SQL can't express.

**Code:** [project/labs/lab_09_snowpark.py](project/labs/lab_09_snowpark.py), run in Snowpark's **local testing mode** (no account).

---

## 1. The lab
```python
from snowflake.snowpark import Session, Window
from snowflake.snowpark.functions import col, count, row_number, sum as sum_

s = Session.builder.config("local_testing", True).create()        # real: .configs({...account, user, ...})
latest = (ev.with_column("RN", row_number().over(Window.partition_by("ORDER_ID").order_by(col("EVENT_TS").desc())))
            .filter(col("RN") == 1).drop("RN"))
latest.write.save_as_table("ORDERS_CURRENT", mode="overwrite")
by_city = (s.table("ORDERS_CURRENT").filter(col("STATUS") == "delivered")
            .group_by("CITY").agg(count("ORDER_ID").alias("ORDERS"), sum_("AMOUNT").alias("NET_REVENUE")))
```
```
  Bengaluru   165    188,053.52
  Chennai     171    202,811.43
  Hyderabad   170    209,193.59
  Pune        146    176,543.28
```
A test checks these equal the SQL MERGE pipeline from lesson 04.

## 2. Snowpark vs PySpark
| | Snowpark | PySpark |
|---|---|---|
| Runs on | Snowflake warehouse (pushed-down SQL) | Spark cluster |
| API | Very similar DataFrame API (`select`, `filter`, `group_by`, windows) | DataFrame API |
| Lazy? | Yes, until `collect()` / `to_pandas()` / `save_as_table()` | Yes |
| Python code that can't be SQL | UDFs, UDTFs, vectorized (pandas) UDFs, stored procedures, in a secure sandbox with Anaconda packages | UDFs / pandas UDFs on executors |
| Migration | Snowpark Connect lets many PySpark DataFrame jobs run on Snowflake with few changes | — |

## 3. Where Python runs
| Feature | Use |
|---|---|
| Stored procedure (Python) | Orchestrate steps, call Snowpark from a task |
| UDF / vectorized UDF | Row-wise or batch logic (parsing, scoring) |
| UDTF | One row in, many rows out |
| Notebooks in Snowsight | Interactive work on warehouse or container runtime |
| Snowpark Container Services | Any container (APIs, GPUs, custom apps) next to the data |
| Streamlit in Snowflake | Internal data apps under Snowflake RBAC |

## 4. Rules of thumb
- Push work down: filter and aggregate in Snowpark; `to_pandas()` only small results.
- Prefer built-in functions over Python UDFs (UDFs are slower and harder to optimise).
- Test locally with `local_testing`; note it doesn't support every function, so keep an integration test on a real account.

## Check yourself
1. Where does `group_by().agg()` actually execute?
2. When do you need a UDF instead of DataFrame functions?
3. What's the risk of `to_pandas()` on a 200 GB table?

---

**Next:** [11: AI, Iceberg and Newer Features (2025–2026)](11-ai-iceberg-and-2026-features.md)
