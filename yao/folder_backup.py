"""User-facing backup folder container (data.enc + metadata.json) with B2 verification."""

from __future__ import annotations

import json
import os
import shutil
import tempfile
from pathlib import Path

from .archive import (
    ARCHIVE_FORMAT_SHORT,
    HEADER_LIMIT,
    MAGIC_YAO1,
    MAGIC_YAO2,
    U32,
    BackupStats,
    RestoreStats,
    _strict_json_loads,
    create_backup,
    read_archive_info,
    restore_backup,
    verify_archive,
)
from .errors import InvalidArchiveError, MetadataMismatchError
from .path_safety import validate_destination_root_no_symlinks
from .sources import check_cancel, normalize_sources, normalize_user_path

PAYLOAD_NAME = "data.enc"
METADATA_NAME = "metadata.json"


def _verify_folder_metadata_against_stats(metadata: dict, stats: RestoreStats) -> None:
    """Enforce B2 cross-verification of external metadata.json against decoded archive data BEFORE commit."""
    hdr = stats.header_metadata
    if not hdr:
        raise MetadataMismatchError("Không có header đã giải mã để đối chiếu metadata.json.")
    if metadata.get("cipher") != hdr.get("cipher") or metadata.get("kdf") != hdr.get("kdf"):
        raise MetadataMismatchError(
            "metadata.json bên ngoài không khớp thông số mật mã (cipher/kdf) trong data.enc."
        )

    if stats.archive_version == 2:
        trailer = stats.trailer_metadata
        if metadata.get("version") == 2 and metadata.get("archive_id") != hdr.get("archive_id"):
            raise MetadataMismatchError(
                "archive_id trong metadata.json không khớp với header của data.enc."
            )
        checks = (
            ("files", trailer.get("files")),
            ("directories", trailer.get("directories")),
            ("bytes_original", trailer.get("bytes_original")),
            ("created_at", trailer.get("created_at")),
        )
        for field_name, verified_val in checks:
            if metadata.get(field_name) != verified_val:
                raise MetadataMismatchError(
                    f"Trường '{field_name}' trong metadata.json không khớp dữ liệu đã xác thực trong data.enc."
                )
        if metadata.get("version") == 2 and "skipped" in metadata:
            if metadata.get("skipped") != trailer.get("skipped"):
                raise MetadataMismatchError(
                    "Trường 'skipped' trong metadata.json không khớp dữ liệu trong data.enc."
                )
    else:
        for field_name, actual_val in (
            ("files", stats.files),
            ("directories", stats.directories),
            ("bytes_original", stats.bytes_written),
        ):
            if metadata.get(field_name) != actual_val:
                raise MetadataMismatchError(
                    f"Trường '{field_name}' trong metadata.json không khớp dữ liệu giải mã từ YAO1 data.enc."
                )


def create_folder_backup(
    source, destination, password, *, progress=None, cancelled=None, timings=None
) -> BackupStats:
    """Create a B2-compliant backup folder containing YAF data.enc and sanitized preview metadata.json."""
    destination = Path(normalize_user_path(destination)).expanduser().absolute()
    sources = normalize_sources(source)
    if destination.exists():
        raise FileExistsError("Thư mục bản sao đã tồn tại. Hãy đặt tên mới.")
    for item in sources:
        if item.is_dir() and destination.resolve().is_relative_to(item):
            raise ValueError("Nơi lưu bản sao phải nằm ngoài tất cả thư mục nguồn.")
    check_cancel(cancelled)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = Path(tempfile.mkdtemp(prefix=".yao-backup-", dir=destination.parent))
    if os.name == "posix":
        os.chmod(temporary, 0o700)
    try:
        payload = temporary / PAYLOAD_NAME
        stats = create_backup(
            sources,
            payload,
            password,
            progress=progress,
            cancelled=cancelled,
            # This unique staging directory is owned by this operation.
            overwrite=True,
            timings=timings,
        )
        with payload.open("rb") as handle:
            if handle.read(4) not in (MAGIC_YAO2, MAGIC_YAO1):
                raise InvalidArchiveError("Không đọc được dữ liệu vừa tạo.")
            length = U32.unpack(handle.read(4))[0]
            if length < 2 or length > HEADER_LIMIT:
                raise InvalidArchiveError("Metadata vượt giới hạn.")
            header = _strict_json_loads(handle.read(length))
        # B2 policy: never write source_names or sensitive paths into unauthenticated plaintext metadata.json.
        metadata = {
            "format": "Yao backup folder",
            "version": 2,
            "payload": PAYLOAD_NAME,
            "archive_format": ARCHIVE_FORMAT_SHORT,
            "archive_id": header["archive_id"],
            "created_at": stats.created_at,
            "files": stats.files,
            "directories": stats.directories,
            "bytes_original": stats.bytes_read,
            "skipped": stats.skipped,
            "cipher": header["cipher"],
            "kdf": header["kdf"],
            "preview_verified": False,
            "note": "Thông tin xem trước chưa được xác thực mật mã. Dữ liệu xác thực nằm trong data.enc.",
        }
        with (temporary / METADATA_NAME).open("w", encoding="utf-8") as handle:
            json.dump(metadata, handle, ensure_ascii=False, indent=2)
            handle.flush()
            os.fsync(handle.fileno())
        check_cancel(cancelled)
        if destination.exists():
            raise FileExistsError(
                "Thư mục bản sao vừa được tạo bởi tác vụ khác; chọn tên mới."
            )
        temporary.rename(destination)
        return stats
    finally:
        if temporary.exists():
            shutil.rmtree(temporary, ignore_errors=True)


def read_folder_metadata(folder) -> dict:
    """Read and schema-check external metadata.json plus payload header preview (marked unverified)."""
    folder = Path(normalize_user_path(folder)).expanduser()
    metadata_path = folder / METADATA_NAME
    payload_path = folder / PAYLOAD_NAME
    if (
        not folder.is_dir()
        or not metadata_path.is_file()
        or not payload_path.is_file()
    ):
        raise InvalidArchiveError(
            "Chọn thư mục bản sao có đủ metadata.json và data.enc."
        )
    if metadata_path.stat().st_size > HEADER_LIMIT:
        raise InvalidArchiveError("Metadata vượt giới hạn.")
    try:
        raw_bytes = metadata_path.read_bytes()
        metadata = _strict_json_loads(raw_bytes)
        if (
            metadata.get("format") != "Yao backup folder"
            or metadata.get("version") not in (1, 2)
            or isinstance(metadata.get("version"), bool)
        ):
            raise ValueError("Invalid folder metadata version")
        if metadata.get("payload") != PAYLOAD_NAME:
            raise ValueError("Invalid folder payload field")
    except (InvalidArchiveError, ValueError, UnicodeError) as exc:
        raise InvalidArchiveError(
            "metadata.json không đúng định dạng bản sao."
        ) from exc

    payload_info = read_archive_info(payload_path)
    out = dict(metadata)
    out["preview_verified"] = False
    out["archive_format_detected"] = payload_info["format_name"]
    out["payload_version"] = payload_info["version"]
    return out


def verify_folder_backup(
    folder,
    password: str,
    *,
    progress=None,
    cancelled=None,
    allow_legacy_high_kdf: bool = False,
) -> RestoreStats:
    """Verify data.enc integrity AND B2 cross-match with external metadata.json in isolation."""
    metadata = read_folder_metadata(folder)
    folder_path = Path(normalize_user_path(folder)).expanduser().resolve()
    return verify_archive(
        folder_path / PAYLOAD_NAME,
        password,
        progress=progress,
        cancelled=cancelled,
        allow_legacy_high_kdf=allow_legacy_high_kdf,
        pre_commit_check=lambda st: _verify_folder_metadata_against_stats(metadata, st),
    )


def restore_folder_backup(
    folder,
    destination,
    password,
    *,
    overwrite=False,
    progress=None,
    cancelled=None,
    timings=None,
    allow_legacy_high_kdf: bool = False,
    enforce_windows_rules: bool | None = None,
    case_insensitive: bool | None = None,
) -> RestoreStats:
    """Verify archive and B2 metadata cross-match in staging before committing to destination."""
    metadata = read_folder_metadata(folder)
    folder_path = Path(normalize_user_path(folder)).expanduser().resolve()
    raw_target = Path(normalize_user_path(destination)).expanduser()
    validate_destination_root_no_symlinks(raw_target)
    target_resolved = raw_target.resolve()
    if (
        target_resolved == folder_path
        or target_resolved.is_relative_to(folder_path)
        or folder_path.is_relative_to(target_resolved)
    ):
        raise ValueError("Thư mục khôi phục phải tách biệt với thư mục chứa bản sao.")
    return restore_backup(
        folder_path / PAYLOAD_NAME,
        raw_target,
        password,
        overwrite=overwrite,
        progress=progress,
        cancelled=cancelled,
        timings=timings,
        allow_legacy_high_kdf=allow_legacy_high_kdf,
        pre_commit_check=lambda st: _verify_folder_metadata_against_stats(metadata, st),
        enforce_windows_rules=enforce_windows_rules,
        case_insensitive=case_insensitive,
    )
