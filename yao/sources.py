"""Source selection and cancellable inventory; no file contents are modified."""

from __future__ import annotations

import os
import platform
import re
import stat
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from .errors import TaskCancelledError

_WIN_DRIVE_RE = re.compile(r"^([A-Za-z]):(?:[\\/](.*))?$")


def is_wsl() -> bool:
    """Return True when executing inside Windows Subsystem for Linux (WSL/WSL2)."""
    if os.name != "posix":
        return False
    if Path("/mnt/wsl").exists() or "microsoft" in platform.release().lower():
        return True
    try:
        return "microsoft" in Path("/proc/version").read_text(encoding="utf-8", errors="ignore").lower()
    except OSError:
        return False


_is_wsl = is_wsl


def normalize_user_path(value: str | Path) -> str:
    """Normalize user-entered paths, mapping Windows drive paths when running on WSL."""
    if isinstance(value, Path):
        return str(value)
    text = value.strip()
    if not text:
        return ""
    if is_wsl():
        match = _WIN_DRIVE_RE.match(text)
        if match:
            drive_root = Path("/mnt") / match.group(1).lower()
            if drive_root.is_dir():
                rest = (match.group(2) or "").replace("\\", "/").lstrip("/")
                return str(drive_root / rest) if rest else str(drive_root)
    return text


def check_cancel(cancelled: Callable[[], bool] | None) -> None:
    if cancelled and cancelled():
        raise TaskCancelledError("Đã hủy tác vụ.")


def normalize_sources(source: str | Path | Sequence[str | Path]) -> list[Path]:
    values = [source] if isinstance(source, (str, Path)) else list(source)
    if not values:
        raise ValueError("Chưa chọn nguồn dữ liệu.")
    result = []
    for value in values:
        path = Path(normalize_user_path(value)).expanduser().absolute()
        if _is_skipped_reparse_or_link(path):
            raise ValueError(f"Hãy chọn nguồn thật thay cho liên kết: {path}")
        if not path.exists():
            raise FileNotFoundError(f"Nguồn không tồn tại: {path}")
        if not path.is_file() and not path.is_dir():
            raise ValueError(f"Nguồn không phải tệp hoặc thư mục thông thường: {path}")
        path = path.resolve()
        if any(
            path == parent or (parent.is_dir() and path.is_relative_to(parent))
            for parent in result
        ):
            continue
        result = [
            other
            for other in result
            if not (path.is_dir() and other.is_relative_to(path))
        ]
        result.append(path)
    return result


def _is_skipped_reparse_or_link(path: Path) -> bool:
    """Detect POSIX symlinks as well as Windows NTFS junctions / reparse points."""
    if path.is_symlink():
        return True
    if hasattr(path, "is_junction") and path.is_junction():
        return True
    try:
        st = os.lstat(path)
    except OSError:
        return False
    reparse_attr = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x0400)
    return bool(getattr(st, "st_reparse_tag", 0) or (getattr(st, "st_file_attributes", 0) & reparse_attr))


def iter_source(
    source: Path, cancelled=None, skipped=None
) -> Iterator[tuple[str, Path, bool]]:
    check_cancel(cancelled)
    if source.is_file():
        yield source.name, source, False
        return

    def onerror(error):
        if isinstance(error, PermissionError):
            target = Path(error.filename) if error.filename else None
            if target is not None and target != source:
                if skipped:
                    skipped(error.filename)
                return
        raise error

    for current, dirnames, filenames in os.walk(
        source, followlinks=False, onerror=onerror
    ):
        check_cancel(cancelled)
        current_path = Path(current)
        for name in list(dirnames):
            if _is_skipped_reparse_or_link(current_path / name):
                dirnames.remove(name)
                if skipped:
                    skipped(str(current_path / name))
        dirnames.sort()
        relative = current_path.relative_to(source)
        if relative != Path("."):
            yield relative.as_posix(), current_path, True
        for filename in sorted(filenames):
            check_cancel(cancelled)
            path = current_path / filename
            try:
                is_reg = (
                    not _is_skipped_reparse_or_link(path)
                    and stat.S_ISREG(path.stat().st_mode)
                )
            except PermissionError:
                is_reg = False
            if not is_reg:
                if skipped:
                    skipped(str(path))
                continue
            yield path.relative_to(source).as_posix(), path, False


def iter_sources(sources: list[Path], cancelled=None, skipped=None):
    used = set()
    for source in sources:
        label = source.name or source.anchor.replace(":", "").strip("/\\") or "root"
        original = label
        number = 2
        while label.casefold() in used:
            label = f"{original}-{number}"
            number += 1
        used.add(label.casefold())
        if len(sources) > 1 and source.is_dir():
            yield label, source, True
        for relative, path, directory in iter_source(source, cancelled, skipped):
            if len(sources) > 1:
                relative = f"{label}/{relative}" if source.is_dir() else label
            yield relative, path, directory


@dataclass
class ScanResult:
    files: int = 0
    directories: int = 0
    bytes_total: int = 0
    skipped: int = 0
    preview: list[tuple[str, int]] = field(default_factory=list)
    sources: list[str] = field(default_factory=list)


def scan_sources(source, *, progress=None, cancelled=None) -> ScanResult:
    sources = normalize_sources(source)
    result = ScanResult(sources=[str(path) for path in sources])

    def skip(path):
        result.skipped += 1

    for relative, path, directory in iter_sources(sources, cancelled, skip):
        if directory:
            result.directories += 1
        else:
            size = path.stat().st_size
            result.files += 1
            result.bytes_total += size
            if len(result.preview) < 250:
                result.preview.append((relative, size))
        if progress:
            progress(result.bytes_total, str(path))
    return result
