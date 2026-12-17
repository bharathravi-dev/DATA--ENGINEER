# Chapter 28 project: an architect's toolkit

This chapter is about thinking and writing, so the code is small. It is a set of checks that do the mechanical part of an architect's review, so you can spend your time on judgement. It needs Python 3 and PyYAML only, and runs in seconds. Tested on 2026-12-15 with Python 3.13.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
./run_labs.sh      # 8 labs -> results/labs/*.txt
./run_local.sh     # 8 tests, the FoodRun design doc, checked solutions -> results/
```

## Layout

| Path | What |
|---|---|
| `tools/requirements_lint.py` | Flags requirements that are missing who, freshness, correctness, volume or budget, have no number, or use vague words |
| `tools/diagrams.py` | Renders a YAML model as C4 context, C4 container and data-flow diagrams (Mermaid), and checks the model |
| `tools/design_doc.py` | Design-doc linter: required sections, two or more options, numeric requirements, cost in money, risks with mitigations, phased rollout |
| `tools/plain_language.py` | Reading ease and a jargon list with plain alternatives |
| `tools/estimate.py` | Three-point estimates, critical path, scheduling with N people, Monte Carlo P50/P85 |
| `tools/review.py` | Code review findings by severity, phrased to teach |
| `tools/cost_model.py` | FoodRun platform cost at 1k, 100k, 1M and 10M orders/day (placeholder prices) |
| `models/` | FoodRun requirements, platform model, a flawed draft model, project plan, a week of requests, reference-architecture notes |
| `docs/` | A weak design doc, a good one (Finance revenue), and a flawed pull request to review |
| `labs/lab_01 … lab_08` | Requirements, diagrams, design docs, plain-language trade-offs, estimation, reviews and mentoring, stakeholders, practice ladder |
| `mini_project.py` | Writes `results/foodrun_design_doc.md` and `results/foodrun_diagrams.md`, then checks the doc; exits 1 if it fails |
| `tests/test_tools.py` | 8 checks |
| `solutions/solutions.py` | Checked solutions for exercises 2, 4, 6, 8, 10, 12, 13, 15, 17, 19 |

## Viewing the diagrams
`results/foodrun_diagrams.md` contains Mermaid diagrams. GitHub and VS Code (with a Mermaid preview extension) render them. All three were checked with mermaid-cli 11 on 2026-12-15.

## Not run here
- **Prices** in `tools/cost_model.py` are illustrative placeholders. ⚠️ VERIFY them with your provider before you put a number in front of anyone.
- **Readability scores** use a heuristic syllable counter. Use them to compare two drafts, not as an absolute grade.
