# 08: Behavioral Rounds and the STAR Format

> Behavioral rounds decide as many offers as technical ones. Interviewers want evidence of how you behave: past situations, your actions, measurable results. STAR is the structure that makes a 2-minute story easy to follow and easy to score.

**Tools:** [project/star_check.py](project/star_check.py) · template [project/behavioral/star_template.md](project/behavioral/star_template.md) · example [project/behavioral/example_story_late_data.md](project/behavioral/example_story_late_data.md)

---

## 1. What they're assessing
Ownership, problem solving, collaboration and conflict handling, communication, learning from failure, prioritisation under pressure, and (for senior roles) influence without authority. Every question maps to one or two of these.

## 2. STAR
| Part | Share of the story | Content |
|---|---|---|
| **S**ituation | ~15% | context and stakes, briefly |
| **T**ask | ~10% | what *you* owned |
| **A**ction | ~55% | what *you* did, step by step, with one decision and why |
| **R**esult | ~15% | what changed, with a number |
| (+ Learned) | ~5% | what you'd do differently |
Speak for 1.5–3 minutes (~200–400 words), then stop and let them ask.

## 3. Common mistakes
- **"We" all the way through.** The interviewer can't hire your team. Say "I" for your actions and credit others specifically.
- **No result, or no number.** "It went well" → "runtime dropped from 2 hours to 18 minutes".
- **Long situation, short action.** Context is the warm-up, not the story.
- **Blaming others** in conflict and failure stories. Show what you controlled.
- **A failure story that's secretly a success** ("I work too hard"). Pick a real mistake, owned, with what changed afterwards.

## 4. Checking a story
`star_check.py` reads a story in the template format and checks the sections, a number in the Result, "I" vs "we" in the Action, that Action is the longest part, a lesson, and the speaking time:
```
python star_check.py behavioral/my_story.md
  [x] has Situation ... [x] Result has a number ... [x] 'I' >= 'we' in Action (I=9, we=0) ...
  9/9 for example_story_late_data.md
```
It can't judge whether the story is good, but it catches the structural mistakes above.

## 5. Where stories come from if you're new
Course projects, the labs in this course (honestly described as projects, never as job experience), college work, previous non-data jobs, volunteering, group projects. A real small story told well beats an inflated big one; interviewers dig into details and inconsistencies show.

## Check yourself
1. What share of the story should the Action be?
2. Rewrite "We fixed the slow job" as an Action with a decision and an "I".
3. Why is a number in the Result so important?

---

**Next:** [09: Your Story Bank: Challenge, Failure, Conflict, Ownership, Tight Deadline](09-story-bank.md)
