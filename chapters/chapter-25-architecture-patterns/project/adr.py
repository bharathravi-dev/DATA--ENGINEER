"""A tiny Architecture Decision Record tool (lesson 08).

  python adr.py new "Use Delta Lake as the table format" [--dir adrs]
  python adr.py lint [--dir adrs]                 exit 1 if any ADR breaks a rule
  python adr.py supersede 2 5 [--dir adrs]        ADR 2 is replaced by ADR 5 (updates both files)
  python adr.py index [--dir adrs]                writes adrs/README.md, a table of all ADRs

Format: Michael Nygard's ADR (context, decision, consequences) plus an explicit 'Options considered'.
"""
import argparse
import re
import sys
from datetime import date
from pathlib import Path

SECTIONS = ["Context", "Options considered", "Decision", "Consequences"]
STATUS = re.compile(r"^(Proposed|Accepted|Rejected|Deprecated|Superseded by ADR-(\d{4}))$")
TEMPLATE = """# ADR {num:04d}: {title}

- Status: Proposed
- Date: {today}
- Deciders: <names or teams>

## Context
<What is the problem? What forces are at play: requirements, constraints, team, budget, deadlines?>

## Options considered
- **<Option A>**: <one line, with its main pro and con>
- **<Option B>**: <one line>

## Decision
We will use **<Option A>** because <the one or two reasons that decided it>.

## Consequences
### Positive
- <what gets easier>

### Negative
- <what gets harder, what it costs, what we must now watch>
"""


def slug(title):
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:60]


def files(folder):
    return sorted(p for p in Path(folder).glob("[0-9][0-9][0-9][0-9]-*.md"))


def new(folder, title, today=None):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    nums = [int(p.name[:4]) for p in files(folder)]
    num = max(nums, default=0) + 1
    path = folder / f"{num:04d}-{slug(title)}.md"
    path.write_text(TEMPLATE.format(num=num, title=title, today=today or date.today().isoformat()))
    return path


def parse(path):
    text = Path(path).read_text()
    meta = dict(re.findall(r"^- (Status|Date|Deciders): (.*)$", text, re.M))
    head = re.search(r"^# ADR (\d{4}): (.+)$", text, re.M)
    secs = {}
    for m in re.finditer(r"^## (.+?)\n(.*?)(?=^## |\Z)", text, re.M | re.S):
        secs[m.group(1).strip()] = m.group(2).strip()
    return dict(text=text, meta=meta, num=head.group(1) if head else None,
                title=head.group(2) if head else None, sections=secs)


def lint_one(path, all_nums):
    p = parse(path)
    errs = []
    if not p["num"]:
        return ["first line must be '# ADR NNNN: Title'"]
    if p["num"] != Path(path).name[:4]:
        errs.append(f"heading number {p['num']} does not match file name")
    st = p["meta"].get("Status", "")
    m = STATUS.match(st)
    if not m:
        errs.append(f"status '{st}' must be Proposed/Accepted/Rejected/Deprecated/Superseded by ADR-NNNN")
    elif m.group(2) and m.group(2) not in all_nums:
        errs.append(f"superseded by ADR-{m.group(2)}, which does not exist")
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", p["meta"].get("Date", "")):
        errs.append("date must be YYYY-MM-DD")
    for s in SECTIONS:
        body = p["sections"].get(s, "")
        if not body or "<" in body and ">" in body and re.search(r"<[^>]+>", body):
            errs.append(f"section '{s}' is missing or still has template placeholders")
    options = re.findall(r"^- \*\*(.+?)\*\*", p["sections"].get("Options considered", ""), re.M)
    if len(options) < 2:
        errs.append("list at least two options (a decision with one option is not a decision)")
    decision = p["sections"].get("Decision", "")
    if options and not any(o.lower() in decision.lower() for o in options):
        errs.append("decision does not name any of the options considered")
    cons = p["sections"].get("Consequences", "")
    if "### Negative" not in cons or not re.search(r"### Negative\s*\n\s*- \S", cons):
        errs.append("consequences need a '### Negative' list: every choice has a cost")
    return errs


def lint(folder, out=print):
    fs = files(folder)
    nums = {p.name[:4] for p in fs}
    bad = 0
    for f in fs:
        errs = lint_one(f, nums)
        out(f"  {'FAIL' if errs else 'ok  '} {f.name}")
        for e in errs:
            out(f"       - {e}")
        bad += bool(errs)
    return bad


def supersede(folder, old, new_):
    fs = {int(p.name[:4]): p for p in files(folder)}
    o, n = fs[old], fs[new_]
    o.write_text(re.sub(r"^- Status: .*$", f"- Status: Superseded by ADR-{new_:04d}", o.read_text(), count=1, flags=re.M))
    t = n.read_text()
    if f"Supersedes: ADR-{old:04d}" not in t:
        t = re.sub(r"^(- Date: .*)$", rf"\1\n- Supersedes: ADR-{old:04d}", t, count=1, flags=re.M)
    n.write_text(t)


def index(folder):
    rows = ["# Architecture Decision Records", "", "| ADR | Title | Status | Date |", "|---|---|---|---|"]
    for f in files(folder):
        p = parse(f)
        rows.append(f"| [{p['num']}]({f.name}) | {p['title']} | {p['meta'].get('Status', '?')} | {p['meta'].get('Date', '?')} |")
    (Path(folder) / "README.md").write_text("\n".join(rows) + "\n")
    return "\n".join(rows)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["new", "lint", "supersede", "index"])
    ap.add_argument("args", nargs="*")
    ap.add_argument("--dir", default=str(Path(__file__).resolve().parent / "adrs"))
    a = ap.parse_args()
    if a.cmd == "new":
        print(new(a.dir, " ".join(a.args)))
    elif a.cmd == "lint":
        sys.exit(1 if lint(a.dir) else 0)
    elif a.cmd == "supersede":
        supersede(a.dir, int(a.args[0]), int(a.args[1]))
    else:
        print(index(a.dir))
