"""Deliver the weekly report: email with attachments + a Slack message.

    python reports/deliver.py --local      # local SMTP and Slack stand-ins, prints what was delivered

In production the same code points at your SMTP relay (or SES / SendGrid /
Microsoft Graph) and a real Slack incoming-webhook URL, both read from a
secret store, never from code. --local starts an SMTP server (aiosmtpd) and a
tiny HTTP server that pretend to be those, so you can see the exact payloads.
"""
from __future__ import annotations

import argparse
import json
import os
import smtplib
import sys
import threading
import time
import urllib.request
from email.message import EmailMessage
from email.parser import BytesParser
from email.policy import default
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import ROOT, weekly_report_data  # noqa: E402

RECEIVED: dict[str, list] = {"emails": [], "slack": []}


def summary_text(d) -> str:
    c, p = d["tot_cur"], d["tot_pre"]
    rev_ch = (float(c.net_revenue) / float(p.net_revenue) - 1) * 100
    worst = (d["cur"].net_revenue / d["pre"].net_revenue - 1).idxmin()
    return (f"FoodRun week of {d['week']}: net revenue ₹{float(c.net_revenue):,.0f} ({rev_ch:+.1f}% WoW), "
            f"{int(c.orders)} orders, cancellations {float(c.cancellation_rate) * 100:.1f}%. "
            f"Weakest city this week: {worst}.")


def build_email(d, attachments: list[Path], sender: str, to: list[str]) -> EmailMessage:
    msg = EmailMessage()
    msg["Subject"] = f"FoodRun weekly report: week of {d['week']}"
    msg["From"], msg["To"] = sender, ", ".join(to)
    msg.set_content(summary_text(d) + "\n\nThe full report is attached. Definitions are on the last Excel sheet.")
    for a in attachments:
        sub = "pdf" if a.suffix == ".pdf" else "vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        msg.add_attachment(a.read_bytes(), maintype="application", subtype=sub, filename=a.name)
    return msg


def send_email(msg: EmailMessage, host: str, port: int, user: str | None = None, password: str | None = None) -> None:
    with smtplib.SMTP(host, port, timeout=10) as s:
        if user:                      # real relays: TLS + login, credentials from a secret store
            s.starttls()
            s.login(user, password or "")
        s.send_message(msg)


def post_slack(webhook_url: str, text: str, link: str) -> int:
    body = {"text": text, "blocks": [
        {"type": "section", "text": {"type": "mrkdwn", "text": f"*Weekly report*\n{text}"}},
        {"type": "context", "elements": [{"type": "mrkdwn", "text": f"<{link}|Open the dashboard>"}]}]}
    req = urllib.request.Request(webhook_url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=10) as r:
        return r.status


# ------------------------------------------------------------------ local stand-ins
def start_local_servers() -> tuple[int, int, callable]:
    from aiosmtpd.controller import Controller

    class Handler:
        async def handle_DATA(self, server, session, envelope):
            RECEIVED["emails"].append(BytesParser(policy=default).parsebytes(envelope.content))
            return "250 OK"

    import socket
    with socket.socket() as sk:          # find a free port
        sk.bind(("127.0.0.1", 0))
        smtp_port = sk.getsockname()[1]
    smtp = Controller(Handler(), hostname="127.0.0.1", port=smtp_port)
    smtp.start()

    class Slack(BaseHTTPRequestHandler):
        def do_POST(self):
            RECEIVED["slack"].append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            self.send_response(200); self.end_headers(); self.wfile.write(b"ok")

        def log_message(self, *a):
            pass

    http = HTTPServer(("127.0.0.1", 0), Slack)
    threading.Thread(target=http.serve_forever, daemon=True).start()

    def stop():
        smtp.stop(); http.shutdown()
    return smtp_port, http.server_address[1], stop


def deliver(local: bool = True) -> dict:
    import excel_report
    import pdf_report
    d = weekly_report_data()
    files = [pdf_report.build(), excel_report.build()]
    if local:
        smtp_port, http_port, stop = start_local_servers()
        host, webhook = "127.0.0.1", f"http://127.0.0.1:{http_port}/hook"
    else:  # production: everything from the environment (populated from a secret store)
        smtp_port, stop = int(os.environ["SMTP_PORT"]), lambda: None
        host, webhook = os.environ["SMTP_HOST"], os.environ["SLACK_WEBHOOK_URL"]
    try:
        msg = build_email(d, files, "reports@foodrun.example", ["leadership@foodrun.example", "finance@foodrun.example"])
        send_email(msg, host, smtp_port, os.environ.get("SMTP_USER") if not local else None,
                   os.environ.get("SMTP_PASSWORD") if not local else None)
        status = post_slack(webhook, summary_text(d), "https://bi.foodrun.example/exec")
        time.sleep(0.2)
    finally:
        stop()
    return {"files": files, "slack_status": status, "summary": summary_text(d)}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--local", action="store_true", default=True)
    a = ap.parse_args()
    r = deliver(local=a.local)
    m = RECEIVED["emails"][0]
    print(f"email: '{m['Subject']}' to {m['To']}")
    print(f"  attachments: {[p.get_filename() for p in m.iter_attachments()]}")
    print(f"  body: {m.get_body(('plain',)).get_content().strip()[:160]}...")
    print(f"slack: status {r['slack_status']}, text: {RECEIVED['slack'][0]['text']}")
