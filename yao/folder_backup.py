"""User-facing backup folders containing an encrypted payload and metadata."""

from __future__ import annotations

import json
import os
import shutil
import tempfile
from pathlib import Path

from .archive import HEADER_LIMIT, MAGIC, U32, create_backup, restore_backup
from .errors import InvalidArchiveError
from .sources import check_cancel, normalize_sources, normalize_user_path

PAYLOAD_NAME = "data.enc"
METADATA_NAME = "metadata.json"


def create_folder_backup(
    source, destination, password, *, progress=None, cancelled=None
):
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
        )
        with payload.open("rb") as handle:
            if handle.read(4) != MAGIC:
                raise InvalidArchiveError("Không đọc được dữ liệu vừa tạo.")
            length = U32.unpack(handle.read(4))[0]
            if length > HEADER_LIMIT:
                raise InvalidArchiveError("Metadata vượt giới hạn.")
            header = json.loads(handle.read(length))
        metadata = {
            "format": "Yao backup folder",
            "version": 1,
            "payload": PAYLOAD_NAME,
            "created_at": header["created_at"],
            "source_names": [p.name or p.anchor for p in sources],
            "files": stats.files,
            "directories": stats.directories,
            "bytes_original": stats.bytes_read,
            "cipher": header["cipher"],
            "kdf": header["kdf"],
            "note": "Thông tin mô tả. Tham số giải mã gốc nằm trong data.enc.",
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
            shutil.rmtree(temporary)


def read_folder_metadata(folder):
    folder = Path(normalize_user_path(folder)).expanduser()
    metadata_path = folder / METADATA_NAME
    if (
        not folder.is_dir()
        or not metadata_path.is_file()
        or not (folder / PAYLOAD_NAME).is_file()
    ):
        raise InvalidArchiveError(
            "Chọn thư mục bản sao có đủ metadata.json và data.enc."
        )
    if metadata_path.stat().st_size > HEADER_LIMIT:
        raise InvalidArchiveError("Metadata vượt giới hạn.")
    try:
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        if (
            not isinstance(metadata, dict)
            or metadata.get("format") != "Yao backup folder"
            or metadata.get("version") != 1
        ):
            raise ValueError
        if metadata.get("payload") != PAYLOAD_NAME:
            raise ValueError
    except (ValueError, UnicodeError) as exc:
        raise InvalidArchiveError(
            "metadata.json không đúng định dạng bản sao."
        ) from exc
    return metadata


def restore_folder_backup(
    folder, destination, password, *, overwrite=False, progress=None, cancelled=None
):
    read_folder_metadata(folder)
    folder = Path(normalize_user_path(folder)).expanduser().resolve()
    target = Path(normalize_user_path(destination)).expanduser().resolve()
    if (
        target == folder
        or target.is_relative_to(folder)
        or folder.is_relative_to(target)
    ):
        raise ValueError("Thư mục khôi phục phải tách biệt với thư mục chứa bản sao.")
    return restore_backup(
        folder / PAYLOAD_NAME,
        target,
        password,
        overwrite=overwrite,
        progress=progress,
        cancelled=cancelled,
    )
