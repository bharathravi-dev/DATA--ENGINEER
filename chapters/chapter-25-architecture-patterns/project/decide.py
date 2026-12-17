"""Weighted decision matrix with a sensitivity check (lessons 07 and 12).

A decision file (YAML) lists criteria with weights and options with 1-5 scores per criterion.
The interesting output is not the winner but whether the winner is ROBUST: does it change
if any single weight moves by +/-30%? If yes, that criterion is where the real debate is.

Usage: python decide.py decisions/stream_engine.yaml
"""
import sys
from pathlib import Path

import yaml


def load(path):
    d = yaml.safe_load(Path(path).read_text())
    validate(d)
    return d


def validate(d):
    crit = d["criteria"]
    for name, opt in d["options"].items():
        missing = set(crit) - set(opt["scores"])
        extra = set(opt["scores"]) - set(crit)
        if missing or extra:
            raise ValueError(f"{name}: missing {sorted(missing)} extra {sorted(extra)}")
        for c, s in opt["scores"].items():
            if not 1 <= s <= 5:
                raise ValueError(f"{name}.{c}: score {s} not in 1..5")
    return True


def scores(d, weights=None):
    w = weights or {c: v["weight"] for c, v in d["criteria"].items()}
    tot = sum(w.values())
    out = {}
    for name, opt in d["options"].items():
        if any(opt["scores"][c] < d["criteria"][c].get("minimum", 1) for c in d["criteria"]):
            out[name] = None                                    # fails a hard requirement
            continue
        out[name] = round(sum(w[c] * opt["scores"][c] for c in w) / tot, 3)
    return out


def winner(sc):
    ok = {k: v for k, v in sc.items() if v is not None}
    return max(ok, key=ok.get) if ok else None


def sensitivity(d, swing=0.3):
    """For each criterion, scale its weight by (1-swing) and (1+swing); report winner flips."""
    base_w = {c: v["weight"] for c, v in d["criteria"].items()}
    base = winner(scores(d))
    flips = []
    for c in base_w:
        for f in (1 - swing, 1 + swing):
            w = dict(base_w)
            w[c] = base_w[c] * f
            win = winner(scores(d, w))
            if win != base:
                flips.append((c, f, win))
    return base, flips


def report(d, out=print):
    sc = scores(d)
    base, flips = sensitivity(d)
    out(f"Decision: {d['question']}")
    crit = list(d["criteria"])
    nw = max(len(n) for n in d["options"]) + 2
    out("  " + f"{'option':<{nw}}" + "".join(f"{c[:10]:>11}" for c in crit) + f"{'score':>8}")
    out("  " + f"{'(weight)':<{nw}}" + "".join(f"{d['criteria'][c]['weight']:>11}" for c in crit))
    for name, opt in d["options"].items():
        s = sc[name]
        out("  " + f"{name:<{nw}}" + "".join(f"{opt['scores'][c]:>11}" for c in crit)
            + (f"{s:>8.2f}" if s is not None else f"{'FAILS':>8}"))
    failed = [n for n, s in sc.items() if s is None]
    if failed:
        out(f"  fails a minimum: {failed}")
    out(f"  winner: {base}")
    if flips:
        for c, f, w in flips:
            out(f"  NOT ROBUST: weight of '{c}' x{f:.1f} -> winner becomes {w}")
    else:
        out("  robust: no single weight change of +/-30% changes the winner")
    return base, flips


if __name__ == "__main__":
    report(load(sys.argv[1]))
