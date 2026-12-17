"""Observability helpers: structured logs, freshness, volume anomalies, SLOs, alert routing."""
import json
import logging
import statistics
from datetime import datetime, timedelta


class JsonFormatter(logging.Formatter):
    def format(self, record):
        base = {"ts": datetime.fromtimestamp(record.created).isoformat(timespec="seconds"), "level": record.levelname,
                "logger": record.name, "msg": record.getMessage()}
        base.update(getattr(record, "ctx", {}))
        return json.dumps(base, default=str)


def get_logger(name, stream=None):
    log = logging.getLogger(name)
    log.handlers.clear()
    h = logging.StreamHandler(stream)
    h.setFormatter(JsonFormatter())
    log.addHandler(h)
    log.setLevel(logging.INFO)
    log.propagate = False
    return log


def freshness_ok(order_date, landed_at, sla_hour=6):
    """Data for a day must land by sla_hour the next morning."""
    deadline = datetime.combine(order_date, datetime.min.time()) + timedelta(days=1, hours=sla_hour)
    return landed_at <= deadline, (landed_at - deadline).total_seconds() / 3600


def volume_anomaly(history, today_value, weekday_history=None, threshold=0.35):
    """Compare today with the median of the same weekday in previous weeks (seasonality-aware).
    Returns (is_anomaly, expected, ratio). history/weekday_history are lists of past counts."""
    ref = weekday_history if weekday_history else history
    expected = statistics.median(ref)
    ratio = today_value / expected if expected else float("inf")
    return abs(ratio - 1) > threshold, expected, ratio


def zscore(history, value):
    mu, sd = statistics.mean(history), statistics.pstdev(history) or 1
    return (value - mu) / sd


def slo_report(results, target):
    """results: list of booleans (good event?) over the window. Error budget = allowed bad events."""
    n, good = len(results), sum(results)
    budget = n * (1 - target)
    used = n - good
    return {"window": n, "good": good, "sli": good / n, "target": target, "budget_events": round(budget, 2),
            "bad_events": used, "budget_used_pct": round(100 * used / budget, 1) if budget else None}


SEVERITY_ROUTES = {"critical": "page on-call (PagerDuty/Opsgenie)", "high": "team channel + ticket",
                   "warning": "team channel", "info": "dashboard only"}


def route(alerts):
    """Deduplicate by (check, dataset, day) and route by severity."""
    seen, out = set(), []
    for a in alerts:
        k = (a["check"], a["dataset"], a.get("day"))
        if k in seen:
            continue
        seen.add(k)
        out.append({**a, "route": SEVERITY_ROUTES[a["severity"]]})
    return out
