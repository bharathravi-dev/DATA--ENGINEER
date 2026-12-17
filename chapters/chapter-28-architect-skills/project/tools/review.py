"""Reviewing designs and code (lesson 06).

Findings carry a severity, and a review sends the important ones first, phrased so the author learns
(the "conventional comments" style: label, subject, reason, suggestion or question).
"""
import re

SEVERITY = {"blocking": 0, "major": 1, "minor": 2, "nit": 3}

CODE_RULES = [  # (pattern, severity, label, comment)
    (r'(PASSWORD|SECRET|TOKEN|KEY)\s*=\s*["\']', "blocking", "issue",
     "a credential is in the code. Read it from the secret store (Ch 26 lesson 09); rotate it if this was ever pushed."),
    (r'if_exists="append"|mode\("append"\)|mode="append"', "blocking", "issue",
     "appending makes re-runs double the day's revenue. How would you make this safe to re-run? (overwrite the day "
     "or MERGE on (day, city), Ch 26 lesson 05)"),
    (r"SELECT \*", "major", "suggestion",
     "SELECT * reads every column and every day, then filters in pandas. Push the date filter and the columns into SQL."),
    (r"\.apply\(lambda", "minor", "suggestion",
     "row-by-row apply is slow at 1M rows; a vectorised expression (np.where or SQL CASE) does the same."),
    (r'"delivered" else 0', "major", "question",
     "refunds count as 0 here. Finance's rule (design doc) subtracts refunds. Which is intended? A unit test would pin it."),
    (r"^import duckdb", "nit", "nitpick", "duckdb is imported but not used."),
]


def review_code(src, path):
    findings = []
    for i, line in enumerate(src.splitlines(), 1):
        for pat, sev, label, comment in CODE_RULES:
            if re.search(pat, line):
                findings.append(dict(where=f"{path}:{i}", severity=sev, label=label, comment=comment))
    if "def test_" not in src:
        findings.append(dict(where=path, severity="major", label="suggestion",
                             comment="no tests. One unit test for the net-amount rule and one for a re-run would catch both issues above."))
    return sorted(findings, key=lambda f: SEVERITY[f["severity"]])


def summarise(findings, limit=5):
    """What to send: blocking and major first, cap the list, roll nits into one line."""
    main = [f for f in findings if f["severity"] in ("blocking", "major")][:limit]
    rest = [f for f in findings if f not in main]
    return main, rest
