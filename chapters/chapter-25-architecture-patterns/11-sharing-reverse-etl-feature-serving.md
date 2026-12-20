# 11 · Sharing Data, Reverse ETL, APIs and Feature Serving ⭐

> Lab: [lab_11_reverse_etl_and_features.py](project/labs/lab_11_reverse_etl_and_features.py) · output: [results](project/results/labs/lab_11_reverse_etl_and_features.txt)

Gold tables are only useful when the data reaches the people and systems that act on it. This lesson covers four ways data leaves the lakehouse.

## 1. Sharing data with other companies

FoodRun wants to share daily payout data with a partner bank, and restaurant sales data with a large restaurant chain.

| Approach | How it works | Good | Watch out |
|---|---|---|---|
| **Delta Sharing** (open protocol) | A sharing server issues short-lived, pre-signed URLs to the Parquet files of the shared table version. The recipient reads with Spark, pandas, Power BI and others | No copy; recipient can use any client; live data | You manage recipients, tokens and audit (Unity Catalog does this on Databricks) |
| **Snowflake data sharing / BigQuery Analytics Hub** | Grant access to tables inside the vendor; recipient queries with their own compute | Zero copy, instant, governed | Recipient needs the same vendor (or a reader account) |
| **Files to SFTP or a bucket** | Export CSV or Parquet daily | Works with anyone | Copies drift; no revocation; security risk |
| **API** | Partner calls your endpoint | Fine-grained control | You build and run the API |

Delta Sharing was not run here: it needs a sharing server (the open-source reference server, or Databricks). ⚠️ NOT RUN. Design rules that apply to every approach:
- Share a **view or a dedicated share table**, never your internal Silver.
- Filter rows per recipient (the bank sees only its own merchants).
- Version and contract what you share (lesson 10).
- Audit every read, and make access revocable.

## 2. Reverse ETL: lakehouse → operational tools

Reverse ETL pushes modelled data back into the tools teams work in: CRM, marketing automation, support desk, ad platforms. Example: "VIP customer" segments into the CRM so support agents see them.

Lab 11 syncs a Gold segment table into a mock CRM API:

```
run 1: sent 3,000 rows, 2 retried batches after 429; CRM has 3,000 contacts
run 2 (nothing changed): sent 0 rows
run 3 (after 300 new orders): sent 258 changed rows; 75 customers changed segment
CRM matches Gold exactly.
```

The four properties that matter:
1. **Diff-based:** hash each row and send only changes. SaaS APIs have rate limits and per-call costs.
2. **Idempotent writes:** upsert by an external ID. If the job crashes after the API call but before recording "synced", the rerun resends those rows and nothing is duplicated.
3. **Retries with backoff** on 429 and 5xx responses (Ch 12's API patterns).
4. **Mark synced only after success.** The sync state is updated in the same step as a successful response, never before.

Tools: Hightouch, Census, and others (⚠️ VERIFY current offerings). Writing it yourself is reasonable for one or two destinations; buy when you have ten (lesson 07's curve again).

## 3. APIs over data

When an application needs data, such as a restaurant's "orders today" in the partner app:
- **Never let apps query the lakehouse directly** for user-facing paths. Latency, concurrency and cost are all wrong.
- Serve from a store built for it: a real-time OLAP store (lesson 06), a key-value store loaded from Gold, or a cache.
- Put an API layer in front with authentication, rate limits and a versioned contract. GraphQL and REST both work.
- Track freshness: the API response says "data as of 10:42".

## 4. Feature serving for ML: point-in-time correctness

A **feature store** (Ch 21 lesson 08) keeps two views of each feature:
- **Offline:** history for training, read with a **point-in-time join**.
- **Online:** the latest value, in a low-latency store for inference.

The classic mistake is a training join that uses a feature value **published after** the event being predicted. Lab 11 measures it:

```
naive join (same hour's average, which includes this order): corr 0.88, error 3.46 min
point-in-time ASOF join (latest value published BEFORE the order): corr 0.69, error 5.87 min
```

The naive model looks great offline and disappoints in production, because at prediction time the current hour isn't finished. The fix is an `ASOF JOIN ... ON f.available_at <= o.order_time`. Here `available_at` is when the feature value was **published**, not the period it describes. Feature stores do this join for you and serve the same definition online, so training and serving see the same thing.

## Interview angle
"How do you get data back into the CRM?" Reverse ETL, diff-based, idempotent upserts by external ID, retries with backoff, state updated only after success. "Share data with a partner?" Use a sharing protocol over a dedicated, filtered, audited share instead of file exports. "Your model was great offline and poor online?" Check the training data for leakage, and use point-in-time joins on publication time.

---

**Next:** [12 · Mini Project: FoodRun Architecture Decision Pack](12-mini-project-foodrun-decision-pack.md)
