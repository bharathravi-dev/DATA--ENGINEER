# More Scenarios 18: Postmortems and On-Call Handover

> Senior candidates are asked "tell me about an incident you led" and "how do you run on-call?". The answer is a process: fast response, clear ownership, blameless learning, fewer repeats.

---

## 1. On-call basics for data teams
| Practice | Detail |
|---|---|
| Severity levels | SEV1: wrong numbers in regulatory/financial reports or customer-facing data; SEV2: key dashboards late beyond SLA; SEV3: non-critical pipelines failing |
| Runbooks | Per pipeline: owner, SLA, dependencies, common failures, rerun command, who to call upstream |
| Alerts | Actionable only; each links to a runbook; noisy alerts fixed or deleted |
| Handover | Written note at shift change: open incidents, flaky jobs, planned backfills, upcoming risky deploys |
| Load | Track pages per week; more than a few per shift means fixing systems, not hiring heroes |

## 2. Blameless postmortem template
```
Title, date, severity, author, status
Summary (3 lines): what happened, impact, duration
Impact: which data/reports, which users, how long, financial/regulatory effect
Timeline (IST): detection, escalation, mitigation, resolution
Root cause(s): the technical cause and the contributing conditions (why our checks didn't catch it)
What went well / what didn't
Action items: owner, due date, type (prevent / detect / mitigate)
```
Ask "why" until you reach a system you can change (missing check, unsafe default, unclear ownership), not a person.

## 3. Metrics
Time to detect, time to mitigate, repeat incidents, percentage of incidents found by monitors vs by users. A good quarter: most incidents detected by your monitors before users notice.

## 4. Interview answer shape
Pick one real incident: impact in business terms, how it was detected, the steps you led, the root cause, and the two preventive actions you shipped, plus a metric that improved afterwards (e.g. "user-reported data incidents went from 6 a month to 1").

## Check yourself
1. What makes a postmortem blameless?
2. Name three things in a good handover note.
3. Which metric shows your monitoring is working?
