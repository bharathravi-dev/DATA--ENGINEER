"""PII protection techniques: masking, keyed hashing (pseudonymisation), tokenisation, and envelope encryption
with a key-encryption key (what a KMS / Key Vault does for you). Keys here are generated locally for the lab;
in production they live in AWS KMS, Azure Key Vault or GCP KMS and never in code."""
import base64
import hashlib
import hmac
import os
import secrets

from cryptography.hazmat.primitives.ciphers.aead import AESGCM


def mask_email(e):
    if e is None:
        return None
    user, _, domain = e.partition("@")
    return f"{user[0]}***@{domain}"


def mask_phone(p):
    if p is None:
        return None
    digits = [ch for ch in p if ch.isdigit()]
    return "*" * (len(digits) - 4) + "".join(digits[-4:])


def sha256(v):
    """Plain hash: NOT anonymisation. Anyone with a list of candidate values can recompute it."""
    return hashlib.sha256(v.encode()).hexdigest()


def keyed_hash(v, key):
    """HMAC-SHA256 with a secret key (a 'pepper'): stable for joins, not reversible without the key."""
    return hmac.new(key, v.lower().strip().encode(), hashlib.sha256).hexdigest()


class TokenVault:
    """Tokenisation: replace a value with a random token; the mapping lives only in a locked-down vault."""

    def __init__(self):
        self._fwd, self._rev = {}, {}

    def tokenize(self, v):
        if v not in self._fwd:
            t = "tok_" + secrets.token_hex(8)
            self._fwd[v], self._rev[t] = t, v
        return self._fwd[v]

    def detokenize(self, t):
        return self._rev.get(t)

    def forget(self, v):
        t = self._fwd.pop(v, None)
        self._rev.pop(t, None)


class Kms:
    """Stand-in for a KMS: holds the key-encryption key (KEK) and wraps/unwraps data keys (DEKs)."""

    def __init__(self):
        self._kek = AESGCM(AESGCM.generate_key(bit_length=256))

    def wrap(self, dek):
        nonce = os.urandom(12)
        return nonce + self._kek.encrypt(nonce, dek, b"dek")

    def unwrap(self, blob):
        return self._kek.decrypt(blob[:12], blob[12:], b"dek")


def encrypt_field(v, dek, aad=b""):
    nonce = os.urandom(12)
    return base64.b64encode(nonce + AESGCM(dek).encrypt(nonce, v.encode(), aad)).decode()


def decrypt_field(token, dek, aad=b""):
    raw = base64.b64decode(token)
    return AESGCM(dek).decrypt(raw[:12], raw[12:], aad).decode()
