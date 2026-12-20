# 13: Solutions

> Try each exercise first. Checked by script: 5, 11, 14, 18, 20 (`cd project && python solutions/solutions.py`, output in [results/solutions.txt](project/results/solutions.txt)).

## A. Quality dimensions and tools
**1.**
```sql
SELECT count(*)                                         AS rows,
       avg((name IS NOT NULL AND city IS NOT NULL)::INT) AS completeness,
       avg((city IN ('Bengaluru','Delhi','Hyderabad','Mumbai','Pune','Chennai'))::INT) AS validity,
       count(DISTINCT restaurant_id) / count(*)          AS uniqueness
FROM restaurants;
```
On the sample: 120 rows, 120 distinct ids, no nulls. Thresholds: uniqueness and validity 100% (it's a small reference table: any problem is real), completeness 100% for `name` and `city`. Also check that every `restaurant_id` in orders exists here (consistency).

**2.** Validity checks form and range; accuracy is agreement with reality. An order with `amount = 450.00` and `status = 'delivered'` is valid, but inaccurate if the customer actually paid 540 (digits swapped) or the order was never delivered. You detect accuracy problems by reconciling with a source of truth: the payment provider's settlement totals, the restaurant's records, or customer complaints.

**3.** Combine a rate and a count: fail only if `consistency < 99% AND bad_rows >= 20`, or warn at 0.5% and fail at 2% (Soda style). A real problem (say, every order of one restaurant pointing to a missing customer) crosses both, while 5 noisy rows on a small day doesn't.

**4.**
```python
suite.add_expectation(gxe.ExpectColumnValuesToBeInSet(column="city", value_set=CITIES, mostly=0.99))   # nulls don't count against it
suite.add_expectation(gxe.ExpectColumnMeanToBeBetween(column="amount", min_value=700, max_value=850))
```
2026-03-02 passes both (mean 771.3). 2026-03-03 fails the mean (628.5) as well as the range rule. The mean is useful because it catches problems no row rule targets: an amount in paise instead of rupees, a currency change, a pricing bug that halves amounts while keeping them positive.

**5.** `Rule("customer_exists", "customer_id IN (SELECT customer_id FROM customers)", "warn")`:
```
ex05 orphans on 2026-03-02: 3; valid rows warn=1189 drop=1186
```
As warn, the 3 orphans stay in silver (counted); as drop they move to quarantine. Prefer warn plus a fix upstream, or a late-arriving-dimension pattern (an "unknown customer" placeholder updated later, Ch 4), because the order really happened and dropping it understates revenue.

**6.**
```yaml
checks for orders_day:
  - failed rows:
      name: refund rate too high
      fail query: |
        SELECT 1 FROM orders_day HAVING avg(CASE WHEN status = 'refunded' THEN 1 ELSE 0 END) > 0.08
  - schema:
      warn:
        when schema changes: any
```
(`refund_pct` could also be a user-defined metric: `- refund_pct < 8: refund_pct query: SELECT 100.0 * avg(...) FROM orders_day` ⚠️ VERIFY syntax for your Soda version.)

**7.** 150 order_ids appear twice. GX counts unexpected *rows*: every row whose order_id is not unique, so both copies: 300. Soda's `duplicate_count` counts duplicated *values* (or extra rows, depending on version): 150. Neither is wrong; know which one your alert threshold refers to.

## B. Quarantine and dbt
**8.**
| column | purpose |
|---|---|
| all source columns, raw types (strings if needed) | the record as received |
| `reasons ARRAY<STRING>` | every rule it failed |
| `batch_id`, `source_file`, `order_date` | where it came from, partitioning |
| `quarantined_at TIMESTAMP` | when |
| `pipeline_version` | which code rejected it |
| `reprocessed_at`, `reprocess_batch_id`, `resolution` (fixed, discarded, accepted) | lifecycle and audit |
Partition by date, restrict access like silver (it holds PII), retention aligned with raw data, included in erasure jobs.

**9.**
```yaml
models:
  - name: stg_orders
    columns:
      - name: order_id
        data_tests: [not_null, unique]                       # fail (error)
      - name: amount
        data_tests:
          - dbt_utils.expression_is_true: {expression: "> 0", config: {severity: error, error_if: ">0"}}
      - name: status
        data_tests:
          - accepted_values: {values: [delivered, cancelled, refunded]}
      - name: city
        data_tests:
          - not_null: {config: {severity: error, warn_if: ">0", error_if: ">50"}}
    data_tests:
      - dbt_utils.expression_is_true:
          expression: "delivered_at IS NULL OR delivered_at >= ordered_at"
          config: {severity: warn}
```
dbt tests don't remove rows; to emulate drop, filter in the model (`WHERE amount > 0 AND city IS NOT NULL`) and build a `stg_orders_rejected` model with the inverse condition.

**10.** Against: a missing city on 0.4% of rows is a row problem, not a batch problem. Failing the batch would block 99.6% good data every day and burn the error budget for nothing. Drop (quarantine) the row and alert on the rate; escalate to fail only if the rate jumps (e.g. > 5%, which suggests the source broke a field).

## C. Governance
**11.**
```
ex11 downstream of raw_orders.amount: ['mart_city_revenue.revenue', 'mart_customer_value.lifetime_value', 'stg_orders.amount']
```
All are owned by `analytics-team` in the catalog; also notify the consumers of the two marts (finance dashboard, CRM) because DECIMAL changes rounding and types in their tools.

**12.**
```sql
SELECT c.home_city, count(DISTINCT o.customer_id) AS customers
FROM stg_orders AS o JOIN stg_customers AS c ON o.customer_id = c.customer_id
GROUP BY c.home_city
```
No PII tag propagates: `customers` derives from `customer_id`, which isn't tagged, and an aggregate count isn't personal data. That's correct, with one caveat: very small groups can identify people (a city with 2 customers), so set a minimum group size before publishing (exercise 14).

**13.** "Phone numbers have only about ten billion possible values, so anyone can hash all of them in minutes and look ours up: the hash protects nothing. It's still personal data under GDPR/DPDP and a breach would be reportable. Fix: use a keyed hash (HMAC) with a secret stored in our key vault, or tokenise if support needs the real number back."

**14.**
```
ex14 quasi-identifiers (city, year(signup_date)): k = 13, groups smaller than 5: 0
ex14 quasi-identifiers (city, signup_date): k = 1, groups smaller than 5: 1583
```
(city, signup year) gives k = 13: every combination covers at least 13 customers, safe at k ≥ 5. (city, exact signup date) makes most customers unique (k = 1): never publish that. Generalise (year, month) or suppress small groups.

**15.**
```sql
CREATE FUNCTION foodrun.gov.mask_phone(p STRING) RETURN
  CASE WHEN is_account_group_member('support') THEN p ELSE concat('******', right(p, 4)) END;
ALTER TABLE foodrun.silver.customers ALTER COLUMN phone SET MASK foodrun.gov.mask_phone;

CREATE FUNCTION foodrun.gov.city_rows(city STRING) RETURN
  is_account_group_member('data-platform-admins') OR
  (is_account_group_member('ops-pune') AND city = 'Pune');
ALTER TABLE foodrun.silver.orders SET ROW FILTER foodrun.gov.city_rows ON (city);
```
At scale, attach masks by tag (ABAC policies on `PII.phone`) instead of per table ⚠️ VERIFY availability in your workspace.

**16.** Places: `raw` order files and customers source, `silver_orders`, `quarantine_orders` (rejected rows are personal data too), `gold_customer_value`, any OpenLineage/log output (should contain none: check), plus Delta history of each table. Steps: add customer 7 to a suppression list; `DELETE WHERE customer_id = 7` on silver and quarantine; rebuild customer value; VACUUM after the retention period (the lab used 0 hours for the demo); for raw files, rewrite the affected day files or rely on raw retention; verify by scanning tables and files; log evidence. With deletion vectors: `REORG TABLE ... APPLY (PURGE)` before VACUUM, otherwise the rows remain physically in the old files.

**17.** AWS: "Lake buckets use SSE-KMS with a customer-managed key and S3 Bucket Keys; bucket policies deny requests without TLS and Block Public Access is on. KMS key policies grant decrypt only to the ETL and analytics roles; key admins can't read data; every decrypt is in CloudTrail; keys rotate yearly automatically. Redshift/Glue/Athena results are KMS-encrypted; JDBC and Kafka use TLS with certificate verification; EMR/Databricks enable in-transit and local-disk encryption. PII columns are additionally hashed or masked." (Azure: Storage with CMK in Key Vault (purge protection on), secure transfer required, min TLS 1.2, private endpoints, Databricks CMK, managed identities.)

## D. Observability
**18.**
```
ex18 threshold 0.10: 2 alerts ['03-04', '03-06']
ex18 threshold 0.20: 1 alerts ['03-06']
ex18 threshold 0.35: 1 alerts ['03-06']
```
At 0.10 it also flags 2026-03-04 (16% high because of the duplicate load: a real problem). Normal days stay within about ±10%, so 0.15 is a reasonable choice here; recheck after a few months of history and during sales or holidays.

**19.**
```json
{"level": "WARNING", "msg": "gold publication held", "pipeline": "orders_daily", "run_id": "…", "order_date": "2026-03-03",
 "rows_in": 1170, "rows_quarantined": 118, "quarantine_rate": 0.101, "threshold": 0.05, "top_reason": "amount_positive",
 "action": "held", "runbook": "https://wiki.example.com/runbooks/orders-daily#held"}
```
Metrics: `foodrun_gold_publication_held_total{pipeline="orders_daily"}` += 1, `foodrun_rows{outcome="quarantined"}` += 118, gauge `foodrun_quarantine_rate{pipeline="orders_daily"} 0.101`, and the freshness gauge for gold is *not* updated (so the staleness alert fires if nobody acts).

**20.**
```
ex20 target 99%: budget 0.3 days, one late day uses 333.3%
```
A 99% monthly target allows 0.3 bad days, so a single late day blows the budget three times over: the target is stricter than the system's real reliability (34 of 35 days on time ≈ 97%). Pick SLOs from history and consumer needs (95–97% here), or measure over a longer window (a quarter) so single days don't dominate.

**21.**
| SLO | SLI | Measured from |
|---|---|---|
| Freshness: 95% of days published by 07:00 | days with `gold` partition committed by 07:00 / days | run table end time or Delta commit time |
| Correctness: 99% of published days pass the reconciliation with raw | reconciled days / published days | the verification step (mini project §7) |
| Completeness: 98% of days within ±15% of the same-weekday baseline, or explained | days not flagged (or flagged and annotated) / days | volume monitor results |

**22.** Personal. Postmortem template: what happened (impact on whom, for how long), timeline, root cause, what detected it (and how it could have been detected earlier), action items with owners.

---

**Next:** [14: Interview Questions](14-interview-questions.md)
