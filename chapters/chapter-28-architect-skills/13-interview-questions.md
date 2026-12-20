# 13 · Interview Questions: Architect Skills Beyond Technology

Architect interviews test judgement and communication as much as technology. Many of these are behavioural: answer with a real example (situation, what you did, the result with a number, what you learned), as practised in Ch 24.

## Requirements
1. **The business asks for "real-time". What do you do?** Ask who uses it and for which decision; get freshness with a percentile, correctness, volume, budget, all as numbers; offer options with prices; write it back.
2. **How do you find the real requirement behind a request?** Ask what decision changes and what being wrong or late costs. "Every second" usually turns out to mean "by lunch".
3. **What are non-functional requirements and why do they decide architecture?** Scale, freshness, reliability, security, cost. Two systems with the same features but different NFRs look nothing alike (Ch 26).
4. **How do you handle conflicting requirements from two teams?** Make the conflict explicit with numbers and costs, look for a design that serves both (shared Silver, different Gold), and if one must win, the person who owns both priorities decides, in writing.

## Diagrams and design docs
5. **What is the C4 model?** Four zoom levels with fixed meanings: context, containers, components, code. Most designs need levels 1–2.
6. **What makes a diagram good?** Title, legend, one level, every box named with technology and owner, every arrow labelled with data and protocol, no orphans.
7. **Why a data-flow diagram as well as C4?** It shows what data moves, how much and how sensitive. Security and cost discussions need it.
8. **What goes in a design doc?** Summary, context, goals and non-goals, numeric requirements, at least two options, decision, architecture, cost, risks with mitigations, phased rollout, open questions.
9. **Why are non-goals important?** They stop scope creep and tell reviewers what not to worry about.
10. **Design doc vs ADR?** The doc explores a problem and options; an ADR records one decision with its context and consequences, briefly, and is never edited, only superseded.
11. **How long should a design doc be?** As short as the decision allows: usually 2–6 pages plus appendices, with a summary a busy reader can act on.

## Explaining trade-offs
12. **Explain batch vs streaming to a CFO.** Morning newspaper vs live TV: the paper is cheap and complete; live TV costs a crew all day. Then the two numbers: cost and when the data is ready.
13. **How do you present a recommendation to executives?** Their goal, two or three options with money/time/risk, the recommendation and main reason, what would change it, the ask.
14. **An executive disagrees with your recommendation. What do you do?** Find out what they know that you don't (often a business constraint). Restate their concern, show the numbers again, and agree on what evidence would settle it. If they own the decision, record it and make it work.

## Estimation and roadmaps
15. **How do you estimate a large project?** Break it into tasks under ~10 days, three-point estimates with the team, dependencies and critical path, a Monte Carlo or PERT range, P50 and P85 for a stated team size.
16. **Why not just add people to finish faster?** The critical path is a floor, and new people need onboarding and coordination (Brooks's law).
17. **How do you phase a platform build?** Each phase ends with something a named user uses, with exit criteria. Avoid phases that deliver only infrastructure.
18. **Your project is slipping. What do you do?** Tell stakeholders early with the new range and why, offer options (cut scope, move date, add a specific skill), and re-plan the next phase.

## Reviews and mentoring
19. **How do you review a design?** Problem and requirements first, then alternatives, NFRs, failure modes, operations, rollout. Lead with the few points that change the design.
20. **How do you give code review feedback?** Severity labels, blocking first, questions where the author can find the answer, reasons and links, nits grouped or automated.
21. **Tell me about a time you disagreed in a review.** (Behavioural.) Show that you argued from requirements and numbers, listened, and either changed your mind or reached a recorded decision.
22. **How do you mentor a junior engineer?** A skills matrix agreed together, two focus areas tied to real work, teaching reviews, stretch tasks with a safety net, regular check-ins.
23. **How do you spread good practice across many teams?** Golden paths, templates, design review clubs, written ADRs and runbooks, office hours.

## Stakeholders and saying no
24. **How do you prioritise requests to a platform team?** A published roadmap and intake process; score value, effort, risk and alignment; capacity left after commitments; four answers: yes, yes-if, not now, no.
25. **How do you say no to a senior leader?** Acknowledge the goal, find the need, give the reason in their terms, offer an alternative, and name who can change the priority. Escalate together.
26. **When is no non-negotiable?** When it breaks a security, privacy or legal rule. Even then, offer a compliant alternative.
27. **How do you keep security and compliance teams on side?** Involve them early with the data-flow diagram, make controls part of the golden path, and don't surprise them before launch.

## The architect role
28. **What does a data architect do that a senior data engineer doesn't?** Sets direction across teams: requirements, standards, platform choices, trade-offs, roadmaps. Spends more time on documents, reviews and people; still codes enough to stay honest.
29. **How do you stay hands-on?** Prototypes for risky decisions, reviewing code, owning a small tool, being on the escalation path for incidents.
30. **Walk me through a design you're proud of.** Use the design doc structure: problem with numbers, options, decision and why, what happened, what you'd change. Have one ready: the FoodRun design doc from the mini project is a good rehearsal.
31. **What's a decision you got wrong?** (Behavioural.) A real one, what signal you missed, how you found out, what you changed in your process.
32. **How do you critique a vendor's reference architecture?** Requirements, scale, cost, failure modes, classification, ownership, alternatives, exit plan: usually missing, and that's where the work is.

---

**Next:** [14 · Practice Plan, Checklist and What Comes Next](14-practice-plan-and-checklist.md)
