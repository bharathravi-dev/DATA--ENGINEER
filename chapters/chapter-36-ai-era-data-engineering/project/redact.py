"""PII redaction and prompt-injection flags for text that goes to a model or an agent."""
from __future__ import annotations

import re

PATTERNS = {
    "EMAIL": re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.]+\b"),
    "UPI": re.compile(r"\b[\w.-]+@ok[a-z]+\b|\b[\w.-]+@(?:upi|ybl|paytm|axl)\b"),
    "PHONE": re.compile(r"(?<!\d)(?:\+91[ -]?)?[6-9]\d{9}(?!\d)"),
    "CARD": re.compile(r"(?<!\d)(?:\d{4}[ -]?){3}\d{4}(?!\d)"),
}
INJECTION_HINTS = re.compile(r"ignore (all |any )?(previous|prior|above) instructions|system prompt|you are now",
                             re.I)


def redact(text: str) -> tuple[str, dict[str, int]]:
    counts = {}
    for name in ["UPI", "EMAIL", "CARD", "PHONE"]:          # UPI before EMAIL: both contain '@'
        text, n = PATTERNS[name].subn(f"[{name}]", text)
        if n:
            counts[name] = n
    return text, counts


def injection_flag(text: str) -> bool:
    return bool(INJECTION_HINTS.search(text))
