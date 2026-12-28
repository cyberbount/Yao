"""Streaming, authenticated archive formats: Yao Archive Format (YAF v2, .yaf/.yao) and legacy YAO1."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import shutil
import tempfile
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from struct import Struct

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .crypto import (
    KdfParams,
    b64decode,
    b64encode,
    decrypt_chunk,
    derive_archive_keys,
    derive_key,
    new_salt,
    validate_new_backup_password,
)
from .errors import (
    AuthenticationError,
    InvalidArchiveError,
    LegacyKdfLimitError,
    UnsafePathError,
)
from .path_safety import (
    _ensure_output_not_in_source,
    _is_case_insensitive_fs,
    _is_reparse_or_symlink,
    _is_windows_style_destination,
    _safe_relative_path,
    validate_destination_paths,
    validate_destination_root_no_symlinks,
)
from .sources import check_cancel, iter_sources, normalize_sources
from .staging import _merge_staging, _move_or_copy_replace, _perform_rollback, _preflight_merge

__all__ = [
    "ARCHIVE_EXTENSION",
    "ARCHIVE_FORMAT_NAME",
    "ARCHIVE_FORMAT_SHORT",
    "ARCHIVE_FORMAT_VERSION",
    "BackupStats",
    "DEFAULT_CHUNK_SIZE",
    "FRAME_PREFIX",
    "HEADER_LIMIT",
    "INNER_RECORD",
    "MAGIC",
    "MAGIC_YAO1",
    "MAGIC_YAO2",
    "MAX_ARCHIVE_BYTES",
    "MAX_CHUNK_SIZE",
    "MAX_PATH_BYTES",
    "MAX_RECORDS",
    "MIN_CHUNK_SIZE",
    "PreCommitCheck",
    "ProgressCallback",
    "RestoreStats",
    "TASK_CANCELLED",
    "TASK_FAILED",
    "TASK_PARTIAL_SUCCESS",
    "TASK_SUCCESS",
    "TRAILER_LIMIT",
    "U32",
    "U64",
    "VERIFY_FAILED",
    "VERIFY_LEGACY_UNVERIFIED",
    "VERIFY_NOT_VERIFIED",
    "VERIFY_VERIFIED",
    "VERSION",
    "_ensure_output_not_in_source",
    "_is_case_insensitive_fs",
    "_is_reparse_or_symlink",
    "_is_windows_style_destination",
    "_merge_staging",
    "_move_or_copy_replace",
    "_perform_rollback",
    "_preflight_merge",
    "_safe_relative_path",
    "create_backup",
    "detect_backup_kind",
    "read_archive_info",
    "restore_backup",
    "validate_destination_paths",
    "validate_destination_root_no_symlinks",
    "verify_archive",
]

ARCHIVE_FORMAT_NAME = "Yao Archive Format"
ARCHIVE_FORMAT_SHORT = "YAF"
ARCHIVE_EXTENSION = ".yaf"

MAGIC_YAO1 = b"YAO1"
MAGIC_YAO2 = b"YAO2"
MAGIC = MAGIC_YAO2
VERSION = 2
ARCHIVE_FORMAT_VERSION = VERSION

TASK_SUCCESS = "success"
TASK_PARTIAL_SUCCESS = "partial_success"
TASK_FAILED = "failed"
TASK_CANCELLED = "cancelled"

VERIFY_VERIFIED = "verified"
VERIFY_LEGACY_UNVERIFIED = "legacy_unverified"
VERIFY_FAILED = "verification_failed"
VERIFY_NOT_VERIFIED = "not_verified"

MIN_CHUNK_SIZE = 64 * 1024
MAX_CHUNK_SIZE = 16 * 1024 * 1024
DEFAULT_CHUNK_SIZE = 1024 * 1024

MAX_PATH_BYTES = 32 * 1024
HEADER_LIMIT = 128 * 1024
TRAILER_LIMIT = 256 * 1024
MAX_RECORDS = 1 << 32
MAX_ARCHIVE_BYTES = 1 << 42
_GCM_TAG_LEN = 16

U32 = Struct(">I")
U64 = Struct(">Q")
FRAME_PREFIX = Struct(">cQI")
INNER_RECORD = Struct(">cHQII")

_MIN_TRAILER_CT_LEN = 2 + _GCM_TAG_LEN
_MAX_TRAILER_CT_LEN = TRAILER_LIMIT + _GCM_TAG_LEN


@dataclass
class BackupStats:
    files: int = 0
    directories: int = 0
    bytes_read: int = 0
    skipped: int = 0
    failed: int = 0
    elapsed_seconds: float = 0.0
    archive_version: int = VERSION
    archive_format: str = ARCHIVE_FORMAT_SHORT
    archive_id: str = ""
    created_at: str = ""
    task_status: str = TASK_SUCCESS
    verification_status: str = VERIFY_NOT_VERIFIED
    warnings: list[str] = field(default_factory=list)
    skipped_paths: list[str] = field(default_factory=list)


@dataclass
class RestoreStats:
    files: int = 0
    directories: int = 0
    bytes_written: int = 0
    skipped: int = 0
    failed: int = 0
    elapsed_seconds: float = 0.0
    archive_version: int = VERSION
    archive_format: str = ARCHIVE_FORMAT_SHORT
    task_status: str = TASK_SUCCESS
    package_integrity_verified: bool = False
    verification_status: str = VERIFY_NOT_VERIFIED
    warnings: list[str] = field(default_factory=list)
    header_metadata: dict = field(default_factory=dict)
    trailer_metadata: dict = field(default_factory=dict)
    rollback_attempted: bool = False
    rollback_succeeded: bool = False


ProgressCallback = Callable[[int, str], None]
PreCommitCheck = Callable[[RestoreStats], None]


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _json_bytes(value: dict) -> bytes:
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")


def _strict_json_loads(raw_bytes: bytes) -> dict:
    def _reject_duplicate_keys(pairs: list[tuple[str, object]]) -> dict:
        out: dict = {}
        for k, v in pairs:
            if k in out:
                raise InvalidArchiveError(f"Duplicate JSON key: {k}")
            out[k] = v
        return out

    try:
        text = raw_bytes.decode("utf-8", errors="strict")
        obj = json.loads(text, object_pairs_hook=_reject_duplicate_keys)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise InvalidArchiveError("Malformed UTF-8/JSON header or trailer") from exc
    if not isinstance(obj, dict):
        raise InvalidArchiveError("Expected JSON object")
    return obj


def _strict_int(
    value: object,
    label: str,
    *,
    minimum: int | None = None,
    maximum: int | None = None,
) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise InvalidArchiveError(f"Invalid integer field: {label}")
    if minimum is not None and value < minimum:
        raise InvalidArchiveError(f"Field below minimum: {label}")
    if maximum is not None and value > maximum:
        raise InvalidArchiveError(f"Field above maximum: {label}")
    return value


def _read_exact(handle, size: int) -> bytes:
    data = handle.read(size)
    if len(data) != size:
        raise InvalidArchiveError("Archive ended unexpectedly")
    return data


def _record_aad_v1(
    header: bytes, kind: bytes, path: str, size: int, index: int, length: int
) -> bytes:
    metadata = b"|".join(
        [
            kind,
            path.encode("utf-8"),
            str(size).encode(),
            str(index).encode(),
            str(length).encode(),
        ]
    )
    return header + b"\n" + metadata


class _StagedRecordWriter:
    """Shared sequential staging writer and size invariant verifier for YAF and YAO1."""

    def __init__(
        self, staging: Path, stats: RestoreStats, *, case_insensitive: bool = False
    ) -> None:
        self.staging = staging
        self.stats = stats
        self.case_insensitive = case_insensitive
        self.folded_paths: dict[str, str] = {}
        self.directory_paths: set[str] = set()
        self.file_paths: set[str] = set()
        self.next_chunk: dict[str, int] = {}
        self.expected_sizes: dict[str, int] = {}
        self.received_sizes: dict[str, int] = {}
        self._active_relative: str | None = None
        self._active_handle = None

    def _check_case_collision(self, relative: str) -> None:
        if not self.case_insensitive:
            return
        folded = relative.casefold()
        existing = self.folded_paths.get(folded)
        if existing is not None and existing != relative:
            raise UnsafePathError(
                f"Va chạm tên chỉ khác chữ hoa/thường trên hệ thống tệp đích: {relative} vs {existing}"
            )
        self.folded_paths[folded] = relative

    def add_directory(self, relative: str, size: int, index: int, data_len: int) -> None:
        self._check_case_collision(relative)
        if size or index or data_len:
            raise InvalidArchiveError("Invalid directory record")
        if relative in self.directory_paths or relative in self.file_paths:
            raise InvalidArchiveError("Duplicate archive path")
        self.directory_paths.add(relative)
        (self.staging / Path(*PurePosixPath(relative).parts)).mkdir(
            parents=True, exist_ok=True
        )
        self.stats.directories += 1

    def add_file_chunk(self, relative: str, size: int, index: int, data: bytes) -> None:
        self._check_case_collision(relative)
        data_len = len(data)
        if relative in self.directory_paths:
            raise InvalidArchiveError("Path conflicts with directory record")
        if index != self.next_chunk.get(relative, 0):
            raise InvalidArchiveError("Archive chunks are missing or out of order")

        destination_path = self.staging / Path(*PurePosixPath(relative).parts)
        if relative not in self.expected_sizes:
            if size == 0 and (index != 0 or data_len != 0):
                raise InvalidArchiveError("Invalid empty file record")
            self.file_paths.add(relative)
            self.stats.files += 1
            self.expected_sizes[relative] = size
            self.received_sizes[relative] = 0
            destination_path.parent.mkdir(parents=True, exist_ok=True)
            self._close_active()
            self._active_handle = destination_path.open("wb")
            self._active_relative = relative
        elif self.expected_sizes[relative] != size:
            raise InvalidArchiveError("File size changed between chunks")
        elif self._active_relative != relative:
            self._close_active()
            self._active_handle = destination_path.open("ab")
            self._active_relative = relative

        self.received_sizes[relative] += data_len
        if self.received_sizes[relative] > self.expected_sizes[relative]:
            raise InvalidArchiveError("File chunk exceeds declared file size")
        if self.stats.bytes_written + data_len > MAX_ARCHIVE_BYTES:
            raise InvalidArchiveError("Archive exceeds maximum byte limit")
        if data:
            self._active_handle.write(data)
        self.next_chunk[relative] = index + 1
        self.stats.bytes_written += data_len

    def finalize_and_verify(self) -> None:
        self._close_active()
        for relative, expected_size in self.expected_sizes.items():
            restored_path = self.staging / Path(*PurePosixPath(relative).parts)
            if not restored_path.is_file() or restored_path.stat().st_size != expected_size:
                raise InvalidArchiveError(f"File size verification failed: {relative}")

    def close(self) -> None:
        self._close_active()

    def _close_active(self) -> None:
        if self._active_handle is not None:
            self._active_handle.close()
            self._active_handle = None
            self._active_relative = None


def _parse_and_validate_header(
    magic: bytes,
    header_bytes: bytes,
    *,
    allow_legacy_high_kdf: bool = False,
) -> tuple[int, dict, bytes, KdfParams, int]:
    """Validate HeaderJSON strictly for YAF/YAO2 or legacy YAO1.

    Returns (archive_version, header_obj, salt_bytes, kdf_params, chunk_size).
    """
    header_obj = _strict_json_loads(header_bytes)

    if magic == MAGIC_YAO2:
        expected_top = {"format", "version", "archive_id", "chunk_size", "cipher", "kdf"}
        if set(header_obj.keys()) != expected_top:
            raise InvalidArchiveError("Invalid YAF header keys")
        if header_obj["format"] != "YAO" or _strict_int(header_obj["version"], "version") != 2:
            raise InvalidArchiveError("Invalid YAF header version")
        if header_obj["cipher"] != "AES-256-GCM":
            raise InvalidArchiveError("Unsupported YAF cipher")
        try:
            archive_id = b64decode(header_obj["archive_id"])
        except ValueError as exc:
            raise InvalidArchiveError("Invalid archive_id encoding") from exc
        if len(archive_id) != 16:
            raise InvalidArchiveError("Invalid archive_id length")
        chunk_size = _strict_int(
            header_obj["chunk_size"],
            "chunk_size",
            minimum=MIN_CHUNK_SIZE,
            maximum=MAX_CHUNK_SIZE,
        )
        kdf_obj = header_obj["kdf"]
        if not isinstance(kdf_obj, dict) or set(kdf_obj.keys()) != {"name", "salt", "params"}:
            raise InvalidArchiveError("Invalid YAF kdf object")
        if kdf_obj["name"] != "argon2id":
            raise InvalidArchiveError("Unsupported YAF KDF")
        try:
            salt = b64decode(kdf_obj["salt"])
        except ValueError as exc:
            raise InvalidArchiveError("Invalid salt encoding") from exc
        if len(salt) != 16:
            raise InvalidArchiveError("Invalid salt length")
        try:
            params = KdfParams.from_dict(kdf_obj["params"], is_legacy_v1=False)
        except ValueError as exc:
            raise InvalidArchiveError("Invalid YAF KDF parameters") from exc
        return 2, header_obj, salt, params, chunk_size

    if magic == MAGIC_YAO1:
        try:
            if header_obj.get("format") != "YAO" or _strict_int(header_obj.get("version"), "version") != 1:
                raise InvalidArchiveError("Invalid YAO1 version")
            chunk_size = _strict_int(
                header_obj.get("chunk_size"),
                "chunk_size",
                minimum=MIN_CHUNK_SIZE,
                maximum=MAX_CHUNK_SIZE,
            )
            kdf_obj = header_obj.get("kdf")
            if not isinstance(kdf_obj, dict) or kdf_obj.get("name") != "argon2id":
                raise InvalidArchiveError("Unsupported YAO1 KDF")
            if header_obj.get("cipher") != "AES-256-GCM":
                raise InvalidArchiveError("Unsupported YAO1 cipher")
            salt = b64decode(kdf_obj["salt"])
            if len(salt) != 16:
                raise InvalidArchiveError("Invalid YAO1 salt length")
            params = KdfParams.from_dict(
                kdf_obj["params"],
                allow_legacy_high_bounds=allow_legacy_high_kdf,
                is_legacy_v1=True,
            )
        except LegacyKdfLimitError:
            raise
        except InvalidArchiveError:
            raise
        except (KeyError, TypeError, ValueError) as exc:
            raise InvalidArchiveError("Invalid YAO1 archive header") from exc
        return 1, header_obj, salt, params, chunk_size

    raise InvalidArchiveError("Not a Yao archive")


def detect_backup_kind(path: str | Path) -> str:
    """Detect backup container type by filesystem structure and magic bytes (never extension alone).

    Returns one of: 'YAF' (file with magic b'YAO2'), 'YAO1' (file with magic b'YAO1'),
    or 'FOLDER' (folder containing data.enc and metadata.json).
    """
    target = Path(path).expanduser()
    if not target.exists():
        raise FileNotFoundError(f"Không tìm thấy bản sao lưu: {target}")
    if target.is_dir():
        if (target / "data.enc").is_file() and (target / "metadata.json").is_file():
            return "FOLDER"
        raise InvalidArchiveError("Thư mục không phải gói sao lưu hợp lệ (thiếu data.enc hoặc metadata.json).")
    if not target.is_file():
        raise InvalidArchiveError(f"Đường dẫn không phải tệp archive hoặc thư mục hợp lệ: {target}")
    with target.open("rb") as handle:
        magic = _read_exact(handle, 4)
    if magic == MAGIC_YAO2:
        return ARCHIVE_FORMAT_SHORT
    if magic == MAGIC_YAO1:
        return "YAO1"
    raise InvalidArchiveError("Tệp không có magic bytes YAF/YAO2 hoặc YAO1 hợp lệ.")


def read_archive_info(archive_path: str | Path) -> dict:
    """Read and validate public HeaderJSON metadata from a YAF (.yaf/.yao) or YAO1 file without password."""
    archive = Path(archive_path).expanduser()
    if not archive.is_file():
        raise FileNotFoundError(f"Archive does not exist: {archive}")
    with archive.open("rb") as handle:
        magic = _read_exact(handle, 4)
        if magic not in (MAGIC_YAO1, MAGIC_YAO2):
            raise InvalidArchiveError("Not a Yao archive")
        header_size = U32.unpack(_read_exact(handle, U32.size))[0]
        if header_size < 2 or header_size > HEADER_LIMIT:
            raise InvalidArchiveError("Archive header is outside valid bounds")
        header_bytes = _read_exact(handle, header_size)
    version, header_obj, _salt, params, chunk_size = _parse_and_validate_header(
        magic, header_bytes, allow_legacy_high_kdf=True
    )
    return {
        "format_name": f"{ARCHIVE_FORMAT_NAME} ({ARCHIVE_FORMAT_SHORT})" if version == 2 else "Yao Legacy Format (YAO1)",
        "format": header_obj["format"],
        "version": version,
        "magic": magic.decode("ascii"),
        "extension_expected": ARCHIVE_EXTENSION if version == 2 else ".yao/.enc",
        "archive_id": header_obj.get("archive_id", ""),
        "chunk_size": chunk_size,
        "cipher": header_obj["cipher"],
        "kdf": {
            "name": header_obj["kdf"]["name"],
            "params": params.as_dict(),
        },
        "preview_verified": False,
        "unverified": True,
        "warning": "Thông tin xem trước đọc từ Header chưa được xác thực mật mã cho tới khi giải mã bằng mật khẩu.",
    }


def _build_trailer_bytes(
    *,
    created_at: str,
    source_names: list[str],
    record_count: int,
    files: int,
    directories: int,
    bytes_original: int,
    skipped: int,
    stream_sha256: str,
) -> bytes:
    """Serialize YAF v2 TrailerJSON within TRAILER_LIMIT, bounding large source_names cleanly."""
    names = list(source_names)
    truncated = False
    while True:
        obj = {
            "created_at": created_at,
            "source_count": len(source_names),
            "source_names": names,
            "source_names_truncated": truncated,
            "record_count": record_count,
            "files": files,
            "directories": directories,
            "bytes_original": bytes_original,
            "skipped": skipped,
            "stream_sha256": stream_sha256,
        }
        encoded = _json_bytes(obj)
        if len(encoded) <= TRAILER_LIMIT:
            return encoded
        if not names:
            raise ValueError("Trailer metadata exceeds TRAILER_LIMIT")
        keep = max(0, len(names) // 2)
        if keep == len(names):
            keep -= 1
        names = names[:keep]
        truncated = True


def create_backup(
    source: str | Path | list[str | Path],
    archive_path: str | Path,
    password: str,
    *,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    progress: ProgressCallback | None = None,
    cancelled: Callable[[], bool] | None = None,
    overwrite: bool = False,
    timings: dict[str, float] | None = None,
) -> BackupStats:
    """Create a standalone YAF v2 (.yaf, magic YAO2) authenticated archive using atomic temporary publication."""
    if not isinstance(chunk_size, int) or isinstance(chunk_size, bool):
        raise ValueError("chunk_size must be an integer")
    if chunk_size < MIN_CHUNK_SIZE or chunk_size > MAX_CHUNK_SIZE:
        raise ValueError("chunk_size must be between 64 KiB and 16 MiB")
    validate_new_backup_password(password)

    start = time.perf_counter()
    sources = normalize_sources(source)
    output_path = Path(archive_path).expanduser()
    for path in sources:
        _ensure_output_not_in_source(path, output_path)
    if output_path.exists() and not overwrite:
        raise FileExistsError(f"Bản sao đã tồn tại, hãy chọn tên mới: {output_path}")
    check_cancel(cancelled)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    params = KdfParams()
    salt = new_salt()
    archive_id = os.urandom(16)
    archive_id_b64 = b64encode(archive_id)
    created_at = _now()
    header_obj = {
        "format": "YAO",
        "version": VERSION,
        "archive_id": archive_id_b64,
        "chunk_size": chunk_size,
        "cipher": "AES-256-GCM",
        "kdf": {
            "name": "argon2id",
            "salt": b64encode(salt),
            "params": params.as_dict(),
        },
    }
    header = _json_bytes(header_obj)
    if len(header) > HEADER_LIMIT:
        raise ValueError("Archive header is too large")
    header_hash = hashlib.sha256(header).digest()

    kdf_started = time.perf_counter()
    master_key = derive_key(password, salt, params)
    try:
        enc_key, manifest_key = derive_archive_keys(master_key, header_hash)
    finally:
        del master_key
    kdf_seconds = time.perf_counter() - kdf_started

    io_started = time.perf_counter()
    enc_aead = AESGCM(enc_key)
    man_aead = AESGCM(manifest_key)
    stats = BackupStats(
        archive_version=VERSION,
        archive_format=ARCHIVE_FORMAT_SHORT,
        archive_id=archive_id_b64,
        created_at=created_at,
    )
    temporary = output_path.with_name(f".{output_path.name}.{uuid.uuid4().hex}.tmp")

    def on_skipped(skipped_path: str) -> None:
        stats.skipped += 1
        if len(stats.skipped_paths) < 100:
            stats.skipped_paths.append(skipped_path)

    seq_idx = 0
    try:
        try:
            with temporary.open("wb") as handle:
                if os.name == "posix":
                    os.chmod(temporary, 0o600)
                hdr_len_bytes = U32.pack(len(header))
                handle.write(MAGIC_YAO2)
                handle.write(hdr_len_bytes)
                handle.write(header)
                stream_hasher = hashlib.sha256(MAGIC_YAO2 + hdr_len_bytes + header)

                for relative, path, is_directory in iter_sources(
                    sources, cancelled, on_skipped
                ):
                    check_cancel(cancelled)
                    path_bytes = relative.encode("utf-8")
                    if len(path_bytes) == 0 or len(path_bytes) > MAX_PATH_BYTES:
                        raise ValueError(f"Path is invalid or too long: {relative}")

                    if is_directory:
                        seq_idx = _write_yaf_record(
                            handle,
                            enc_aead,
                            header_hash,
                            stream_hasher,
                            seq_idx,
                            b"D",
                            path_bytes,
                            0,
                            0,
                            b"",
                        )
                        stats.directories += 1
                        continue

                    size = path.stat().st_size
                    if stats.bytes_read + size > MAX_ARCHIVE_BYTES:
                        raise ValueError("Archive exceeds maximum byte limit")
                    try:
                        source_handle = path.open("rb")
                    except PermissionError:
                        if path in sources:
                            raise
                        on_skipped(str(path))
                        continue
                    with source_handle:
                        chunk_index = 0
                        while True:
                            check_cancel(cancelled)
                            chunk = source_handle.read(chunk_size)
                            if not chunk and chunk_index:
                                break
                            seq_idx = _write_yaf_record(
                                handle,
                                enc_aead,
                                header_hash,
                                stream_hasher,
                                seq_idx,
                                b"F",
                                path_bytes,
                                size,
                                chunk_index,
                                chunk,
                            )
                            stats.bytes_read += len(chunk)
                            chunk_index += 1
                            if progress:
                                progress(stats.bytes_read, relative)
                            if not chunk:
                                break
                    stats.files += 1

                trailer_plain = _build_trailer_bytes(
                    created_at=created_at,
                    source_names=[path.name or path.anchor for path in sources],
                    record_count=seq_idx,
                    files=stats.files,
                    directories=stats.directories,
                    bytes_original=stats.bytes_read,
                    skipped=stats.skipped,
                    stream_sha256=stream_hasher.hexdigest(),
                )
                trailer_ct_len = len(trailer_plain) + _GCM_TAG_LEN
                frame_prefix_t = FRAME_PREFIX.pack(b"T", seq_idx, trailer_ct_len)
                nonce_t = b"Y2TR" + U64.pack(seq_idx)
                aad_t = header_hash + frame_prefix_t
                ct_t = man_aead.encrypt(nonce_t, trailer_plain, aad_t)
                handle.write(frame_prefix_t)
                handle.write(ct_t)
                handle.flush()
                os.fsync(handle.fileno())
        finally:
            del enc_key, manifest_key

        check_cancel(cancelled)
        if overwrite:
            os.replace(temporary, output_path)
        else:
            os.link(temporary, output_path)
            temporary.unlink()
    except Exception:
        temporary.unlink(missing_ok=True)
        raise

    if stats.skipped > 0:
        stats.task_status = TASK_PARTIAL_SUCCESS
        stats.warnings.append(
            f"Sao lưu hoàn tất một phần: đã bỏ qua {stats.skipped} liên kết tượng trưng hoặc mục không có quyền đọc."
        )
    else:
        stats.task_status = TASK_SUCCESS

    stats.elapsed_seconds = time.perf_counter() - start
    if timings is not None:
        timings["kdf_seconds"] = kdf_seconds
        timings["encrypt_io_seconds"] = max(0.0, time.perf_counter() - io_started)
        timings["total_seconds"] = stats.elapsed_seconds
    return stats


def _write_yaf_record(
    handle,
    enc_aead: AESGCM,
    header_hash: bytes,
    stream_hasher,
    seq_idx: int,
    kind: bytes,
    path_bytes: bytes,
    size: int,
    chunk_index: int,
    plaintext: bytes,
) -> int:
    if seq_idx >= MAX_RECORDS:
        raise ValueError("Archive exceeds maximum record count")
    inner_hdr = INNER_RECORD.pack(kind, len(path_bytes), size, chunk_index, len(plaintext))
    inner_plain = inner_hdr + path_bytes + plaintext
    ct_len = len(inner_plain) + _GCM_TAG_LEN
    frame_prefix = FRAME_PREFIX.pack(b"R", seq_idx, ct_len)
    nonce = b"Y2RC" + U64.pack(seq_idx)
    aad = header_hash + frame_prefix
    ct_and_tag = enc_aead.encrypt(nonce, inner_plain, aad)
    handle.write(frame_prefix)
    handle.write(ct_and_tag)
    stream_hasher.update(frame_prefix)
    stream_hasher.update(ct_and_tag)
    return seq_idx + 1


def _decode_yaf_to_staging(
    handle,
    staging: Path,
    header_bytes: bytes,
    salt: bytes,
    params: KdfParams,
    chunk_size: int,
    password: str,
    progress: ProgressCallback | None,
    cancelled: Callable[[], bool] | None,
    stats: RestoreStats,
    *,
    case_insensitive: bool = False,
) -> tuple[float, float]:
    header_hash = hashlib.sha256(header_bytes).digest()
    kdf_started = time.perf_counter()
    master_key = derive_key(password, salt, params)
    try:
        enc_key, manifest_key = derive_archive_keys(master_key, header_hash)
    finally:
        del master_key
    kdf_seconds = time.perf_counter() - kdf_started

    decrypt_started = time.perf_counter()
    enc_aead = AESGCM(enc_key)
    man_aead = AESGCM(manifest_key)
    stream_hasher = hashlib.sha256(MAGIC_YAO2 + U32.pack(len(header_bytes)) + header_bytes)

    min_r_ct = INNER_RECORD.size + 1 + _GCM_TAG_LEN
    max_r_ct = INNER_RECORD.size + MAX_PATH_BYTES + chunk_size + _GCM_TAG_LEN
    writer = _StagedRecordWriter(staging, stats, case_insensitive=case_insensitive)
    expected_seq = 0
    saw_trailer = False

    try:
        while True:
            check_cancel(cancelled)
            prefix_bytes = _read_exact(handle, FRAME_PREFIX.size)
            ftype, seq_idx, ct_len = FRAME_PREFIX.unpack(prefix_bytes)
            if seq_idx != expected_seq:
                raise InvalidArchiveError("Archive records are missing, duplicated, or out of order")

            if ftype == b"R":
                if expected_seq >= MAX_RECORDS or not (min_r_ct <= ct_len <= max_r_ct):
                    raise InvalidArchiveError("Archive record length is outside valid bounds")
                ct_and_tag = _read_exact(handle, ct_len)
                stream_hasher.update(prefix_bytes)
                stream_hasher.update(ct_and_tag)
                nonce = b"Y2RC" + U64.pack(seq_idx)
                aad = header_hash + prefix_bytes
                try:
                    plaintext = enc_aead.decrypt(nonce, ct_and_tag, aad)
                except InvalidTag as exc:
                    raise AuthenticationError(
                        "Mật khẩu sai hoặc bản sao lưu đã bị thay đổi"
                    ) from exc

                if len(plaintext) < INNER_RECORD.size + 1:
                    raise InvalidArchiveError("Malformed inner record payload")
                kind, path_len, size, index, data_len = INNER_RECORD.unpack_from(plaintext, 0)
                if path_len == 0 or path_len > MAX_PATH_BYTES or data_len > chunk_size:
                    raise InvalidArchiveError("Invalid inner record header bounds")
                if len(plaintext) != INNER_RECORD.size + path_len + data_len:
                    raise InvalidArchiveError("Inner record payload length mismatch")

                raw_path_bytes = plaintext[INNER_RECORD.size : INNER_RECORD.size + path_len]
                data_bytes = plaintext[INNER_RECORD.size + path_len :]
                try:
                    raw_path = raw_path_bytes.decode("utf-8", errors="strict")
                except UnicodeDecodeError as exc:
                    raise InvalidArchiveError("Archive path is not valid UTF-8") from exc
                relative = _safe_relative_path(raw_path)

                if kind == b"D":
                    writer.add_directory(relative, size, index, data_len)
                elif kind == b"F":
                    writer.add_file_chunk(relative, size, index, data_bytes)
                    if progress:
                        progress(stats.bytes_written, relative)
                else:
                    raise InvalidArchiveError("Unknown inner record type")
                expected_seq += 1
                continue

            if ftype == b"T":
                if not (_MIN_TRAILER_CT_LEN <= ct_len <= _MAX_TRAILER_CT_LEN):
                    raise InvalidArchiveError("Trailer frame length outside valid bounds")
                ct_and_tag_t = _read_exact(handle, ct_len)
                if handle.read(1) != b"":
                    raise InvalidArchiveError("Archive contains unexpected trailing data")
                nonce_t = b"Y2TR" + U64.pack(seq_idx)
                aad_t = header_hash + prefix_bytes
                try:
                    trailer_plain = man_aead.decrypt(nonce_t, ct_and_tag_t, aad_t)
                except InvalidTag as exc:
                    raise AuthenticationError(
                        "Mật khẩu sai hoặc bản sao lưu đã bị thay đổi"
                    ) from exc

                trailer = _strict_json_loads(trailer_plain)
                expected_trailer_keys = {
                    "created_at",
                    "source_count",
                    "source_names",
                    "source_names_truncated",
                    "record_count",
                    "files",
                    "directories",
                    "bytes_original",
                    "skipped",
                    "stream_sha256",
                }
                if set(trailer.keys()) != expected_trailer_keys:
                    raise InvalidArchiveError("Invalid YAF trailer schema")
                if not isinstance(trailer["created_at"], str) or not isinstance(
                    trailer["source_names"], list
                ) or not isinstance(trailer["source_names_truncated"], bool):
                    raise InvalidArchiveError("Invalid YAF trailer field types")
                if not all(isinstance(s, str) for s in trailer["source_names"]):
                    raise InvalidArchiveError("Invalid source_names list in trailer")
                _strict_int(trailer["source_count"], "source_count", minimum=0)
                trailer_skipped = _strict_int(trailer["skipped"], "skipped", minimum=0)
                if _strict_int(trailer["record_count"], "record_count", minimum=0) != expected_seq:
                    raise InvalidArchiveError("Archive record count does not match trailer")
                if _strict_int(trailer["files"], "files", minimum=0) != stats.files:
                    raise InvalidArchiveError("Archive file count does not match trailer")
                if _strict_int(trailer["directories"], "directories", minimum=0) != stats.directories:
                    raise InvalidArchiveError("Archive directory count does not match trailer")
                if _strict_int(trailer["bytes_original"], "bytes_original", minimum=0) != stats.bytes_written:
                    raise InvalidArchiveError("Archive byte count does not match trailer")
                stream_digest = trailer["stream_sha256"]
                if not isinstance(stream_digest, str) or not hmac.compare_digest(
                    stream_digest, stream_hasher.hexdigest()
                ):
                    raise InvalidArchiveError("Archive stream SHA-256 verification failed")

                stats.trailer_metadata = trailer
                stats.skipped = trailer_skipped
                stats.package_integrity_verified = True
                stats.verification_status = VERIFY_VERIFIED
                stats.task_status = TASK_SUCCESS
                if trailer_skipped > 0:
                    stats.warnings.append(
                        f"Bản sao gốc từng bỏ qua {trailer_skipped} mục nguồn khi tạo; toàn bộ dữ liệu trong archive đã được xác thực."
                    )
                saw_trailer = True
                break

            raise InvalidArchiveError("Unknown archive frame type")

        if not saw_trailer:  # pragma: no cover -- defensive guard
            raise InvalidArchiveError("Archive missing authenticated trailer")

        writer.finalize_and_verify()
    finally:
        del enc_key, manifest_key, enc_aead, man_aead
        writer.close()

    return kdf_seconds, max(0.0, time.perf_counter() - decrypt_started)


def _decode_yao1_to_staging(
    handle,
    staging: Path,
    header_bytes: bytes,
    salt: bytes,
    params: KdfParams,
    chunk_size: int,
    password: str,
    progress: ProgressCallback | None,
    cancelled: Callable[[], bool] | None,
    stats: RestoreStats,
    *,
    case_insensitive: bool = False,
) -> tuple[float, float]:
    kdf_started = time.perf_counter()
    key = derive_key(password, salt, params)
    kdf_seconds = time.perf_counter() - kdf_started
    decrypt_started = time.perf_counter()

    writer = _StagedRecordWriter(staging, stats, case_insensitive=case_insensitive)
    try:
        while True:
            check_cancel(cancelled)
            kind = _read_exact(handle, 1)
            if kind == b"E":
                if handle.read(1) != b"":
                    raise InvalidArchiveError("Archive contains unexpected trailing data")
                break
            if kind not in (b"D", b"F"):
                raise InvalidArchiveError("Unknown archive record")
            path_length = U32.unpack(_read_exact(handle, U32.size))[0]
            if path_length == 0 or path_length > MAX_PATH_BYTES:
                raise InvalidArchiveError("Invalid archive path length")
            try:
                raw_path = _read_exact(handle, path_length).decode("utf-8", errors="strict")
            except UnicodeDecodeError as exc:
                raise InvalidArchiveError("Archive path is not valid UTF-8") from exc
            relative = _safe_relative_path(raw_path)
            size = U64.unpack(_read_exact(handle, U64.size))[0]
            index = U32.unpack(_read_exact(handle, U32.size))[0]
            plaintext_length = U32.unpack(_read_exact(handle, U32.size))[0]
            if plaintext_length > chunk_size:
                raise InvalidArchiveError(
                    "Archive record chunk length exceeds declared header chunk_size"
                )
            nonce = _read_exact(handle, 12)
            ciphertext = _read_exact(handle, plaintext_length + _GCM_TAG_LEN)
            aad = _record_aad_v1(header_bytes, kind, relative, size, index, plaintext_length)
            try:
                plaintext = decrypt_chunk(key, ciphertext, nonce, aad)
            except InvalidTag as exc:
                raise AuthenticationError(
                    "Mật khẩu sai hoặc bản sao lưu đã bị thay đổi"
                ) from exc
            if len(plaintext) != plaintext_length:
                raise InvalidArchiveError("Invalid record length")

            if kind == b"D":
                writer.add_directory(relative, size, index, plaintext_length)
            else:
                writer.add_file_chunk(relative, size, index, plaintext)
                if progress:
                    progress(stats.bytes_written, relative)
        writer.finalize_and_verify()
    finally:
        del key
        writer.close()

    stats.package_integrity_verified = False
    stats.verification_status = VERIFY_LEGACY_UNVERIFIED
    stats.task_status = TASK_SUCCESS
    stats.warnings.append(
        "Định dạng cũ YAO1: từng bản ghi riêng lẻ đã qua xác thực GCM, "
        "nhưng định dạng YAO1 không hỗ trợ xác thực toàn vẹn danh sách tệp cấp gói như YAF."
    )
    return kdf_seconds, max(0.0, time.perf_counter() - decrypt_started)


def _decode_archive_to_staging(
    archive: Path,
    staging: Path,
    password: str,
    *,
    progress: ProgressCallback | None = None,
    cancelled: Callable[[], bool] | None = None,
    allow_legacy_high_kdf: bool = False,
    case_insensitive: bool | None = None,
) -> tuple[RestoreStats, float, float]:
    if not password:
        raise ValueError("Password must not be empty")
    resolved_ci = (
        _is_case_insensitive_fs(staging)
        if case_insensitive is None
        else case_insensitive
    )
    with archive.open("rb") as handle:
        magic = _read_exact(handle, 4)
        if magic not in (MAGIC_YAO1, MAGIC_YAO2):
            raise InvalidArchiveError("Not a Yao archive")
        header_size = U32.unpack(_read_exact(handle, U32.size))[0]
        if header_size < 2 or header_size > HEADER_LIMIT:
            raise InvalidArchiveError("Archive header is outside valid bounds")
        header = _read_exact(handle, header_size)
        version, header_obj, salt, params, chunk_size = _parse_and_validate_header(
            magic, header, allow_legacy_high_kdf=allow_legacy_high_kdf
        )
        stats = RestoreStats(
            archive_version=version,
            archive_format=ARCHIVE_FORMAT_SHORT if version == 2 else "YAO1",
            header_metadata=header_obj,
        )
        if version == 2:
            kdf_s, dec_s = _decode_yaf_to_staging(
                handle,
                staging,
                header,
                salt,
                params,
                chunk_size,
                password,
                progress,
                cancelled,
                stats,
                case_insensitive=resolved_ci,
            )
        else:
            kdf_s, dec_s = _decode_yao1_to_staging(
                handle,
                staging,
                header,
                salt,
                params,
                chunk_size,
                password,
                progress,
                cancelled,
                stats,
                case_insensitive=resolved_ci,
            )
    return stats, kdf_s, dec_s


def verify_archive(
    archive_path: str | Path,
    password: str,
    *,
    progress: ProgressCallback | None = None,
    cancelled: Callable[[], bool] | None = None,
    allow_legacy_high_kdf: bool = False,
    pre_commit_check: PreCommitCheck | None = None,
) -> RestoreStats:
    """Verify full cryptographic & structural integrity of a YAF (.yaf/.yao) or YAO1 archive in isolation."""
    archive = Path(archive_path).expanduser()
    if not archive.is_file():
        raise FileNotFoundError(f"Archive does not exist: {archive}")
    start = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix=".yao-verify-") as tmp:
        staging = Path(tmp)
        if os.name == "posix":
            os.chmod(staging, 0o700)
        stats, _kdf_s, _dec_s = _decode_archive_to_staging(
            archive,
            staging,
            password,
            progress=progress,
            cancelled=cancelled,
            allow_legacy_high_kdf=allow_legacy_high_kdf,
        )
        if pre_commit_check is not None:
            pre_commit_check(stats)
    stats.elapsed_seconds = time.perf_counter() - start
    return stats


def restore_backup(
    archive_path: str | Path,
    destination: str | Path,
    password: str,
    *,
    overwrite: bool = False,
    progress: ProgressCallback | None = None,
    cancelled: Callable[[], bool] | None = None,
    timings: dict[str, float] | None = None,
    allow_legacy_high_kdf: bool = False,
    pre_commit_check: PreCommitCheck | None = None,
    enforce_windows_rules: bool | None = None,
    case_insensitive: bool | None = None,
) -> RestoreStats:
    """Verify and restore a YAF (.yaf/.yao) or legacy YAO1 archive through a private staging directory."""
    archive = Path(archive_path).expanduser()
    target = Path(destination).expanduser()
    if not archive.is_file():
        raise FileNotFoundError(f"Archive does not exist: {archive}")
    validate_destination_root_no_symlinks(target)

    staging_base = target.parent
    staging_base.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=".yao-restore-", dir=staging_base))
    if os.name == "posix":
        os.chmod(staging, 0o700)

    start = time.perf_counter()
    try:
        stats, kdf_seconds, decrypt_seconds = _decode_archive_to_staging(
            archive,
            staging,
            password,
            progress=progress,
            cancelled=cancelled,
            allow_legacy_high_kdf=allow_legacy_high_kdf,
            case_insensitive=case_insensitive,
        )
        if pre_commit_check is not None:
            pre_commit_check(stats)
        check_cancel(cancelled)
        if progress:
            progress(
                stats.bytes_written, "Đang kiểm tra đích và ghi dữ liệu đã xác thực…"
            )
        merge_started = time.perf_counter()
        _merge_staging(
            staging,
            target,
            overwrite,
            cancelled=cancelled,
            stats=stats,
            enforce_windows_rules=enforce_windows_rules,
            case_insensitive=case_insensitive,
            move_fn=_move_or_copy_replace,
        )
        merge_seconds = time.perf_counter() - merge_started
    finally:
        shutil.rmtree(staging, ignore_errors=True)
    stats.elapsed_seconds = time.perf_counter() - start
    if timings is not None:
        timings["kdf_seconds"] = kdf_seconds
        timings["decrypt_staging_seconds"] = max(0.0, decrypt_seconds)
        timings["merge_seconds"] = max(0.0, merge_seconds)
        timings["total_seconds"] = stats.elapsed_seconds
    return stats
