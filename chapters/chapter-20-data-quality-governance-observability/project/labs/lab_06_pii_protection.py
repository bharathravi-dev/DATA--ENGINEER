"""Lab 06: protecting PII: masking, plain vs keyed hashing, tokenisation, envelope encryption, and
role-based dynamic masking in SQL (the Unity Catalog column-mask / Snowflake masking-policy idea)."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pii  # noqa: E402
from common import con, title  # noqa: E402

c = con()
cust = c.sql("SELECT customer_id, name, email, phone FROM customers ORDER BY customer_id LIMIT 2000").df()
e, p = cust.email[0], cust.phone[0]

title("1. the techniques on one customer")
key = os.urandom(32)                    # in production: a secret from Key Vault / Secrets Manager
vault, kms = pii.TokenVault(), pii.Kms()
dek = os.urandom(32)
wrapped = kms.wrap(dek)
rows = [("original", e, p),
        ("masked", pii.mask_email(e), pii.mask_phone(p)),
        ("sha256 (plain)", pii.sha256(e)[:20] + "...", pii.sha256(p)[:20] + "..."),
        ("HMAC keyed hash", pii.keyed_hash(e, key)[:20] + "...", pii.keyed_hash(p, key)[:20] + "..."),
        ("token", vault.tokenize(e), vault.tokenize(p)),
        ("AES-GCM encrypted", pii.encrypt_field(e, dek)[:24] + "...", pii.encrypt_field(p, dek)[:24] + "...")]
for name, a, b in rows:
    print(f"  {name:18s} {a:38s} {b}")
print(f"  decrypt with the unwrapped data key: {pii.decrypt_field(pii.encrypt_field(e, dek), kms.unwrap(wrapped))}")
print(f"  detokenize: {vault.detokenize(vault.tokenize(e))}")

title("2. why a plain hash is not anonymisation")
leaked = list(cust.email.sample(500, random_state=1))          # an attacker has a leaked marketing list
plain = {pii.sha256(x) for x in cust.email}
keyed = {pii.keyed_hash(x, key) for x in cust.email}
print(f"  attacker hashes 500 leaked emails and matches the 'anonymised' table:")
print(f"    plain sha256: {sum(pii.sha256(x) in plain for x in leaked)} of 500 re-identified")
print(f"    HMAC (secret key): {sum(pii.sha256(x) in keyed or pii.keyed_hash(x, os.urandom(32)) in keyed for x in leaked)} of 500")
print("  Phone numbers are worse: ~10^10 possible values can be brute-forced in minutes. Hashing is")
print("  pseudonymisation (still personal data under GDPR/DPDP); keyed hashes at least need the key.")

title("3. joins still work on keyed hashes (same input, same output)")
orders = c.sql("SELECT o.order_id, c.email FROM orders o JOIN customers c USING (customer_id) LIMIT 1000").df()
orders["email_h"] = orders.email.map(lambda x: pii.keyed_hash(x, key))
cust["email_h"] = cust.email.map(lambda x: pii.keyed_hash(x, key))
joined = orders[["order_id", "email_h"]].merge(cust[["customer_id", "email_h"]], on="email_h")
print(f"  1000 orders joined to customers on the hashed email: {len(joined)} matches, no raw email in either table")

title("4. dynamic masking by role, in SQL")
c.execute("""CREATE OR REPLACE MACRO mask_email(e, role) AS
             CASE WHEN role IN ('privacy_officer', 'support_lead') THEN e
                  WHEN e IS NULL THEN NULL ELSE e[1] || '***@' || split_part(e, '@', 2) END""")
# a "secure view": readers query customers_v and never get the base table; the session's role decides the output
c.execute("CREATE TEMP TABLE session_ctx(role VARCHAR)")
c.execute("""CREATE VIEW customers_v AS SELECT customer_id, mask_email(email, (SELECT role FROM session_ctx)) AS email
             FROM customers""")
for role in ["analyst", "support_lead"]:
    c.execute("DELETE FROM session_ctx")
    c.execute("INSERT INTO session_ctx VALUES (?)", [role])
    r = c.sql("SELECT * FROM customers_v ORDER BY 1 LIMIT 2").fetchall()
    print(f"  as {role:13s}: {r}")
print("""  Unity Catalog:  CREATE FUNCTION mask_email(e STRING) RETURN CASE WHEN is_account_group_member('support') THEN e
                                                  ELSE regexp_replace(e, '^.', '*') END;
                  ALTER TABLE customers ALTER COLUMN email SET MASK mask_email;      (+ row filters for rows)
  Snowflake: masking policies; BigQuery: policy tags with data masking; Purview / Lake Formation: tag-based access.""")

title("5. choosing a technique")
print("""  masking          display/analytics where the value isn't needed           irreversible view of the value
  keyed hash       join and count distinct without seeing the value          pseudonymous; protect the key
  tokenisation     systems that must occasionally get the real value back    vault holds the mapping
  encryption       store the value, readable only with a key                 crypto-shredding (lab 07)
  drop / aggregate the best protection: don't collect or keep what you don't need""")
