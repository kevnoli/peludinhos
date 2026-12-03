"""CPF handling (spec §7): check digits, AES-GCM encryption with a key
version prefix, and an HMAC blind index for lookups. Both keys come from one
master secret through HKDF (labels `cpf-enc` and `cpf-idx`)."""

import base64
import hashlib
import hmac
import os
import re
from functools import cache

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from app.config import config

KEY_VERSION = "v1"


class InvalidCpf(ValueError):
    pass


def normalize(value: str) -> str:
    """Digits only, validated. Raises InvalidCpf."""
    digits = re.sub(r"\D", "", value)
    if len(digits) != 11 or digits == digits[0] * 11:
        raise InvalidCpf("CPF inválido.")
    for n in (9, 10):
        total = sum(int(d) * w for d, w in zip(digits[:n], range(n + 1, 1, -1), strict=True))
        check = (total * 10) % 11 % 10
        if check != int(digits[n]):
            raise InvalidCpf("CPF inválido.")
    return digits


def mask(digits: str) -> str:
    return f"•••.{digits[3:6]}.{digits[6:9]}-••"


@cache
def _master() -> bytes:
    try:
        raw = config.secret_file.read_bytes().strip()
    except FileNotFoundError as e:
        raise RuntimeError(
            f"Segredo mestre ausente em {config.secret_file}. Gere com `python -m app.cli generate-secret`."
        ) from e
    if len(raw) < 32:
        raise RuntimeError("Segredo mestre curto demais (mínimo 32 bytes).")
    return raw


def _derive(label: bytes) -> bytes:
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=label).derive(_master())


@cache
def _enc_key() -> bytes:
    return _derive(b"cpf-enc")


@cache
def _idx_key() -> bytes:
    return _derive(b"cpf-idx")


def reset_keys() -> None:
    """Forget cached keys (tests, or after replacing the secret file)."""
    for f in (_master, _enc_key, _idx_key):
        f.cache_clear()


def encrypt(digits: str) -> str:
    nonce = os.urandom(12)
    ct = AESGCM(_enc_key()).encrypt(nonce, digits.encode(), KEY_VERSION.encode())
    return f"{KEY_VERSION}:{base64.urlsafe_b64encode(nonce + ct).decode()}"


def decrypt(token: str) -> str:
    version, _, payload = token.partition(":")
    if version != KEY_VERSION:
        raise ValueError(f"Versão de chave desconhecida: {version}")
    raw = base64.urlsafe_b64decode(payload)
    return AESGCM(_enc_key()).decrypt(raw[:12], raw[12:], version.encode()).decode()


def blind_index(digits: str) -> str:
    return hmac.new(_idx_key(), digits.encode(), hashlib.sha256).hexdigest()
