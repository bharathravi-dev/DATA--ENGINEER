# 03: Evaluating LLM Outputs

> An LLM label is a column produced by a model you didn't train and can't fully test. Treat it like any other data-quality problem: a frozen gold set, a cheap baseline, per-class metrics, and a gate that blocks changes that make things worse.

**Code:** [project/evals.py](project/evals.py), [project/labs/lab_03_evaluation.py](project/labs/lab_03_evaluation.py) · **Output:** [results/lab_03_evaluation.txt](project/results/lab_03_evaluation.txt)

---

## 1. The lab
```
Gold set: 300 reviews, 50 per category (frozen, hand-labelled)
Gate: {'macro_f1': 0.9, 'min_class_recall': 0.85, 'refund_recall': 0.95}
system                         accuracy  macro_f1  worst_class    worst_recall  refund_recall  gate
rules (keywords)               0.550     0.565     praise         0.28          -              FAIL
tf-idf + logistic regression   1.000     1.000     late_delivery  1.00          -              PASS
claude-opus-5-5 (simulated)    0.953     0.957     late_delivery  0.92          1.00           PASS
claude-sonnet-5-5 (simulated)  0.933     0.934     app_payment    0.90          1.00           PASS
claude-haiku-5-5 (simulated)   0.900     0.905     app_payment    0.78          1.00           FAIL
```
Three lessons in one table:
1. **Run a cheap baseline first.** Keyword rules fail badly (sarcasm like "Great, only 70 minutes late" reads as praise). A TF-IDF model trained on 600 labelled reviews scores 1.000, because this data is template-generated and the model memorises the templates. Real reviews are messier, but the habit holds: if a classic model already passes the gate, it is cheaper, faster and deterministic.
2. **Look at the worst class, not the average.** The simulated Haiku has 0.90 accuracy but only 0.78 recall on payment complaints. The gate fails it.
3. **Make the gate about what the business needs.** Refund requests trigger money; the gate asks for 0.95 recall on them.

## 2. Building a gold set
| Step | Practice |
|---|---|
| Sample | Stratified by class (50 each here), plus known hard cases: sarcasm, mixed reviews, other languages |
| Label | Two people label independently; disagreements are discussed and written into labelling rules |
| Freeze | Version it (`gold_v3.parquet`); never tune a prompt on the same rows you report on |
| Size | 200–500 rows catches big regressions; per-class metrics need at least ~30 per class |
| Refresh | Add rows from production mistakes and new topics every month or quarter |

## 3. Metrics that matter
- **Accuracy:** share correct. Misleading when classes are imbalanced.
- **Per-class recall:** of the true `rider` complaints, how many did we catch?
- **Precision:** of the reviews we called `rider`, how many were?
- **Macro F1:** average F1 across classes, so small classes count as much as big ones.
- **Confusion matrix:** where mistakes go. Here `food_quality` leaks into `wrong_or_missing` (4) and `late_delivery` into `food_quality` (3), which tells you which definitions to sharpen.

For extraction (dish, amount, order id) use field-level exact match and null-rate. For free text (summaries) use a rubric scored by people or by an LLM judge (section 6).

## 4. The eval gate in CI
```
== Prompt v2 candidate (adds 'be concise'; simulated side effect on rider reviews) ==
v2 accuracy 0.840 (v1 0.953); gate FAIL: ['macro_f1 0.840 < 0.9', 'recall[rider] 0.42 < 0.85']
rider recall 0.98 -> 0.42; the change is blocked before deploy.
```
Every change to the prompt, model, label list or parsing code runs the gold set first. It costs 300 calls (cents), not a full backfill (lab 02 run 4: $1.47 for 2,000 rows, so about $740 for a million). The mini project does exactly this: a candidate is scored on the gold sample only, and published only if it passes.

```python
GATE = {"macro_f1": 0.90, "min_class_recall": 0.85, "refund_recall": 0.95}
ok, fails = gate(metrics(gold, predicted), refund_recall)
if not ok:
    sys.exit("eval gate failed: " + "; ".join(fails))      # CI job fails, deploy stops
```

## 5. Confidence routing
```
threshold  auto_labelled  accuracy_on_auto  to_humans
0.0        99%            0.960             2
0.6        97%            0.986             10
0.7        46%            0.978             162
```
Accept labels above a threshold automatically and send the rest to people. Choose the threshold on the gold set: here 0.6 removes most mistakes for 3% human review. Self-reported confidence is only a rough signal; check that it actually separates right from wrong on your data (above 0.7 accuracy does not improve, it just sends more to people).

## 6. LLM-as-judge (not run here)
For summaries or answers you can't compare exactly, a second model scores outputs against a rubric ("Does the summary mention the refund request? yes/no"). Rules that keep it honest:
- Binary or 1–3 rubric items, not a 1–10 vibe score.
- Calibrate the judge against 50–100 human-scored examples; report agreement.
- Don't let a model grade its own output with the same prompt.
- Keep humans on a sample every week.

## 7. Monitoring in production
| Signal | Why |
|---|---|
| Label distribution per day | A sudden jump in `app_payment` is either a real outage or a broken prompt |
| DLQ rate, repair rate, retry rate | Provider or prompt problems show up here first |
| Confidence distribution | Drift in inputs (new language, new product) |
| Weekly human sample (e.g. 100 rows) | Ongoing accuracy estimate |
| Disagreement with the baseline model | Cheap drift alarm |

## Check yourself
1. Why can a prompt change raise overall accuracy and still be a bad change?
2. The TF-IDF baseline scored 1.000. Why would you not conclude "we don't need an LLM" from this lab alone?
3. How do you pick a confidence threshold, and what do you check first?

---

**Next:** [04: AI Functions in Warehouse SQL](04-ai-sql-functions-in-warehouses.md)
