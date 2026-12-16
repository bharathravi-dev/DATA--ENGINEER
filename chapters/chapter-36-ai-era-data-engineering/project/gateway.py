"""A minimal AI gateway: one front door for every model call in the data platform.

Per request: team auth -> model allowlist -> PII redaction -> injection flag -> cache ->
rate limit -> budget -> provider call with fallback -> audit log.
Time is a simulated clock so runs are repeatable.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field

from ai_pipeline import build_prompt, repair
from common import ServerError, approx_tokens, cost_usd
from redact import injection_flag, redact


@dataclass
class Team:
    name: str
    daily_budget_usd: float
    rpm: int
    models: tuple[str, ...]
    spent: float = 0.0
    tokens: float = field(default=0.0)      # token bucket
    last: float = 0.0


class Provider:
    """Wraps a model client. outage=(start, end) in simulated seconds makes it fail with 5xx."""

    def __init__(self, name: str, llm, outage: tuple[float, float] | None = None):
        self.name, self.llm, self.outage = name, llm, outage

    def call(self, prompt: str, now: float):
        if self.outage and self.outage[0] <= now < self.outage[1]:
            raise ServerError(f"{self.name} 503")
        return self.llm.complete(prompt)


class Gateway:
    def __init__(self, con, teams: dict[str, Team], routes: dict[str, list[Provider]]):
        self.con, self.teams, self.routes = con, teams, routes
        self.cache: dict[str, dict] = {}
        con.execute("""CREATE OR REPLACE TABLE gateway_log (t DOUBLE, team VARCHAR, model VARCHAR, provider VARCHAR,
            status VARCHAR, in_tok INT, out_tok INT, usd DOUBLE, redactions INT, injection BOOLEAN, cache_hit BOOLEAN,
            prompt_sha VARCHAR)""")

    def _log(self, now, team, model, provider, status, itok=0, otok=0, usd=0.0, red=0, inj=False, hit=False, sha=""):
        self.con.execute("INSERT INTO gateway_log VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                         [now, team, model, provider, status, itok, otok, usd, red, inj, hit, sha])

    def _allow_rate(self, t: Team, now: float) -> bool:
        cap = t.rpm / 60.0                                    # tokens per second, burst = rpm/6
        t.tokens = min(t.rpm / 6, t.tokens + (now - t.last) * cap) if t.last else t.rpm / 6
        t.last = now
        if t.tokens >= 1:
            t.tokens -= 1
            return True
        return False

    def classify(self, team: str, model: str, text: str, now: float) -> dict:
        t = self.teams.get(team)
        if t is None:
            self._log(now, team, model, "-", "401_unknown_team")
            return {"status": 401}
        if model not in t.models:
            self._log(now, team, model, "-", "403_model_not_allowed")
            return {"status": 403}
        clean, counts = redact(text)
        inj = injection_flag(clean)
        prompt = build_prompt(clean)
        sha = hashlib.sha256(prompt.encode()).hexdigest()[:12]   # log a hash, never the raw prompt
        red = sum(counts.values())
        key = f"{model}|{sha}"
        if key in self.cache:
            self._log(now, team, model, "cache", "200", red=red, inj=inj, hit=True, sha=sha)
            return {"status": 200, "label": self.cache[key], "cache": True}
        if not self._allow_rate(t, now):
            self._log(now, team, model, "-", "429_rate_limited", red=red, inj=inj, sha=sha)
            return {"status": 429}
        est = cost_usd(model, approx_tokens(prompt), 40)
        if t.spent + est > t.daily_budget_usd:
            self._log(now, team, model, "-", "402_budget_exceeded", red=red, inj=inj, sha=sha)
            return {"status": 402}
        for p in self.routes[model]:
            try:
                resp = p.call(prompt, now)
            except ServerError:
                self._log(now, team, model, p.name, "503_upstream", red=red, inj=inj, sha=sha)
                continue
            usd = cost_usd(model, resp.input_tokens, resp.output_tokens)
            t.spent += usd
            label = repair(resp.text)
            self.cache[key] = label
            self._log(now, team, model, p.name, "200", resp.input_tokens, resp.output_tokens, usd, red, inj, False, sha)
            return {"status": 200, "label": label, "provider": p.name}
        return {"status": 503}
