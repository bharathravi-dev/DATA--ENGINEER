"""Lab 08: run static checks over AI-generated SQL and PySpark before a person reviews it."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from code_review import review_file  # noqa: E402
from common import save, table  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def main():
    out, rows, verdicts = [], [], []
    for f in sorted((ROOT / "fixtures/ai_code").iterdir()):
        findings = review_file(f.name, f.read_text())
        for sev, rule, msg in findings:
            rows.append(dict(file=f.name, severity=sev, rule=rule, finding=msg))
        blocks = sum(1 for s, _, _ in findings if s == "BLOCK")
        warns = len(findings) - blocks
        verdicts.append(dict(file=f.name, block=blocks, warn=warns,
                             verdict="REJECT" if blocks else ("NEEDS REVIEW" if warns else "OK")))
    out.append(table(rows))
    out.append("\n" + table(verdicts))
    text = "\n".join(out)
    print(text)
    save("lab_08_review_ai_code.txt", text)


if __name__ == "__main__":
    main()
