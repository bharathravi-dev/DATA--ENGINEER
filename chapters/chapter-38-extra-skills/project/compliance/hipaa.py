"""Health data (HIPAA Safe Harbor de-identification) plus a k-anonymity check.

FoodRun Health delivers diet meals for clinics, so order data can include a patient's name,
date of birth, ZIP code and a diet code. Before analysts see it, Safe Harbor
(45 CFR 164.514(b)(2)) requires removing 18 kinds of identifiers. The ones in this data:

  names, street address, phone, email, record numbers  -> removed
  all dates (except year) related to the person          -> year only
  ages over 89                                           -> "90+"
  ZIP codes                                              -> first 3 digits, or "000" where the
                                                            3-digit area has 20,000 people or fewer

Safe Harbor is a checklist, not a guarantee. k-anonymity checks how many people share each
combination of the remaining quasi-identifiers: a group of 1 can still be re-identified.
"""
from __future__ import annotations

from collections import Counter
from datetime import date

# 3-digit ZIPs with 20,000 or fewer people (HHS guidance, 2000 Census): must become "000"
RESTRICTED_ZIP3 = {"036", "059", "063", "102", "203", "556", "692", "790", "821", "823", "830",
                   "831", "878", "879", "884", "890", "893"}
DROP = {"name", "street", "phone", "email", "mrn"}


def age_on(dob: date, on: date) -> int:
    return on.year - dob.year - ((on.month, on.day) < (dob.month, dob.day))


def deidentify(rec: dict, as_of: date) -> dict:
    out = {k: v for k, v in rec.items() if k not in DROP}
    age = age_on(rec["dob"], as_of)
    out["age"] = "90+" if age > 89 else age
    out.pop("dob")
    out["order_year"] = rec["order_date"].year
    out.pop("order_date")
    zip3 = rec["zip"][:3]
    out["zip3"] = "000" if zip3 in RESTRICTED_ZIP3 else zip3
    out.pop("zip")
    return out


def generalize_age(a) -> str:
    if a == "90+":
        return "90+"
    lo = (a // 10) * 10
    return f"{lo}-{lo + 9}"


def k_anonymity(rows: list[dict], quasi: list[str]) -> tuple[int, Counter]:
    groups = Counter(tuple(r[q] for q in quasi) for r in rows)
    return min(groups.values()), groups
