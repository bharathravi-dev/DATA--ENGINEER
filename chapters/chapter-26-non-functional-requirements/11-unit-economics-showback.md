# 11 · Cost Architecture 1: Unit Economics, Tagging, Showback and Chargeback ⭐⭐

> Lab: [lab_09_unit_economics_showback.py](project/labs/lab_09_unit_economics_showback.py) · output: [results](project/results/labs/lab_09_unit_economics_showback.txt)

Ch 18 lesson 11 listed cost levers. This lesson is about the **system** that makes a data platform's cost visible, owned and predictable. The FinOps Foundation calls the phases inform → optimise → operate.

## 1. Tag everything, or nobody owns it

Every resource carries tags such as `team`, `pipeline`, `env` and `cost_center`. Lab 09's 60-day billing export:

```
total 75,600; untagged 9,941 (13.1%)
 old-hive-cluster   emr       5,667
 ml-gpu-adhoc       ec2       4,274
```

The forgotten Hive cluster from the migration (Ch 22 lesson 08) cost 5,667 in two months for nothing. Untagged means unowned, and unowned resources don't get turned off. **Enforce tags at creation with policy** (lesson 12); asking people to tag doesn't work.

## 2. Showback, then chargeback

```
team          direct  + shared   = total
ops           18,087     8,233    26,320
orders        12,178     5,544    17,722
analytics      9,551     4,348    13,899
finance        5,304     2,415     7,719
```

- **Showback:** show each team its cost. This alone changes behaviour.
- **Chargeback:** the cost is billed to the team's budget. It needs agreed **allocation rules** for shared costs (Kafka, storage, the platform team). The lab allocates shared cost by each team's direct compute; alternatives are data volume, query count or headcount. The rule is a negotiation, so write it down.
- Start with showback. Move to chargeback when teams have the levers to change their cost.

## 3. Unit economics: cost per thing the business understands

Total cost going up with volume is fine. **Cost per unit going up** is the signal:

```
days 1-30:  per 1k orders 1.103  per TB 434  per dashboard query 0.129
days 31-60: per 1k orders 1.142  per TB 439  per dashboard query 0.151
city_ops_stream daily cost: 237 before day 40 -> 430 after; orders didn't 1.8x
```

Someone changed the city-ops trigger to 1 second on day 40 (lesson 02's freshness step, Ch 25 lesson 06's cost step). Cost per dashboard query rose 17% while usage didn't change.

Useful units for a data platform:
- **Cost per pipeline run** (and per successful run).
- **Cost per TB processed** and **per TB stored**.
- **Cost per query / per dashboard view.**
- **Cost per business unit:** per 1,000 orders, per active restaurant. This is what the CFO understands.

Put them on the same dashboard as the SLOs (lesson 04). Reliability and cost are traded against each other, so show them together.

## 4. Budgets that warn early

```
Feb day  7: spent    8,498, forecast   33,991 vs budget 35,000  ok
Feb day 14: spent   17,878, forecast   35,756 vs budget 35,000  ALERT: forecast over budget
```

Alert on the **forecast**, not on actual spend. A forecast alert on day 14 leaves two weeks to act; an "over budget" alert on day 27 leaves none. Cloud budgets (AWS Budgets, Azure Cost Management) and Databricks budget policies support forecast alerts. ⚠️ VERIFY features for your platform.

## Interview angle
"How do you control data platform cost?" Tags enforced at creation, showback per team with written allocation rules (chargeback later), unit economics tracked over time (cost per 1,000 orders, per TB, per query), and forecast-based budget alerts. Give an example where a unit cost rose and what caused it.

---

**Next:** [12 · Cost Architecture 2: The Levers and the Guardrails](12-cost-levers-and-guardrails.md)
