"""A small IAM policy evaluator for learning (identity policies + resource policies in one account).

Implements the core of AWS's evaluation logic:
  1. an explicit Deny in any policy wins
  2. otherwise an Allow in any policy grants access
  3. otherwise access is denied (implicit deny)
Supports Action/NotAction, Resource with * and ? wildcards, and the condition operators StringEquals,
StringLike, Bool, IpAddress (exact match only). Real IAM has much more (permission boundaries, SCPs, session
policies, cross-account rules, policy variables): use the IAM policy simulator / Access Analyzer for real policies.
"""
import fnmatch


def _as_list(x):
    return x if isinstance(x, list) else [x]


def _match(patterns, value, case_insensitive=False):
    if case_insensitive:
        return any(fnmatch.fnmatchcase(value.lower(), p.lower()) for p in _as_list(patterns))
    return any(fnmatch.fnmatchcase(value, p) for p in _as_list(patterns))


def _conditions_ok(cond, ctx):
    for op, kv in (cond or {}).items():
        for key, expected in kv.items():
            actual = ctx.get(key)
            if actual is None:
                return False
            exp = [str(e).lower() if op == "Bool" else str(e) for e in _as_list(expected)]
            act = str(actual).lower() if op == "Bool" else str(actual)
            if op in ("StringEquals", "Bool", "IpAddress") and act not in exp:
                return False
            if op == "StringLike" and not any(fnmatch.fnmatchcase(act, e) for e in exp):
                return False
    return True


def _statement_applies(st, action, resource, ctx):
    if "Action" in st and not _match(st["Action"], action, case_insensitive=True):
        return False
    if "NotAction" in st and _match(st["NotAction"], action, case_insensitive=True):
        return False
    if "Resource" in st and not _match(st["Resource"], resource):
        return False
    return _conditions_ok(st.get("Condition"), ctx)


def evaluate(policies, action, resource, ctx=None):
    """Return ('Allow' | 'ExplicitDeny' | 'ImplicitDeny', statement Sid or None)."""
    ctx = ctx or {}
    allowed_by = None
    for pol in policies:
        for st in _as_list(pol["Statement"]):
            if _statement_applies(st, action, resource, ctx):
                if st["Effect"] == "Deny":
                    return "ExplicitDeny", st.get("Sid")
                allowed_by = allowed_by or st.get("Sid", "allow")
    return ("Allow", allowed_by) if allowed_by else ("ImplicitDeny", None)
