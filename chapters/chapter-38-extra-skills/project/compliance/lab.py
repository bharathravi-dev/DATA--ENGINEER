"""Lab: payments, health and SOX patterns on FoodRun data. Writes results/compliance.txt.

    python compliance/lab.py
"""
from __future__ import annotations

import random
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from compliance.audit_log import ChangeLog, sod_violations  # noqa: E402
from compliance.hipaa import deidentify, generalize_age, k_anonymity  # noqa: E402
from compliance.pci import Vault, find_pans, luhn_ok, redact_text  # noqa: E402

TEST_PANS = ["4111111111111111", "5555555555554444", "378282246310005", "6011111111111117"]  # public test numbers


def make_tickets(n: int, rng: random.Random) -> list[str]:
    texts = []
    for i in range(n):
        r = rng.random()
        if r < 0.06:
            p = rng.choice(TEST_PANS)
            p = " ".join(p[j:j + 4] for j in range(0, len(p), 4)) if rng.random() < 0.5 else p
            texts.append(f"Ticket {i}: refund please, I paid with card {p} on order o-{i:05d}")
        elif r < 0.10:
            texts.append(f"Ticket {i}: my phone is 98450{rng.randint(10000, 99999)}, order id 4111111111111112")
        else:
            texts.append(f"Ticket {i}: food was cold, order o-{i:05d}")
    return texts


def payments(rng: random.Random, n: int = 1000) -> list[dict]:
    return [{"payment_id": i, "pan": rng.choice(TEST_PANS), "amount": round(rng.uniform(120, 1400), 2)} for i in range(n)]


def patients(rng: random.Random, n: int = 400) -> list[dict]:
    zips = ["560034", "560095", "600020", "03601", "10001", "94110", "59001", "82301"]
    rows = []
    for i in range(n):
        dob = date(1930, 1, 1) + timedelta(days=rng.randint(0, 33000))
        rows.append({"mrn": f"MRN{i:05d}", "name": f"Patient {i}", "street": f"{i} Main Rd", "phone": "98450xxxxx",
                     "email": f"p{i}@example.com", "dob": dob, "zip": rng.choice(zips),
                     "order_date": date(2026, 12, 1) + timedelta(days=rng.randint(0, 14)),
                     "diet_code": rng.choice(["DIAB-1", "RENAL-2", "CARDIO-1", "LOW-NA"])})
    return rows


def main() -> list[str]:
    rng = random.Random(38)
    out: list[str] = []

    # 1. PCI: find and redact card numbers in support tickets
    tickets = make_tickets(2000, rng)
    found = sum(len(find_pans(t)) for t in tickets)
    naive = sum(1 for t in tickets if any(len(w) >= 13 and w.isdigit() for w in t.replace("-", "").split()))
    redacted = [redact_text(t) for t in tickets]
    left = sum(len(find_pans(t)) for t, _ in redacted)
    out.append(f"PCI tickets: {len(tickets)} tickets, {found} card numbers found with Luhn; "
               f"a 'long digit string' rule flags {naive} tickets (fake order ids too); after redaction {left} remain")
    sample = next(t for t, n in redacted if n)
    out.append(f"  example: {sample}")

    # 2. PCI: tokenize the payments table
    v = Vault()
    pays = payments(rng)
    tokens = [v.tokenize(p["pan"]) for p in pays]
    distinct = len(set(tokens))
    out.append(f"PCI tokens: {len(pays)} payments -> {distinct} distinct tokens for {len(set(p['pan'] for p in pays))} distinct cards; "
               f"tokens passing Luhn: {sum(luhn_ok(t) for t in set(tokens))}; last 4 kept: "
               f"{all(t[-4:] == p['pan'][-4:] for t, p in zip(tokens, pays))}")
    try:
        v.detokenize(tokens[0], "analyst.priya", {"analytics"})
    except PermissionError as e:
        out.append(f"  detokenize as analyst: refused ({e})")
    pan = v.detokenize(tokens[0], "settlement.job", {"payments-settlement"})
    log = v.db.execute("SELECT who, allowed FROM access_log").fetchall()
    out.append(f"  detokenize as settlement job: ok (ends {pan[-4:]}); access log: {log}")

    # 3. HIPAA Safe Harbor + k-anonymity
    pts = patients(rng)
    deid = [deidentify(p, date(2026, 12, 16)) for p in pts]
    removed = sorted(set(pts[0]) - set(deid[0]))
    k1, _ = k_anonymity(deid, ["age", "zip3", "order_year"])
    gen = [{**d, "age": generalize_age(d["age"])} for d in deid]
    k2, groups = k_anonymity(gen, ["age", "zip3", "order_year"])
    out.append(f"HIPAA: removed/replaced {removed}; restricted ZIP3 rows set to 000: {sum(d['zip3'] == '000' for d in deid)}")
    out.append(f"  k-anonymity on (age, zip3, year): k={k1} with exact age; k={k2} after 10-year age bands "
               f"({sum(1 for c in groups.values() if c < 5)} groups still smaller than 5)")
    small = {g for g, c in groups.items() if c < 5}
    kept = [r for r in gen if (r["age"], r["zip3"], r["order_year"]) not in small]
    k3, _ = k_anonymity(kept, ["age", "zip3", "order_year"])
    out.append(f"  suppress rows in groups under 5: {len(gen) - len(kept)} of {len(gen)} rows withheld -> k={k3}")

    # 4. SOX: tamper-evident change log + segregation of duties
    cl = ChangeLog()
    cl.append(change="revenue_model v12", author="asha", approver="ravi", deployer="ci-bot", target="prod", ticket="CHG-101")
    cl.append(change="hotfix fx rates", author="ravi", approver="ravi", deployer="ravi", target="prod", ticket="CHG-102")
    cl.append(change="dev sandbox tweak", author="asha", approver=None, deployer="asha", target="dev", ticket=None)
    cl.append(change="late adjustment", author="kiran", approver=None, deployer="kiran", target="prod", ticket=None)
    out.append(f"SOX: chain intact before edit: {cl.verify() == []}")
    cl.entries[1]["body"]["approver"] = "meera"  # someone 'fixes' the record afterwards
    out.append(f"  after editing entry 1's approver: broken at entries {cl.verify()}")
    from compliance.audit_log import entry_hash
    cl.entries[1]["hash"] = entry_hash(cl.entries[1]["prev"], cl.entries[1]["body"])  # ...and recomputing its hash
    out.append(f"  after also recomputing entry 1's hash: broken at entries {cl.verify()} (the next link no longer matches)")
    cl.entries[1]["body"]["approver"] = "ravi"
    cl.entries[1]["hash"] = entry_hash(cl.entries[1]["prev"], cl.entries[1]["body"])
    for vtxt in sod_violations(cl.entries):
        out.append(f"  SoD: {vtxt}")
    for line in out:
        print(line)
    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "results" / "compliance.txt").write_text("\n".join(out) + "\n")
    return out


if __name__ == "__main__":
    main()
