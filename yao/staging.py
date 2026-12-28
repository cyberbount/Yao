"""Verified staging commit preflight, atomic file replacement, and best-effort rollback."""

from __future__ import annotations

import os
import shutil
import tempfile
import uuid
from collections.abc import Callable
from pathlib import Path

from .errors import RestoreCommitError, RollbackFailedError, TaskCancelledError, UnsafePathError
from .path_safety import (
    _is_case_insensitive_fs,
    _is_reparse_or_symlink,
    validate_destination_paths,
    validate_destination_root_no_symlinks,
)
from .sources import check_cancel


def _move_or_copy_replace(src: Path, dst: Path) -> None:
    """Move src to dst atomically on the same filesystem, falling back cleanly on EXDEV."""
    try:
        os.replace(src, dst)
    except OSError as exc:
        if getattr(exc, "errno", None) != 18:  # EXDEV
            raise
        tmp_dst = dst.with_name(f".{dst.name}.{uuid.uuid4().hex}.tmp")
        try:
            shutil.copy2(src, tmp_dst)
            with tmp_dst.open("rb") as fh:
                os.fsync(fh.fileno())
            os.replace(tmp_dst, dst)
            src.unlink(missing_ok=True)
        except Exception:
            tmp_dst.unlink(missing_ok=True)
            raise


def _preflight_merge(
    staging: Path,
    target: Path,
    overwrite: bool,
    *,
    enforce_windows_rules: bool | None = None,
    case_insensitive: bool | None = None,
) -> list[Path]:
    """Validate destination root/ancestors, reparse/symlink safety, case collisions, and conflicts BEFORE writing."""
    validate_destination_root_no_symlinks(target)
    items = sorted(staging.rglob("*"))
    rel_strings = [item.relative_to(staging).as_posix() for item in items]
    validate_destination_paths(
        rel_strings,
        target,
        enforce_windows_rules=enforce_windows_rules,
        case_insensitive=case_insensitive,
    )

    ci_fs = _is_case_insensitive_fs(target) if case_insensitive is None else case_insensitive
    existing_case_map: dict[str, tuple[str, bool]] = {}
    if ci_fs and not overwrite and target.is_dir():
        for existing_item in target.rglob("*"):
            rel_existing = existing_item.relative_to(target).as_posix()
            existing_case_map[rel_existing.casefold()] = (rel_existing, existing_item.is_dir())

    for item in items:
        rel_posix = item.relative_to(staging).as_posix()
        destination = target / item.relative_to(staging)
        for ancestor in (destination, *destination.parents):
            if ancestor == target.parent:
                break
            if _is_reparse_or_symlink(ancestor):
                raise UnsafePathError(
                    f"Đích chứa liên kết tượng trưng hoặc reparse point: {ancestor}"
                )
        if ci_fs and not overwrite:
            existing_entry = existing_case_map.get(rel_posix.casefold())
            if existing_entry is not None:
                _ex_rel, ex_is_dir = existing_entry
                if item.is_file() or not ex_is_dir:
                    raise FileExistsError(
                        f"Xung đột tên (không phân biệt hoa/thường) đã tồn tại tại đích: {destination}"
                    )
        if destination.exists():
            if item.is_dir() and not destination.is_dir():
                raise FileExistsError(f"Tệp trùng tên thư mục: {destination}")
            if item.is_file() and (not overwrite or destination.is_dir()):
                raise FileExistsError(f"Destination already exists: {destination}")
    return items


def _perform_rollback(
    created_files: list[Path],
    overwritten_backups: list[tuple[Path, Path]],
    created_dirs: list[Path],
    *,
    move_fn: Callable[[Path, Path], None] = _move_or_copy_replace,
) -> tuple[list[str], list[str]]:
    """Attempt best-effort rollback of partial commit; return (errors, preserved_backup_paths)."""
    errors: list[str] = []
    preserved: list[str] = []

    for new_file in reversed(created_files):
        try:
            new_file.unlink(missing_ok=True)
        except OSError as exc:
            errors.append(f"Không thể xóa tệp mới tạo {new_file}: {exc}")

    for orig_dest, backup_copy in reversed(overwritten_backups):
        try:
            orig_dest.parent.mkdir(parents=True, exist_ok=True)
            move_fn(backup_copy, orig_dest)
        except OSError as exc:
            errors.append(f"Không thể hoàn tác {orig_dest}: {exc}")
            preserved.append(str(backup_copy))

    for new_dir in reversed(created_dirs):
        try:
            if new_dir.is_dir():
                new_dir.rmdir()
        except OSError:
            pass

    return errors, preserved


def _merge_staging(
    staging: Path,
    target: Path,
    overwrite: bool,
    *,
    cancelled: Callable[[], bool] | None = None,
    stats=None,
    enforce_windows_rules: bool | None = None,
    case_insensitive: bool | None = None,
    move_fn: Callable[[Path, Path], None] = _move_or_copy_replace,
) -> None:
    """Commit verified staged files into target with preflight checks and best-effort rollback."""
    items = _preflight_merge(
        staging,
        target,
        overwrite,
        enforce_windows_rules=enforce_windows_rules,
        case_insensitive=case_insensitive,
    )
    check_cancel(cancelled)

    target_existed = target.exists()
    target.mkdir(parents=True, exist_ok=True)
    rollback_dir = Path(tempfile.mkdtemp(prefix=".yao-rollback-", dir=target.parent))
    if os.name == "posix":
        os.chmod(rollback_dir, 0o700)

    created_dirs: list[Path] = []
    if not target_existed:
        created_dirs.append(target)
    created_files: list[Path] = []
    overwritten_backups: list[tuple[Path, Path]] = []

    def _ensure_parent_dirs(dir_path: Path) -> None:
        missing: list[Path] = []
        cursor = dir_path
        while cursor != target and cursor != cursor.parent and not cursor.exists():
            missing.append(cursor)
            cursor = cursor.parent
        for part_dir in reversed(missing):
            part_dir.mkdir(exist_ok=True)
            created_dirs.append(part_dir)

    commit_failed_paths: list[str] = []
    try:
        for item in items:
            check_cancel(cancelled)
            relative = item.relative_to(staging)
            destination = target / relative
            if item.is_dir():
                _ensure_parent_dirs(destination)
                continue

            _ensure_parent_dirs(destination.parent)
            if destination.exists():
                if not overwrite:
                    raise FileExistsError(f"Destination already exists: {destination}")
                backup_copy = rollback_dir / relative
                backup_copy.parent.mkdir(parents=True, exist_ok=True)
                move_fn(destination, backup_copy)
                overwritten_backups.append((destination, backup_copy))
                try:
                    move_fn(item, destination)
                except OSError:
                    commit_failed_paths.append(str(destination))
                    raise
            else:
                created_files.append(destination)
                try:
                    move_fn(item, destination)
                except OSError:
                    commit_failed_paths.append(str(destination))
                    raise
    except Exception as commit_exc:
        if isinstance(commit_exc, FileExistsError) and not overwritten_backups and not created_files:
            shutil.rmtree(rollback_dir, ignore_errors=True)
            raise
        if stats is not None:
            stats.rollback_attempted = True
        rb_errors, preserved = _perform_rollback(
            created_files,
            overwritten_backups,
            created_dirs,
            move_fn=move_fn,
        )
        if rb_errors:
            if stats is not None:
                stats.rollback_succeeded = False
            preserved_note = ", ".join(preserved) if preserved else str(rollback_dir)
            raise RollbackFailedError(
                f"Hợp nhất thất bại ({commit_exc}) và hoàn tác chỉ thành công một phần; "
                f"dữ liệu gốc được bảo toàn tại thư mục rollback: {rollback_dir} ({preserved_note}). "
                f"Chi tiết lỗi hoàn tác: {'; '.join(rb_errors)}",
                rollback_succeeded=False,
                rollback_dir=rollback_dir,
                failed_paths=commit_failed_paths or rb_errors,
                preserved_paths=preserved,
            ) from commit_exc

        if stats is not None:
            stats.rollback_succeeded = True
        shutil.rmtree(rollback_dir, ignore_errors=True)
        if isinstance(commit_exc, TaskCancelledError):
            raise
        raise RestoreCommitError(
            f"Ghi dữ liệu vào thư mục đích thất bại nhưng đã hoàn tác an toàn: {commit_exc}",
            rollback_succeeded=True,
            rollback_dir=None,
            failed_paths=commit_failed_paths,
            preserved_paths=[],
        ) from commit_exc

    shutil.rmtree(rollback_dir, ignore_errors=True)
