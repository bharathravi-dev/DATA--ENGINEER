#!/usr/bin/env bash
# Phase 6 validation for the Database Architect's Handbook (see DB_HANDBOOK_PROMPT.md §7).
# Run from anywhere:  bash validate.sh
# Needs only bash, git and python3 (standard library). Exit code 0 = all checks pass.
set -u
cd "$(dirname "$0")" || exit 2
fail=0

echo "== 1. Every command file has a matching guide =="
missing=0
for f in sql/*.md nosql/*.md warehouses/*.md vector/*.md; do
  d="${f%.md}"
  [ -f "$d/README.md" ] || { echo "MISSING GUIDE: $d/README.md"; missing=$((missing+1)); }
done
echo "missing guides: $missing"
[ "$missing" -eq 0 ] || fail=1

echo
echo "== 2. Every guide has all required sections =="
bad=0
for g in */*/README.md; do
  for s in "Efficiency at a Glance" "## A\." "## B\." "## C\." "## D\." "## E\." "## F\." "## G\." "## H\." "## I\." "## J\." "## K\." "## L\." "## M\." "## N\." "## O\." "Last verified"; do
    grep -q "$s" "$g" || { echo "$g missing: $s"; bad=$((bad+1)); }
  done
  if grep -q "Planned: not written yet" "$g"; then
    echo "$g still has 'Planned: not written yet' stubs"; bad=$((bad+1))
  fi
done
echo "section problems: $bad"
[ "$bad" -eq 0 ] || fail=1

echo
echo "== 3. Command files untouched (git) =="
changed=$(git status --porcelain -- 'sql/*.md' 'nosql/*.md' 'warehouses/*.md' 'vector/*.md' | grep -v '/README.md' || true)
if [ -n "$changed" ]; then echo "$changed"; fail=1; else echo "Command files unchanged"; fi

echo
echo "== 4. Broken relative links =="
python3 - <<'PY' || fail=1
import os, re, sys
link = re.compile(r'\]\(([^)\s]+)(?:\s+"[^"]*")?\)')
broken = 0
for root, _, files in os.walk('.'):
    for name in files:
        if not name.endswith('.md'):
            continue
        path = os.path.join(root, name)
        in_code = False
        with open(path, encoding='utf-8') as fh:
            for n, line in enumerate(fh, 1):
                if line.lstrip().startswith('```'):
                    in_code = not in_code
                    continue
                if in_code:
                    continue
                for target in link.findall(line):
                    if re.match(r'^[a-z][a-z0-9+.-]*:', target) or target.startswith('#'):
                        continue
                    if '<' in target:   # template placeholder such as ../<db>.md
                        continue
                    t = target.split('#', 1)[0]
                    if not os.path.exists(os.path.normpath(os.path.join(root, t))):
                        print(f"{path}:{n}: {target}")
                        broken += 1
print(f"broken links: {broken}")
sys.exit(1 if broken else 0)
PY

echo
echo "== 5. Open verification items =="
for g in */*/README.md; do
  printf '%4s  %s\n' "$(grep -c '⚠️ VERIFY' "$g")" "$g"
done
echo "total: $(cat */*/README.md | grep -c '⚠️ VERIFY')"

echo
[ "$fail" -eq 0 ] && echo "RESULT: PASS" || echo "RESULT: FAIL (see above)"
exit "$fail"
