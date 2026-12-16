"""Lab 05: text-to-SQL safely. Guard model-written SQL, score it by execution accuracy,
and compare with a semantic layer that compiles governed metrics to SQL.

The model_sql answers are hand-written fixtures that imitate common mistakes (labelled as such).
"""
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import connect, save, table  # noqa: E402
from foodrun_db import build_warehouse  # noqa: E402
from semantic import SemanticError, compile_query  # noqa: E402
from sql_guard import GuardError, guard  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def result_set(con, sql):
    rows = con.execute(sql).fetchall()
    norm = [tuple(round(v, 2) if isinstance(v, float) else v for v in r) for r in rows]
    return sorted(norm, key=repr)


def main():
    out = []
    con = connect()
    build_warehouse(con)
    cases = yaml.safe_load((ROOT / "fixtures/text_to_sql.yaml").read_text())
    rows, tally = [], {"raw_correct": 0, "raw_wrong": 0, "raw_blocked": 0, "sem_correct": 0, "sem_wrong": 0,
                       "sem_refused": 0}
    for c in cases:
        gold = result_set(con, c["gold_sql"]) if c["gold_sql"] else None
        # path 1: raw text-to-SQL through the guard
        try:
            safe = guard(c["model_sql"])
            got = result_set(con, safe)
            if gold is not None and got == gold:
                raw = "correct"
            elif gold is None:
                raw = "ran (should have refused)"
            else:
                raw = "WRONG (silent)"
        except GuardError as e:
            raw = f"blocked: {str(e)[:38]}"
        except Exception as e:  # noqa: BLE001  runtime error in the database
            raw = f"error: {type(e).__name__}"
        # path 2: semantic layer
        if c["semantic"] is None:
            sem = "refused: not in layer"
        else:
            try:
                got = result_set(con, compile_query(c["semantic"]))
                sem = "correct" if got == gold else "WRONG"
            except SemanticError as e:
                sem = f"refused: {e}"
        tally["raw_correct"] += raw == "correct"
        tally["raw_wrong"] += raw.startswith(("WRONG", "ran", "error"))
        tally["raw_blocked"] += raw.startswith("blocked")
        tally["sem_correct"] += sem == "correct"
        tally["sem_wrong"] += sem.startswith("WRONG")
        tally["sem_refused"] += sem.startswith("refused")
        rows.append(dict(id=c["id"], question=c["question"][:44], raw_sql_path=raw, semantic_path=sem))
    out.append(table(rows))
    n = len(cases)
    out.append(f"\nRaw text-to-SQL (guarded): {tally['raw_correct']}/{n} correct, {tally['raw_wrong']} wrong answers "
               f"returned silently, {tally['raw_blocked']} blocked by guardrails")
    out.append(f"Semantic layer:            {tally['sem_correct']}/{n} correct, {tally['sem_wrong']} wrong, "
               f"{tally['sem_refused']} refused (asked for something the layer does not define)")
    out.append("\nGuard rewrite example (adds a LIMIT):\n  in : SELECT * FROM orders\n  out: " + guard("SELECT * FROM orders"))
    out.append("\nThe dangerous failures are the silent ones: SQL that runs and returns a plausible wrong number.")
    out.append("q11/q12 show the trade-off: the layer refuses until someone adds a weekend dimension or refund metric.")
    text = "\n".join(out)
    print(text)
    save("lab_05_text_to_sql.txt", text)


if __name__ == "__main__":
    main()
