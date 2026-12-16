"""Evaluation helpers: metrics, a rules baseline, a TF-IDF baseline and an eval gate."""
from __future__ import annotations

import asyncio
import random

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, recall_score

from ai_pipeline import Cache, classify_texts
from common import CATEGORIES

GATE = {"macro_f1": 0.90, "min_class_recall": 0.85, "refund_recall": 0.95}


def gold_set(reviews: list[dict], per_class: int = 50, seed: int = 7) -> list[dict]:
    """Stratified sample: what a team would hand-label once and keep frozen."""
    rnd = random.Random(seed)
    out = []
    for c in CATEGORIES:
        pool = [r for r in reviews if r["gold_category"] == c]
        out += rnd.sample(pool, min(per_class, len(pool)))
    return sorted(out, key=lambda r: r["review_id"])


def rules_label(text: str) -> str:
    t = text.lower()
    for cat, words in [("late_delivery", ["late", "slow"]), ("food_quality", ["stale", "bland", "cold"]),
                       ("wrong_or_missing", ["missing", "wrong"]), ("rider", ["rider"]),
                       ("app_payment", ["app", "payment", "upi"]), ("praise", ["good", "great", "loved", "best"])]:
        if any(w in t for w in words):
            return cat
    return "food_quality"


def tfidf_model(train: list[dict]):
    vec = TfidfVectorizer(ngram_range=(1, 2), min_df=2)
    x = vec.fit_transform([r["text"] for r in train])
    clf = LogisticRegression(max_iter=2000).fit(x, [r["gold_category"] for r in train])
    return lambda texts: list(clf.predict(vec.transform(texts)))


def llm_labels(llm, texts: list[str], version: str = "v1") -> list[dict | None]:
    labels, _, _ = asyncio.run(classify_texts(llm, texts, Cache(), version))
    return [labels.get(t) for t in texts]


def metrics(gold: list[str], pred: list[str]) -> dict:
    rec = recall_score(gold, pred, labels=CATEGORIES, average=None, zero_division=0)
    return {"accuracy": accuracy_score(gold, pred),
            "macro_f1": f1_score(gold, pred, labels=CATEGORIES, average="macro", zero_division=0),
            "recall": dict(zip(CATEGORIES, rec)),
            "confusion": confusion_matrix(gold, pred, labels=CATEGORIES)}


def gate(m: dict, refund_recall: float | None = None) -> tuple[bool, list[str]]:
    fails = []
    if m["macro_f1"] < GATE["macro_f1"]:
        fails.append(f"macro_f1 {m['macro_f1']:.3f} < {GATE['macro_f1']}")
    for c, r in m["recall"].items():
        if r < GATE["min_class_recall"]:
            fails.append(f"recall[{c}] {r:.2f} < {GATE['min_class_recall']}")
    if refund_recall is not None and refund_recall < GATE["refund_recall"]:
        fails.append(f"refund_recall {refund_recall:.2f} < {GATE['refund_recall']}")
    return not fails, fails
