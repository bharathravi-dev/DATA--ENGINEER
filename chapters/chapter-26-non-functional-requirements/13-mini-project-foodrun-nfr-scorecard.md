# 13 · Mini Project: FoodRun NFR Scorecard ⭐⭐

> Code: [mini_project.py](project/mini_project.py), [nfr.py](project/nfr.py), spec: [nfr_spec.yaml](project/nfr_spec.yaml) · output: [results/nfr_scorecard.md](project/results/nfr_scorecard.md)

## The brief

FoodRun plans to grow from 1 million to 10 million orders a day in three years. The CTO asks: "Will the platform hold up, and what do we fix first?" You answer with a **non-functional requirements spec** (targets agreed with stakeholders, plus evidence from measurements) and a **scorecard** that checks every requirement automatically.

## The spec

`nfr_spec.yaml` has six sections, each tied to a lesson:

| Section | Requirements | Lesson |
|---|---|---|
| `scale`, `streams`, `capacity` | Lake storage within budget at target scale; Kafka partitions enough for peak | 01–02 |
| `freshness` | City-ops stages fit 300 s with at least 60 s spare | 02 |
| `reliability.slos` | Measured SLI meets each SLO | 04 |
| `reliability.dr_tiers` | Each tier's strategy meets its RPO and RTO in the worst case | 06 |
| `security` | Every bucket policy is private and enforces TLS; untagged spend ≤ 5% | 09, 11 |
| `cost` | Cost per 1,000 orders ≤ target | 11 |

## Run it

```bash
cd project && source .venv/bin/activate
python mini_project.py           # writes results/nfr_scorecard.md; add --strict to fail on any FAIL (for CI)
```

```
PASS capacity    lake storage at 10,000,000/day for 3 years <= 40 TB      28.2 TB
FAIL capacity    Kafka partitions planned (24) cover target peak            need 32 (peak 31,019 ev/s, 7.6 MB/s)
PASS freshness   city-ops stages fit 300 s with >= 60 s margin              stages 135 s, margin 165 s
FAIL reliability gold.city_daily SLO 95.0% over 30 days                     SLI 93.30%
PASS reliability city_ops.freshness SLO 99.0% over 30 days                  SLI 99.37%
PASS reliability DR tier1_money / tier2_core / tier3_bulk                   (3 rows)
PASS security    bucket foodrun-lake-prod policy
FAIL security    bucket foodrun-exports policy                              public access, no network restriction, TLS not enforced
FAIL security    bucket foodrun-ml-scratch policy                           wildcard actions, no network restriction, TLS not enforced
FAIL cost        untagged spend <= 5%                                       13.1%
FAIL cost        cost per 1k orders <= 1.1                                  1.142
7 of 13 pass
```

## Your tasks

Fix each FAIL in the way a real team would. Change the **system** (or the evidence after a real fix), never just the target, unless you can explain to the CTO why the target was wrong.

1. **Partitions.** Either plan 32 partitions now, or show that a faster consumer (4,000 events/s, exercise 2) needs only 16. Which is safer, and why does it matter that partitions are hard to add later?
2. **gold.city_daily SLO.** Lab 03 shows the late days come from incidents (upstream lateness, skew). Propose two engineering fixes. Then argue whether 95% is the right SLO for a daily batch, using the error-budget arithmetic.
3. **Buckets.** Rewrite `security/bucket_policies.json` so both failing buckets pass (exercise 13 shows a passing policy). If `foodrun-exports` really must be shared with a partner, what replaces public access (Ch 25 lesson 11)?
4. **Untagged spend.** Decide what happens to `old-hive-cluster` and `ml-gpu-adhoc`, then write the guardrail that stops it recurring (lab 10 part E).
5. **Cost per 1,000 orders.** Exercise 16 shows that reverting the city-ops trigger mistake brings it to 1.034. Update the evidence and add a review trigger in an ADR (Ch 25): "a freshness change that raises a unit cost by >5% needs approval".
6. **Add a requirement** the spec is missing, for example "the DLQ is less than 0.1% of messages per day" (lesson 07) or "no secrets in the repository" (`nfr.scan_secrets` over your project). Add evidence, a check and a test.

## Done when

- [ ] `python mini_project.py --strict` exits 0.
- [ ] Every change is explained in one line in `results/nfr_scorecard.md` or an ADR.
- [ ] You can present the scorecard in 5 minutes: what passed, what failed, what each fix costs.

---

**Next:** [14 · Exercises](14-exercises.md)
