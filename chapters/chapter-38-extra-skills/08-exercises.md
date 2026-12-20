# 08: Exercises

> Exercises 1–6 have code solutions that check themselves: `cd project && .venv/bin/python solutions/solutions.py`. Exercises 7–10 are written answers.

## Exercise 1: Polars percentile, checked against DuckDB (lesson 02) 🟢
For delivered orders in the 1M-row file, compute the 90th percentile of `delivery_min` per city in Polars (lazy). Compute the same in DuckDB with `quantile_cont`. Prove they match, and name the slowest city.
*Hint:* Polars' default quantile interpolation is not the same as DuckDB's `quantile_cont`. Pick the one that matches.

## Exercise 2: Choose the engine in code (lesson 03) 🟡
Write `choose_engine(data_gb, machine_gb, needs_cluster_features=False, team_on_spark=False, interactive_sql=False)` that returns `"polars"`, `"duckdb"` or `"spark"`. Test it on at least 7 workloads, including: 2 GB on a 16 GB laptop; 60 GB on a 16 GB laptop; the same with a team already on Spark; 2 TB on a 64 GB machine; 5 GB that needs streaming state.

## Exercise 3: Tokenize a card column (lesson 04) 🟡
Generate 500 payments with a `card` column (3 test card numbers) and a free-text `note` that sometimes contains a card number. Output rows with a `card_token` and a redacted note. Prove that **no** card number remains anywhere in the output (scan the JSON of every row with `find_pans`) and that the same card always got the same token.

## Exercise 4: Reach k ≥ 5 with the least data lost (lesson 04) 🔴
Make 300 patients (dob 1940–2000, six ZIP codes), apply `deidentify`, then compare three strategies: 10-year age bands; 20-year bands; 10-year bands with ZIP3 removed. For each, count how many rows you would have to suppress to reach k ≥ 5 on (age, zip3, year). Which strategy loses the least?

## Exercise 5: A sturdier Excel parser (lesson 06) 🟡
Build a v2 workbook: 5 title rows, `₹1,234.00` text amounts, and a total row worded `TOTAL (all outlets)` instead of `Grand Total`. Show what the current parser does with it, then change the parser so the total row's wording is a setting, and prove the 20 data rows reconcile.

## Exercise 6: Quarantine bad fixed-width records (lesson 06) 🟡
Take the settlement file. Cut one record short and put letters into another record's amount. Write a parser that keeps good records, quarantines bad ones with a reason, and compares the good count with the trailer. What should the pipeline do with the file?

## Exercise 7: Read the Scala job (lesson 01) 🟢
Without running it, explain each numbered step of [FoodRunDaily.scala](project/scala/src/FoodRunDaily.scala). Which filter would you remove in production, and why?

## Exercise 8: PCI scope diagram (lesson 04) 🟡
Draw FoodRun's payment flow: app → payment processor → webhook → Kafka → lakehouse → BI. Mark which systems are in PCI scope (a) if raw card numbers reach Kafka, and (b) if only processor tokens do. List three controls you would add to stop card numbers leaking into the lakehouse through free text.

## Exercise 9: Erasure request in a lakehouse (lesson 04) 🔴
A customer in India withdraws consent under the DPDP Act. FoodRun stores their data in bronze (raw JSON), silver Delta tables, gold aggregates, a feature store, backups and BI extracts. Write the runbook: what to delete, what can stay (aggregates without identifiers?), how to handle Delta time travel and backups, and how you prove it was done.

## Exercise 10: Pick the orchestrator (lesson 05) 🟡
Three teams: (a) a 4-person startup team writing Python services, no orchestrator yet; (b) a bank with 900 Airflow DAGs on a managed Airflow service; (c) an analytics team with 300 dbt models who want lineage, freshness checks and cheap dev environments. Recommend an orchestrator and transform tool for each, in three sentences each.

---

**Next:** [09: Solutions](09-solutions.md)
