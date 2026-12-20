# 08: Retries, SLAs and Alerting

> Networks time out and partner APIs flake: retries handle that. Bad data doesn't fix itself: that needs an alert. This lesson configures both and shows what fires when, plus what replaced SLAs in Airflow 3.

## What you'll learn
- `retries`, `retry_delay`, `retry_exponential_backoff`, `max_retry_delay`, `execution_timeout`
- Callbacks: `on_failure_callback`, `on_retry_callback`, `on_success_callback` (Slack/email/PagerDuty)
- SLAs (Airflow 2) and Deadline Alerts (Airflow 3.1+)
- When **not** to retry

**DAG:** [project/dags/l08_retries_alerting.py](project/dags/l08_retries_alerting.py) · **Lab:** [project/labs/lab_08_retries_alerting.py](project/labs/lab_08_retries_alerting.py) · output [results/labs/lab_08_retries_alerting.txt](project/results/labs/lab_08_retries_alerting.txt)

---

## 1. Lab
```
too_slow                     failed   try 1  3.1s     <- execution_timeout=3s, retries=0
always_fails                 failed   try 2           <- retries=1, then gave up
flaky_api_call               success  try 3           <- failed twice, succeeded on the 3rd try

ALERT(retry) flaky_api_call try 1 failed: partner API timeout (attempt 1)
ALERT(retry) flaky_api_call try 2 failed: partner API timeout (attempt 2)
ALERT(failure) too_slow gave up after try 1
ALERT(failure) always_fails gave up after try 2
success callback: flaky_api_call
```
```python
default_args={"retries": 3, "retry_delay": timedelta(seconds=2), "retry_exponential_backoff": True,
              "max_retry_delay": timedelta(seconds=20), "on_retry_callback": on_retry, "on_failure_callback": on_failure}
```
`on_failure_callback` fires only after the **last** try; `on_retry_callback` on each failed try that will be retried.

## 2. Alerting in practice
- Callbacks receive the context (`ti`, `dag_run`, `exception`, `ds`): post to Slack (`SlackWebhookNotifier` / `SlackNotifier` from the slack provider), send email (`SmtpNotifier`), or page (PagerDuty/Opsgenie providers). Notifiers are reusable callback classes: `on_failure_callback=SlackNotifier(text="...")` ⚠️ VERIFY provider class names.
- Alert on **what needs a human**: final failures, data quality gates, missed deadlines. Not every retry.
- Include run link, logical date, task, error, and the owner/runbook.

## 3. SLAs → Deadline Alerts
Airflow 2 had `sla=timedelta(...)` per task, unreliable and removed in Airflow 3. Airflow 3.1 added **Deadline Alerts** on the DAG: "if this run hasn't finished N minutes after its logical date / queue time, call this callback" ⚠️ VERIFY syntax for your version:
```python
from airflow.sdk import DAG, DeadlineAlert, DeadlineReference, AsyncCallback
DAG(..., deadline=DeadlineAlert(reference=DeadlineReference.DAGRUN_LOGICAL_DATE, interval=timedelta(hours=3),
                                callback=AsyncCallback(SlackWebhookNotifier, kwargs={"text": "orders DAG late"})))
```
Freshness checks on the output tables (Ch 20) complement this: they catch late data regardless of which DAG was slow.

## 4. When not to retry
- Data quality failures, schema errors, bad input: retrying gives the same result 3 times slower. The mini project sets `retries=0` on its quality gate.
- Non-idempotent tasks (append without dedupe, sending emails): a retry duplicates. Make them idempotent first (lesson 09).
- Set `execution_timeout` on everything that calls external systems, so a hung call becomes a failure (and a retry) instead of a stuck slot.

## 5. Interview answer
> "I give tasks retries with exponential backoff and an execution timeout for transient failures, but no retries on data quality gates. Final failures trigger callbacks or notifiers to Slack or PagerDuty with the run link and owner. SLAs were removed in Airflow 3; Deadline Alerts replace them, and table freshness checks catch late data end to end."

---

**Next:** [09: Backfills and Idempotent Tasks](09-backfills-idempotency.md)
