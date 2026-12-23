"""Streaming, authenticated archive format for Yao."""

from __future__ import annotations

import binascii
import json
import os
import shutil
import struct
import tempfile
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath

from cryptography.exceptions import InvalidTag

from .crypto import (
    KdfParams,
    b64decode,
    b64encode,
    decrypt_chunk,
    derive_key,
    encrypt_chunk,
    new_salt,
)
from .errors import AuthenticationError, InvalidArchiveError, UnsafePathError
from .sources import check_cancel, iter_sources, normalize_sources

MAGIC = b"YAO1"
VERSION = 1
DEFAULT_CHUNK_SIZE = 1024 * 1024
MAX_PATH_BYTES = 32 * 1024
HEADER_LIMIT = 128 * 1024
U32 = struct.Struct(">I")
U64 = struct.Struct(">Q")


@dataclass
class BackupStats:
    files: int = 0
    directories: int = 0
    bytes_read: int = 0
    skipped: int = 0
    elapsed_seconds: float = 0.0


@dataclass
class RestoreStats:
    files: int = 0
    directories: int = 0
    bytes_written: int = 0
    elapsed_seconds: float = 0.0


ProgressCallback = Callable[[int, str], None]


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _json_bytes(value: dict) -> bytes:
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")


def _read_exact(handle, size: int) -> bytes:
    data = handle.read(size)
    if len(data) != size:
        raise InvalidArchiveError("Archive ended unexpectedly")
    return data


def _safe_relative_path(raw: str) -> str:
    if not raw or "\\" in raw:
        raise UnsafePathError("Archive contains an invalid path")
    path = PurePosixPath(raw)
    if (
        path.is_absolute()
        or path.as_posix() != raw
        or any(part in ("", ".", "..") for part in path.parts)
    ):
        raise UnsafePathError(f"Unsafe archive path: {raw}")
    return path.as_posix()


def _record_aad(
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


def _ensure_output_not_in_source(source: Path, output: Path) -> None:
    source = source.resolve()
    output = output.resolve()
    if source.is_dir():
        try:
            output.relative_to(source)
        except ValueError:
            return
        raise ValueError("The archive cannot be stored inside the source directory")
    if source == output:
        raise ValueError("The archive path cannot be the source file")


def create_backup(
    source: str | Path | list[str | Path],
    archive_path: str | Path,
    password: str,
    *,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    progress: ProgressCallback | None = None,
    cancelled: Callable[[], bool] | None = None,
    overwrite: bool = False,
) -> BackupStats:
    """Create an authenticated `.yao` archive using an atomic final rename."""

    if chunk_size < 64 * 1024 or chunk_size > 16 * 1024 * 1024:
        raise ValueError("chunk_size must be between 64 KiB and 16 MiB")
    start = time.perf_counter()
    sources = normalize_sources(source)
    source_path = sources[0]
    output_path = Path(archive_path).expanduser()
    for path in sources:
        _ensure_output_not_in_source(path, output_path)
    if output_path.exists() and not overwrite:
        raise FileExistsError(f"Bản sao đã tồn tại, hãy chọn tên mới: {output_path}")
    check_cancel(cancelled)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    params = KdfParams()
    salt = new_salt()
    key = derive_key(password, salt, params)
    header_obj = {
        "format": "YAO",
        "version": VERSION,
        "created_at": _now(),
        "source_name": source_path.name,
        "source_names": [path.name for path in sources],
        "chunk_size": chunk_size,
        "kdf": {
            "name": "argon2id",
            "salt": b64encode(salt),
            "params": params.as_dict(),
        },
        "cipher": "AES-256-GCM",
    }
    header = _json_bytes(header_obj)
    if len(header) > HEADER_LIMIT:
        raise ValueError("Archive header is too large")

    stats = BackupStats()
    temporary = output_path.with_name(f".{output_path.name}.{uuid.uuid4().hex}.tmp")

    def on_skipped(_path: str) -> None:
        stats.skipped += 1

    try:
        with temporary.open("wb") as handle:
            handle.write(MAGIC)
            handle.write(U32.pack(len(header)))
            handle.write(header)
            for relative, path, is_directory in iter_sources(
                sources, cancelled, on_skipped
            ):
                check_cancel(cancelled)
                path_bytes = relative.encode("utf-8")
                if len(path_bytes) > MAX_PATH_BYTES:
                    raise ValueError(f"Path is too long: {relative}")
                if is_directory:
                    _write_record(handle, header, key, b"D", relative, 0, 0, b"")
                    stats.directories += 1
                    continue
                size = path.stat().st_size
                with path.open("rb") as source_handle:
                    chunk_index = 0
                    while True:
                        check_cancel(cancelled)
                        chunk = source_handle.read(chunk_size)
                        if not chunk and chunk_index:
                            break
                        _write_record(
                            handle,
                            header,
                            key,
                            b"F",
                            relative,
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
            handle.write(b"E")
            handle.flush()
            os.fsync(handle.fileno())
        check_cancel(cancelled)
        if overwrite:
            os.replace(temporary, output_path)
        else:
            # Publish without replacing a file created since the initial check.
            os.link(temporary, output_path)
            temporary.unlink()
    except Exception:
        temporary.unlink(missing_ok=True)
        raise
    stats.elapsed_seconds = time.perf_counter() - start
    return stats


def _write_record(
    handle,
    header: bytes,
    key: bytes,
    kind: bytes,
    path: str,
    size: int,
    index: int,
    plaintext: bytes,
) -> None:
    path_bytes = path.encode("utf-8")
    nonce = os.urandom(12)
    aad = _record_aad(header, kind, path, size, index, len(plaintext))
    ciphertext = encrypt_chunk(key, plaintext, nonce, aad)
    handle.write(kind)
    handle.write(U32.pack(len(path_bytes)))
    handle.write(path_bytes)
    handle.write(U64.pack(size))
    handle.write(U32.pack(index))
    handle.write(U32.pack(len(plaintext)))
    handle.write(nonce)
    handle.write(ciphertext)


def restore_backup(
    archive_path: str | Path,
    destination: str | Path,
    password: str,
    *,
    overwrite: bool = False,
    progress: ProgressCallback | None = None,
    cancelled: Callable[[], bool] | None = None,
) -> RestoreStats:
    """Verify and restore an archive through a staging directory."""

    archive = Path(archive_path).expanduser()
    target = Path(destination).expanduser()
    if not archive.is_file():
        raise FileNotFoundError(f"Archive does not exist: {archive}")
    target.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=".yao-restore-", dir=target.parent))
    start = time.perf_counter()
    stats = RestoreStats()
    try:
        with archive.open("rb") as handle:
            if _read_exact(handle, len(MAGIC)) != MAGIC:
                raise InvalidArchiveError("Not a Yao archive")
            header_size = U32.unpack(_read_exact(handle, U32.size))[0]
            if header_size > HEADER_LIMIT:
                raise InvalidArchiveError("Archive header is too large")
            header = _read_exact(handle, header_size)
            try:
                header_obj = json.loads(header.decode("utf-8"))
                if header_obj["format"] != "YAO" or header_obj["version"] != VERSION:
                    raise ValueError
                if (
                    header_obj["kdf"]["name"] != "argon2id"
                    or header_obj["cipher"] != "AES-256-GCM"
                ):
                    raise ValueError
                salt = b64decode(header_obj["kdf"]["salt"])
                params = KdfParams.from_dict(header_obj["kdf"]["params"])
            except (
                KeyError,
                TypeError,
                ValueError,
                UnicodeDecodeError,
                binascii.Error,
                json.JSONDecodeError,
            ) as exc:
                raise InvalidArchiveError("Invalid archive header") from exc
            key = derive_key(password, salt, params)
            directory_paths: set[str] = set()
            file_paths: set[str] = set()
            next_chunk: dict[str, int] = {}
            expected_sizes: dict[str, int] = {}
            active_relative: str | None = None
            active_handle = None
            try:
                while True:
                    check_cancel(cancelled)
                    kind = _read_exact(handle, 1)
                    if kind == b"E":
                        if handle.read(1) != b"":
                            raise InvalidArchiveError(
                                "Archive contains unexpected trailing data"
                            )
                        break
                    if kind not in (b"D", b"F"):
                        raise InvalidArchiveError("Unknown archive record")
                    path_length = U32.unpack(_read_exact(handle, U32.size))[0]
                    if path_length == 0 or path_length > MAX_PATH_BYTES:
                        raise InvalidArchiveError("Invalid archive path length")
                    try:
                        raw_path = _read_exact(handle, path_length).decode("utf-8")
                    except UnicodeDecodeError as exc:
                        raise InvalidArchiveError(
                            "Archive path is not valid UTF-8"
                        ) from exc
                    relative = _safe_relative_path(raw_path)
                    size = U64.unpack(_read_exact(handle, U64.size))[0]
                    index = U32.unpack(_read_exact(handle, U32.size))[0]
                    plaintext_length = U32.unpack(_read_exact(handle, U32.size))[0]
                    nonce = _read_exact(handle, 12)
                    ciphertext = _read_exact(handle, plaintext_length + 16)
                    aad = _record_aad(
                        header, kind, relative, size, index, plaintext_length
                    )
                    try:
                        plaintext = decrypt_chunk(key, ciphertext, nonce, aad)
                    except InvalidTag as exc:
                        raise AuthenticationError(
                            "Mật khẩu sai hoặc bản sao lưu đã bị thay đổi"
                        ) from exc
                    if len(plaintext) != plaintext_length:
                        raise InvalidArchiveError("Invalid record length")
                    destination_path = staging / Path(*PurePosixPath(relative).parts)
                    if kind == b"D":
                        if size or index or plaintext:
                            raise InvalidArchiveError("Invalid directory record")
                        if relative in directory_paths or relative in file_paths:
                            raise InvalidArchiveError("Duplicate archive path")
                        directory_paths.add(relative)
                        destination_path.mkdir(parents=True, exist_ok=True)
                        stats.directories += 1
                        continue
                    if relative in directory_paths:
                        raise InvalidArchiveError("Path conflicts with another record")
                    if index != next_chunk.get(relative, 0):
                        raise InvalidArchiveError(
                            "Archive chunks are missing or out of order"
                        )
                    if relative not in expected_sizes:
                        file_paths.add(relative)
                        stats.files += 1
                        expected_sizes[relative] = size
                        if size == 0 and (index != 0 or plaintext_length != 0):
                            raise InvalidArchiveError("Invalid empty file record")
                        destination_path.parent.mkdir(parents=True, exist_ok=True)
                        if active_handle is not None:
                            active_handle.close()
                            active_handle = None
                        active_handle = destination_path.open("wb")
                        active_relative = relative
                    elif expected_sizes[relative] != size:
                        raise InvalidArchiveError("File size changed between chunks")
                    elif active_relative != relative:
                        if active_handle is not None:
                            active_handle.close()
                        active_handle = destination_path.open("ab")
                        active_relative = relative
                    if plaintext:
                        active_handle.write(plaintext)
                    next_chunk[relative] = index + 1
                    stats.bytes_written += len(plaintext)
                    if progress:
                        progress(stats.bytes_written, relative)
            finally:
                if active_handle is not None:
                    active_handle.close()
            for relative, expected_size in expected_sizes.items():
                restored_path = staging / Path(*PurePosixPath(relative).parts)
                if (
                    not restored_path.is_file()
                    or restored_path.stat().st_size != expected_size
                ):
                    raise InvalidArchiveError(
                        f"File size verification failed: {relative}"
                    )
        check_cancel(cancelled)
        if progress:
            progress(
                stats.bytes_written, "Đang ghi dữ liệu đã kiểm tra vào thư mục đích…"
            )
        # Once publishing starts, finish it rather than interrupt halfway.
        _merge_staging(staging, target, overwrite)
    except Exception:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    shutil.rmtree(staging, ignore_errors=True)
    stats.elapsed_seconds = time.perf_counter() - start
    return stats


def _merge_staging(staging: Path, target: Path, overwrite: bool) -> None:
    items = sorted(staging.rglob("*"))
    if target.is_symlink():
        raise UnsafePathError("Thư mục đích không được là liên kết tượng trưng.")
    # Discover all known name/type conflicts before changing destination contents.
    for item in items:
        destination = target / item.relative_to(staging)
        for ancestor in (destination, *destination.parents):
            if ancestor == target.parent:
                break
            if ancestor.is_symlink():
                raise UnsafePathError(f"Đích chứa liên kết tượng trưng: {ancestor}")
        if destination.exists():
            if item.is_dir() and not destination.is_dir():
                raise FileExistsError(f"Tệp trùng tên thư mục: {destination}")
            if item.is_file() and (not overwrite or destination.is_dir()):
                raise FileExistsError(f"Destination already exists: {destination}")
    for item in items:
        relative = item.relative_to(staging)
        destination = target / relative
        if item.is_dir():
            destination.mkdir(parents=True, exist_ok=True)
            continue
        destination.parent.mkdir(parents=True, exist_ok=True)
        if destination.exists() and not overwrite:
            raise FileExistsError(f"Destination already exists: {destination}")
        os.replace(item, destination) if overwrite else shutil.copy2(item, destination)
