"""Row-level security for the dashboard: who may see which cities.

The rule lives in ONE place and is applied to every query, the same idea as
Power BI RLS roles, Looker access_filter, Unity Catalog row filters and
Snowflake row access policies. apply_rls() intersects what the viewer asked
for with what they may see, so a crafted request can't widen access.
"""
from __future__ import annotations

ALL = ["Bengaluru", "Chennai", "Hyderabad", "Pune"]

ACCESS: dict[str, list[str]] = {
    "ceo@foodrun.example": ALL,
    "south.manager@foodrun.example": ["Bengaluru", "Chennai", "Hyderabad"],
    "pune.manager@foodrun.example": ["Pune"],
    "new.joiner@foodrun.example": [],          # no role yet: sees nothing
}


def allowed_cities(viewer: str) -> list[str]:
    return list(ACCESS.get(viewer, []))         # unknown viewer -> nothing (deny by default)


def apply_rls(viewer: str, filters: dict | None) -> dict:
    allowed = allowed_cities(viewer)
    asked = (filters or {}).get("city", allowed)
    asked = asked if isinstance(asked, list) else [asked]
    visible = [c for c in asked if c in allowed]
    out = dict(filters or {})
    out["city"] = visible or ["__no_access__"]   # an impossible value returns zero rows, never all rows
    return out
