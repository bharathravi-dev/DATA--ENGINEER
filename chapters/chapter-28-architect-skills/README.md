# Chapter 28: Architect Skills Beyond Technology

> Part of the [Data Engineering Roadmap](../../DATA_ENGINEERING_ROADMAP.md#chapter-28-architect-skills-beyond-technology) (Part G: Architect). This is the last chapter.
> Previous: [Chapter 27: Platform Engineering & Operating Model](../chapter-27-platform-engineering/README.md) · Next: [Chapter 29: Interview Playbook](../chapter-29-interview-playbook/README.md) (gap-fill chapters 29–38), or back to the [roadmap](../../DATA_ENGINEERING_ROADMAP.md)
>
> **Before you start:** Finish Ch 25 to Ch 27 (and Ch 22 for system design). Needs Python and PyYAML.

## Why this chapter matters
- **Architects are judged by decisions other people can follow.** A great design that nobody understands, funds or reviews doesn't get built.
- **The hard parts aren't technical.** You have to pin down vague requirements, explain trade-offs to executives, estimate honestly, review without crushing people, and say no without losing trust. These skills separate a senior engineer from an architect.
- **They can be practised like code.** This chapter turns them into checks you can run, examples you can copy, and a capstone design doc for FoodRun.

## How this chapter is organised
Lessons 01–08 cover the six roadmap topics. Each one has a lab built on a small tool in [project/tools/](project/tools/):
- a requirements linter;
- diagrams as code (C4 and data-flow diagrams in Mermaid);
- a design-doc linter;
- a plain-language checker;
- three-point estimation with Monte Carlo and team-size scheduling;
- review findings by severity;
- request triage.

Lesson 09 is the roadmap's architect practice ladder. The mini project produces FoodRun's design doc from 1,000 to 10 million orders a day, with a cost estimate, then checks it with the same tools. Outputs from 2026-12-15 are in [project/results/](project/results/).

| File | What you'll learn | Time |
|---|---|---|
| [01-requirements-from-business-problems.md](01-requirements-from-business-problems.md) ⭐⭐ | Who, how fresh, how correct, how big, what budget, as numbers | 45 min |
| [02-c4-and-data-flow-diagrams.md](02-c4-and-data-flow-diagrams.md) ⭐⭐ | C4 levels, data-flow diagrams, diagrams as code | 45 min |
| [03-writing-design-docs.md](03-writing-design-docs.md) ⭐⭐ | The sections, a weak and a good example, the review process | 1 hr |
| [04-explaining-tradeoffs-to-non-technical-people.md](04-explaining-tradeoffs-to-non-technical-people.md) ⭐⭐ | Same decision for engineers and the CFO, measured | 30 min |
| [05-estimation-and-phased-roadmaps.md](05-estimation-and-phased-roadmaps.md) ⭐⭐ | Three-point estimates, critical path, P50/P85, phases | 45 min |
| [06-reviewing-designs-and-code.md](06-reviewing-designs-and-code.md) ⭐⭐ | Severity, comments that teach, design review checklist | 45 min |
| [07-mentoring-juniors.md](07-mentoring-juniors.md) ⭐ | Growth plans, ways to mentor, scaling it | 30 min |
| [08-stakeholders-and-saying-no.md](08-stakeholders-and-saying-no.md) ⭐⭐ | Stakeholder maps, triage, saying no with an alternative | 45 min |
| [09-architect-practice-ladder.md](09-architect-practice-ladder.md) ⭐⭐ | Portfolio redraw + ADRs, reference-architecture critique, certifications | 30 min |
| [10-mini-project-foodrun-design-doc.md](10-mini-project-foodrun-design-doc.md) ⭐⭐⭐ | **Mini project:** FoodRun design doc, 1k to 10M orders/day, with cost | 3 hrs |
| [11-exercises.md](11-exercises.md) | 20 exercises | |
| [12-solutions.md](12-solutions.md) | Solutions (10 checked by code) | |
| [13-interview-questions.md](13-interview-questions.md) | 32 questions with answers | |
| [14-practice-plan-and-checklist.md](14-practice-plan-and-checklist.md) | 3-week plan, roadmap checklist, what comes next | |

## How to use this chapter
1. `cd project && python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt` (PyYAML and pytest only).
2. `./run_labs.sh` runs the 8 labs (seconds).
3. `./run_local.sh` runs the 8 tests, writes the FoodRun design doc and runs the checked solutions.
4. Most of the work is writing: do the exercises in your own words and get someone to review them.

## Where this connects
| Earlier | This chapter uses |
|---|---|
| Ch 22: system design interviews | Requirements, estimation, diagrams |
| Ch 24: behavioural answers | Stories for reviews, mentoring and saying no |
| Ch 25: architecture patterns, ADRs | Options and decisions in the design doc |
| Ch 26: NFRs, capacity, cost | The numbers in requirements and the cost model |
| Ch 27: platform and governance | Golden paths in reviews and mentoring, triage of platform requests |

## Key references
| Resource | Why |
|---|---|
| [The C4 model](https://c4model.com/) (Simon Brown) | Diagram levels and notation |
| [Mermaid flowcharts](https://mermaid.js.org/syntax/flowchart.html) | The diagram-as-code syntax used in lab 02 |
| [Conventional Comments](https://conventionalcomments.org/) | Review comment labels |
| *The Software Architect Elevator* (Gregor Hohpe) | Communicating between engineering and executives |
| *Fundamentals of Software Architecture* (Richards, Ford) | Architecture characteristics, trade-offs, soft skills |
| *Staff Engineer* (Will Larson) and [staffeng.com](https://staffeng.com/) | Influence without authority, writing, mentoring |
| *The Mythical Man-Month* (Fred Brooks) | Why adding people to a late project makes it later |
| [Design Docs at Google](https://www.industrialempathy.com/posts/design-docs-at-google/) (Malte Ubl) | What a design doc is for and how it's reviewed |
