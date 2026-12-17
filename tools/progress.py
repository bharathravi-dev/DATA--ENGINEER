#!/usr/bin/env python3
"""Update a level's progress tracker after you mark your work for the day.

Trackers (pick one with --level; the default is advanced):
  beginner      BEGINNER_PROGRESS_TRACKER.md      (Ch 0-5)
  intermediate  INTERMEDIATE_PROGRESS_TRACKER.md  (Ch 6-12)
  advanced      ADVANCED_PROGRESS_TRACKER.md      (Ch 13-24)
  architect     ARCHITECT_PROGRESS_TRACKER.md     (Ch 25-28)
  gapfill       GAP_FILL_PROGRESS_TRACKER.md      (Ch 29-38, fitted in by each chapter's "Start when")

What it does, in order:
  1. Reads every checklist row. A Status cell may say "done", "doing", "x",
     "wip", or the emoji forms. It rewrites them as ✅ done / 🟡 doing / ⬜ todo.
  2. Fills today's date for any row newly marked done (a date you typed is kept).
  3. Recounts the progress summary table and the streak.
  4. With --log, adds (or extends) today's row in the Daily log.
  5. With --push, commits the tracker and pushes it to GitHub.

Examples (run from the repo root):
  python3 tools/progress.py --level beginner --log "Ch 1 lessons 1-2" --hours 1 --push
  python3 tools/progress.py --level intermediate --log "Ch 6 lessons 1-2" --hours 1 --push
  python3 tools/progress.py --level architect --log "Ch 25 lessons 1-2" --hours 1 --push
  python3 tools/progress.py --level gapfill --log "Ch 30 lessons 1-2" --hours 1 --push
  python3 tools/progress.py
  python3 tools/progress.py --log "Ch 13 lessons 1-3, ran lab_02" --hours 2
  python3 tools/progress.py --log "Ch 13 lesson 4" --hours 1 --push
  python3 tools/progress.py --date 2026-12-16 --log "forgot to log yesterday"

Standard library only; works on Python 3.9+.
"""
import argparse
import datetime as dt
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TRACKERS = {
    "beginner": ("BEGINNER_PROGRESS_TRACKER.md", "Beginner"),
    "intermediate": ("INTERMEDIATE_PROGRESS_TRACKER.md", "Intermediate"),
    "advanced": ("ADVANCED_PROGRESS_TRACKER.md", "Advanced"),
    "architect": ("ARCHITECT_PROGRESS_TRACKER.md", "Architect"),
    "gapfill": ("GAP_FILL_PROGRESS_TRACKER.md", "Gap-fill"),
}
TRACKER = ROOT / TRACKERS["advanced"][0]  # set from --level in main()
LEVEL = TRACKERS["advanced"][1]

DONE, DOING, TODO = "✅ done", "🟡 doing", "⬜ todo"
ROW = re.compile(r"^\|\s*(\d+)\.(\w+)\s*\|")
SUMMARY_START, SUMMARY_END = "<!-- summary:start -->", "<!-- summary:end -->"
LOG_START, LOG_END = "<!-- log:start -->", "<!-- log:end -->"
LOG_HEADER = "| Date | Hours | What I did | Items finished |\n|---|---|---|---|"


def normalise(status):
    s = status.strip().lower()
    if "✅" in s or s in {"x", "[x]", "y", "yes"} or "done" in s or "complete" in s:
        return DONE
    if "🟡" in s or "doing" in s or "wip" in s or "progress" in s or "started" in s:
        return DOING
    return TODO


def update_rows(lines, today):
    """Normalise status cells and fill dates. Returns per-chapter counts."""
    chapters = {}
    newly_done = []
    for i, line in enumerate(lines):
        m = ROW.match(line)
        if not m:
            continue
        cells = line.strip().strip("|").split("|")
        if len(cells) < 5:
            continue
        row_id, item, status, date = (c.strip() for c in cells[:4])
        # a "|" typed in Notes would add a column; escape it so the table stays intact
        notes = re.sub(r"(?<!\\)\|", r"\\|", "|".join(cells[4:]).strip())
        new_status = normalise(status)
        if new_status == DONE and not date:
            date = today
            newly_done.append(row_id)
        lines[i] = "| {} | {} | {} | {} | {} |".format(row_id, item, new_status, date, notes)
        ch = int(m.group(1))
        c = chapters.setdefault(ch, {"done": 0, "doing": 0, "total": 0, "dates": []})
        c["total"] += 1
        if new_status == DONE:
            c["done"] += 1
            c["dates"].append(date)
        elif new_status == DOING:
            c["doing"] += 1
    return chapters, newly_done


def bar(done, total, width=10):
    filled = round(width * done / total) if total else 0
    return "█" * filled + "░" * (width - filled)


def block(lines, start, end):
    """Index of the start and end marker lines."""
    try:
        return lines.index(start), lines.index(end)
    except ValueError:
        sys.exit("Marker {} or {} is missing from {}".format(start, end, TRACKER.name))


def log_dates(lines):
    s, e = block(lines, LOG_START, LOG_END)
    dates = set()
    for line in lines[s + 1:e]:
        m = re.match(r"^\|\s*(\d{4}-\d{2}-\d{2})\s*\|", line)
        if m:
            dates.add(m.group(1))
    return dates


def streak(dates, today):
    """Consecutive days in the log ending today (or yesterday, if today is not logged yet)."""
    day = dt.date.fromisoformat(today)
    if day.isoformat() not in dates:
        day -= dt.timedelta(days=1)
    n = 0
    while day.isoformat() in dates:
        n += 1
        day -= dt.timedelta(days=1)
    return n


def write_summary(lines, chapters, today, names):
    s, e = block(lines, SUMMARY_START, SUMMARY_END)
    out = ["| Chapter | Done | Doing | Total | Progress |", "|---|---|---|---|---|"]
    tot_done = tot_doing = tot = 0
    for ch in sorted(chapters):
        c = chapters[ch]
        pct = round(100 * c["done"] / c["total"]) if c["total"] else 0
        out.append("| [{}](#{}) | {} | {} | {} | {} {}% |".format(
            names.get(ch, "Ch {}".format(ch)), anchor(names.get(ch, "")),
            c["done"], c["doing"], c["total"], bar(c["done"], c["total"]), pct))
        tot_done += c["done"]
        tot_doing += c["doing"]
        tot += c["total"]
    pct = round(100 * tot_done / tot) if tot else 0
    out.append("| **All " + LEVEL + "** | **{}** | **{}** | **{}** | **{} {}%** |".format(
        tot_done, tot_doing, tot, bar(tot_done, tot), pct))
    dates = log_dates(lines)
    all_done_dates = [d for c in chapters.values() for d in c["dates"] if d]
    out += [
        "",
        "Last updated: **{}** · Days logged: **{}** · Current streak: **{} day(s)** · "
        "Finished today: **{}**".format(
            today, len(dates), streak(dates, today), all_done_dates.count(today)),
    ]
    lines[s + 1:e] = out
    return tot_done, tot


def anchor(heading):
    """GitHub's heading anchor: lower-case, drop punctuation and emoji, spaces to dashes."""
    a = heading.strip().lower()
    a = re.sub(r"[^\w\- ]", "", a)
    return a.replace(" ", "-")


def chapter_names(lines):
    names = {}
    for line in lines:
        m = re.match(r"^## (Ch (\d+):.*)$", line)
        if m:
            names[int(m.group(2))] = m.group(1).strip()
    return names


def add_log(lines, day, text, hours, finished):
    s, e = block(lines, LOG_START, LOG_END)
    body = lines[s + 1:e]
    if not any(l.startswith("| Date |") for l in body):
        body = LOG_HEADER.split("\n") + [l for l in body if l.strip()]
    text = text.replace("|", "/").strip()
    for i, line in enumerate(body):
        if line.startswith("| {} |".format(day)):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            old_hours = float(cells[1] or 0)
            new_hours = old_hours + (hours or 0)
            joined = "; ".join(x for x in (cells[2], text) if x)
            body[i] = "| {} | {:g} | {} | {} |".format(day, new_hours, joined, finished)
            break
    else:
        # newest first, right under the header
        body.insert(2, "| {} | {:g} | {} | {} |".format(day, hours or 0, text, finished))
    lines[s + 1:e] = body


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, text=True, capture_output=True)


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--log", help="one line about what you did today")
    p.add_argument("--hours", type=float, help="hours studied today (added to today's log)")
    p.add_argument("--date", help="YYYY-MM-DD to use instead of today (to back-fill a missed day)")
    p.add_argument("--push", action="store_true", help="commit the tracker and push to GitHub")
    p.add_argument("--level", choices=sorted(TRACKERS), default="advanced",
                   help="which tracker to update (default: advanced)")
    a = p.parse_args()

    global TRACKER, LEVEL
    TRACKER, LEVEL = ROOT / TRACKERS[a.level][0], TRACKERS[a.level][1]
    if not TRACKER.exists():
        sys.exit("{} is missing".format(TRACKER.name))

    today = a.date or dt.date.today().isoformat()
    try:
        dt.date.fromisoformat(today)
    except ValueError:
        sys.exit("--date must look like 2026-12-17")

    lines = TRACKER.read_text(encoding="utf-8").split("\n")
    chapters, newly_done = update_rows(lines, today)
    finished_today = sum(c["dates"].count(today) for c in chapters.values())
    if a.log or a.hours:
        add_log(lines, today, a.log or "", a.hours, finished_today)
    done, total = write_summary(lines, chapters, today, chapter_names(lines))
    TRACKER.write_text("\n".join(lines), encoding="utf-8")

    print("Updated {}".format(TRACKER.name))
    if newly_done:
        print("  Newly done ({}): {}".format(len(newly_done), ", ".join(newly_done)))
    print("  {} tracker: {}/{} done ({}%)".format(LEVEL, done, total, round(100 * done / total) if total else 0))

    if a.push:
        git("add", TRACKER.name)
        if git("diff", "--cached", "--quiet", "--", TRACKER.name).returncode == 0:
            print("  Nothing new to commit.")
            return
        msg = "progress ({}): {} ({} finished, {}/{} total)".format(
            a.level, today, finished_today, done, total)
        # commit only the tracker, even if other files are staged
        r = git("commit", "-m", msg, "--", TRACKER.name)
        if r.returncode:
            sys.exit(r.stderr or r.stdout)
        print("  Committed: " + msg)
        r = git("push")
        if r.returncode:
            sys.exit("  Push failed:\n" + (r.stderr or r.stdout))
        print("  Pushed.")


if __name__ == "__main__":
    main()
