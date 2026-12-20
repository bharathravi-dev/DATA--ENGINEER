# 09: Solutions

> Exercises 1–6 are in [project/solutions/solutions.py](project/solutions/solutions.py) and check themselves. Real output:

```
Exercise 1: p90 delivery minutes match between Polars and DuckDB (max diff 7.1e-15); slowest city Bengaluru at 55.6 min
Exercise 2: engine rules give the expected answer for 7 workloads (e.g. 60 GB on a 16 GB laptop -> polars, streaming)
Exercise 3: 500 payments tokenized to 3 tokens; notes masked; card numbers left in output: 0
Exercise 4: rows to suppress for k>=5: 10-year bands 20, 20-year bands 2, 10-year bands, no zip3 0; least loss: 10-year bands, no zip3
Exercise 5: header found below 5 title rows; '₹' amounts parsed; default rule "failed: time data 'None' does not match format '%d/%m/%Y'"; with total_pattern the 20 rows reconcile: 2,190.00 = 2,190.00
Exercise 6: 118 good records, 2 quarantined [(6, 'short record'), (11, 'non-numeric amount')]; trailer says 120, so the file is held until the partner resends
6/6 solutions passed
```

## Exercise 1
```python
pol = (pl.scan_parquet(path).filter(pl.col("status") == "delivered")
         .group_by("city").agg(pl.col("delivery_min").quantile(0.9, interpolation="linear").alias("p90"))
         .sort("city").collect())
duck = duckdb.sql(f"SELECT city, quantile_cont(delivery_min, 0.9) p90 FROM '{path}' "
                  "WHERE status = 'delivered' GROUP BY city ORDER BY city").pl()
```
`interpolation="linear"` matches `quantile_cont`. Polars' default (`"nearest"`) matches neither `quantile_cont` nor, always, `quantile_disc`. **Lesson:** when two engines disagree on a percentile, check the interpolation method before anything else. Spark's `percentile_approx` is approximate by design, so compare it with a tolerance.

## Exercise 2
```python
def choose_engine(data_gb, machine_gb, needs_cluster_features=False, team_on_spark=False, interactive_sql=False):
    if needs_cluster_features or data_gb > 10 * machine_gb:
        return "spark"
    if team_on_spark and data_gb > machine_gb:
        return "spark"
    return "duckdb" if interactive_sql else "polars"
```
60 GB on 16 GB returns `polars` because Polars' streaming engine and DuckDB's spilling handle many queries over data a few times RAM. 500 GB on 64 GB is a judgement call: it returns `polars` by this rule, but a big join or sort there would push you to Spark. Say that in the interview: the function is a starting point.

## Exercise 3
Tokenize with the `Vault`, redact notes with `redact_text`, then scan `json.dumps(row)` for every output row with `find_pans`. Result: 3 tokens for 3 cards, 0 card numbers left. Scanning the **serialised output**, not only the columns you changed, is what catches the leak in a column you forgot.

## Exercise 4
| Strategy | Rows to suppress for k ≥ 5 |
|---|---:|
| 10-year bands | 20 |
| 20-year bands | 2 |
| 10-year bands, no ZIP3 | 0 |

Here, dropping ZIP3 loses the fewest rows. Whether that is "least information lost" depends on the analysis: if regional differences matter, 20-year bands with 2 rows suppressed may be better. Generalisation and suppression trade off different kinds of loss; ask the analysts which one hurts them less.

## Exercise 5
The current parser treats `TOTAL (all outlets)` as a data row, and fails on its empty date: `time data 'None' does not match format '%d/%m/%Y'`. Failing loudly is the good outcome here. The fix in [parse_excel.py](project/ingestion/parse_excel.py) makes the total-row wording a setting:
```python
def parse(path, sheet="Orders", total_pattern=r"grand total"): ...
    elif re.match(total_pattern, first, re.IGNORECASE):
        grand = parse_amount(r[names.index("amount_inr_gross")])

P.parse(p, total_pattern=r"(grand\s+)?total\b")   # 20 rows, 2,190.00 = 2,190.00, reconciled
```
Header detection by words found the header below the 5 title rows without any change. Put `total_pattern`, the sheet name and the date format in a per-partner config file, not in code.

## Exercise 6
Check each detail record's length against the layout width and that the amount field is all digits. 118 good, 2 quarantined (a short record and letters in an amount); the trailer says 120. **Hold the whole file** and ask the partner to resend: loading 118 of 120 settlement records would make finance reconcile against wrong totals. Keep the quarantine rows with line numbers and reasons so the partner can fix them.

## Exercise 7
1. Typed read into `Dataset[Order]`. 2. Two filters: `deliveredTyped` (lambda) and `delivered` (column). 3. Daily city aggregates. 4. Top 3 per city with `row_number` over a window. 5. Count of deliveries over 60 minutes using `Option.exists`. In production, use the **column filter** for everything you can: the lambda filter stops Spark from pushing the predicate into the Parquet scan and forces every row to be deserialised into an `Order`. The slow-delivery count can be written as `delivered.filter($"delivery_min" > 60).count()`.

## Exercise 8
(a) Raw card numbers in Kafka: the webhook service, Kafka, every consumer, the lakehouse and anything that can reach them are in scope. (b) Only processor tokens: scope shrinks to the app's payment screen and the processor integration; Kafka, the lakehouse and BI are out of scope. Controls: a Luhn scanner at ingestion on every free-text field (support notes, chat, refund reasons), with masking and an alert; a DLP scan of the lake on a schedule; schema contracts that forbid card-like columns; masking policies on any column tagged `payment`.

## Exercise 9
A good runbook:
1. **Find:** use the person-to-data map (customer id, phone, email hashes) to list every table and file.
2. **Delete in silver/gold:** `DELETE` by key in Delta, then compaction and `VACUUM` with retention shorter than the deadline; for Iceberg, expire snapshots.
3. **Bronze raw files:** rewrite affected files without the person, or (better design) keep bronze encrypted with per-customer keys and **crypto-shred** by deleting the key.
4. **Aggregates:** may stay if they cannot identify the person (counts over groups large enough, no small cells).
5. **Feature store and ML:** delete features; note models trained on the data in the record (retraining policy).
6. **BI extracts and caches:** refresh or delete.
7. **Backups:** document the backup expiry; restore procedures must re-apply erasures (keep an erasure list).
8. **Prove:** log each step with time and row counts, and run a final search for the person's keys that returns zero.

## Exercise 10
(a) Startup: **Prefect** (or Dagster) with **dbt Core** or plain SQL; lightest to start, Python-native, managed cloud option, no platform team needed. (b) Bank: **stay on Airflow 3** on the managed service; migration risk and retraining cost outweigh gains; adopt Airflow assets and better testing gradually. (c) Analytics team: **Dagster with dbt** (assets, lineage, freshness, checks out of the box), or evaluate **SQLMesh** if incremental correctness and virtual dev environments are the main pain.

---

**Next:** [10: Interview Questions](10-interview-questions.md)
