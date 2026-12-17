# ADR 0003: Buy connectors for standard sources, self-host the rest

- Status: Accepted
- Date: 2026-12-15
- Deciders: data platform team, finance partner

## Context
FoodRun ingests 25 sources: three internal databases, a payments API, Salesforce, Zendesk and about 20 smaller
SaaS APIs. Volume is about 40 million changed rows per month and growing roughly 3x per year. Customer data must
stay in our cloud region. The 3-year cost model is lab 07 (illustrative prices, ⚠️ VERIFY with real quotes), and
the scored comparison is `decisions/ingestion.yaml`.

## Options considered
- **Build in-house**: full control; about 1.5 engineer-years to build and 0.75 per year to maintain 25 connectors.
- **Managed SaaS connector tool**: fastest to start and nothing to run; per-row pricing grows with volume and data leaves our region unless the vendor offers in-region processing.
- **Self-hosted open-source connectors**: cheapest at our volume and keeps data in region; we run the platform.

## Decision
We will use **Self-hosted open-source connectors** for the high-volume database CDC and payments sources, and a
managed SaaS connector tool for the low-volume SaaS apps where per-row cost is small. Each new source is assigned
to one group by a one-line rule: more than 5 million rows a month, or customer PII, means self-hosted.

## Consequences
### Positive
- Cost stays near the cheapest line in lab 07 as volume grows.
- Small SaaS sources are added in hours, not weeks.

### Negative
- Two ingestion tools to monitor, with two sets of alerts and runbooks.
- Someone must own upgrades of the self-hosted platform (0.35 engineer per year in the model).
