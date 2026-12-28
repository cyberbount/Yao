"""Path safety, reparse/symlink detection, Windows NTFS rules, and case-collision checks."""

from __future__ import annotations

import os
import re
import stat
import uuid
from collections.abc import Iterable
from pathlib import Path, PurePosixPath

from .errors import UnsafePathError
from .sources import is_wsl

_WIN_FORBIDDEN_CHARS_RE = re.compile(r'[<>:"|?*\x00-\x1f]')
_WIN_RESERVED_NAMES = {
    "CON",
    "PRN",
    "AUX",
    "NUL",
    *{f"COM{i}" for i in range(1, 10)},
    *{f"LPT{i}" for i in range(1, 10)},
}


def _safe_relative_path(raw: str) -> str:
    """Validate and canonicalize an archive entry relative POSIX path."""
    if not raw or "\\" in raw or "\x00" in raw or raw == ".":
        raise UnsafePathError("Archive contains an invalid path")
    if any(ord(ch) < 32 for ch in raw):
        raise UnsafePathError("Archive path contains control characters")
    path = PurePosixPath(raw)
    if (
        path.is_absolute()
        or path.as_posix() != raw
        or any(part in ("", ".", "..") for part in path.parts)
    ):
        raise UnsafePathError(f"Unsafe archive path: {raw}")
    if path.parts and len(path.parts[0]) >= 2 and path.parts[0][1] == ":":
        raise UnsafePathError(f"Drive-prefixed path is not allowed: {raw}")
    return path.as_posix()


def _is_reparse_or_symlink(path: Path) -> bool:
    """Detect POSIX symlinks as well as Windows symlinks, junctions, and reparse points."""
    if path.is_symlink():
        return True
    try:
        st = os.lstat(path)
    except OSError:
        return False
    if getattr(st, "st_reparse_tag", 0):
        return True
    reparse_attr = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x0400)
    return bool(getattr(st, "st_file_attributes", 0) & reparse_attr)


def _iter_path_prefixes_no_resolve(path: Path) -> list[Path]:
    """Return every lexical prefix from anchor/cwd to `path` without calling `.resolve()`."""
    expanded = path.expanduser()
    if expanded.is_absolute():
        cur = Path(expanded.anchor)
        prefixes = [cur]
        parts = expanded.parts[1:]
    else:
        cwd = Path.cwd()
        cur = Path(cwd.anchor)
        prefixes = [cur]
        for part in cwd.parts[1:]:
            cur = cur / part
            prefixes.append(cur)
        parts = expanded.parts

    for part in parts:
        if part in ("", "."):
            continue
        cur = cur / part
        prefixes.append(cur)
    return prefixes


def validate_destination_root_no_symlinks(target: Path) -> None:
    """Reject symlinks, junctions, or reparse points on `target` or any ancestor directory.

    Checks components lexically without `.resolve()` so parent/grandparent links cannot
    be silently traversed before staging creation or commit. This narrows, but does not
    eliminate, kernel-level TOCTOU races if an adversary swaps directories mid-commit.
    """
    for candidate in _iter_path_prefixes_no_resolve(target):
        if _is_reparse_or_symlink(candidate):
            raise UnsafePathError(
                f"Đường dẫn đích hoặc thư mục cha chứa liên kết tượng trưng / reparse point: {candidate}"
            )


def _is_windows_style_destination(target: Path) -> bool:
    """Return True on Windows or when target resolves to a WSL Windows drive mount."""
    if os.name == "nt":
        return True
    if is_wsl():
        for probe in (target, *target.parents):
            try:
                resolved = probe.resolve()
                if (
                    len(resolved.parts) >= 3
                    and resolved.parts[:2] == ("/", "mnt")
                    and len(resolved.parts[2]) == 1
                ):
                    return True
                break
            except OSError:
                continue
    return False


def _is_case_insensitive_fs(target: Path) -> bool:
    """Detect whether the destination filesystem treats names case-insensitively."""
    if os.name == "nt":
        return True
    probe_dir = target
    while probe_dir and not probe_dir.exists():
        if probe_dir.parent == probe_dir:
            break
        probe_dir = probe_dir.parent
    if not probe_dir.is_dir():
        return False
    token = uuid.uuid4().hex[:10]
    lower_probe = probe_dir / f".yao-case-{token}"
    upper_probe = probe_dir / f".YAO-CASE-{token}"
    try:
        with lower_probe.open("wb"):
            pass
        return upper_probe.exists()
    except OSError:
        return _is_windows_style_destination(target)
    finally:
        lower_probe.unlink(missing_ok=True)


def validate_destination_paths(
    relative_paths: Iterable[str],
    target: Path,
    *,
    enforce_windows_rules: bool | None = None,
    case_insensitive: bool | None = None,
) -> None:
    """Validate destination relative paths for platform safety and case collisions."""
    win_rules = (
        _is_windows_style_destination(target)
        if enforce_windows_rules is None
        else enforce_windows_rules
    )
    ci_fs = _is_case_insensitive_fs(target) if case_insensitive is None else case_insensitive
    seen_case: dict[str, str] = {}
    for rel in relative_paths:
        canonical = _safe_relative_path(rel)
        if win_rules:
            for part in PurePosixPath(canonical).parts:
                if _WIN_FORBIDDEN_CHARS_RE.search(part):
                    raise UnsafePathError(
                        f"Tên tệp không hợp lệ trên Windows/NTFS (hoặc chứa ADS ':'): {rel}"
                    )
                if part.endswith((" ", ".")):
                    raise UnsafePathError(
                        f"Tên tệp kết thúc bằng dấu cách/chấm không an toàn trên Windows: {rel}"
                    )
                base = part.split(".", 1)[0].upper()
                if base in _WIN_RESERVED_NAMES:
                    raise UnsafePathError(
                        f"Tên thiết bị dành riêng của Windows không được phép: {rel}"
                    )
        if ci_fs:
            folded = canonical.casefold()
            existing = seen_case.get(folded)
            if existing is not None and existing != canonical:
                raise UnsafePathError(
                    f"Va chạm tên không phân biệt hoa/thường trên hệ thống tệp đích: {existing} vs {canonical}"
                )
            seen_case[folded] = canonical


def _ensure_output_not_in_source(source: Path, output: Path) -> None:
    """Reject writing a backup archive inside or over its own source path."""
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
