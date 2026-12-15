# 15: pandas Essentials (and the pandas → PySpark Mapping)

> **Why learn pandas when the course teaches PySpark?** pandas is used for small and medium data, quick analysis, tests, Airflow tasks, pandas UDFs in Spark, and in interviews. The PySpark DataFrame API was heavily inspired by it, so learning pandas makes PySpark easier, and vice versa.
> Install: `pip install pandas pyarrow`. The examples use the files in `practice-data/`; run them from the chapter folder. Outputs are shown as comments.

## What you'll learn
- Series and DataFrames; reading CSV, JSON and Parquet
- Inspecting data: `head`, `info`, `describe`, `dtypes`, `shape`
- Selecting and filtering (`[]`, `loc`, `iloc`, boolean masks, `query`)
- Cleaning: types, strings, missing values, duplicates
- New columns, `apply` vs vectorized operations
- `groupby` / `agg`, `merge` (joins), `pivot_table`, `concat`
- Dates in pandas
- Writing outputs; memory and performance tips
- When pandas is the wrong tool, and how each operation maps to PySpark

---

## 1. Series & DataFrame

```python
import pandas as pd

s = pd.Series([60800, 800, 12000], name="amount")            # one column, with an index
df = pd.DataFrame({
    "order_id": [1, 2, 3],
    "amount":   [60800, 800, 12000],
    "status":   ["DELIVERED", "DELIVERED", "SHIPPED"],
})
print(df)
#    order_id  amount     status
# 0         1   60800  DELIVERED
# 1         2     800  DELIVERED
# 2         3   12000    SHIPPED
```
A **DataFrame** is a table: rows have an **index** (0, 1, 2… by default) and columns have names. Each column is a **Series** with a single dtype.

---

## 2. Reading data

```python
orders = pd.read_csv("practice-data/orders.csv")
products = pd.read_csv("practice-data/products.csv", dtype={"product_id": "int64"})
customers = pd.json_normalize(pd.read_json("practice-data/customers.json").to_dict("records"))  # flattens nested JSON
events = pd.read_json("practice-data/events.jsonl", lines=True)    # ⚠️ fails on the broken line → see the cleanup below
# pd.read_parquet("x.parquet"), pd.read_excel("x.xlsx"), pd.read_sql(sql, engine)   (file 14)

# Read a big CSV in chunks
for chunk in pd.read_csv("big.csv", chunksize=100_000):
    ...

# Robust JSONL load: parse line by line, skipping bad lines (file 07), then build the DataFrame
import json
good = []
with open("practice-data/events.jsonl", encoding="utf-8") as f:
    for line in f:
        try:
            good.append(json.loads(line))
        except json.JSONDecodeError:
            pass
events = pd.DataFrame(good)
```
Useful `read_csv` options: `usecols=[...]`, `dtype={...}`, `parse_dates=["order_date"]`, `na_values=["", "NA", "-"]`, `sep="|"`, `encoding="utf-8-sig"`, `nrows=1000`.

---

## 3. Inspecting

```python
orders.shape                 # (12, 5)            rows, columns
orders.columns.tolist()      # ['order_id', 'customer_id', 'order_date', 'amount', 'status']
orders.head(3)               # the first rows (.tail() for the last ones)
orders.dtypes
# order_id        int64
# customer_id     int64
# order_date     object      ← strings (mixed formats)
# amount         object      ← NOT numeric, because of '12a'!
# status         object
orders.info()                # dtypes + non-null counts + memory
orders.describe()            # stats for numeric columns
orders["status"].value_counts()     # counts per value (like GROUP BY + COUNT)
orders.isna().sum()          # nulls per column → amount: 1
orders.nunique()             # distinct values per column
```

---

## 4. Selecting & filtering

```python
orders["amount"]                         # one column → Series
orders[["order_id", "amount"]]           # several columns → DataFrame
orders.loc[0, "status"]                  # by LABEL: row index 0, column "status"
orders.iloc[0, 4]                        # by POSITION: 1st row, 5th column
orders.loc[orders["customer_id"] == 1, ["order_id", "amount"]]   # rows by condition + chosen columns

# Boolean masks: use & | ~ with parentheses (not `and` / `or`)
mask = (orders["customer_id"] == 1) & (orders["status"].str.strip() == "DELIVERED")
orders[mask]
orders[orders["status"].isin(["SHIPPED", "PENDING"])]
orders.query("customer_id == 1 and order_id > 2")              # SQL-like string syntax
```

---

## 5. Cleaning ⭐

```python
df = pd.read_csv("practice-data/orders.csv", dtype=str)        # read everything as strings first, then convert deliberately

df["status"] = df["status"].str.strip().str.upper()           # vectorized string methods via .str
df["amount"] = pd.to_numeric(df["amount"], errors="coerce")   # '12a' → NaN, '' → NaN (instead of crashing)
df["order_date"] = pd.to_datetime(df["order_date"], format="%Y-%m-%d", errors="coerce")  # '25/03/2026' → NaT
df["order_id"] = df["order_id"].astype(int)

bad = df[df["amount"].isna() | df["order_date"].isna()]       # quarantine
good = df.dropna(subset=["amount", "order_date"])
good = good.drop_duplicates(subset=["order_id"], keep="last")  # dedupe on the business key
good["amount"] = good["amount"].astype("int64")

print(len(good), len(bad))        # 8 3
print(good["status"].value_counts().to_dict())   # {'DELIVERED': 6, 'CANCELLED': 1, 'SHIPPED': 1}
```
| Task | pandas |
|---|---|
| Fill missing | `df["email"].fillna("n/a")`, `df.fillna({"amount": 0})` |
| Drop missing | `df.dropna(subset=["amount"])` |
| Rename columns | `df.rename(columns={"amt": "amount"})`, `df.columns = [c.lower() for c in df.columns]` |
| Change type | `astype("int64")`, `pd.to_numeric`, `pd.to_datetime` |
| Replace values | `df["status"].replace({"DELIVERD": "DELIVERED"})` |
| Duplicates | `df.duplicated(subset=[...])`, `df.drop_duplicates(...)` |
| Missing values | **NaN** for numbers, **NaT** for datetimes, `None`/NaN for objects; nullable types: `"Int64"`, `"string"`, `"boolean"` |

> ⚠️ An integer column with a missing value becomes **float** (`60800.0`) unless you use the nullable `"Int64"` dtype (capital I).

---

## 6. New columns: vectorize, don't loop

```python
good["amount_with_tax"] = (good["amount"] * 1.18).round(2)        # ✅ vectorized: fast (runs in C)
good["size"] = pd.cut(good["amount"], bins=[0, 10_000, 50_000, float("inf")],
                      labels=["Small", "Medium", "Big"])
import numpy as np
good["is_big"] = np.where(good["amount"] >= 50_000, "Y", "N")      # vectorized if/else
good["month"] = good["order_date"].dt.to_period("M").astype(str)   # .dt accessor for dates
good = good.assign(net=lambda d: d["amount"] - 100)                # chainable

# ❌ Slow: .apply with a Python function runs row by row
good["label"] = good.apply(lambda r: f"{r['order_id']}-{r['status']}", axis=1)
# ✅ Faster, vectorized:
good["label"] = good["order_id"].astype(str) + "-" + good["status"]
```
**Rule:** `iterrows()` and `apply(axis=1)` are last resorts. Vectorized code is often 100× faster. That's the same reason **Python UDFs are slow in Spark**.

---

## 7. groupby & aggregation ⭐

```python
good.groupby("status")["amount"].sum()
# status
# CANCELLED      7000
# DELIVERED    166200
# SHIPPED        7000

summary = (good.groupby("customer_id")
               .agg(orders=("order_id", "count"),
                    revenue=("amount", "sum"),
                    max_order=("amount", "max"),
                    first_order=("order_date", "min"))
               .reset_index()
               .sort_values(["revenue", "customer_id"], ascending=[False, True]))   # tie-breaker → deterministic order
print(summary)
#    customer_id  orders  revenue  max_order first_order
# 0            1       3    79800      60800  2026-01-05
# 3            4       1    60800      60800  2026-03-01
# 1            2       2    19800      19000  2026-01-12
# 2            3       2    19800      12800  2026-02-15

# Window-style operations (like SQL window functions)
good["customer_total"] = good.groupby("customer_id")["amount"].transform("sum")   # keeps every row
good["order_seq"] = good.sort_values("order_date").groupby("customer_id").cumcount() + 1
good["running"] = good.sort_values("order_date").groupby("customer_id")["amount"].cumsum()
good["rank"] = good["amount"].rank(method="dense", ascending=False)
```

---

## 8. Joins (merge), concat, pivot

```python
cust = pd.DataFrame({"customer_id": [1, 2, 3, 4, 5],
                     "name": ["Anil", "Bhavna", "Chetan", "Deepa", "Farhan"]})

joined = good.merge(cust, on="customer_id", how="left", validate="many_to_one")   # validate catches fan-out!
# how = "inner" | "left" | "right" | "outer" | "cross"

# Anti-join: customers with no orders
no_orders = cust.merge(good[["customer_id"]].drop_duplicates(), on="customer_id",
                       how="left", indicator=True).query("_merge == 'left_only'")
print(no_orders["name"].tolist())    # ['Farhan']

combined = pd.concat([df_jan, df_feb], ignore_index=True)     # UNION ALL (stack rows)

pivot = good.pivot_table(index="customer_id", columns="status", values="amount",
                         aggfunc="sum", fill_value=0)          # rows → columns
long = pivot.reset_index().melt(id_vars="customer_id", var_name="status", value_name="amount")   # unpivot
```
`validate="many_to_one"` raises an error if the right side has duplicate keys. It's a built-in **fan-out guard** (Chapter 1, file 08).

---

## 9. Writing & performance

```python
good.to_csv("output/orders_clean.csv", index=False)       # index=False, or you get an extra column
good.to_parquet("output/orders_clean.parquet", index=False)   # keeps the dtypes; columnar
good.to_json("output/orders_clean.jsonl", orient="records", lines=True, date_format="iso")
```
| Tip | Why |
|---|---|
| `usecols` and explicit `dtype` when reading | Less memory, no guessing |
| `category` dtype for repeated strings | `df["status"] = df["status"].astype("category")` uses much less memory |
| Parquet over CSV | Faster I/O, types kept |
| Vectorize; avoid `apply`/`iterrows` | Speed |
| `chunksize` for big files | Memory |
| `df.memory_usage(deep=True)` | Find the heavy columns |
| `pd.options.mode.copy_on_write = True` | Avoids the confusing `SettingWithCopyWarning` (default in pandas 3) |

### When pandas is the wrong tool
pandas runs on **one machine, in memory** (roughly: comfortable up to a few GB). Beyond that:
| Data size | Tool |
|---|---|
| < ~1–5 GB | pandas (or **Polars**: faster, multi-threaded, lazy) |
| 5 GB – 100 GB on one machine | Polars, DuckDB (SQL on files) |
| 100 GB+ / distributed / production lakehouse | **PySpark** (your course) |

---

## 10. ⭐ pandas → PySpark cheat sheet

| Task | pandas | PySpark |
|---|---|---|
| Read CSV | `pd.read_csv(p)` | `spark.read.option("header", True).csv(p)` |
| Shape | `df.shape` | `df.count(), len(df.columns)` |
| Schema | `df.dtypes` / `df.info()` | `df.printSchema()` |
| Show | `df.head()` | `df.show(5)` / `display(df)` |
| Select | `df[["a", "b"]]` | `df.select("a", "b")` |
| Filter | `df[df["a"] > 5]` | `df.filter(F.col("a") > 5)` |
| New column | `df["c"] = df["a"] * 2` | `df.withColumn("c", F.col("a") * 2)` |
| If/else | `np.where(cond, x, y)` | `F.when(cond, x).otherwise(y)` |
| Rename | `df.rename(columns={"a": "b"})` | `df.withColumnRenamed("a", "b")` |
| Cast | `df["a"].astype(int)` | `F.col("a").cast("int")` |
| Safe cast | `pd.to_numeric(x, errors="coerce")` | `F.expr("try_cast(a AS INT)")` |
| Drop nulls | `df.dropna(subset=["a"])` | `df.dropna(subset=["a"])` |
| Fill nulls | `df.fillna({"a": 0})` | `df.fillna({"a": 0})` |
| Dedupe | `df.drop_duplicates(["k"])` | `df.dropDuplicates(["k"])` |
| Group | `df.groupby("k").agg(total=("v", "sum"))` | `df.groupBy("k").agg(F.sum("v").alias("total"))` |
| Count values | `df["k"].value_counts()` | `df.groupBy("k").count()` |
| Join | `a.merge(b, on="k", how="left")` | `a.join(b, "k", "left")` |
| Union | `pd.concat([a, b])` | `a.unionByName(b)` |
| Sort | `df.sort_values("a", ascending=False)` | `df.orderBy(F.col("a").desc())` |
| Window | `groupby().transform("sum")`, `cumsum`, `rank` | `F.sum("v").over(Window.partitionBy("k"))` |
| Pivot | `pivot_table(...)` | `df.groupBy("k").pivot("c").sum("v")` |
| Strings | `df["s"].str.upper()` | `F.upper("s")` |
| Dates | `pd.to_datetime`, `.dt.month` | `F.to_date`, `F.month` |
| Write Parquet | `df.to_parquet(p)` | `df.write.mode("overwrite").parquet(p)` |
| Convert | — | `spark_df.toPandas()` (⚠️ collects to the driver) / `spark.createDataFrame(pdf)` |
| Execution | **Eager** (runs immediately) | **Lazy** (runs on an action) |
| Mutability | You can modify in place | **Immutable**: every operation returns a new DataFrame |

**pandas on Spark:** `import pyspark.pandas as ps` gives a pandas-like API that runs on Spark. **Pandas UDFs** (`@pandas_udf`) let you apply vectorized pandas code to Spark data in batches (much faster than row-by-row UDFs).

---

## Common mistakes
1. Using `and` / `or` in masks (use `&` / `|` with parentheses)
2. `SettingWithCopyWarning`: modifying a filtered slice (use `.loc`, `.copy()`, or copy-on-write)
3. `apply`/`iterrows` on big data
4. Forgetting `index=False` when writing
5. Integer columns turning into float because of NaN
6. Merges that fan out silently (use `validate=`)
7. Loading data that's too big for memory (use chunks, Polars/DuckDB, or Spark)
8. `toPandas()` on a huge Spark DataFrame (crashes the driver)

## Interview questions
1. `loc` vs `iloc`?
2. How do you handle missing values in pandas?
3. `merge` vs `concat` vs `join`?
4. Why is `apply` slow? What's the alternative?
5. How do you read a 20 GB CSV with pandas?
6. pandas vs PySpark: when do you use each?
7. What is `groupby().transform()` used for?
8. How do you remove duplicates, keeping the latest record per key?

## Try it yourself (answers in [20-solutions.md](20-solutions.md#15-pandas-essentials))
1. Load `orders.csv`, clean it as in section 5, and produce the revenue per month for non-cancelled orders.
2. Flatten `customers.json` with `pd.json_normalize` and count the customers per city.
3. Join the clean orders to customers and find each city's total revenue.
4. For each customer, add the columns `order_seq` (1, 2, 3…) and `days_since_prev_order`.
5. Rewrite your answers to 1 and 3 in PySpark syntax (using the cheat sheet; you'll run them during the course).

**Next:** [16-testing-and-code-quality.md](16-testing-and-code-quality.md)
