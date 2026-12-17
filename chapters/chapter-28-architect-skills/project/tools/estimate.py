"""Estimation and phased roadmaps (lesson 05).

Three-point estimates (optimistic, most likely, pessimistic) per task, dependencies between tasks, and a
Monte Carlo simulation that gives a delivery date range (P50, P85) instead of one number. Phases are cut so
each one ends in something a user can use.
"""
import random


def sample(o, m, p, rnd):
    """Triangular distribution: simple, explainable, skewed right like real work."""
    return rnd.triangular(o, p, m)


def schedule(tasks, durations):
    """Earliest finish per task given dependencies (critical path). tasks: {name: {deps: [...]}}."""
    finish = {}

    def f(t):
        if t not in finish:
            start = max((f(d) for d in tasks[t].get("deps", [])), default=0)
            finish[t] = start + durations[t]
        return finish[t]

    for t in tasks:
        f(t)
    return finish


def critical_path(tasks, durations):
    finish = schedule(tasks, durations)
    end = max(finish, key=finish.get)
    path = [end]
    while tasks[path[-1]].get("deps"):
        path.append(max(tasks[path[-1]]["deps"], key=finish.get))
    return list(reversed(path)), finish[end]


def simulate(tasks, n=5000, seed=28, people=None):
    """Return sorted total durations (days) over n simulated projects.
    people=None assumes unlimited parallel work (critical path); a number uses schedule_with_people."""
    rnd = random.Random(seed)
    totals = []
    for _ in range(n):
        d = {t: sample(*v["est"], rnd) for t, v in tasks.items()}
        totals.append(schedule_with_people(tasks, d, people) if people else max(schedule(tasks, d).values()))
    return sorted(totals)


def pct(xs, p):
    return xs[min(len(xs) - 1, int(len(xs) * p))]


def schedule_with_people(tasks, durations, people):
    """List scheduling: a task starts when its deps are done and someone is free. One person per task.
    Ready tasks are picked by longest remaining path first (the usual heuristic)."""
    tail = {}

    def rest(t):                       # longest path from t to the end
        if t not in tail:
            nxt = [u for u, v in tasks.items() if t in v.get("deps", [])]
            tail[t] = durations[t] + max((rest(u) for u in nxt), default=0)
        return tail[t]

    done, running, time, free = {}, [], 0.0, people
    pending = set(tasks)
    while pending or running:
        ready = sorted([t for t in pending if all(d in done for d in tasks[t].get("deps", []))], key=rest, reverse=True)
        while free and ready:
            t = ready.pop(0)
            pending.remove(t)
            running.append((time + durations[t], t))
            free -= 1
        running.sort()
        end, t = running.pop(0)
        time, done[t], free = end, end, free + 1
    return time
