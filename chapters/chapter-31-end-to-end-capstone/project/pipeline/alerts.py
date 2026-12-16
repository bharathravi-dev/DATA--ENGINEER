"""Alerts: one function every task uses when something needs a human.

With SLACK_WEBHOOK_URL set, posts to Slack (Teams and PagerDuty webhooks work the
same way). Without it, appends to results/alerts.jsonl, so local runs stay quiet
but you can still see what would have been sent.
"""
from __future__ import annotations

import json
import os
import urllib.request
from datetime import datetime, timezone

from pipeline.common import CFG, ROOT


def send(title: str, details: dict, severity: str = "error") -> str:
    msg = {"time": datetime.now(timezone.utc).isoformat(timespec="seconds"), "severity": severity,
           "title": title, "details": details}
    hook = os.environ.get(CFG["alerts"]["slack_webhook_env"])
    if hook:
        body = {"text": f":rotating_light: *{title}*\n```{json.dumps(details, indent=1, default=str)[:2500]}```"}
        req = urllib.request.Request(hook, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=10).read()
        return "slack"
    out = ROOT / "results" / "alerts.jsonl"
    out.parent.mkdir(exist_ok=True)
    with open(out, "a") as fh:
        fh.write(json.dumps(msg, default=str) + "\n")
    print(f"ALERT [{severity}] {title}")
    return str(out)
