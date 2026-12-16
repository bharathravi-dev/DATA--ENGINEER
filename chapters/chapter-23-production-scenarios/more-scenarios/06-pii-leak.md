# More Scenarios 06: PII Leaked Into the Wrong Place

> "Customer phone numbers are visible in a dashboard shared with restaurant partners" or "emails are in our application logs." A data incident with legal deadlines: act fast, in the right order.

---

## 1. The answer
- **Contain first (minutes):** revoke access to the dashboard/share/bucket; stop the pipeline producing it; preserve evidence (don't delete logs you need for the investigation).
- **Escalate:** security and the data protection officer immediately. Laws set notification clocks: GDPR 72 hours to the regulator; India's DPDP Act and its rules require notifying the Data Protection Board and affected people. Legal decides; you supply facts.
- **Assess:** what data (fields, how many people), since when, who accessed it (access logs, query history), copies made (exports, downstream tables, caches, backups).
- **Remediate:** remove or mask the data everywhere it spread; VACUUM/expire snapshots; purge caches and search indexes; rotate any exposed secrets.
- **Root cause:** how did it get there? Unmasked column added to a view; `SELECT *` picked up a new column; debug logging of request bodies; missing tag on a new table.
- **Prevent:** PII tags in the catalog with masking policies applied by default; column-level security; `SELECT *` banned in shared views; log redaction in collectors; scanners that look for phone/email patterns in tables and logs (Ch 36 lesson 07); access reviews.

## 2. Follow-ups
- *"The partner already downloaded it."* Legal handles contractual deletion requests; record what was sent.
- *"How do you prove it's gone?"* Search for the identifiers across tables, files and logs; record the evidence.
- *"Who should have caught it?"* Blameless postmortem: the system (missing default masking) failed, not one person.

## Check yourself
1. What are the first three actions, in order?
2. Why must you not delete the access logs?
3. Name three controls that would have prevented the leak.
