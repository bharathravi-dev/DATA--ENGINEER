"""Lab 08 (lesson 09): network rules, encryption with customer-managed keys, and secrets.

A. Lint storage bucket policies (AWS-style JSON) for the classic mistakes: public access, no TLS, no VPC limit.
B. Envelope encryption with the `cryptography` library: a data key (DEK) encrypts data, a master key (KEK,
   the 'customer-managed key' in a KMS) wraps the DEK. Rotating the KEK re-wraps keys, not terabytes.
   Crypto-shredding: delete one customer's DEK and their data is unreadable everywhere, backups included.
C. Scan code for hard-coded secrets before it reaches Git.
"""
import base64
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from common import title

title("A. Bucket policy linter")
POLICIES = {
    "foodrun-lake-prod": {"Statement": [
        {"Effect": "Allow", "Principal": {"AWS": "arn:aws:iam::111122223333:role/lake-writer"}, "Action": "s3:PutObject",
         "Resource": "arn:aws:s3:::foodrun-lake-prod/*", "Condition": {"StringEquals": {"aws:SourceVpce": "vpce-0abc"}}},
        {"Effect": "Deny", "Principal": "*", "Action": "s3:*", "Resource": "arn:aws:s3:::foodrun-lake-prod/*",
         "Condition": {"Bool": {"aws:SecureTransport": "false"}}}]},
    "foodrun-exports": {"Statement": [
        {"Effect": "Allow", "Principal": "*", "Action": "s3:GetObject", "Resource": "arn:aws:s3:::foodrun-exports/*"}]},
    "foodrun-ml-scratch": {"Statement": [
        {"Effect": "Allow", "Principal": {"AWS": "arn:aws:iam::111122223333:root"}, "Action": "s3:*",
         "Resource": "arn:aws:s3:::foodrun-ml-scratch/*"}]},
}


def lint(policy):
    issues = []
    sts = policy["Statement"]
    for s in sts:
        if s["Effect"] == "Allow" and s.get("Principal") in ("*", {"AWS": "*"}):
            issues.append("PUBLIC: Allow to Principal '*' (anyone on the internet)")
        if s["Effect"] == "Allow" and s.get("Action") in ("s3:*", "*"):
            issues.append("BROAD: Allow s3:* (least privilege: name the actions)")
        if s["Effect"] == "Allow" and "Condition" not in s:
            issues.append("NO NETWORK LIMIT: no aws:SourceVpce / aws:SourceIp condition (private endpoint only)")
    if not any(s["Effect"] == "Deny" and "aws:SecureTransport" in json.dumps(s.get("Condition", {})) for s in sts):
        issues.append("NO TLS: missing Deny when aws:SecureTransport is false")
    return issues


for name, pol in POLICIES.items():
    iss = lint(pol)
    print(f"  {name:<20} {'ok' if not iss else ''}")
    for i in iss:
        print(f"     - {i}")
print("  Run this kind of check in CI on Terraform plans (policy as code, Ch 27) and continuously on the")
print("  live account (cloud security posture tools). ⚠️ AWS syntax shown; Azure/GCP have equivalents.")

title("B. Envelope encryption, KEK rotation, crypto-shredding")
kek_v1 = AESGCM.generate_key(bit_length=256)             # lives in the KMS/HSM, never leaves it in real life
customers = {f"cust-{i}": json.dumps({"name": f"Customer {i}", "phone": f"+91-98000000{i:02d}"}) for i in range(1, 6)}
store, wrapped_keys = {}, {}


def wrap(kek, dek):
    nonce = os.urandom(12)
    return nonce + AESGCM(kek).encrypt(nonce, dek, b"dek")


def unwrap(kek, blob):
    return AESGCM(kek).decrypt(blob[:12], blob[12:], b"dek")


for cid, record in customers.items():                     # one DEK per customer (per-subject keys)
    dek = AESGCM.generate_key(bit_length=256)
    nonce = os.urandom(12)
    store[cid] = nonce + AESGCM(dek).encrypt(nonce, record.encode(), cid.encode())
    wrapped_keys[cid] = wrap(kek_v1, dek)


def read(cid, kek):
    dek = unwrap(kek, wrapped_keys[cid])
    blob = store[cid]
    return AESGCM(dek).decrypt(blob[:12], blob[12:], cid.encode()).decode()


print(f"  stored ciphertext for cust-1: {base64.b64encode(store['cust-1'][:24]).decode()}...")
print(f"  read with KEK v1: {read('cust-1', kek_v1)}")
kek_v2 = AESGCM.generate_key(bit_length=256)
data_bytes = sum(len(v) for v in store.values())
for cid in wrapped_keys:                                   # rotation: re-wrap 32-byte keys only
    wrapped_keys[cid] = wrap(kek_v2, unwrap(kek_v1, wrapped_keys[cid]))
print(f"  KEK rotated: re-wrapped {len(wrapped_keys)} keys ({len(wrapped_keys) * 32} B of key material); "
      f"{data_bytes} B of data untouched")
print(f"  read with KEK v2: {read('cust-2', kek_v2)}")
del wrapped_keys["cust-3"]                                 # GDPR/DPDP erasure request for cust-3
try:
    read("cust-3", kek_v2)
except KeyError:
    print("  cust-3's key deleted: their ciphertext (in the lake, in every backup and replica) is now unreadable")
print("  That is crypto-shredding: erasure without rewriting petabytes of Parquet and old backups (Ch 20 lesson 07).")
print("  It only works if wrapped keys live in a key store with its OWN retention, not inside the data backups.")

title("C. Secret scanning before commit")
# The fake secrets are assembled at runtime so this file itself doesn't trip GitHub's push protection.
FAKE_AWS = "AKIA" + "IOSFODNN7EXAMPLE"                      # AWS's documented example key id
FAKE_DBX = "dapi" + "0123456789abcdef" * 2
code = f'''
import boto3
AWS_ACCESS_KEY_ID = "{FAKE_AWS}"
jdbc = "jdbc:postgresql://orders-db:5432/app?user=etl&password=Summer2026!"
token = os.environ["DATABRICKS_TOKEN"]          # good: from the environment / secret scope
headers = {{"Authorization": "Bearer {FAKE_DBX}"}}
'''
RULES = {
    "AWS access key": r"AKIA[0-9A-Z]{16}",
    "password in URL": r"password=[^&\s\"']+",
    "Databricks token": r"dapi[0-9a-f]{32}",
}
for i, line in enumerate(code.strip().splitlines(), 1):
    for name, rx in RULES.items():
        m = re.search(rx, line)
        if m:                                    # report it redacted: scanners must not leak what they find
            red = line.strip().replace(m.group(0), m.group(0)[:6] + "***")
            print(f"  line {i}: {name}: {red}")
print("  The fix is never 'delete the line': the secret is in Git history. Rotate it, then load secrets from")
print("  a secret manager (Key Vault, Secrets Manager, Databricks secret scopes) at runtime. Tools: gitleaks,")
print("  trufflehog, GitHub secret scanning, as a pre-commit hook and in CI.")
