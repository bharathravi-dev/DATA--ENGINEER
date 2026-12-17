"""Check a behavioral story written in Markdown against what interviewers listen for:
STAR sections present, a measurable result, 'I' more than 'we' in the Action, a lesson learned, and a
speaking time of about 1.5-3 minutes (~130 words per minute). Usage: python star_check.py behavioral/my_story.md"""
import re
import sys
from pathlib import Path

WPM = 130


def sections(text):
    parts = re.split(r"(?im)^\s*#*\s*\**(situation|task|action|result|learned|lesson)\**\s*:?\s*$", text)
    out = {}
    for i in range(1, len(parts) - 1, 2):
        out[parts[i].lower().replace("lesson", "learned")] = parts[i + 1].strip()
    return out


def check(text):
    s = sections(text)
    action = s.get("action", "")
    i_count = len(re.findall(r"\bI\b|\bI'(m|ve|d)\b", action))
    we_count = len(re.findall(r"(?i)\bwe\b|\bour\b", action))
    words = len(re.findall(r"\w+", " ".join(s.values())))
    minutes = words / WPM
    return {
        "has Situation": "situation" in s,
        "has Task": "task" in s,
        "has Action": "action" in s,
        "has Result": "result" in s,
        "Result has a number (%, time, money, count)": bool(re.search(r"\d", s.get("result", ""))),
        f"'I' >= 'we' in Action (I={i_count}, we={we_count})": i_count >= we_count and i_count > 0,
        "Action is the longest part": bool(action) and len(action) >= max(len(v) for v in s.values()),
        "has a lesson / what you'd do differently": "learned" in s,
        f"speaking time 1.5-3 min (~{minutes:.1f} min)": 1.5 <= minutes <= 3.0,
    }


if __name__ == "__main__":
    path = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).parent / "behavioral" / "example_story_late_data.md")
    res = check(path.read_text())
    for k, ok in res.items():
        print(f"  [{'x' if ok else ' '}] {k}")
    print(f"  {sum(res.values())}/{len(res)} for {path.name}")
    sys.exit(0 if all(res.values()) else 1)
