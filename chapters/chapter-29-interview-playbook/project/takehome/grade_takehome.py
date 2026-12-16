"""Score a take-home submission folder against the rubric reviewers actually use.

    python takehome/grade_takehome.py takehome/template
    python takehome/grade_takehome.py path/to/your/submission

It checks what a reviewer checks in the first 10 minutes. It can't judge design
quality; lesson 08 lists what a human reviewer looks at beyond this.
"""
from __future__ import annotations

import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

SECTIONS = ["problem", "assumption", "how to run", "design", "data quality", "trade-off", "next"]
SECRET = re.compile(r"(AKIA[0-9A-Z]{16}|password\s*=\s*['\"][^'\"]+['\"]|secret\s*=\s*['\"][^'\"]+['\"]|"
                    r"token\s*=\s*['\"][A-Za-z0-9_\-]{12,}['\"])", re.I)


@dataclass
class Item:
    name: str
    points: int
    got: int
    note: str = ""


def code_files(root: Path) -> list[Path]:
    return [p for p in root.rglob("*.py") if ".venv" not in p.parts and "__pycache__" not in p.parts]


def grade(root: Path, run_tests: bool = True) -> list[Item]:
    items: list[Item] = []
    readme = next((p for p in root.iterdir() if p.name.lower() == "readme.md"), None)
    text = readme.read_text(encoding="utf-8").lower() if readme else ""
    have = [s for s in SECTIONS if s in text]
    items.append(Item("README sections", 25, round(25 * len(have) / len(SECTIONS)),
                      "missing: " + ", ".join(sorted(set(SECTIONS) - set(have))) if len(have) < len(SECTIONS) else ""))

    files = code_files(root)
    code = "\n".join(p.read_text(encoding="utf-8", errors="ignore") for p in files)
    tests = [p for p in files if p.name.startswith("test_")]
    n_tests = sum(len(re.findall(r"^def test_", p.read_text(encoding="utf-8"), re.M)) for p in tests)
    items.append(Item("Tests written (3+)", 10, 10 if n_tests >= 3 else 3 * n_tests, f"{n_tests} tests"))

    passed = 0
    note = "no tests to run"
    if run_tests and tests:
        r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", str(root)],
                           capture_output=True, text=True, timeout=300, cwd=root)
        passed = 15 if r.returncode == 0 else 0
        note = (r.stdout.strip().splitlines() or ["?"])[-1]
    items.append(Item("Tests pass", 15, passed, note))

    req = root / "requirements.txt"
    pinned = req.exists() and all("==" in l for l in req.read_text().splitlines() if l.strip() and not l.startswith("#"))
    items.append(Item("Dependencies pinned", 5, 5 if pinned else 0))

    leaks = SECRET.findall(code)
    items.append(Item("No hard-coded secrets", 10, 0 if leaks else 10, f"{len(leaks)} found" if leaks else ""))

    idem_doc = any(w in text for w in ("idempot", "rerun", "re-run"))
    idem_test = bool(re.search(r"def test_\w*(idempot|rerun)", code))
    items.append(Item("Rerun safety explained and tested", 10, 5 * idem_doc + 5 * idem_test))

    dq = any(w in code.lower() for w in ("quarantine", "reject", "dead_letter", "bad_row"))
    items.append(Item("Bad data handled (not dropped silently)", 10, 10 if dq else 0))

    items.append(Item("Logging, not only print", 5, 5 if "import logging" in code else 0))
    sample = any(p.name.startswith("sample_output") for p in root.iterdir())
    items.append(Item("Sample output included", 5, 5 if sample else 0))
    gi = root / ".gitignore"
    items.append(Item(".gitignore for outputs and venv", 5,
                      5 if gi.exists() and ".venv" in gi.read_text() else 0))
    return items


def report(items: list[Item]) -> int:
    total = sum(i.got for i in items)
    for i in items:
        print(f"{i.got:>3}/{i.points:<3} {i.name}{'  (' + i.note + ')' if i.note else ''}")
    print(f"TOTAL {total}/100  {'strong' if total >= 85 else 'ok' if total >= 65 else 'weak'}")
    return total


if __name__ == "__main__":
    report(grade(Path(sys.argv[1]).resolve()))
