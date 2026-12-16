from datetime import date

import pytest

from compliance.audit_log import ChangeLog, entry_hash, sod_violations
from compliance.hipaa import deidentify, k_anonymity
from compliance.pci import Vault, find_pans, luhn_ok, mask, redact_text


def test_luhn_and_find():
    assert luhn_ok("4111111111111111") and not luhn_ok("4111111111111112")
    assert find_pans("card 4111 1111 1111 1111, order 4111111111111112") == ["4111111111111111"]
    assert mask("4111111111111111") == "411111******1111"
    text, n = redact_text("pay 5555-5555-5555-4444 now")
    assert n == 1 and "5555-5555" not in text


def test_vault_tokens():
    v = Vault()
    t = v.tokenize("4111111111111111")
    assert t == v.tokenize("4111 1111 1111 1111")  # deterministic per card
    assert t[-4:] == "1111" and not luhn_ok(t) and t != "4111111111111111"
    with pytest.raises(PermissionError):
        v.detokenize(t, "analyst", {"analytics"})
    assert v.detokenize(t, "settle", {"payments-settlement"}) == "4111111111111111"
    with pytest.raises(ValueError):
        v.tokenize("1234")


def test_safe_harbor():
    rec = {"mrn": "M1", "name": "A", "street": "x", "phone": "y", "email": "z", "dob": date(1930, 5, 1),
           "zip": "03601", "order_date": date(2026, 12, 3), "diet_code": "DIAB-1"}
    d = deidentify(rec, date(2026, 12, 16))
    assert d == {"diet_code": "DIAB-1", "age": "90+", "order_year": 2026, "zip3": "000"}
    k, _ = k_anonymity([d, d, {**d, "zip3": "560"}], ["age", "zip3"])
    assert k == 1


def test_change_log_and_sod():
    cl = ChangeLog()
    cl.append(change="a", author="x", approver="y", deployer="ci", target="prod", ticket="C1")
    cl.append(change="b", author="x", approver="x", deployer="x", target="prod", ticket="C2")
    assert cl.verify() == []
    cl.entries[0]["body"]["approver"] = "z"
    assert cl.verify() == [0]
    cl.entries[0]["hash"] = entry_hash(cl.entries[0]["prev"], cl.entries[0]["body"])
    assert cl.verify() == [1]
    assert sod_violations(cl.entries) == ["#1 b: approved by its own author/deployer (x)"]
