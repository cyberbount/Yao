"""Cryptographic primitives used by the Yao archive format."""

from __future__ import annotations

import base64
import os
from dataclasses import dataclass

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .errors import DependencyError


@dataclass(frozen=True)
class KdfParams:
    """Argon2id parameters stored in an archive header."""

    time_cost: int = 3
    memory_cost_kib: int = 64 * 1024
    parallelism: int = 2
    hash_length: int = 32

    def as_dict(self) -> dict[str, int]:
        return {
            "time_cost": self.time_cost,
            "memory_cost_kib": self.memory_cost_kib,
            "parallelism": self.parallelism,
            "hash_length": self.hash_length,
        }

    @classmethod
    def from_dict(cls, data: dict) -> KdfParams:
        try:
            result = cls(
                time_cost=int(data["time_cost"]),
                memory_cost_kib=int(data["memory_cost_kib"]),
                parallelism=int(data["parallelism"]),
                hash_length=int(data["hash_length"]),
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("Invalid Argon2id parameters") from exc
        if not 1 <= result.time_cost <= 20:
            raise ValueError("Invalid Argon2id time cost")
        if not 8 * 1024 <= result.memory_cost_kib <= 1024 * 1024:
            raise ValueError("Invalid Argon2id memory cost")
        if not 1 <= result.parallelism <= 16 or result.hash_length != 32:
            raise ValueError("Invalid Argon2id parameters")
        return result


def new_salt() -> bytes:
    return os.urandom(16)


def derive_key(password: str, salt: bytes, params: KdfParams) -> bytes:
    """Derive a 256-bit key with Argon2id.

    Argon2id is intentionally a required dependency. Falling back silently to
    another KDF would make archives less predictable and weaken the assignment's
    cryptographic design.
    """

    if not password:
        raise ValueError("Password must not be empty")
    try:
        from argon2.low_level import Type, hash_secret_raw
    except ImportError as exc:  # pragma: no cover - depends on environment
        raise DependencyError(
            "argon2-cffi is required. Install dependencies from requirements.txt."
        ) from exc
    return hash_secret_raw(
        password.encode("utf-8"),
        salt,
        time_cost=params.time_cost,
        memory_cost=params.memory_cost_kib,
        parallelism=params.parallelism,
        hash_len=params.hash_length,
        type=Type.ID,
    )


def b64encode(value: bytes) -> str:
    return base64.b64encode(value).decode("ascii")


def b64decode(value: str) -> bytes:
    return base64.b64decode(value.encode("ascii"), validate=True)


def encrypt_chunk(key: bytes, plaintext: bytes, nonce: bytes, aad: bytes) -> bytes:
    return AESGCM(key).encrypt(nonce, plaintext, aad)


def decrypt_chunk(key: bytes, ciphertext: bytes, nonce: bytes, aad: bytes) -> bytes:
    return AESGCM(key).decrypt(nonce, ciphertext, aad)
