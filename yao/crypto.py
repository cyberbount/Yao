"""Cryptographic primitives used by the Yao archive format."""

from __future__ import annotations

import base64
import binascii
import os
from dataclasses import dataclass

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from .errors import DependencyError, LegacyKdfLimitError

MIN_BACKUP_PASSWORD_LEN = 12
MIN_ACCOUNT_PASSWORD_LEN = 8

# Tightened YAO2 KDF safety limits against untrusted header resource DoS
MIN_KDF_TIME_COST = 1
MAX_KDF_TIME_COST = 10
MIN_KDF_MEMORY_KIB = 8 * 1024
MAX_KDF_MEMORY_KIB = 256 * 1024  # 256 MiB
MIN_KDF_PARALLELISM = 1
MAX_KDF_PARALLELISM = 8
KDF_HASH_LENGTH = 32
MAX_KDF_COST_BUDGET = 1024 * 1024  # time_cost * memory_cost_kib <= 1 GiB-pass

# Legacy YAO1 bounds (permitted only when explicitly authorized for legacy recovery)
LEGACY_MAX_KDF_TIME_COST = 20
LEGACY_MAX_KDF_MEMORY_KIB = 1024 * 1024  # 1 GiB
LEGACY_MAX_KDF_PARALLELISM = 16


def _strict_int(value: object, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"Invalid integer for {label}")
    return value


@dataclass(frozen=True)
class KdfParams:
    """Argon2id parameters stored in an archive header."""

    time_cost: int = 3
    memory_cost_kib: int = 64 * 1024
    parallelism: int = 2
    hash_length: int = 32
    enforce_tight_bounds: bool = True

    def as_dict(self) -> dict[str, int]:
        return {
            "time_cost": self.time_cost,
            "memory_cost_kib": self.memory_cost_kib,
            "parallelism": self.parallelism,
            "hash_length": self.hash_length,
        }

    @classmethod
    def from_dict(
        cls,
        data: dict,
        *,
        allow_legacy_high_bounds: bool = False,
        is_legacy_v1: bool = False,
    ) -> KdfParams:
        if not isinstance(data, dict):
            raise ValueError("Invalid Argon2id parameters")
        expected_keys = {"time_cost", "memory_cost_kib", "parallelism", "hash_length"}
        if set(data.keys()) != expected_keys:
            raise ValueError("Unexpected Argon2id parameter keys")
        t = _strict_int(data["time_cost"], "time_cost")
        m = _strict_int(data["memory_cost_kib"], "memory_cost_kib")
        p = _strict_int(data["parallelism"], "parallelism")
        h = _strict_int(data["hash_length"], "hash_length")

        if h != KDF_HASH_LENGTH:
            raise ValueError("Invalid Argon2id hash_length")
        if t < MIN_KDF_TIME_COST or m < MIN_KDF_MEMORY_KIB or p < MIN_KDF_PARALLELISM:
            raise ValueError("Argon2id parameters below safe minimum")

        fits_tight = (
            t <= MAX_KDF_TIME_COST
            and m <= MAX_KDF_MEMORY_KIB
            and p <= MAX_KDF_PARALLELISM
            and (t * m) <= MAX_KDF_COST_BUDGET
        )
        if fits_tight:
            return cls(
                time_cost=t,
                memory_cost_kib=m,
                parallelism=p,
                hash_length=h,
                enforce_tight_bounds=True,
            )

        fits_legacy = (
            t <= LEGACY_MAX_KDF_TIME_COST
            and m <= LEGACY_MAX_KDF_MEMORY_KIB
            and p <= LEGACY_MAX_KDF_PARALLELISM
        )
        if is_legacy_v1 and fits_legacy:
            if allow_legacy_high_bounds:
                return cls(
                    time_cost=t,
                    memory_cost_kib=m,
                    parallelism=p,
                    hash_length=h,
                    enforce_tight_bounds=False,
                )
            raise LegacyKdfLimitError(
                f"Bản sao YAO1 cũ sử dụng tham số Argon2id vượt giới hạn an toàn mặc định "
                f"(time_cost={t}, memory_cost_kib={m}, parallelism={p}; giới hạn hiện tại: "
                f"t<={MAX_KDF_TIME_COST}, m<={MAX_KDF_MEMORY_KIB} KiB, p<={MAX_KDF_PARALLELISM}, "
                f"t*m<={MAX_KDF_COST_BUDGET}). Có thể cho phép đọc tường minh qua chế độ legacy."
            )
        raise ValueError("Argon2id parameters exceed maximum allowed cost bounds")


def new_salt() -> bytes:
    return os.urandom(16)


def validate_new_backup_password(password: str) -> None:
    """Enforce minimum password length for newly created backups (non-retroactive)."""
    if not isinstance(password, str) or not password:
        raise ValueError("Mật khẩu không được để trống.")
    if len(password) < MIN_BACKUP_PASSWORD_LEN:
        raise ValueError(
            f"Mật khẩu bảo vệ bản sao lưu mới cần tối thiểu {MIN_BACKUP_PASSWORD_LEN} ký tự."
        )


def derive_key(password: str, salt: bytes, params: KdfParams) -> bytes:
    """Derive a 256-bit key with Argon2id.

    Yao uses Argon2id (t=3, m=64 MiB, p=2) as a memory-hard KDF choice; note that
    RFC 9106 §4 uniform memory-constrained guidance uses p=4 lanes, whereas Yao
    selects p=2 lanes to balance desktop CPU load while preserving 64 MiB RAM hardness.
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


def derive_archive_keys(master_key: bytes, header_hash: bytes) -> tuple[bytes, bytes]:
    """Derive independent 256-bit enc_key and manifest_key via HKDF-SHA256 (RFC 5869)."""
    if len(master_key) != 32 or len(header_hash) != 32:
        raise ValueError("Expected 32-byte master_key and header_hash")
    enc_key = HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=header_hash,
        info=b"YAO2-RECORD-AEAD",
    ).derive(master_key)
    manifest_key = HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=header_hash,
        info=b"YAO2-TRAILER-AEAD",
    ).derive(master_key)
    return enc_key, manifest_key


derive_yao2_keys = derive_archive_keys


def b64encode(value: bytes) -> str:
    return base64.b64encode(value).decode("ascii")


def b64decode(value: str) -> bytes:
    if not isinstance(value, str):
        raise ValueError("Expected Base64 string")
    try:
        return base64.b64decode(value.encode("ascii"), validate=True)
    except (UnicodeEncodeError, binascii.Error) as exc:
        raise ValueError("Invalid Base64 value") from exc


def encrypt_chunk(key: bytes, plaintext: bytes, nonce: bytes, aad: bytes) -> bytes:
    return AESGCM(key).encrypt(nonce, plaintext, aad)


def decrypt_chunk(key: bytes, ciphertext: bytes, nonce: bytes, aad: bytes) -> bytes:
    return AESGCM(key).decrypt(nonce, ciphertext, aad)


def evaluate_password_strength(password: str) -> tuple[int, str]:
    """Score password strength on a 0-100 scale with a Vietnamese rating label."""
    if not password:
        return 0, "Chưa nhập"
    length = len(password)
    score = min(45, length * 3)
    has_lower = any(ch.islower() for ch in password)
    has_upper = any(ch.isupper() for ch in password)
    has_digit = any(ch.isdigit() for ch in password)
    has_symbol = any(not ch.isalnum() for ch in password)
    classes = sum((has_lower, has_upper, has_digit, has_symbol))
    if has_lower:
        score += 12
    if has_upper:
        score += 14
    if has_digit:
        score += 14
    if has_symbol:
        score += 15
    if len(set(password)) <= 3:
        score = min(score, 20)
    elif length < 8:
        score = min(score, 38)
    elif length < 10 and classes <= 1:
        score = min(score, 35)
    score = max(1, min(100, score))
    if score < 40:
        return score, "Yếu"
    if score < 70:
        return score, "Trung bình"
    if score < 85:
        return score, "Mạnh"
    return score, "Rất mạnh"
