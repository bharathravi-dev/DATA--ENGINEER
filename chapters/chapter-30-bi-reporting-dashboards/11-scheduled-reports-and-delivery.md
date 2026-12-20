# 11: Scheduled Reports and Delivery

> Many leaders never open a dashboard. They read the Monday email. A data engineer is often asked to "just send the numbers every week": an Excel file for finance, a PDF for leadership, a Slack line for the team. Do it with the same governed numbers as the dashboard, on a schedule, after the data is checked.

**Code:** [project/reports/](project/reports/): `excel_report.py`, `pdf_report.py`, `deliver.py`.

---

## 1. The flow
```
pipeline done → checks pass (lesson 10) → build Excel + PDF → email + Slack → log what was sent
```
All three outputs read from `weekly_report_data()` in [common.py](project/reports/common.py), which uses the semantic layer, so the email can't disagree with the dashboard.

## 2. Excel for finance
```
$ python reports/excel_report.py
wrote results/foodrun_weekly_2026-11-02.xlsx
```
| Sheet | What it shows | Why |
|---|---|---|
| Summary | This week vs last week, with live formulas like `=B5/C5-1` | Finance will check your maths: give them formulas, not pasted numbers |
| By city | City table with conditional formatting on change | Spot the weak city at a glance |
| Daily | Daily revenue with an Excel line chart | Native chart, editable |
| Definitions | Every metric's definition from `metrics.yml` | Ends "what does net revenue mean?" emails |

Built with **openpyxl**. Number formats (`₹#,##0`, `0.0%`) are set on cells, so values stay numbers.

## 3. PDF for leadership
```
$ python reports/pdf_report.py
wrote results/foodrun_weekly_2026-11-02.pdf
```
One A4 page made with matplotlib: a KPI table (this week, previous, change), the daily revenue trend and a city table. Rule: **if it doesn't fit on one page, it's a dashboard, not a report.**

## 4. Email + Slack
```
$ python reports/deliver.py --local
email: 'FoodRun weekly report: week of 2026-11-02' to leadership@foodrun.example, finance@foodrun.example
  attachments: ['foodrun_weekly_2026-11-02.pdf', 'foodrun_weekly_2026-11-02.xlsx']
  body: FoodRun week of 2026-11-02: net revenue ₹133,796 (+16.3% WoW), 277 orders, cancellations 6.7%. Weakest city this week: Hyderabad.
slack: status 200, text: FoodRun week of 2026-11-02: net revenue ₹133,796 (+16.3% WoW), 277 orders, ...
```
`--local` starts a real SMTP server (aiosmtpd) and an HTTP stand-in for a Slack incoming webhook, so you see the exact payloads. In production the code reads `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD` and `SLACK_WEBHOOK_URL` from the environment (filled from a secret store: Ch 19, Ch 26). Never put a webhook URL in code: anyone with it can post to your channel.

## 5. Scheduling
| Option | Good for | Watch out |
|---|---|---|
| cron | One script on one box | No retries, no dependency on the pipeline |
| **Airflow task after the pipeline** (Ch 16) | Reports that must wait for checked data | The usual choice |
| BI-tool subscriptions (Power BI, Tableau, Looker schedules) | Snapshots of existing dashboards | Can fire before data refreshes unless triggered by the refresh |
| Warehouse alerts (Snowflake alerts, Databricks SQL alerts) | "Tell me when X crosses Y" | Threshold alerts, not reports |

An Airflow sketch:
```python
check = BashOperator(task_id="dashboard_checks", bash_command="python dashboard/checks.py")
excel = BashOperator(task_id="excel", bash_command="python reports/excel_report.py")
pdf = BashOperator(task_id="pdf", bash_command="python reports/pdf_report.py")
send = BashOperator(task_id="deliver", bash_command="python reports/deliver.py")
build_gold >> check >> [excel, pdf] >> send
```
`checks.py` exits non-zero on failure, so nothing is sent when numbers are wrong.

## 6. Delivery rules
1. **Idempotent:** a retry must not send twice. Record `(report, week)` as sent; skip if already there.
2. **Say the period and the freshness** in the subject or first line.
3. **Lead with the takeaway**, then the numbers ("Hyderabad is the weak city").
4. **Distribution lists, not people**, so joiners and leavers are handled by IT.
5. **Respect access:** a city manager's report contains only their cities (RLS applies to emails too).
6. Large files → send a link to governed storage, not a 20 MB attachment.

## Check yourself
1. Why give finance formulas instead of values?
2. What stops the Monday email from going out with wrong numbers?
3. The Airflow task retried and the CEO got the email twice. What was missing?

---

**Next:** [12: Security, RLS, Governance and Embedded Analytics](12-security-rls-governance-embedded.md)
