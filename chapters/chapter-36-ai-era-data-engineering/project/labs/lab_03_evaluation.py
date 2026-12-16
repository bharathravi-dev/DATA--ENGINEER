"""Lab 03: evaluate LLM labels against a frozen gold set, compare baselines, gate a prompt change."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import CATEGORIES, MockLLM, make_reviews, save, table  # noqa: E402
from evals import GATE, gate, gold_set, llm_labels, metrics, rules_label, tfidf_model  # noqa: E402


def main():
    out = []
    reviews = make_reviews(2000)
    gold = gold_set(reviews)
    train = make_reviews(600, seed=99)                    # separate labelled data for the classic baseline
    texts, y = [g["text"] for g in gold], [g["gold_category"] for g in gold]
    out.append(f"Gold set: {len(gold)} reviews, {len(gold) // len(CATEGORIES)} per category (frozen, hand-labelled)")

    systems = {"rules (keywords)": [rules_label(t) for t in texts],
               "tf-idf + logistic regression": tfidf_model(train)(texts)}
    llm_rows = {}
    for model in ["claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5"]:
        labs = llm_labels(MockLLM(model), texts)
        llm_rows[model] = labs
        systems[f"{model} (simulated)"] = [lb["category"] if lb else "none" for lb in labs]

    rows = []
    for name, pred in systems.items():
        m = metrics(y, pred)
        refund = None
        if name.startswith("claude"):
            labs = llm_rows[name.split(" ")[0]]
            pos = [i for i, g in enumerate(gold) if g["gold_refund"]]
            refund = sum(1 for i in pos if labs[i] and labs[i]["refund_requested"]) / len(pos)
        ok, fails = gate(m, refund)
        rows.append(dict(system=name, accuracy=f"{m['accuracy']:.3f}", macro_f1=f"{m['macro_f1']:.3f}",
                         worst_class=min(m["recall"], key=m["recall"].get),
                         worst_recall=f"{min(m['recall'].values()):.2f}",
                         refund_recall="-" if refund is None else f"{refund:.2f}", gate="PASS" if ok else "FAIL"))
    out.append(f"\nGate: {GATE}\n" + table(rows))

    m = metrics(y, systems["claude-opus-5-5 (simulated)"])
    out.append("\nConfusion matrix, claude-opus-5-5 (simulated); rows = gold, cols = predicted")
    short = [c[:9] for c in CATEGORIES]
    out.append(table([(c[:9], *map(str, r)) for c, r in zip(CATEGORIES, m["confusion"])], ["gold\\pred", *short]))

    # A prompt change that quietly hurts one class: the gate must catch it before deploy
    out.append("\n== Prompt v2 candidate (adds 'be concise'; simulated side effect on rider reviews) ==")
    v2 = llm_labels(MockLLM("claude-opus-5-5", bias={"rider": "late_delivery"}), texts, version="v2")
    m2 = metrics(y, [lb["category"] if lb else "none" for lb in v2])
    ok, fails = gate(m2)
    out.append(f"v2 accuracy {m2['accuracy']:.3f} (v1 {m['accuracy']:.3f}); gate {'PASS' if ok else 'FAIL'}: {fails}")
    out.append(f"rider recall {m['recall']['rider']:.2f} -> {m2['recall']['rider']:.2f}; the change is blocked before deploy.")
    out.append("Note: the gold set is template-generated, so TF-IDF memorises it. Real reviews are messier;"
               " always run the cheap baseline first, and keep the LLM only if it beats the baseline on the gate.")

    # Confidence routing: auto-accept above a threshold, send the rest to people
    out.append("\n== Confidence routing (claude-opus-5-5, simulated) ==")
    labs = llm_rows["claude-opus-5-5"]
    rows = []
    for th in (0.0, 0.6, 0.7, 0.8):
        keep = [(lb, g) for lb, g in zip(labs, gold) if lb and lb["confidence"] >= th]
        acc = sum(lb["category"] == g["gold_category"] for lb, g in keep) / len(keep)
        rows.append(dict(threshold=th, auto_labelled=f"{len(keep) / len(gold):.0%}", accuracy_on_auto=f"{acc:.3f}",
                         to_humans=len(gold) - len(keep)))
    out.append(table(rows))
    text = "\n".join(out)
    print(text)
    save("lab_03_evaluation.txt", text)


if __name__ == "__main__":
    main()
