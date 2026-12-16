# More Scenarios 10: Communicating an SLA Breach

> "The 08:00 revenue dashboard won't be ready until 11:00. The CFO presents at 09:30." Interviewers ask this to see whether you communicate early, clearly and honestly.

---

## 1. Principles
- **Tell people before they find out.** Send the first message as soon as you know the SLA will be missed, not when it's fixed.
- **Impact first, cause later.** What is late or wrong, who is affected, when you expect a fix.
- **Give a next update time,** and keep it even if there's no news.
- **Offer a workaround:** yesterday's numbers clearly labelled, a partial dataset, a manual extract with caveats.
- **No blame in public channels;** the postmortem is blameless.

## 2. Templates
**First notice (within 15 minutes):**
> **Delayed: Revenue dashboard (daily)** · Impact: today's numbers not available at 08:00; yesterday's are correct. · Cause: upstream order export arrived 2 h late; under investigation. · ETA: 11:00 IST (medium confidence). · Workaround: preliminary totals by 09:00 from the operational DB, marked "unreconciled". · Next update: 08:45.

**Resolution:**
> **Resolved: Revenue dashboard** · Data complete and reconciled at 10:40. · Cause: partner export job failed after their deploy; we now alert if the file is late by 30 min. · Postmortem: Thursday.

## 3. During the incident
One incident lead, one channel, one status page or pinned message. Engineers fix; the lead communicates. Write a timeline as you go (it becomes the postmortem).

## 4. Interview answer shape
"First, I'd confirm the impact and ETA within minutes, then message the stakeholders directly with what's affected, a realistic time and a workaround, and set the next update time. While the team fixes it, I'd keep updates on schedule. Afterwards, a blameless postmortem with a preventive action, here an alert on the late upstream file and an SLA agreed with the partner."

## Check yourself
1. What four things go in the first message?
2. Why give a next update time when you have no news?
3. What workaround could you offer for a late daily dashboard?
