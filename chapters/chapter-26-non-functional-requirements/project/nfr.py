"""Reusable non-functional-requirement calculators (used by the mini project and the tests).

Each function is the arithmetic from one lesson, kept small so you can check it by hand.
"""
import json
import math
import re

SECONDS_PER_DAY = 86_400


# lesson 01 --------------------------------------------------------------------------------------
def daily_bytes(orders_per_day, streams):
    """streams: {name: (events_per_order, bytes_per_event)} -> raw bytes per day."""
    return sum(orders_per_day * epo * bpe for epo, bpe in streams.values())


def lake_storage(raw_per_day, compression, years, time_travel_overhead=0.15):
    return raw_per_day / compression * (1 + time_travel_overhead) * 365 * years


def peak_rates(orders_per_day, streams, peak_factor):
    events = sum(orders_per_day * epo for epo, _ in streams.values())
    raw = daily_bytes(orders_per_day, streams)
    return events / SECONDS_PER_DAY * peak_factor, raw / SECONDS_PER_DAY * peak_factor / 1e6


def partitions_needed(peak_eps, peak_mb_s, consumer_eps, partition_mb_s, headroom=2.0, minimum=3):
    by_bytes = math.ceil(peak_mb_s * headroom / partition_mb_s)
    by_consumers = math.ceil(peak_eps * headroom / consumer_eps)
    return max(minimum, by_bytes, by_consumers)


def freshness_total(stages):
    return sum(stages.values())


# lesson 04 --------------------------------------------------------------------------------------
def error_budget(slo, window_units):
    return (1 - slo) * window_units


def burn_rate(bad, total, slo):
    return (bad / total) / (1 - slo) if total else 0.0


# lesson 06 --------------------------------------------------------------------------------------
def dr_worst_case(strategy, lake_tb, detect=15, decide=30, validate=30):
    """strategy: dict(interval_min, lag_min, restore_tb_per_hour or None). Returns (worst RPO min, RTO min)."""
    rpo = strategy["interval_min"] + strategy["lag_min"]
    tbh = strategy.get("restore_tb_per_hour")
    restore = lake_tb / tbh * 60 if tbh else 5
    return rpo, detect + decide + validate + restore


# lesson 09 --------------------------------------------------------------------------------------
def lint_bucket_policy(policy):
    issues = []
    sts = policy["Statement"]
    for s in sts:
        if s["Effect"] == "Allow" and s.get("Principal") in ("*", {"AWS": "*"}):
            issues.append("public access")
        if s["Effect"] == "Allow" and s.get("Action") in ("s3:*", "*"):
            issues.append("wildcard actions")
        if s["Effect"] == "Allow" and "Condition" not in s:
            issues.append("no network restriction")
    if not any(s["Effect"] == "Deny" and "aws:SecureTransport" in json.dumps(s.get("Condition", {})) for s in sts):
        issues.append("TLS not enforced")
    return issues


SECRET_RULES = {"aws_key": r"AKIA[0-9A-Z]{16}", "password_in_url": r"password=[^&\s\"']+",
                "databricks_token": r"dapi[0-9a-f]{32}"}


def scan_secrets(text):
    return [(i, name) for i, line in enumerate(text.splitlines(), 1)
            for name, rx in SECRET_RULES.items() if re.search(rx, line)]


# lesson 12 --------------------------------------------------------------------------------------
def serverless_breakeven_hours(provisioned_per_hour, serverless_per_hour):
    return 24 * provisioned_per_hour / serverless_per_hour
