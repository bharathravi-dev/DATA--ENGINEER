# 05 · Estimating Effort and Planning a Phased Delivery Roadmap ⭐⭐

> Lab: [lab_05_estimation_roadmap.py](project/labs/lab_05_estimation_roadmap.py) · output: [results](project/results/labs/lab_05_estimation_roadmap.txt) · tool: [estimate.py](project/tools/estimate.py) · plan: [foodrun_platform_plan.yaml](project/models/foodrun_platform_plan.yaml)

"How long will it take?" is the question architects answer worst, usually with one optimistic number. This lesson gives you ranges, the critical path, and phases that deliver value early.

## 1. Three-point estimates

For each task, give **optimistic, most likely, pessimistic** in working days (`landing_zone: [5, 8, 15]`). Real work is skewed right: things go wrong more than they go unexpectedly well. Two common ways to combine the three:
- **PERT:** mean = (o + 4m + p) / 6, standard deviation ≈ (p − o) / 6.
- **Monte Carlo:** sample each task from a triangular distribution thousands of times and read the percentiles.

## 2. One number vs a range

```
sum of 'most likely' (one person, one task at a time): 75 working days
critical path with 'most likely' (parallel work):      31 days: landing_zone -> ci_and_iac -> rider_stream -> feature_tables
Monte Carlo over 5,000 runs:  P10 35  P50 39  P85 44  P95 46 days
```

The "most likely" critical path (31 days) is below even the P10. Pessimistic tails add up along dependency chains; optimistic ones don't. **Commit to P85, plan to P50, and say both.**

## 3. People and the critical path

```
1 engineer(s):   75 working days
2 engineer(s):   42
3 engineer(s):   36
4 engineer(s):   31
6 engineer(s):   31
```

From 1 to 3 people saves most of the time. From 4 people on, the critical path is the floor: more people don't help unless tasks on it can be split. Real teams also pay onboarding and coordination costs (Brooks's law: adding people to a late project makes it later).

## 4. Phases that deliver value

Cut the roadmap so **each phase ends with something a named user can use**:

```
Phase 1: Finance gets daily net revenue          (landing zone, CI/IaC, CDC, Silver, Gold)   P50 day 29 / P85 day 32
Phase 2: reconciliation + city ops live dashboard (recon, rider stream, dashboard, catalog)    P50 day 36 / P85 day 40
Phase 3: data science features + golden path      (features, golden-path kit)                  P50 day 40 / P85 day 44
```

These dates assume every independent task can run in parallel. The mini project reruns them for a team of 3 (phase 3 moves to P50 day 42, P85 day 46).

Phases make value arrive early, let you learn and re-plan, and give stakeholders a reason to keep funding the work. A phase with no user ("infrastructure phase, 3 months") is a risk: it can be cancelled with nothing to show.

## 5. Estimation habits
- **Break tasks down** until each is under about 10 days; uncertainty hides in big tasks.
- **Estimate with the people doing the work**, and compare with past projects (reference class).
- **List assumptions and dependencies** on other teams. Waiting on a firewall change is often the critical path.
- **Re-estimate every phase.** A roadmap is a forecast, not a promise.
- **Add explicit buffer at the end**, visible, rather than padding every task.

## Interview angle
"How long will the migration take?" Break it down, give three-point estimates, find the critical path, give a range (P50 and P85) for a stated team size, and deliver in phases that each give a user something. Explain why more people don't shorten the critical path.

---

**Next:** [06 · Reviewing Other Engineers' Designs and Code](06-reviewing-designs-and-code.md)
