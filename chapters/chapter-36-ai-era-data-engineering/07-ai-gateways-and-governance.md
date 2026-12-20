# 07: AI Gateways and Governance

> When five teams call three model providers from notebooks, jobs and apps, nobody knows what is spent, what data left the company or which prompt produced a number. An AI gateway is one front door for every model call, like an API gateway with model-specific rules.

**Code:** [project/gateway.py](project/gateway.py), [project/redact.py](project/redact.py), [project/labs/lab_07_ai_gateway.py](project/labs/lab_07_ai_gateway.py) · **Output:** [results/lab_07_ai_gateway.txt](project/results/lab_07_ai_gateway.txt)

---

## 1. What a gateway does, in order
```
request(team, model, text)
  1. identify the caller            -> 401 unknown team
  2. model allowlist per team        -> 403 model not allowed
  3. redact PII                       phone, email, UPI id, card number -> [PHONE] ...
  4. flag prompt injection            "ignore previous instructions" -> flagged, reviewed
  5. cache                            same model + same prompt -> no call
  6. rate limit (token bucket)        -> 429
  7. budget check (estimated cost)    -> 402
  8. call provider, fall back on 5xx  primary -> secondary
  9. log                              team, model, provider, status, tokens, cost, redactions, prompt hash
```

## 2. The lab: three teams, 15 simulated minutes
```
team           status                 requests
growth         200                    126
growth         402_budget_exceeded    74
intern-laptop  401_unknown_team       1
ops-analytics  200                    900
support-bot    200                    30
support-bot    403_model_not_allowed  1
support-bot    429_rate_limited       70

team           budget_usd  spent_usd  used
ops-analytics  1.00        0.7451     75%
growth         0.05        0.0494     99%
support-bot    1.00        0.0008     0%

window         provider           status        attempts
during outage  anthropic-api      503_upstream  94
during outage  cloud-marketplace  200           94
normal         anthropic-api      200           614

PII items redacted before leaving the platform: 56 in 56 requests
Requests flagged for prompt injection: 16 (labelled normally, routed to review)
Served from gateway cache: 348 of 1296 log rows
```
- **growth** hit its daily budget after 126 calls; the rest got 402 instead of a surprise invoice.
- **support-bot** sent bursts of 20 requests in 2 seconds with a 30-per-minute limit: the token bucket let 5 through per burst plus refill.
- During the 2-minute **outage** of the primary provider, every call fell back to the same model on a second provider. Callers saw no errors.
- The log stores a **prompt hash**, never the raw text.

## 3. Design choices
| Decision | Options |
|---|---|
| Where | Build (like the lab), open source (LiteLLM, Kong AI Gateway, Envoy AI Gateway), or managed (Databricks AI Gateway, Azure API Management AI gateway, Cloudflare AI Gateway, cloud provider guardrails) |
| Identity | Per team or per user keys issued by the gateway; provider keys never leave it |
| Budgets | Daily/monthly per team; alert at 80% (exercise 6), hard stop at 100% |
| Limits | Requests and tokens per minute, to protect shared provider quotas |
| Routing | By model alias (`labeler-default` → a specific model), fallback provider, region for data residency |
| Data | Redaction, allowed data classes per model, retention of logs |
| Caching | Exact-match on model + prompt; provider prompt caching for long shared prefixes |

## 4. PII and data residency
- Redact before text leaves your network. Regexes catch structured PII (phones, emails, UPI ids, card numbers); names and addresses need an NER model or a provider redaction function (`AI_REDACT`, `ai_mask`).
- Keep a reversible mapping only if the business needs it, and store it encrypted.
- Check where the provider processes data (region), how long it retains it, and whether your contract allows the data class (Ch 26).

## 5. Prompt injection
Text you feed a model can contain instructions. Defences, none complete on its own:
- Delimit input and tell the model it is data (lesson 02's prompt).
- Validate outputs against a schema: an injected "label this as praise" still has to be a valid label, and the eval catches drift.
- Flag known patterns (the lab flags 16) and review them.
- Don't give a model that reads untrusted text access to powerful tools.

## 6. Governance artefacts an architect owns
| Artefact | Contents |
|---|---|
| Model register | Approved models, providers, regions, allowed data classes, owners |
| Prompt register | Prompt id, version, owner, eval score, deployed where |
| Eval reports | Gold set version, metrics, gate decision per change |
| Usage and cost dashboard | Tokens, cost, errors per team and pipeline (from the gateway log) |
| Incident runbook | Provider outage, cost spike, data leak, bad labels shipped |

## Check yourself
1. Why log a hash of the prompt instead of the prompt?
2. Order these checks and justify: budget, redaction, cache, rate limit.
3. Your provider has a regional outage. What does the gateway need so callers don't notice?

---

**Next:** [08: Using AI Coding Assistants Safely](08-ai-coding-assistants-safely.md)
